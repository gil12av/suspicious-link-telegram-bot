# =============================================================================
# כלי עזר לעיבוד קישורים
# - חילוץ קישורים מטקסט (כולל IP, פורט, פרמטרים ודומיינים בעברית)
# - נרמול קישורים
# - מעקב אחרי הפניות, בלי לגשת לכתובות ברשת פנימית
# =============================================================================

import ipaddress
import re
import socket
from dataclasses import dataclass, field
from typing import Iterable, List, Optional
from urllib.parse import urlsplit, urlunsplit

import requests
import tldextract

from core.config import config

USER_AGENT = "ClickSafe/1.0"

# רשימת הסיומות המובנית בחבילה – בלי הורדה מהרשת
_ICANN_SUFFIXES = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)
_ALL_SUFFIXES = tldextract.TLDExtract(
    suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True
)

_IPV4 = r"(?:\d{1,3}\.){3}\d{1,3}"
_CANDIDATE_RE = re.compile(
    r"(?P<full>https?://[^\s<>\"]+)"
    # כתובת IP בלי סכימה – רק עם פורט או נתיב, כדי לא לתפוס מספרי גרסה
    rf"|(?<![\w@.\-/])(?P<ip>{_IPV4}(?::\d{{1,5}}[^\s<>\"]*|/[^\s<>\"]*))"
    r"|(?<![\w@.\-/])(?P<bare>(?:[\w-]{1,63}\.)+[^\W\d_][\w-]{1,62}(?![\w@-])"
    r"(?::\d{1,5})?(?:[/?#][^\s<>\"]*)?)",
    re.IGNORECASE,
)
# אות שימוש שנצמדת לקישור: "ל-google.com", "בgoogle.com"
_HEBREW_PREFIX_RE = re.compile(r"^[\u05d0-\u05ea]{1,3}-?(?=[a-z0-9])", re.IGNORECASE)
_SCHEME_RE = re.compile(r"^(?:[a-z][a-z0-9+\-.]*:)?//", re.IGNORECASE)
# סיומות שהן גם מדינות וגם סוגי קבצים נפוצים ("main.py")
_FILE_LIKE_SUFFIXES = {"py", "md", "sh", "rs"}


def _strip_trailing_punctuation(url: str) -> str:
    """מסיר פיסוק של המשפט שנדבק לסוף הקישור, ושומר על סוגריים מאוזנים"""
    pairs = {")": "(", "]": "[", "}": "{"}
    while url:
        last = url[-1]
        if last in ".,;:!?'\"׳״”’…*":
            url = url[:-1]
        elif last in pairs and url.count(last) > url.count(pairs[last]):
            url = url[:-1]
        else:
            break
    return url


def _is_real_bare_domain(url: str) -> bool:
    """קישור בלי סכימה נחשב רק אם הסיומת קיימת ולא מדובר בשם קובץ"""
    host = re.split(r"[/?#:]", url, maxsplit=1)[0]
    parts = _ICANN_SUFFIXES(host)
    if not parts.suffix or not parts.domain:
        return False
    is_plain_name = host == url and not parts.subdomain
    return not (is_plain_name and parts.suffix.lower() in _FILE_LIKE_SUFFIXES)


def extract_urls(text: str) -> list[str]:
    """מחלץ קישורים מהטקסט, ללא כפילויות ולפי סדר ההופעה"""
    urls = []
    for match in _CANDIDATE_RE.finditer(text or ""):
        url = _strip_trailing_punctuation(match.group(0))
        if match.lastgroup == "bare":
            url = _HEBREW_PREFIX_RE.sub("", url)
            if not _is_real_bare_domain(url):
                continue
        elif match.lastgroup == "full" and not get_host(url):
            continue
        urls.append(url)
    return unique_urls(urls)


def unique_urls(urls: Iterable[str]) -> list[str]:
    """מסיר כפילויות, גם כשאותו קישור כתוב פעם עם https ופעם בלי"""
    seen, result = set(), []
    for url in urls:
        try:
            key = normalize_url(url)
        except ValueError:
            key = url
        if key not in seen:
            seen.add(key)
            result.append(url)
    return result


def is_url(text: str) -> bool:
    """בודק אם הטקסט מכיל קישור"""
    return bool(extract_urls(text))


def get_host(url: str) -> str:
    """שם המארח בלבד, או מחרוזת ריקה אם הכתובת לא תקינה"""
    try:
        return urlsplit(url if _SCHEME_RE.match(url) else f"//{url}").hostname or ""
    except ValueError:
        return ""


