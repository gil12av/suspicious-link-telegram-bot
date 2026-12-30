"""Tests for the Telegram handlers. Update and Context are mocked, nothing is sent."""
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from telegram import InlineKeyboardMarkup, MessageEntity

from app import telegram_bot as bot
from core import conversation
from core.schemas import AnalysisResult, MessageAnalysis, MlResult, UrlResult, Verdict


def _update(text=None, caption=None, chat_type="private", entities=None) -> MagicMock:
    update = MagicMock()
    message = update.message
    message.text, message.caption = text, caption
    message.chat.type = chat_type
    message.chat.send_action = AsyncMock()
    message.parse_entities.return_value = entities or {}
    message.parse_caption_entities.return_value = entities or {}
    message.reply_text = AsyncMock()
    update.effective_user.first_name = "דנה"
    return update


def _callback(action: str) -> MagicMock:
    update = MagicMock()
    update.callback_query.data = action
    update.callback_query.answer = AsyncMock()
    update.callback_query.message.reply_text = AsyncMock()
    return update


def _replies(update) -> list[str]:
    return [call.args[0] for call in update.message.reply_text.call_args_list]


def _found(*verdicts) -> MessageAnalysis:
    results = [
        AnalysisResult(
            UrlResult("https://a.com", "https://a.com", "a.com", 900, True, 0, [], verdict=verdict),
            MlResult("unknown", None, None, []),
        )
        for verdict in verdicts
    ]
    return MessageAnalysis("", ["https://a.com"] * len(results), results)


async def _send(update, analysis):
    with patch("app.telegram_bot.analyze_message", return_value=analysis) as analyze:
        await bot.handle_message(update, MagicMock())
    return analyze


async def test_start_greets_by_name_with_buttons():
    update = _update()
    await bot.start(update, MagicMock())
    call = update.message.reply_text.call_args
    assert "דנה" in call.args[0] and "ClickSafe" in call.args[0]
    assert isinstance(call.kwargs["reply_markup"], InlineKeyboardMarkup)


@pytest.mark.parametrize("verdict, has_button", [
    (Verdict.DANGEROUS, True), (Verdict.SUSPICIOUS, True),
    (Verdict.NO_FINDINGS, False), (Verdict.INCOMPLETE, False),
])
async def test_one_reply_per_link_and_a_button_only_after_a_warning(verdict, has_button):
    update = _update("https://a.com")
    await _send(update, _found(verdict))
    assert len(_replies(update)) == 1
    markup = update.message.reply_text.call_args.kwargs["reply_markup"]
    assert (markup is not None) is has_button
    update.message.chat.send_action.assert_awaited_once()


async def test_two_links_get_two_replies():
    update = _update("https://a.com https://b.com")
    await _send(update, _found(Verdict.NO_FINDINGS, Verdict.SUSPICIOUS))
    assert len(_replies(update)) == 2


@pytest.mark.parametrize("verdict, helped", [(Verdict.SUSPICIOUS, True), (Verdict.NO_FINDINGS, False)])
async def test_someone_who_already_clicked_a_bad_link_gets_help(verdict, helped):
    update = _update("נכנסתי ל https://a.com")
    await _send(update, _found(verdict))
    assert (conversation.ALREADY_CLICKED in _replies(update)) is helped


async def test_message_without_a_link_gets_a_conversation_reply():
    update = _update("תודה!")
    await _send(update, _found())
    assert _replies(update)[0] in conversation._REPLIES[conversation.Intent.THANKS]


async def test_group_chat_without_a_link_is_left_alone():
    update = _update("מה קורה חברים", chat_type="group")
    await _send(update, _found())
    assert _replies(update) == []
    update.message.chat.send_action.assert_not_awaited()


async def test_link_hidden_behind_text_is_checked():
    hidden = MessageEntity(MessageEntity.TEXT_LINK, 0, 10, url="https://evil.com/login")
    analyze = await _send(_update("bank.co.il", entities={hidden: "bank.co.il"}), _found(Verdict.SUSPICIOUS))
    analyze.assert_called_once_with("bank.co.il", ["https://evil.com/login"])


async def test_photo_caption_is_checked():
    analyze = await _send(_update(caption="https://a.com"), _found(Verdict.NO_FINDINGS))
    analyze.assert_called_once_with("https://a.com", [])


async def test_failure_sends_a_friendly_error():
    update = _update("https://a.com")
    with patch("app.telegram_bot.analyze_message", side_effect=Exception("crash")):
        await bot.handle_message(update, MagicMock())
    assert _replies(update) == [conversation.ERROR]


@pytest.mark.parametrize("action, reply", [
    *bot.ACTION_REPLIES.items(), ("check_another", conversation.HOW_IT_WORKS),
])
async def test_buttons_reply_including_ones_from_old_messages(action, reply):
    update = _callback(action)
    await bot.handle_action(update, MagicMock())
    update.callback_query.answer.assert_awaited_once()
    update.callback_query.message.reply_text.assert_awaited_once_with(reply)


def test_bot_token_is_not_logged(caplog):
    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with caplog.at_level(logging.INFO), httpx.Client(transport=transport) as client:
        client.post("https://api.telegram.org/botFAKETOKEN/getUpdates")
    assert "FAKETOKEN" not in caplog.text


def test_app_builds_with_all_handlers(monkeypatch):
    monkeypatch.setattr(bot.config, "bot_token", "123456:FAKE")
    assert len(bot.create_app().handlers[0]) == 5
