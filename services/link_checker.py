# =============================================================================
# שירות ניתוח קישורים לבדיקת אבטחה
# קובץ זה מכיל את הלוגיקה לבדיקת אבטחת קישורים:
# - חישוב גיל דומיין באמצעות WHOIS
# - בדיקת תקפות תעודת SSL
# - ספירת הפניות מחדש (redirects)
# - הרחבת קישורים מקוצרים
# - בדיקה מול מסדי איומים מקומיים
# - יצירת המלצות אבטחה מבוססות כללים
# =============================================================================

import datetime
import logging
from urllib.parse import urlparse
import whois
import requests
from requests.exceptions import SSLError as RequestsSSLError, ConnectionError, Timeout

from core.schemas import UrlResult
from core.config import config
from .url_utils import normalize_url, expand_url
from .feeds import check_local_feeds

logger = logging.getLogger(__name__)


def extract_domain(url: str) -> str:
    """מחלץ דומיין מה-URL"""
    p = urlparse(url if "://" in url else "http://" + url)
    return p.hostname or p.path.split("/")[0]


def _domain_candidates(domain: str) -> list[str]:
    """Return progressively broader domain candidates for WHOIS lookup."""
    cleaned = (domain or "").strip().strip(".").lower()
    if not cleaned:
        return []

    candidates = []
    seen = set()

    def add(candidate: str):
        if candidate and candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)

    add(cleaned)
    if cleaned.startswith("www."):
        add(cleaned[4:])

    labels = cleaned.split(".")
    for idx in range(1, len(labels) - 1):
        add(".".join(labels[idx:]))

    return candidates


def _lookup_whois_record(domain: str):
    """Support both `python-whois` and other whois module variants."""
    for attr_name in ("whois", "query", "domain"):
        lookup = getattr(whois, attr_name, None)
        if callable(lookup):
            return lookup(domain)
    raise AttributeError("No supported WHOIS lookup function found")


def _normalize_creation_date(creation_date):
    """Normalize creation dates returned by WHOIS libraries."""
    if isinstance(creation_date, list):
        creation_date = next((value for value in creation_date if value), None)

    if isinstance(creation_date, datetime.date) and not isinstance(creation_date, datetime.datetime):
        creation_date = datetime.datetime.combine(creation_date, datetime.time.min)

    if isinstance(creation_date, datetime.datetime) and getattr(creation_date, "tzinfo", None):
        creation_date = creation_date.replace(tzinfo=None)

    return creation_date if isinstance(creation_date, datetime.datetime) else None


def get_domain_age_days(domain: str):
    """מחזיר את גיל הדומיין בימים"""
    for candidate in _domain_candidates(domain):
        try:
            record = _lookup_whois_record(candidate)
            creation_date = _normalize_creation_date(getattr(record, "creation_date", None))
            if creation_date is None and isinstance(record, dict):
                creation_date = _normalize_creation_date(record.get("creation_date"))
            if creation_date is not None:
                return (datetime.datetime.now() - creation_date).days
        except Exception as exc:
            logger.debug("WHOIS lookup failed for %s: %s", candidate, exc)

    return None


def check_ssl_valid(domain: str):
    """
    בדיקת SSL אמינה באמצעות בקשת HTTPS אמיתית עם אימות תעודה (certifi).
    מחזיר:
      True  – החיבור בוצע בהצלחה עם אימות תעודה
      False – יש תעודה לא תקפה / כשל אימות
      None  – לא ניתן לבדוק (Timeout/רשת/חסימה)
    """
    try:
        # HEAD לא תמיד מותר, אז נשתמש ב‑GET קטן עם stream כדי לא להוריד תוכן
        r = requests.get(f"https://{domain}", timeout=config.request_timeout,
                         allow_redirects=True, headers={"User-Agent": "OneClickSafe/1.0"},
                         stream=True)
        r.close()
        return True
    except (RequestsSSLError, requests.exceptions.SSLError):
        return False
    except (Timeout, ConnectionError):
        return None
    except Exception:
        return None


def count_redirects(url: str):
    """סופר את מספר ההפניות (redirects)"""
    try:
        r = requests.get(url, allow_redirects=True, timeout=config.request_timeout,
                        headers={"User-Agent": "OneClickSafe/1.0"})
        return len(r.history)
    except Exception:
        return None


def _generate_recommendation(url_result: UrlResult) -> str:
    """יוצר המלצה מבוססת על תוצאות הניתוח"""
    # אם נמצא במסדי איומים - זה מסוכן מיד!
    if url_result.feeds_hit:
        feed_names = ', '.join(url_result.feeds_hit)
        return f"🚨 UNSAFE: This URL was found in known phishing/threat databases ({feed_names}). DO NOT visit this link or provide any personal information. It is highly recommended to avoid this website completely."

    flags = []
    notes = []

    if url_result.domain_age_days is None:
        notes.append("Domain age could not be verified")
    elif url_result.domain_age_days < 30:
        flags.append("This is a very new domain")

    if url_result.ssl_valid is False:
        flags.append("SSL is invalid or missing")
    elif url_result.ssl_valid is None:
        notes.append("SSL status could not be verified")

    if url_result.num_redirects is None:
        notes.append("Redirect count could not be verified")
    elif url_result.num_redirects >= 3:
        flags.append(f"Too many redirects ({url_result.num_redirects})")

    if flags:
        message = "⚠️ Suspicious signals detected: " + " · ".join(flags) + "."
        if notes:
            message += " Some checks were unavailable: " + " · ".join(notes) + "."
        return message + " Take precautions before continuing."

    if notes:
        return "ℹ️ No strong risk signals were found, but some checks were unavailable: " + " · ".join(notes) + "."

    return "✅ The link looks good according to the available checks."


def analyze_url(url: str) -> UrlResult:
    """מנתח קישור ומחזיר תוצאה מובנית"""
    # נרמול הלינק והרחבת קיצור אם יש
    url_norm = normalize_url(url)
    final_url, redirects_from_expand = expand_url(url_norm)

    domain = extract_domain(final_url)
    age_days = get_domain_age_days(domain)
    ssl_ok = check_ssl_valid(domain)
    # אם ההרחבה כבר ספרה רידיירקטים – נשתמש בזה, אחרת נבדוק כרגיל
    redirects = redirects_from_expand if redirects_from_expand is not None else count_redirects(final_url)
    feed_hits = check_local_feeds(final_url)

    url_result = UrlResult(
        original_url=url,
        normalized_url=url_norm,
        domain=domain,
        domain_age_days=age_days,
        ssl_valid=ssl_ok,
        num_redirects=redirects,
        feeds_hit=feed_hits,
        recommendation=""  # יתמלא בהמשך
    )

    # יצירת ההמלצה
    url_result.recommendation = _generate_recommendation(url_result)

    return url_result
