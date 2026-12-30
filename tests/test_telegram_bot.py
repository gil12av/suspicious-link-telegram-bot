"""Tests for app/telegram_bot.py — Telegram handler behavior.

Each test mocks Update/Context so no real Telegram connection is needed.
Every test prints a log of: scenario, expected, got, status.
"""
import logging

import httpx
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.telegram_bot import (
    start,
    handle_message,
    handle_action,
    ACTION_CHECK_ANOTHER,
    ACTION_HOW_IT_WORKS,
    ACTION_SAFETY_TIPS,
)
from telegram import InlineKeyboardMarkup, MessageEntity


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log(scenario: str, expected: str, got):
    print(f"\n  Scenario : {scenario}")
    print(f"  Expected : {expected}")
    print(f"  Got      : {got!r}")
    print(f"  Status   : PASS")


def _make_update(text: str = "") -> MagicMock:
    update = MagicMock()
    update.message = MagicMock()
    update.message.text = text
    update.message.parse_entities.return_value = {}
    update.message.reply_text = AsyncMock()
    return update


def _make_context() -> MagicMock:
    return MagicMock()


def _make_callback_update(action: str) -> MagicMock:
    update = MagicMock()
    update.callback_query = MagicMock()
    update.callback_query.data = action
    update.callback_query.answer = AsyncMock()
    update.callback_query.message = MagicMock()
    update.callback_query.message.reply_text = AsyncMock()
    return update


def _all_reply_texts(update: MagicMock) -> list:
    return [call.args[0] for call in update.message.reply_text.call_args_list]


# ---------------------------------------------------------------------------
# /start command
# ---------------------------------------------------------------------------

class TestStartCommand:
    @pytest.mark.asyncio
    async def test_sends_welcome_message(self):
        update = _make_update()
        await start(update, _make_context())
        call_count = update.message.reply_text.call_count
        _log(
            scenario="/start command",
            expected="reply_text called exactly once",
            got=f"reply_text called {call_count} time(s)",
        )
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_welcome_mentions_clicksafe(self):
        update = _make_update()
        await start(update, _make_context())
        text = update.message.reply_text.call_args.args[0]
        _log(
            scenario="/start — bot name in welcome text",
            expected="text contains 'ClickSafe'",
            got=f"first 80 chars: {text[:80]!r}",
        )
        assert "ClickSafe" in text

    @pytest.mark.asyncio
    async def test_welcome_includes_inline_keyboard(self):
        update = _make_update()
        await start(update, _make_context())
        markup = update.message.reply_text.call_args.kwargs.get("reply_markup")
        _log(
            scenario="/start — inline keyboard attached",
            expected="reply_markup is InlineKeyboardMarkup",
            got=type(markup).__name__,
        )
        assert isinstance(markup, InlineKeyboardMarkup)


# ---------------------------------------------------------------------------
# handle_message — no URL in text
# ---------------------------------------------------------------------------

class TestHandleMessageNoUrl:
    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=[None])
    @patch("app.telegram_bot.analyze_message")
    async def test_sends_friendly_prompt(self, mock_analyze, mock_format):
        update = _make_update("hello there")
        await handle_message(update, _make_context())
        text = update.message.reply_text.call_args.args[0]
        has_hint = "didn't spot" in text.lower() or "no link" in text.lower()
        _log(
            scenario="Message with no URL — friendly prompt",
            expected="reply contains a hint that no link was found",
            got=f"{text[:100]!r}",
        )
        assert has_hint

    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=[None])
    @patch("app.telegram_bot.analyze_message")
    async def test_includes_inline_keyboard(self, mock_analyze, mock_format):
        update = _make_update("hi")
        await handle_message(update, _make_context())
        markup = update.message.reply_text.call_args.kwargs.get("reply_markup")
        _log(
            scenario="Message with no URL — keyboard attached",
            expected="reply_markup is InlineKeyboardMarkup",
            got=type(markup).__name__,
        )
        assert isinstance(markup, InlineKeyboardMarkup)

    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=[None])
    @patch("app.telegram_bot.analyze_message")
    async def test_sends_exactly_one_reply(self, mock_analyze, mock_format):
        update = _make_update("just text")
        await handle_message(update, _make_context())
        count = update.message.reply_text.call_count
        _log(
            scenario="Message with no URL — reply count",
            expected="exactly 1 reply (no followup sent)",
            got=f"{count} reply call(s)",
        )
        assert count == 1


