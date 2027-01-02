# =============================================================================
# ניתוח טכני של קישור: גיל דומיין, SSL, הפניות ורשימות איומים
# =============================================================================

import datetime
import logging
import re
from urllib.parse import urlsplit

import requests
import whois
from whois.whois import NICClient

from core.schemas import UrlResult
from core.config import config
from core.verdict import decide
from .url_utils import PublicOnlySession, get_host, normalize_url, registrable_domain, resolve_url
from .feeds import check_feeds
from .site_identity import identify, shared_host

logger = logging.getLogger(__name__)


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


_IL_ASSIGNED_RE = re.compile(r"^assigned:\s*(\d{2}-\d{2}-\d{4})", re.MULTILINE)


def _israeli_domain_age_days(domain: str):
    """המרשם הישראלי מחזיר את תאריך הרישום בשדה assigned, שהספרייה לא קוראת"""
    text = NICClient().whois_lookup(None, domain, 0, quiet=True)
    match = _IL_ASSIGNED_RE.search(text or "")
    if not match:
        return None
    return (datetime.datetime.now() - datetime.datetime.strptime(match.group(1), "%d-%m-%Y")).days


def get_domain_age_days(host: str):
    """גיל הדומיין הרשום בימים, או None אם לא ידוע"""
    domain = registrable_domain(host)
    if domain is None or shared_host(host):
        return None
    try:
        if domain.endswith(".il"):
            return _israeli_domain_age_days(domain)
        record = _lookup_whois_record(domain)
        creation_date = _normalize_creation_date(getattr(record, "creation_date", None))
        if creation_date is not None:
            return (datetime.datetime.now() - creation_date).days
    except Exception as exc:
        logger.debug("WHOIS lookup failed: %s", type(exc).__name__)
    return None


def check_ssl_valid(netloc: str):
    """True = תעודה תקינה, False = תעודה לא תקינה, None = לא ניתן לבדוק"""
    try:
        with PublicOnlySession() as session:
            session.get(f"https://{netloc}", timeout=config.request_timeout,
                        allow_redirects=False, stream=True).close()
        return True
    except requests.exceptions.SSLError:
        return False
    except (requests.RequestException, ValueError):
        return None


def analyze_url(url: str) -> UrlResult:
    """מנתח קישור ומחזיר תוצאה מובנית"""
    normalized = normalize_url(url)
    resolution = resolve_url(normalized)
    host = get_host(resolution.final_url)
    parts = urlsplit(resolution.final_url)
    ssl_target = parts.netloc.rpartition("@")[2] if parts.scheme == "https" else host

    feeds = check_feeds(resolution.hops)
    result = UrlResult(
        original_url=url,
        normalized_url=normalized,
        domain=host,
        domain_age_days=get_domain_age_days(host),
        ssl_valid=check_ssl_valid(ssl_target),
        num_redirects=resolution.num_redirects,
        feeds_hit=feeds.hits,
        feeds_unavailable=feeds.unavailable,
        feeds_similar=feeds.similar,
        identity=identify(resolution.hops),
    )
    result.verdict, result.reasons = decide(result)
    return result
