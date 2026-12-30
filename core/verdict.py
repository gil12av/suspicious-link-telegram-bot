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


def _warning_signs(result: UrlResult) -> List[str]:
    signs = []
    if result.feeds_similar:
        signs.append(
            "The same page, with different parameters, is a known threat "
            f"({', '.join(result.feeds_similar)})"
        )
    # גם אם הכתובת מפנה בהמשך לדומיין רגיל
    if is_ip_host(result.domain) or is_ip_host(get_host(result.normalized_url)):
        signs.append("The link uses a raw IP address instead of a site name")
    if "@" in urlsplit(result.normalized_url).netloc:
        signs.append("The link hides its real address behind an @ sign")
    if result.domain_age_days is not None and result.domain_age_days < NEW_DOMAIN_DAYS:
        signs.append(f"The domain is very new ({result.domain_age_days} days)")
    if result.ssl_valid is False:
        signs.append("The SSL certificate is invalid")
    if result.num_redirects is not None and result.num_redirects >= MANY_REDIRECTS:
        signs.append(f"The link redirects many times ({result.num_redirects})")
    return signs


def _missing_checks(result: UrlResult) -> List[str]:
    missing = [f"{name} threat list" for name in result.feeds_unavailable]
    if result.num_redirects is None:
        missing.append("where the link leads (the site did not respond)")
    if result.domain_age_days is None:
        missing.append("domain age")
    if result.ssl_valid is None:
        missing.append("SSL certificate")
    return missing


def decide(result: UrlResult) -> Tuple[Verdict, str]:
    """מחזיר את המסקנה ואת ההסבר למשתמש"""
    missing = _missing_checks(result)
    not_checked = f"\nNot checked: {', '.join(missing)}." if missing else ""

    if result.feeds_hit:
        return Verdict.DANGEROUS, (
            f"This link appears in a list of known threats ({', '.join(result.feeds_hit)}). "
            "Do not open it or enter any details."
        )

    signs = _warning_signs(result)
    if signs:
        listed = "\n".join(f"• {sign}" for sign in signs)
        return Verdict.SUSPICIOUS, (
            f"{listed}\nDo not enter passwords or payment details.{not_checked}"
        )

    if result.num_redirects is None or REQUIRED_FEED in result.feeds_unavailable:
        return Verdict.INCOMPLETE, (
            f"I could not complete the essential checks, so treat this link with care.{not_checked}"
        )

    return Verdict.NO_FINDINGS, (
        f"None of the checks found a problem. This does not guarantee the site is safe.{not_checked}"
    )
