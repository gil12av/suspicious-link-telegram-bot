# =============================================================================
# אפליקציית בוט טלגרם
# קובץ זה מכיל רק את הלוגיקה הספציפית לטלגרם:
# - טיפול באירועי טלגרם (/start, הודעות טקסט)
# - ניהול מחזור חיי הבוט
# - לוגינג ושגיאות
# =============================================================================

from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telegram import MessageEntity, Update, InlineKeyboardButton, InlineKeyboardMarkup

import logging

from core.config import config
from core.pipeline import analyze_message
from core.formatters import format_message_analysis, format_error_message

# הגדרת לוג
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
# httpx רושם ב-INFO את כתובת הבקשה המלאה, והיא כוללת את הטוקן של הבוט
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

ACTION_CHECK_ANOTHER = "check_another"
ACTION_HOW_IT_WORKS = "how_it_works"
ACTION_SAFETY_TIPS = "safety_tips"


def _main_menu_keyboard() -> InlineKeyboardMarkup:
    """Inline actions shown after welcome and analysis replies."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Check another URL", callback_data=ACTION_CHECK_ANOTHER)],
        [
            InlineKeyboardButton("How it works", callback_data=ACTION_HOW_IT_WORKS),
            InlineKeyboardButton("Safety tips", callback_data=ACTION_SAFETY_TIPS),
        ],
    ])


async def _send_followup_actions(message):
    """Send a small follow-up with actions for the next step."""
    await message.reply_text(
        "Want to check another link? Send me a new URL or tap one of the options below.",
        reply_markup=_main_menu_keyboard()
    )


# תגובה לפעולת /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "Hi, I'm ClickSafe.\n\n"
        "Send me any link and I'll check it for phishing signals like threat-feed matches, "
        "SSL status, redirects and domain age.\n\n"
        "You can paste a full URL like `https://example.com` whenever you're ready."
    )
    await update.message.reply_text(
        welcome_text,
        reply_markup=_main_menu_keyboard(),
        parse_mode="Markdown"
    )


def _linked_urls(message) -> list[str]:
    """קישורים שטלגרם זיהתה, כולל קישור שמסתתר מאחורי טקסט אחר"""
    entities = message.parse_entities([MessageEntity.URL, MessageEntity.TEXT_LINK])
    return [entity.url or text for entity, text in entities.items()]


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """טיפול בהודעות טקסט עם קישורים"""
    text = update.message.text.strip()

    try:
        # הרצת צינור העיבוד
        analysis = analyze_message(text, _linked_urls(update.message))

        # עיצוב התוצאות להודעות טלגרם
        messages = format_message_analysis(analysis)

        # No URL detected — reply with a friendly prompt + keyboard
        if messages == [None]:
            await update.message.reply_text(
                "I didn't spot a link in that message.\n\n"
                "Paste any URL (e.g. `https://example.com`) and I'll check it for you.",
                reply_markup=_main_menu_keyboard(),
                parse_mode="Markdown"
            )
            return

        # שליחת כל ההודעות
        for message in messages:
            await update.message.reply_text(message)

        await _send_followup_actions(update.message)

    except Exception as e:
        logger.exception("Error processing message")
        await update.message.reply_text(format_error_message())


async def handle_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button actions."""
    query = update.callback_query
    await query.answer()

    if query.data == ACTION_CHECK_ANOTHER:
        await query.message.reply_text(
            "Send me the next URL and I'll analyze it for you.",
            reply_markup=_main_menu_keyboard()
        )
        return

    if query.data == ACTION_HOW_IT_WORKS:
        await query.message.reply_text(
            "I review the link using a few signals:\n"
            "1. Threat intelligence feeds\n"
            "2. SSL availability\n"
            "3. Redirect behavior\n"
            "4. Domain age when available\n\n"
            "Then I give one answer with the reasons, and tell you what I could not check. "
            "No check can guarantee that a site is safe.",
            reply_markup=_main_menu_keyboard()
        )
        return

    if query.data == ACTION_SAFETY_TIPS:
        await query.message.reply_text(
            "Quick safety tips:\n"
            "- Avoid entering passwords after opening unexpected links\n"
            "- Be extra careful with login, wallet, banking, and delivery pages\n"
            "- Check the domain carefully for misspellings\n"
            "- If something feels off, do not continue",
            reply_markup=_main_menu_keyboard()
        )
        return


# מטפל שגיאות גלובלי – כדי שלא תראה שוב את 'No error handlers are registered'
async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE):
    logging.exception("Unhandled error", exc_info=context.error)
    if hasattr(update, "message") and update.message:
        await update.message.reply_text(format_error_message())


def create_app():
    """יצירת אפליקציית הבוט"""
    if not config.bot_token:
        raise ValueError("BOT_TOKEN not found in environment variables")

    app = ApplicationBuilder().token(config.bot_token).build()

    # רישום ה-handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(handle_action))
    app.add_error_handler(on_error)

    return app


def run_bot():
    """הרצת הבוט (חסימתית)"""
    app = create_app()
    print("🤖 bot running…")
    app.run_polling()
