# =============================================================================
# מה הבוט אומר כשאין קישור לבדוק: ברכות, תודות, שאלות, ומי שכבר נפל בפח
# הטקסט הוא HTML של טלגרם
# =============================================================================

import random
import re
from enum import Enum
from html import escape
from typing import Optional


class Intent(Enum):
    ALREADY_CLICKED = "already_clicked"
    THANKS = "thanks"
    HELP = "help"
    GREETING = "greeting"
    LONG_TEXT = "long_text"
    OTHER = "other"


_ALREADY_CLICKED_RE = re.compile(
    r"\b(לחצתי|נכנסתי|מסרתי|הזנתי|הכנסתי|שילמתי|העברתי כסף|נתתי (להם )?(את )?ה?(פרטים|סיסמה|אשראי)"
    r"|גנבו לי|פרצו לי|עקצו אותי|נעקצתי|i clicked|i entered|i paid|got hacked)\b", re.IGNORECASE)
# "לא נכנסתי" הוא בדיוק ההפך
_DID_NOT_RE = re.compile(r"\b(לא|עוד לא|עדיין לא|didn't|did not)\s+(לחצתי|נכנסתי|מסרתי|הזנתי|הכנסתי|שילמתי|click|enter|pay)")
_THANKS_RE = re.compile(r"\b(תודה|תודות|thanks|thank you|thx)\b", re.IGNORECASE)
_HELP_RE = re.compile(
    r"\b(עזרה|איך (זה|אתה|הבוט) עובד|מה אתה (יודע|עושה|יכול)|מי אתה|מה זה|help|how does (it|this) work|who are you)\b",
    re.IGNORECASE)
_GREETING_RE = re.compile(
    r"\b(היי|הי|שלום|הלו|אהלן|בוקר טוב|צהריים טובים|ערב טוב|לילה טוב|מה נשמע|מה קורה|מה שלומך|hi|hello|hey)\b",
    re.IGNORECASE)

SHORT_MESSAGE_WORDS = 6
LONG_MESSAGE_WORDS = 12

HOW_IT_WORKS = (
    "🔍 <b>מה אני בודק?</b>\n\n"
    "• אם הקישור מופיע ברשימות של הונאות מוכרות\n"
    "• מתי האתר נרשם. אתרי הונאה הם הרבה פעמים חדשים מאוד\n"
    "• לאן הקישור באמת מוביל, ואם תעודת האבטחה תקינה\n\n"
    "אני עדיין לומד, והונאות חדשות יכולות לעבור אותי. "
    "אם משהו מרגיש לא בסדר, כדאי לסמוך על התחושה גם אם לא מצאתי כלום.\n\n"
    "אני לא שומר את ההודעות שנשלחות אליי."
)

SAFETY_TIPS = (
    "🛡 <b>איך מזהים הונאה בלי בוט?</b>\n\n"
    "• <b>לוחצים עליך למהר?</b> \"החשבון ייחסם היום\" זה טריק ישן\n"
    "• <b>מבקשים סכום קטן?</b> עמלת משלוח של כמה שקלים היא דרך להשיג את פרטי האשראי\n"
    "• <b>הכתובת כמעט נכונה?</b> אות אחת שונה וזה כבר אתר אחר\n"
    "• <b>יש ספק?</b> נכנסים לאתר הרשמי לבד, או מתקשרים למספר שמופיע בו\n\n"
    "וקוד שהגיע ב-SMS לא מוסרים לאף אחד."
)

ALREADY_CLICKED = (
    "זה קורה להרבה אנשים, ועדיין יש מה לעשות. מה קרה?\n\n"
    "<b>רק נכנסת לאתר?</b>\n"
    "לסגור אותו ולא להזין כלום. אם ירד קובץ, לא לפתוח אותו.\n\n"
    "<b>מסרת סיסמה?</b>\n"
    "להחליף אותה עכשיו דרך האתר הרשמי, וגם בכל מקום אחר שבו היא בשימוש. "
    "כדאי להפעיל אימות דו-שלבי.\n\n"
    "<b>מסרת פרטי אשראי או שילמת?</b>\n"
    "להתקשר מיד לחברת האשראי או לבנק, לבטל את הכרטיס ולבדוק חיובים.\n\n"
    "אפשר גם להתקשר ל-119, המוקד של מערך הסייבר הלאומי. אם נגנב כסף, כדאי להגיש תלונה במשטרה."
)