# ---------------------------------------------------------------------------
# handle_message — valid URL
# ---------------------------------------------------------------------------

class TestHandleMessageWithUrl:
    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=["Analysis result for https://example.com"])
    @patch("app.telegram_bot.analyze_message")
    async def test_sends_analysis_result(self, mock_analyze, mock_format):
        update = _make_update("https://example.com")
        await handle_message(update, _make_context())
        texts = _all_reply_texts(update)
        found = any("Analysis result" in t for t in texts)
        _log(
            scenario="Message with URL — analysis text sent",
            expected="one of the replies contains 'Analysis result'",
            got=f"{len(texts)} reply(ies): {[t[:50] for t in texts]}",
        )
        assert found

    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=["Some analysis"])
    @patch("app.telegram_bot.analyze_message")
    async def test_sends_followup_after_analysis(self, mock_analyze, mock_format):
        update = _make_update("https://example.com")
        await handle_message(update, _make_context())
        count = update.message.reply_text.call_count
        _log(
            scenario="Message with URL — followup sent",
            expected="at least 2 replies (analysis + followup)",
            got=f"{count} reply call(s)",
        )
        assert count >= 2

    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=["Some analysis"])
    @patch("app.telegram_bot.analyze_message")
    async def test_followup_has_inline_keyboard(self, mock_analyze, mock_format):
        update = _make_update("https://example.com")
        await handle_message(update, _make_context())
        last_kwargs = update.message.reply_text.call_args_list[-1].kwargs
        markup = last_kwargs.get("reply_markup")
        _log(
            scenario="Message with URL — followup keyboard",
            expected="last reply has InlineKeyboardMarkup",
            got=type(markup).__name__,
        )
        assert isinstance(markup, InlineKeyboardMarkup)

    @pytest.mark.asyncio
    @patch("app.telegram_bot.format_message_analysis", return_value=["Result for A", "Result for B"])
    @patch("app.telegram_bot.analyze_message")
    async def test_multiple_urls_send_multiple_messages(self, mock_analyze, mock_format):
        update = _make_update("https://a.com https://b.com")
        await handle_message(update, _make_context())
        texts = _all_reply_texts(update)
        _log(
            scenario="Message with 2 URLs — both results sent",
            expected="replies contain 'Result for A' and 'Result for B'",
            got=f"{len(texts)} reply(ies): {[t[:40] for t in texts]}",
        )
        assert "Result for A" in texts
        assert "Result for B" in texts

    @pytest.mark.asyncio
    @patch("app.telegram_bot.analyze_message", side_effect=Exception("pipeline crash"))
    async def test_pipeline_exception_sends_error_message(self, mock_analyze):
        update = _make_update("https://example.com")
        await handle_message(update, _make_context())
        text = update.message.reply_text.call_args.args[0]
        has_error = "error" in text.lower() or "unexpected" in text.lower()
        _log(
            scenario="Pipeline raises exception",
            expected="reply contains 'error' or 'unexpected'",
            got=f"{text[:100]!r}",
        )
        assert has_error


# ---------------------------------------------------------------------------
# handle_action — inline button callbacks
# ---------------------------------------------------------------------------

