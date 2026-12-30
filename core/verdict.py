# =============================================================================
# המסקנה: תשובה אחת שמבוססת על כל הבדיקות
# =============================================================================

from typing import List, Tuple
from urllib.parse import urlsplit

from core.schemas import UrlResult, Verdict
from services.url_utils import get_host, is_ip_host

NEW_DOMAIN_DAYS = 30
MANY_REDIRECTS = 3
# בלי הרשימה הזו אי אפשר לומר "לא נמצאו סימנים"
REQUIRED_FEED = "OpenPhish"


def _days_ago(days: int) -> str:
    if days <= 0:
        return "היום"
    return {1: "אתמול", 2: "לפני יומיים"}.get(days, f"לפני {days} ימים")


def _warning_signs(result: UrlResult) -> List[str]:
    signs = []
    if result.feeds_similar:
        signs.append(f"אותו דף, עם פרטים קצת שונים, מופיע ברשימת הונאות ({', '.join(result.feeds_similar)})")
    # גם אם הכתובת מפנה בהמשך לדומיין רגיל
    if is_ip_host(result.domain) or is_ip_host(get_host(result.normalized_url)):
        signs.append("במקום שם של אתר יש בקישור מספרים (כתובת IP). אתרים רגילים לא עושים את זה")
    if "@" in urlsplit(result.normalized_url).netloc:
        signs.append("יש בקישור סימן @ שמסתיר לאן הוא באמת מוביל")
    if result.domain_age_days is not None and result.domain_age_days < NEW_DOMAIN_DAYS:
        signs.append(f"האתר חדש מאוד, הדומיין נרשם {_days_ago(result.domain_age_days)}")
    if result.ssl_valid is False:
        signs.append("תעודת האבטחה של האתר לא תקינה")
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
    signs = _warning_signs(result)
    if signs:
        return Verdict.SUSPICIOUS, signs
    if result.num_redirects is None or REQUIRED_FEED in result.feeds_unavailable:
        return Verdict.INCOMPLETE, []
    return Verdict.NO_FINDINGS, []
