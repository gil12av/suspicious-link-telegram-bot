# =============================================================================
# כלי עזר לעיבוד וניהול קישורים
# קובץ זה מכיל פונקציות לעיבוד קישורים:
# - זיהוי והוצאת קישורים מהודעות טקסט
# - נורמליזציה של קישורים (הוספת סכימה, טיפול ב-IDN)
# - הרחבת קישורים מקוצרים עם בדיקת הפניות
# =============================================================================

import re
import requests
from urllib.parse import urlsplit, urlunsplit

from core.config import config


# זיהוי והוצאת לינקים מהודעה – גם בלי http/https
BARE_URL_RE = re.compile(
    r'(?ix)\b('
    r'(?:https?://|ftp://|file://|//)?'          # סכימה אופציונלית (או //)
    r'(?:www\.)?'                                # www. אופציונלי
    r'(?:[a-z0-9-]{1,63}\.)+[a-z]{2,63}'         # דומיין
    r'(?:/[^\s<>"]*)?'                           # נתיב אופציונלי
    r')'
)

_SCHEME_RE = re.compile(r'^(?:[a-z][a-z0-9+\-.]*:)?//', re.IGNORECASE)


def is_url(text: str) -> bool:
    """בודק אם הטקסט מכיל קישור"""
    return bool(extract_urls(text))


def extract_urls(text: str) -> list[str]:
    """מחלץ קישורים מהטקסט"""
    # מסיר תווים עוטפים נפוצים <>"" ומחזיר רשימת מועמדים
    candidates = [m.group(1).strip('<>"') for m in BARE_URL_RE.finditer(text)]
    # מסנן טוקנים שמכילים רווחים/תוים בעייתיים
    return [c for c in candidates if ' ' not in c]


def normalize_url(raw: str, default_scheme: str = "https") -> str:
    """מנרמל קישור - מוסיף סכימה, מטפל ב-IDN, מנקה path"""
    if not raw:
        return raw
    raw = raw.strip().strip('<>"\'')
    # אם מתחיל ב-// – נצרף סכימה
    if raw.startswith("//"):
        raw = f"{default_scheme}:{raw}"
    # אם אין סכימה בכלל – נוסיף
    if not _SCHEME_RE.match(raw):
        raw = f"{default_scheme}://{raw}"

    # פירוק והרכבה כדי לטפל ב-IDN בצורה בטוחה (כולל userinfo/port)
    parts = urlsplit(raw)

    host = parts.hostname or ""
    host_ascii = host.encode("idna").decode("ascii") if host else ""

    # שימור userinfo ו-port אם קיימים
    userinfo = ""
    if parts.username:
        userinfo = parts.username
        if parts.password:
            userinfo += f":{parts.password}"
        userinfo += "@"

    port = f":{parts.port}" if parts.port else ""
    netloc = f"{userinfo}{host_ascii}{port}"

    # הורדת סלאשים כפולים מיותרים ב-path + הסרת trailing slash (מלבד root)
    path = re.sub(r"/{2,}", "/", parts.path or "")
    if path not in ("", "/"):
        path = path.rstrip("/")

    return urlunsplit((parts.scheme, netloc, path, parts.query, parts.fragment))


def expand_url(url: str, timeout: float = 5.0, max_redirects: int = 5):
    """
    מחזיר (final_url, num_redirects). לא זורק חריגות – במקרה תקלה מחזיר (url, 0)
    """
    try:
        session = requests.Session()
        session.max_redirects = max_redirects
        # נתחיל ב-HEAD כדי לא למשוך תוכן מיותר
        r = session.head(url, allow_redirects=True, timeout=timeout)
        final = r.url
        redirects = len(r.history)
        # אם לא היו רידיירקטים ובכל זאת זה שירות קיצור, ננסה GET קצר
        if redirects == 0 and any(s in url.lower() for s in ("bit.ly", "tinyurl", "t.co", "goo.gl", "ow.ly", "buff.ly")):
            r = session.get(url, allow_redirects=True, timeout=timeout, stream=True)
            final = r.url
            redirects = len(r.history)
        return final, redirects
    except Exception:
        return url, 0