def is_ip_host(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def public_suffixes(host: str, include_private: bool = False) -> tldextract.ExtractResult:
    """פירוק המארח. include_private מתייחס גם ל-github.io וכדומה כסיומת."""
    return (_ALL_SUFFIXES if include_private else _ICANN_SUFFIXES)(host)


def registrable_domain(host: str) -> Optional[str]:
    """
    הדומיין שנרשם בפועל: www.google.co.il -> google.co.il
    מחזיר None לכתובת IP ולאתר על פלטפורמה משותפת (x.github.io),
    כי שם גיל הדומיין שייך לפלטפורמה ולא לאתר.
    """
    if not host or is_ip_host(host):
        return None
    domain = _ICANN_SUFFIXES(host).top_domain_under_public_suffix
    if not domain or _ALL_SUFFIXES(host).top_domain_under_public_suffix != domain:
        return None
    return domain


def normalize_url(raw: str, default_scheme: str = "https") -> str:
    """מנרמל קישור - מוסיף סכימה, מטפל ב-IDN, מנקה path"""
    if not raw:
        return raw
    raw = raw.strip().strip("<>\"'")
    if raw.startswith("//"):
        raw = f"{default_scheme}:{raw}"
    if not _SCHEME_RE.match(raw):
        raw = f"{default_scheme}://{raw}"

    parts = urlsplit(raw)
    host = parts.hostname or ""
    if ":" in host:  # IPv6
        host_ascii = f"[{host}]"
    else:
        host_ascii = host.encode("idna").decode("ascii") if host else ""

    userinfo = parts.netloc.rpartition("@")[0]
    userinfo = f"{userinfo}@" if userinfo else ""
    port = f":{parts.port}" if parts.port else ""

    path = re.sub(r"/{2,}", "/", parts.path or "")
    if path not in ("", "/"):
        path = path.rstrip("/")

    return urlunsplit(
        (parts.scheme, f"{userinfo}{host_ascii}{port}", path, parts.query, parts.fragment)
    )


class BlockedAddressError(requests.RequestException):
    """הכתובת מובילה לרשת פנימית"""


class VisitsDisabledError(requests.RequestException):
    """פתיחת אתרים כבויה בסביבה הזו"""


class PublicOnlySession(requests.Session):
    """
    הדרך היחידה לפתוח קישור של משתמש. לא פותח כלום אלא אם VISIT_SITES=1,
    כדי שקישור חשוד לא ייפתח בטעות ממחשב אישי.

    Session שמסרב לגשת לכתובות פנימיות. requests קורא ל-send גם על כל הפניה,
    ולכן הבדיקה חלה על כל תחנה בדרך. לא מגן מפני DNS rebinding.
    """

    def __init__(self):
        super().__init__()
        self.headers["User-Agent"] = USER_AGENT
        self.trust_env = False
        self.visited: List[str] = []  # כל כתובת שניסינו, גם אם לא ענתה

    def send(self, request, **kwargs):
        if not config.visit_sites:
            raise VisitsDisabledError("Site visits are turned off", request=request)
        self.visited.append(request.url)
        host = urlsplit(request.url).hostname or ""
        try:
            infos = socket.getaddrinfo(host, None)
        except (OSError, UnicodeError) as exc:
            raise requests.ConnectionError("Host lookup failed", request=request) from exc
        for info in infos:
            if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
                raise BlockedAddressError("Non-public address", request=request)
        return super().send(request, **kwargs)


@dataclass
class Resolution:
    """לאן הקישור מוביל בפועל"""
    final_url: str
    num_redirects: Optional[int]  # None = לא הצלחנו לבדוק
    hops: List[str] = field(default_factory=list)  # כל הכתובות בדרך, כולל המקור


def resolve_url(url: str, timeout: Optional[float] = None, max_redirects: int = 10) -> Resolution:
    """עוקב אחרי הפניות. לא זורק חריגות: בכשל num_redirects הוא None."""
    timeout = timeout or config.request_timeout
    head_answered = False
    with PublicOnlySession() as session:
        session.max_redirects = max_redirects

        def result(num_redirects):
            hops = list(dict.fromkeys(session.visited)) or [url]
            return Resolution(hops[-1], num_redirects, hops)

        # HEAD זול יותר, אבל יש אתרים שחוסמים אותו או לא מפנים בו
        for method in ("HEAD", "GET"):
            try:
                response = session.request(
                    method, url, allow_redirects=True, timeout=timeout, stream=True
                )
                response.close()
            except requests.TooManyRedirects:
                return result(max_redirects)
            except (requests.RequestException, ValueError):
                continue
            if method == "HEAD" and (response.status_code >= 400 or not response.history):
                head_answered = response.status_code < 400
                continue
            resolution = result(len(response.history))
            resolution.final_url = response.url
            return resolution

        # האתר ענה בלי להפנות, ורק בקשת ה-GET אליו נכשלה
        if head_answered and len(set(session.visited)) == 1:
            return result(0)
        return result(None)
