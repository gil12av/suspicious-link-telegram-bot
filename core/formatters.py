# =============================================================================
# כלי עיצוב הודעות לבוט טלגרם
# קובץ זה מכיל פונקציות לעיצוב תוצאות הניתוח להודעות טלגרם:
# - עיצוב תוצאה בודדת של קישור
# - עיצוב תגובות שגיאה
# - שמירה על פורמט ההודעות הקיים
# =============================================================================

from core.schemas import MessageAnalysis, AnalysisResult


def fmt(value, suffix=""):
    """פונקציית עזר לעיצוב ערכים - מחליפה None ב-Unknown"""
    return "Unknown" if value is None else f"{value}{suffix}"


def format_analysis_result(result: AnalysisResult) -> str:
    """
    מעצב תוצאת ניתוח קישור להודעה בטלגרם

    Args:
        result: AnalysisResult עם url_result ו-ml_result

    Returns:
        מחרוזת מעוצבת לשליחה בטלגרם
    """
    url_result = result.url_result

    # המרת ערכים לעיצוב
    ssl_str = "Valid ✅" if url_result.ssl_valid is True else ("Invalid ❌" if url_result.ssl_valid is False else "Unknown")
    age_str = "Unknown" if url_result.domain_age_days is None else f'{url_result.domain_age_days} Days'
    redirects_str = "Unknown" if url_result.num_redirects is None else str(url_result.num_redirects)

    # עיצוב מקורות האיומים
    feeds = url_result.feeds_hit or []
    if feeds:
        feeds_line = f"🚨 UNSAFE - Found in threat databases: {', '.join(feeds)}"
    else:
        feeds_line = "🧰 Feeds: Not listed"

    # עיצוב תוצאת ML
    ml_result = result.ml_result
    label = ml_result.label
    conf = ml_result.confidence
    
    # אם נמצא במסדי איומים אבל ML אומר legit - נציין את הסתירה
    if feeds and label == "legit":
        ml_line = f"🧪 ML: {label}" + (f" ({conf:.2f})" if conf is not None else "") + " ⚠️ (Note: ML classification contradicts threat feed data)"
    else:
        ml_line = f"🧪 ML: {label}" + (f" ({conf:.2f})" if conf is not None else "")

    # הרכבת ההודעה הסופית
    # אם נמצא במסדי איומים - נציג אזהרה בולטת בתחילה
    if feeds:
        message = (
            f"🚨 ⚠️ WARNING: UNSAFE LINK DETECTED ⚠️ 🚨\n\n"
            f"🔗 Link: {url_result.original_url}\n"
            f"🌐 Domain: {url_result.domain}\n"
            f"{feeds_line}\n\n"
            f"📅 Domain age: {age_str}\n"
            f"🔒 SSL: {ssl_str}\n"
            f"↪️  Number of Redirect: {redirects_str}\n\n"
            f"{ml_line}\n\n"
            f"🧠 {url_result.recommendation}"
        )
    else:
        message = (
            f"🔗 Link: {url_result.original_url}\n"
            f"🌐 Domain: {url_result.domain}\n"
            f"📅 Domain age: {age_str}\n"
            f"🔒 SSL: {ssl_str}\n"
            f"↪️  Number of Redirect: {redirects_str}\n\n"
            f"{feeds_line}\n\n"
            f"{ml_line}\n\n"
            f"🧠 {url_result.recommendation}"
        )

    return message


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
