"""Tests for replies to messages without a link."""
import pytest

from core.conversation import Intent, detect_intent, reply_without_link, says_already_clicked, welcome


@pytest.mark.parametrize("text, intent", [
    ("היי", Intent.GREETING),
    ("הי מה נשמע?", Intent.GREETING),
    ("Hello", Intent.GREETING),
    ("תודה רבה!", Intent.THANKS),
    ("היי תודה", Intent.THANKS),
    ("איך זה עובד?", Intent.HELP),
    ("מה אתה יודע לעשות", Intent.HELP),
    ("עזרה", Intent.HELP),
    ("אוי לא, לחצתי על הקישור", Intent.ALREADY_CLICKED),
    ("נכנסתי ומסרתי פרטי אשראי, מה עושים?", Intent.ALREADY_CLICKED),
    ("נתתי להם את הסיסמה", Intent.ALREADY_CLICKED),
    ("לא נכנסתי לקישור", Intent.OTHER),
    ("בננה", Intent.OTHER),
    ("", Intent.OTHER),
    ("שלום, החבילה שלך ממתינה בסניף הדואר. יש לשלם עמלה של 12 שקלים עד מחר כדי לשחרר אותה", Intent.LONG_TEXT),
])
def test_intent(text, intent):
    assert detect_intent(text) is intent
    assert reply_without_link(text)[1]


def test_saying_no_is_not_already_clicked():
    assert not says_already_clicked("עוד לא נכנסתי")
    assert says_already_clicked("נכנסתי")


def test_welcome_uses_the_name_safely():
    assert welcome("דנה").startswith("היי דנה!")
    assert "&lt;b&gt;" in welcome("<b>")
    assert welcome(None).startswith("היי!")
