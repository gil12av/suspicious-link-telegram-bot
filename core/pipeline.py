# =============================================================================
# צינור עיבוד מרכזי לבדיקת קישורים
# קובץ זה מתאם את כל שלבי העיבוד:
# - חילוץ קישורים מהודעה
# - ניתוח טכני של כל קישור
# - סיווג באמצעות למידת מכונה
# - אגרגציה של תוצאות
# =============================================================================

import logging

from core.schemas import MessageAnalysis, AnalysisResult, MlResult, UrlResult
from services.url_utils import extract_urls
from services.link_checker import analyze_url
from ml.ml_infer import ml_predict

logger = logging.getLogger(__name__)


def analyze_message(message_text: str) -> MessageAnalysis:
    """
    מנתח הודעה שלמה - מחלץ קישורים, מנתח כל אחד, ומריץ ML

    Args:
        message_text: טקסט ההודעה המקורי

    Returns:
        MessageAnalysis עם כל התוצאות
    """
    logger.info(f"📥 Message received: {message_text}")

    # 1. חילוץ קישורים
    extracted_urls = extract_urls(message_text)
    logger.info(f"🔗 URLs extracted: {extracted_urls}")

    if not extracted_urls:
        return MessageAnalysis(
            original_text=message_text,
            extracted_urls=[],
            results=[]
        )

    results = []

    # 2. עיבוד כל קישור
    for url in extracted_urls:
        logger.info(f"📡 Processing URL: {url}")

        try:
            # ניתוח טכני
            url_result = analyze_url(url)
            logger.info(f"🔍 Technical analysis complete for {url}")

            # סיווג ML - שימוש בטקסט ההודעה ובנתונים הטכניים
            ml_result = _classify_with_ml(message_text, url, url_result)
            logger.info(f"🧪 ML classification complete for {url}: {ml_result.label}")

            # אגרגציה
            analysis_result = AnalysisResult(
                url_result=url_result,
                ml_result=ml_result
            )
            results.append(analysis_result)

        except Exception as e:
            logger.exception(f"❌ Error analyzing {url}: {e}")
            # במקרה של שגיאה, ניצור תוצאה עם ערכי ברירת מחדל
            error_result = AnalysisResult(
                url_result=UrlResult(
                    original_url=url,
                    normalized_url=url,
                    domain="unknown",
                    domain_age_days=None,
                    ssl_valid=None,
                    num_redirects=None,
                    feeds_hit=[],
                    recommendation="❌ Error analyzing link, please try again later"
                ),
                ml_result=MlResult(
                    label="unknown",
                    confidence=None,
                    proba_vector=None,
                    reasons=["Analysis failed"]
                )
            )
            results.append(error_result)

    return MessageAnalysis(
        original_text=message_text,
        extracted_urls=extracted_urls,
        results=results
    )


def _classify_with_ml(message_text: str, url: str, url_result: UrlResult) -> MlResult:
    """
    מריץ סיווג ML עם הנתונים הזמינים

    Args:
        message_text: טקסט ההודעה המלא
        url: ה-URL המנותח
        url_result: תוצאת הניתוח הטכני

    Returns:
        MlResult עם הסיווג
    """
    try:
        # המרת תוצאת הניתוח הטכני לפורמט ש-ML מצפה לו
        agent_result = {
            "domain_age_days": url_result.domain_age_days,
            "ssl_valid": url_result.ssl_valid,
            "num_redirects": url_result.num_redirects,
            "feeds_hit": url_result.feeds_hit
        }

        # הרצת הסקה
        ml_output = ml_predict(
            message_text=message_text,
            url=url,
            agent_result=agent_result
        )

        return MlResult(
            label=ml_output["label"],
            confidence=ml_output["confidence"],
            proba_vector=ml_output["proba_vector"],
            reasons=ml_output["reasons"]
        )

    except Exception as e:
        logger.exception(f"Error in ML classification: {e}")
        return MlResult(
            label="unknown",
            confidence=None,
            proba_vector=None,
            reasons=["ML classification failed"]
        )