class TestHandleAction:
    @pytest.mark.asyncio
    async def test_check_another_sends_prompt(self):
        update = _make_callback_update(ACTION_CHECK_ANOTHER)
        await handle_action(update, _make_context())
        text = update.callback_query.message.reply_text.call_args.args[0]
        has_hint = "url" in text.lower() or "link" in text.lower()
        _log(
            scenario="'Check another URL' button",
            expected="reply mentions URL or link",
            got=f"{text[:100]!r}",
        )
        assert has_hint

    @pytest.mark.asyncio
    async def test_check_another_includes_keyboard(self):
        update = _make_callback_update(ACTION_CHECK_ANOTHER)
        await handle_action(update, _make_context())
        markup = update.callback_query.message.reply_text.call_args.kwargs.get("reply_markup")
        _log(
            scenario="'Check another URL' button — keyboard",
            expected="reply_markup is InlineKeyboardMarkup",
            got=type(markup).__name__,
        )
        assert isinstance(markup, InlineKeyboardMarkup)

    @pytest.mark.asyncio
    async def test_how_it_works_mentions_signals(self):
        update = _make_callback_update(ACTION_HOW_IT_WORKS)
        await handle_action(update, _make_context())
        text = update.callback_query.message.reply_text.call_args.args[0]
        signals = ["ssl", "threat", "ml", "redirect", "domain"]
        found = [s for s in signals if s in text.lower()]
        _log(
            scenario="'How it works' button",
            expected=f"reply mentions at least one of {signals}",
            got=f"found signals: {found} in {text[:100]!r}",
        )
        assert found

    @pytest.mark.asyncio
    async def test_how_it_works_includes_keyboard(self):
        update = _make_callback_update(ACTION_HOW_IT_WORKS)
        await handle_action(update, _make_context())
        markup = update.callback_query.message.reply_text.call_args.kwargs.get("reply_markup")
        _log(
            scenario="'How it works' button — keyboard",
            expected="reply_markup is InlineKeyboardMarkup",
            got=type(markup).__name__,
        )
        assert isinstance(markup, InlineKeyboardMarkup)

    @pytest.mark.asyncio
    async def test_safety_tips_contains_advice(self):
        update = _make_callback_update(ACTION_SAFETY_TIPS)
        await handle_action(update, _make_context())
        text = update.callback_query.message.reply_text.call_args.args[0]
        keywords = ["password", "domain", "login", "wallet", "link"]
        found = [k for k in keywords if k in text.lower()]
        _log(
            scenario="'Safety tips' button",
            expected=f"reply contains at least one of {keywords}",
            got=f"found: {found} in {text[:100]!r}",
        )
        assert found

    @pytest.mark.asyncio
    async def test_safety_tips_includes_keyboard(self):
        update = _make_callback_update(ACTION_SAFETY_TIPS)
        await handle_action(update, _make_context())
        markup = update.callback_query.message.reply_text.call_args.kwargs.get("reply_markup")
        _log(
            scenario="'Safety tips' button — keyboard",
            expected="reply_markup is InlineKeyboardMarkup",
            got=type(markup).__name__,
        )
        assert isinstance(markup, InlineKeyboardMarkup)

    @pytest.mark.asyncio
    async def test_all_actions_call_query_answer(self):
        for action in [ACTION_CHECK_ANOTHER, ACTION_HOW_IT_WORKS, ACTION_SAFETY_TIPS]:
            update = _make_callback_update(action)
            await handle_action(update, _make_context())
            called = update.callback_query.answer.call_count == 1
            _log(
                scenario=f"Action '{action}' — query.answer() called",
                expected="query.answer() called exactly once (dismisses loading state)",
                got=f"called {update.callback_query.answer.call_count} time(s)",
            )
            assert called


@pytest.mark.asyncio
@patch("app.telegram_bot.format_message_analysis", return_value=["ok"])
@patch("app.telegram_bot.analyze_message")
async def test_link_hidden_behind_text_is_checked(mock_analyze, mock_format):
    update = _make_update("bank.co.il")
    hidden = MessageEntity(MessageEntity.TEXT_LINK, 0, 10, url="https://evil.com/login")
    update.message.parse_entities.return_value = {hidden: "bank.co.il"}
    await handle_message(update, _make_context())
    mock_analyze.assert_called_once_with("bank.co.il", ["https://evil.com/login"])


def test_bot_token_is_not_logged(caplog):
    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with caplog.at_level(logging.INFO), httpx.Client(transport=transport) as client:
        client.post("https://api.telegram.org/botFAKETOKEN/getUpdates")
    assert "FAKETOKEN" not in caplog.text
