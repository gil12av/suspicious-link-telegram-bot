# =============================================================================
# המסקנה: תשובה אחת שמבוססת על כל הבדיקות
# =============================================================================

from typing import List, Tuple
from urllib.parse import urlsplit

from core.schemas import UrlResult, Verdict
from services.site_identity import may_forward
from services.url_utils import get_host, is_ip_host

NEW_DOMAIN_DAYS = 30
YOUNG_DOMAIN_DAYS = 180
ESTABLISHED_DOMAIN_DAYS = 5 * 365
MANY_REDIRECTS = 3
# בלי הרשימה הזו אי אפשר לומר "לא נמצאו סימנים"
REQUIRED_FEED = "OpenPhish"


def _days_ago(days: int) -> str:
    if days <= 0:
        return "היום"
    return {1: "אתמול", 2: "לפני יומיים"}.get(days, f"לפני {days} ימים")


def _brand_name_is_probably_innocent(result: UrlResult) -> bool:
    """אתר ותיק ששמו מזכיר מותג הוא לרוב עסק אחר או אתר מקומי של אותו מותג (amazonia, ing.de)"""
    if result.identity.disguised:  # אין סיבה תמימה לכתוב paypal באות קירילית
        return False
    return result.domain_age_days is not None and result.domain_age_days >= ESTABLISHED_DOMAIN_DAYS


def _strong_signs(result: UrlResult) -> List[str]:
    """כל אחד מאלה מספיק כדי לומר שהקישור חשוד"""
    identity, signs = result.identity, []
    if _brand_name_is_probably_innocent(result):
        pass
    elif identity.imitates and identity.disguised:
        signs.append(f"הכתובת נראית כמעט כמו של {identity.imitates}, אבל היא כתובה אחרת")
    elif identity.imitates:
        signs.append(f"השם של {identity.imitates} מופיע בכתובת, אבל זה לא האתר הרשמי שלהם")
    if result.feeds_similar:
        signs.append(f"אותו דף, עם פרטים קצת שונים, מופיע ברשימת הונאות ({', '.join(result.feeds_similar)})")
    # גם אם הכתובת מפנה בהמשך לדומיין רגיל
    if is_ip_host(result.domain) or is_ip_host(get_host(result.normalized_url)):
        signs.append("במקום שם של אתר יש בקישור מספרים (כתובת IP). אתרים רגילים לא עושים את זה")
    if "@" in urlsplit(result.normalized_url).netloc:
        signs.append("יש בקישור סימן @ שמסתיר לאן הוא באמת מוביל")
    if "%" in urlsplit(result.normalized_url).netloc:
        signs.append("שם האתר כתוב בקידוד שמסתיר את הכתובת האמיתית")
    if result.domain_age_days is not None and result.domain_age_days < NEW_DOMAIN_DAYS:
        signs.append(f"האתר חדש מאוד, הדומיין נרשם {_days_ago(result.domain_age_days)}")
    if result.ssl_valid is False:
        signs.append("תעודת האבטחה של האתר לא תקינה")
    return signs


def _weak_signs(result: UrlResult) -> List[str]:
    """כל אחד מאלה קורה גם באתרים תקינים. רק שניים ביחד הם חשד."""
    identity, signs = result.identity, []
    if identity.shared_host:
        signs.append(f"הדף נבנה בשירות שכל אחד יכול לפתוח בו אתר ({identity.shared_host})")
    brand = identity.mentions or (identity.imitates if _brand_name_is_probably_innocent(result) else None)
    if brand:
        signs.append(f"השם של {brand} מופיע בכתובת, וזו לא אחת הכתובות הרשמיות שאני מכיר")
    if identity.random_name:
        signs.append("השם של האתר נראה כאילו נוצר אוטומטית")
    if identity.lure_words:
        signs.append(f"יש בכתובת מילים שנוכלים אוהבים ({', '.join(identity.lure_words[:3])})")
    if result.domain_age_days is not None and NEW_DOMAIN_DAYS <= result.domain_age_days < YOUNG_DOMAIN_DAYS:
        signs.append(f"האתר די חדש, הדומיין נרשם {_days_ago(result.domain_age_days)}")
    if result.num_redirects is not None and result.num_redirects >= MANY_REDIRECTS:
        signs.append(f"הקישור מקפיץ בין כמה כתובות ({result.num_redirects}) לפני שמגיעים לאתר")
    return signs


def missing_checks(result: UrlResult) -> List[str]:
    missing = []
    if result.num_redirects is None:
        missing.append("לאן הקישור מוביל")
    if result.ssl_valid is None:
        missing.append("תעודת האבטחה")
    if result.domain_age_days is None:
        missing.append("גיל האתר")
    missing += [f"רשימת {name}" for name in result.feeds_unavailable]
    return missing


def decide(result: UrlResult) -> Tuple[Verdict, List[str]]:
    """מחזיר את המסקנה ואת הסיבות לה"""
    if result.feeds_hit:
        return Verdict.DANGEROUS, [f"הוא מופיע ברשימה של הונאות מוכרות ({', '.join(result.feeds_hit)})"]
    strong, weak = _strong_signs(result), _weak_signs(result)
    if strong or len(weak) >= 2:
        return Verdict.SUSPICIOUS, strong + weak
    official = result.identity.official_name
    visited = result.num_redirects is not None
    feed_checked = REQUIRED_FEED not in result.feeds_unavailable
    if official and may_forward(result.normalized_url, visited):
        return Verdict.INCOMPLETE, [f"הכתובת שייכת ל{official}, אבל הקישור יכול להעביר משם לאתר אחר"]
    if official and feed_checked:
        return Verdict.OFFICIAL, []
    if not visited or not feed_checked:
        return Verdict.INCOMPLETE, weak
    return Verdict.NO_FINDINGS, weak
