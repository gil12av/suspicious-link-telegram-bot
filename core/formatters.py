# =============================================================================
# כלי עיצוב הודעות לבוט טלגרם
# קובץ זה מכיל פונקציות לעיצוב תוצאות הניתוח להודעות טלגרם:
# - עיצוב תוצאה בודדת של קישור
# - עיצוב תגובות שגיאה
# - שמירה על פורמט ההודעות הקיים
# =============================================================================

from core.schemas import AnalysisResult, MessageAnalysis, Verdict

HEADLINES = {
    Verdict.DANGEROUS: "🚨 WARNING: dangerous link",
    Verdict.SUSPICIOUS: "⚠️ Suspicious link",
    Verdict.NO_FINDINGS: "🔎 No warning signs found",
    Verdict.INCOMPLETE: "❔ Could not fully check this link",
}


def _feeds_line(hits: list[str], unavailable: list[str]) -> str:
    parts = []
    if hits:
        parts.append(f"found in {', '.join(hits)}")
    elif len(unavailable) < 2:
        parts.append("Not listed")
    if unavailable:
        parts.append(f"not checked: {', '.join(unavailable)}")
    return f"🧰 Threat lists: {'; '.join(parts)}"


def format_analysis_result(result: AnalysisResult) -> str:
    """
    מעצב תוצאת ניתוח קישור להודעה בטלגרם: קודם המסקנה, אחר כך הפרטים.
    תוצאת ה-ML לא מוצגת עד שיימדד שהיא אמינה.
    """
    url = result.url_result
    ssl = {True: "Valid", False: "Invalid", None: "Unknown"}[url.ssl_valid]
    age = "Unknown" if url.domain_age_days is None else f"{url.domain_age_days} days"
    redirects = "Unknown" if url.num_redirects is None else url.num_redirects

    return (
        f"{HEADLINES[url.verdict]}\n\n"
        f"🔗 Link: {url.original_url}\n"
        f"🌐 Leads to: {url.domain}\n\n"
        f"{url.recommendation}\n\n"
        f"{_feeds_line(url.feeds_hit, url.feeds_unavailable)}\n"
        f"📅 Domain age: {age}\n"
        f"🔒 SSL: {ssl}\n"
        f"↪️ Redirects: {redirects}"
    )


def format_message_analysis(analysis: MessageAnalysis) -> list[str]:
    """
    מעצב ניתוח מלא של הודעה לרשימת הודעות טלגרם

    Args:
        analysis: MessageAnalysis עם כל התוצאות

    Returns:
        רשימת הודעות מעוצבות (אחת לכל קישור)
    """
    if not analysis.extracted_urls:
        return [None]  # sentinel: no URL found

    messages = []
    for result in analysis.results:
        try:
            message = format_analysis_result(result)
            messages.append(message)
        except Exception as e:
            # במקרה של שגיאה בעיצוב, נשלח הודעת שגיאה
            error_msg = f"❌ Error formatting result for {result.url_result.original_url}, try again later"
            messages.append(error_msg)

    return messages


def format_error_message(error_type: str = "general") -> str:
    """מעצב הודעת שגיאה כללית"""
    return "❌ An unexpected error occurred, we are handling it. "
