# =============================================================================
# תשובת הבוט על קישור: קודם מסקנה וסיבה, והפרטים הטכניים מקופלים בסוף
# הטקסט הוא HTML של טלגרם, ולכן כל מה שמגיע מבחוץ עובר escape
# =============================================================================

import re
from html import escape

from core.schemas import AnalysisResult, MessageAnalysis, UrlResult, Verdict
from core.verdict import missing_checks
from services.url_utils import get_host

HEADLINES = {
    Verdict.OFFICIAL: "✅ <b>זו הכתובת הרשמית של {name}</b>",
    Verdict.DANGEROUS: "🚨 <b>לא להיכנס לקישור הזה!</b>",
    Verdict.SUSPICIOUS: "⚠️ <b>הקישור הזה נראה לי חשוד</b>",
    # לא 👍 או ✅: מי שקורא רק את השורה הראשונה יבין מזה שהאתר בטוח
    Verdict.NO_FINDINGS: "🔎 <b>לא מצאתי משהו חשוד</b>",
    Verdict.INCOMPLETE: "🤷 <b>לא הצלחתי לבדוק את הקישור עד הסוף</b>",
}

ADVICE = {
    Verdict.OFFICIAL: (
        "הכתובת עצמה אמיתית, אבל זה לא אומר שההודעה שקיבלת אמיתית. "
        "קוד שהגיע ב-SMS לא מוסרים לאף אחד, גם אם מבקשים יפה."
    ),
    Verdict.DANGEROUS: "הכי בטוח למחוק את ההודעה ולא למסור שום פרט.",
    Verdict.SUSPICIOUS: (
        "עדיף לא להזין שם סיסמה או פרטי אשראי. אם זה אמור להיות גוף מוכר, "
        "כמו בנק או חברת משלוחים, כדאי להיכנס לאתר שלו ישירות ולא דרך הקישור."
    ),
    Verdict.NO_FINDINGS: (
        "זו לא הבטחה שהאתר בטוח. אם מבקשים שם סיסמה או תשלום, "
        "שווה לוודא שזו באמת הכתובת הרשמית."
    ),
    Verdict.INCOMPLETE: "עד שיהיה ברור יותר, עדיף להתייחס אליו בזהירות ולא למסור פרטים.",
}

WARNINGS = (Verdict.DANGEROUS, Verdict.SUSPICIOUS)
MAX_LINK_LENGTH = 60


def _short_link(url: str) -> str:
    """הקישור כטקסט קצר ולא לחיץ"""
    link = re.sub(r"^https?://", "", url, flags=re.IGNORECASE).rstrip("/")
    if len(link) > MAX_LINK_LENGTH:
        link = link[:MAX_LINK_LENGTH] + "…"
    return f"<code>{escape(link)}</code>"


def _details(url: UrlResult) -> str:
    age = "לא ידוע" if url.domain_age_days is None else f"{url.domain_age_days:,} ימים"
    ssl = {True: "תקינה", False: "לא תקינה", None: "לא נבדקה"}[url.ssl_valid]
    redirects = "לא ידוע" if url.num_redirects is None else url.num_redirects
    if url.feeds_hit:
        feeds = f"נמצא ב-{', '.join(url.feeds_hit)}"
    elif len(url.feeds_unavailable) >= 2:
        feeds = "לא נבדקו"
    else:
        feeds = "לא נמצא"
        if url.feeds_unavailable:
            feeds += f" (לא נבדק ב-{url.feeds_unavailable[0]})"
    return (
        "<blockquote expandable>פרטים טכניים\n"
        f"גיל הדומיין: {age}\n"
        f"תעודת אבטחה: {ssl}\n"
        f"מספר הפניות: {redirects}\n"
        f"רשימות הונאה: {feeds}</blockquote>"
    )


def format_analysis_result(result: AnalysisResult) -> str:
    """תוצאת ה-ML לא מוצגת עד שיימדד שהיא אמינה."""
    url = result.url_result
    headline = HEADLINES[url.verdict].format(name=escape(url.identity.official_name or ""))
    lines = [headline, _short_link(url.original_url)]
    started_at = get_host(url.normalized_url).removeprefix("www.")
    if url.domain and url.domain.removeprefix("www.") != started_at:
        lines.append(f"מוביל אל {_short_link(url.domain)}")

    if url.reasons:
        lines += ["", "<b>למה?</b>" if url.verdict in WARNINGS else "<b>שווה לשים לב:</b>", *(f"• {escape(reason)}" for reason in url.reasons)]
    lines += ["", ADVICE[url.verdict]]

    missing = missing_checks(url)
    if missing and url.verdict is not Verdict.DANGEROUS:
        lines += ["", f"<i>מה לא הצלחתי לבדוק: {escape(', '.join(missing))}.</i>"]
    return "\n".join([*lines, "", _details(url)])


def format_message_analysis(analysis: MessageAnalysis) -> list[str]:
    """הודעה אחת לכל קישור. רשימה ריקה אם אין קישורים."""
    return [format_analysis_result(result) for result in analysis.results]