NOT_TEXT = "אני יודע לקרוא רק טקסט וקישורים 🙈\nאפשר להדביק כאן את הקישור או את ההודעה שקיבלת, ואבדוק."

ERROR = "אוי, משהו השתבש אצלי 😕\nאפשר לנסות שוב עוד רגע. עד אז, עדיף לא להיכנס לקישור."

_REPLIES = {
    Intent.GREETING: [
        "היי! 👋 קיבלת קישור שנראה מוזר? אפשר לשלוח לי אותו.",
        "שלום! 😊 יש קישור שכדאי לבדוק?",
        "אהלן! אפשר להעביר אליי כל הודעה עם קישור, ואגיד מה אני חושב.",
    ],
    Intent.THANKS: [
        "בכיף! 😊 אני כאן אם יגיע עוד משהו חשוד.",
        "תמיד שמח לעזור 🙌",
        "אין בעד מה! ואם מישהו במשפחה קיבל הודעה מוזרה, אפשר להעביר גם אותה.",
    ],
    Intent.OTHER: [
        "לא ראיתי כאן קישור 🤔\nאפשר להדביק אותו או להעביר אליי את ההודעה כמו שהיא.",
        "אני הכי טוב בקישורים 🙂 אפשר לשלוח לי אחד ואבדוק אותו.",
    ],
    Intent.HELP: [HOW_IT_WORKS],
    Intent.ALREADY_CLICKED: [ALREADY_CLICKED],
    Intent.LONG_TEXT: [
        "קראתי, אבל אין כאן קישור, ואני עדיין לא יודע לשפוט הודעה לפי הטקסט בלבד.\n\n"
        "כדאי לשאול: מלחיצים אותי? מבקשים כסף, סיסמה או קוד? "
        "אם כן, עדיף לא לענות, ולפנות לשולח דרך האתר הרשמי שלו.\n\n"
        "ואם היה בהודעה קישור, אפשר להדביק אותו כאן.",
    ],
}


def welcome(first_name: Optional[str]) -> str:
    name = f" {escape(first_name)}" if first_name else ""
    return (
        f"היי{name}! אני ClickSafe 👋\n\n"
        "קיבלת הודעה עם קישור ולא ברור אם היא אמיתית? "
        "אפשר להעביר אותה אליי או להדביק את הקישור, ואגיד מה מצאתי ולמה.\n\n"
        "אני לא יודע הכול, וכשאני לא בטוח אני אומר את זה."
    )


def says_already_clicked(text: str) -> bool:
    return bool(_ALREADY_CLICKED_RE.search(text)) and not _DID_NOT_RE.search(text)


def detect_intent(text: str) -> Intent:
    words = len(text.split())
    # הודעה ארוכה היא לרוב הודעה שהועברה, גם אם היא נפתחת ב"שלום"
    if words <= LONG_MESSAGE_WORDS * 2 and says_already_clicked(text):
        return Intent.ALREADY_CLICKED
    if words > LONG_MESSAGE_WORDS:
        return Intent.LONG_TEXT
    if _HELP_RE.search(text):
        return Intent.HELP
    if words <= SHORT_MESSAGE_WORDS:
        if _THANKS_RE.search(text):
            return Intent.THANKS
        if _GREETING_RE.search(text):
            return Intent.GREETING
    return Intent.OTHER


def reply_without_link(text: str) -> tuple[Intent, str]:
    intent = detect_intent(text)
    return intent, random.choice(_REPLIES[intent])
