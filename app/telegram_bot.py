# =============================================================================
# אפליקציית בוט טלגרם: קבלת הודעות ושליחת תשובות
# הניסוחים נמצאים ב-core/conversation.py וב-core/formatters.py
# =============================================================================

import asyncio
import logging

from telegram import (
    BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, MessageEntity, Update,
)
from telegram.constants import ChatAction, ChatType, ParseMode
from telegram.ext import (
    ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, Defaults, MessageHandler, filters,
)

from core import conversation
from core.config import config
from core.conversation import Intent
from core.formatters import format_message_analysis
from core.pipeline import analyze_message
from core.schemas import Verdict

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
# httpx רושם ב-INFO את כתובת הבקשה המלאה, והיא כוללת את הטוקן של הבוט
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

ACTION_HOW_IT_WORKS = "how_it_works"
ACTION_SAFETY_TIPS = "safety_tips"
ACTION_ALREADY_CLICKED = "already_clicked"

ACTION_REPLIES = {
    ACTION_HOW_IT_WORKS: conversation.HOW_IT_WORKS,
    ACTION_SAFETY_TIPS: conversation.SAFETY_TIPS,
    ACTION_ALREADY_CLICKED: conversation.ALREADY_CLICKED,
}


def _menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔍 מה אני בודק", callback_data=ACTION_HOW_IT_WORKS),
            InlineKeyboardButton("🛡 טיפים", callback_data=ACTION_SAFETY_TIPS),
        ],
        [InlineKeyboardButton("😟 כבר נכנסתי לקישור", callback_data=ACTION_ALREADY_CLICKED)],
    ])


def _after_warning() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("😟 כבר נכנסתי לקישור", callback_data=ACTION_ALREADY_CLICKED)],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        conversation.welcome(user.first_name if user else None), reply_markup=_menu()
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(conversation.HOW_IT_WORKS, reply_markup=_menu())


def _text_and_links(message) -> tuple[str, list[str]]:
    """הטקסט או הכיתוב, והקישורים שטלגרם זיהתה, כולל קישור שמסתתר מאחורי טקסט אחר"""
    types = [MessageEntity.URL, MessageEntity.TEXT_LINK]
    if message.text:
        text, entities = message.text, message.parse_entities(types)
    else:
        text, entities = message.caption or "", message.parse_caption_entities(types)
    return text.strip(), [entity.url or shown for entity, shown in entities.items()]


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """הודעת טקסט, או תמונה עם כיתוב"""
    message = update.message
    is_private = message.chat.type == ChatType.PRIVATE

    try:
        text, links = _text_and_links(message)
        if is_private or links:
            await message.chat.send_action(ChatAction.TYPING)
        # הבדיקה איטית וחוסמת, ולכן רצה בצד כדי לא לתקוע את הבוט
        analysis = await asyncio.to_thread(analyze_message, text, links)

        if not analysis.results:
            # בקבוצה הבוט לא מתערב בשיחה שאין בה קישור
            if is_private:
                intent, reply = conversation.reply_without_link(text)
                await message.reply_text(
                    reply, reply_markup=_menu() if intent in (Intent.HELP, Intent.OTHER) else None
                )
            return

        warned = False
        for result, reply in zip(analysis.results, format_message_analysis(analysis)):
            is_warning = result.url_result.verdict in (Verdict.DANGEROUS, Verdict.SUSPICIOUS)
            warned = warned or is_warning
            await message.reply_text(
                reply, do_quote=True, reply_markup=_after_warning() if is_warning else None
            )
        if warned and is_private and conversation.says_already_clicked(text):
            await message.reply_text(conversation.ALREADY_CLICKED)

    except Exception:
        logger.exception("Error processing message")
        await message.reply_text(conversation.ERROR)


async def handle_not_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """מדבקה, הקלטה או תמונה בלי כיתוב"""
    await update.message.reply_text(conversation.NOT_TEXT)


async def handle_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """לחיצה על כפתור. כפתור ישן מהודעה קודמת מקבל את ההסבר הכללי."""
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(ACTION_REPLIES.get(query.data, conversation.HOW_IT_WORKS))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error("Unhandled error", exc_info=context.error)


async def _set_commands(app):
    await app.bot.set_my_commands([
        BotCommand("start", "להתחיל"),
        BotCommand("help", "מה אני בודק"),
    ])


def create_app():
    """יצירת אפליקציית הבוט"""
    if not config.bot_token:
        raise ValueError("BOT_TOKEN not found in environment variables")

    defaults = Defaults(
        parse_mode=ParseMode.HTML,
        # תצוגה מקדימה הופכת גם קישור מסוכן ללחיץ
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )
    app = ApplicationBuilder().token(config.bot_token).defaults(defaults).post_init(_set_commands).build()

    new_message = filters.UpdateType.MESSAGE
    not_text = filters.PHOTO | filters.VIDEO | filters.VOICE | filters.AUDIO | filters.Sticker.ALL | filters.Document.ALL
    app.add_handler(CommandHandler("start", start, filters=new_message))
    app.add_handler(CommandHandler("help", help_command, filters=new_message))
    app.add_handler(MessageHandler(new_message & (filters.TEXT | filters.CAPTION) & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(new_message & filters.ChatType.PRIVATE & not_text, handle_not_text))
    app.add_handler(CallbackQueryHandler(handle_action))
    app.add_error_handler(on_error)
    return app


def run_bot():
    """הרצת הבוט (חסימתית)"""
    app = create_app()
    print("🤖 bot running…")
    app.run_polling()
