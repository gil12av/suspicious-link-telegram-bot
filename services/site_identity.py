# =============================================================================
# של מי האתר? לפי הכתובת בלבד, בלי לפתוח אותו
# - כתובת רשמית של מותג מוכר
# - כתובת שמתחזה למותג: השם שלו בדומיין אחר, אות שהוחלפה או תווים דומים
# - אתר על שירות אירוח שכל אחד יכול לפתוח בו דף
# =============================================================================

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Set
from urllib.parse import unquote, urlsplit

from .brands import (
    BRANDS, FREE_HOSTING, LURE_WORDS, PUBLIC_PAGE_HOSTS, SUSPECT_PATH_WORDS, SUSPECT_WORDS, Brand,
)
from .url_utils import get_host, is_ip_host, public_suffixes

# אותיות קיריליות ויווניות שנראות כמו אותיות באנגלית
_LOOKALIKES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s",
    "һ": "h", "ԁ": "d", "ԛ": "q", "ԝ": "w", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h", "ӏ": "l",
    "α": "a", "ο": "o", "ρ": "p", "ν": "v", "τ": "t", "ι": "i", "κ": "k", "ε": "e", "υ": "u", "η": "n",
    "ı": "i", "ɡ": "g", "ł": "l", "ø": "o", "đ": "d",
})
# ספרות שמחליפות אותיות. ל-1 יש שתי קריאות
_DIGITS = [str.maketrans("01345789", "oieastbg"), str.maketrans("01345789", "oleastbg")]

DISTINCTIVE_BRANDS = [brand for brand in BRANDS if not brand.common_word]
MIN_FUZZY_LENGTH = 6
RANDOM_NAME_PARTS = 3
RANDOM_PART_LENGTH = 6
RANDOM_NAME_DIGITS = 4


@dataclass
class SiteIdentity:
    official_name: Optional[str] = None  # הכתובת הרשמית של המותג הזה
    imitates: Optional[str] = None  # נראה כמו המותג הזה, אבל הכתובת לא שלו
    disguised: bool = False  # השם נכתב בתווים מוחלפים או דומים
    mentions: Optional[str] = None  # המותג מוזכר רק בתת-דומיין או בהמשך הכתובת, וזה קורה גם באתרים תקינים
    shared_host: Optional[str] = None  # שירות אירוח שכל אחד יכול לפתוח בו דף
    random_name: bool = False  # שם שנראה כאילו נוצר אוטומטית
    lure_words: List[str] = field(default_factory=list)


def _belongs(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")


def official_brand(host: str) -> Optional[Brand]:
    """המותג שהכתובת שלו. הדומיין הספציפי ביותר קובע (btl.gov.il לפני gov.il)."""
    matches = [(len(d), b) for b in BRANDS for d in b.domains if _belongs(host, d)]
    return max(matches, key=lambda match: match[0])[1] if matches else None


def shared_host(host: str) -> Optional[str]:
    """שירות האירוח, אם הדף שייך למי שפתח אותו ולא לבעל הדומיין"""
    for domain in PUBLIC_PAGE_HOSTS:
        if _belongs(host, domain):
            return domain
    for domain in FREE_HOSTING:
        if host.endswith(f".{domain}") and host != f"www.{domain}":
            return domain
    private = public_suffixes(host, include_private=True)
    if private.domain and private.suffix != public_suffixes(host).suffix:
        return private.suffix
    return None


def _to_unicode(host: str) -> str:
    labels = []
    for label in host.split("."):
        try:
            labels.append(label.encode("ascii").decode("idna") if label.startswith("xn--") else label)
        except UnicodeError:
            labels.append(label)
    return ".".join(labels)


def _plain_latin(text: str) -> str:
    """paypаl (עם a קירילית) -> paypal"""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return without_accents.translate(_LOOKALIKES)


def _tokens(label: str) -> Set[str]:
    """מילים בודדות, וגם צמדים ושלשות שהופרדו במקף: israel-post -> israelpost"""
    words = [w for w in label.split("-") if w]
    joined = {"".join(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words) - n + 1)}
    return joined


def _one_edit_apart(a: str, b: str) -> bool:
    """אות אחת שונה, חסרה, נוספה, או שתי אותיות סמוכות שהתחלפו"""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1:] == b[i + 1:] or (a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])
    longer, shorter = (a, b) if len(a) > len(b) else (b, a)
    return longer[i + 1:] == shorter[i:]


def _imitates(brand: Brand, labels: List[str], has_lure: bool) -> Optional[bool]:
    """None = לא מתחזה. אחרת: האם השם מוסווה בתווים אחרים."""
    keywords = [k.replace("-", "") for k in brand.keywords]
    for label in labels:
        plain = _plain_latin(label)
        as_written = _tokens(label.lower())
        variants = _tokens(plain) | {t for table in _DIGITS for t in _tokens(plain.translate(table))}
        for keyword in keywords:
            if brand.common_word:
                # מילה רגילה: רק כמילה שלמה, ורק לצד מילת פיתוי
                if has_lure and keyword in as_written:
                    return False
                if len(keyword) >= 5 and keyword in variants - as_written:
                    return True
                continue
            if keyword in as_written:
                return False
            if keyword in variants and len(keyword) >= 4:
                return True
            # שם קצר שהודבק למילת פיתוי: leumibank, secureleumi
            if len(keyword) >= 4 and any(
                    keyword + word in as_written or word + keyword in as_written for word in LURE_WORDS):
                return False
            if len(keyword) < MIN_FUZZY_LENGTH:
                continue
            if any(keyword in token for token in as_written):
                return False
            if any(keyword in token for token in variants):
                return True
            # האות הראשונה זהה, כדי ש-finance לא ייחשב חיקוי של binance
            if any(t[0] == keyword[0] and t != f"{keyword}s" and _one_edit_apart(t, keyword)
                   for t in variants if len(t) >= MIN_FUZZY_LENGTH):
                return True
    return None


def _words_from(labels: List[str], vocabulary: frozenset) -> List[str]:
    found = []
    for label in labels:
        for token in re.split(r"[^a-z]+", label.lower()):
            if token in vocabulary:
                found.append(token)
            else:
                found += [w for w in vocabulary if len(w) >= 5 and (token.startswith(w) or token.endswith(w))]
    return sorted(set(found))


def _looks_random(label: str) -> bool:
    """הרבה ספרות, או כמה מילים מומצאות ברצף (kavdoro-zermari-dazvani)"""
    parts = [p for p in label.split("-") if p]
    invented = len(parts) >= RANDOM_NAME_PARTS and all(
        len(p) >= RANDOM_PART_LENGTH and p.isalpha() and p[-1] in "aiou" for p in parts)
    return invented or sum(c.isdigit() for c in label) >= RANDOM_NAME_DIGITS


def _find_brand(labels: List[str], has_lure: bool, brands: Iterable[Brand] = BRANDS):
    for brand in brands:
        disguised = _imitates(brand, labels, has_lure)
        if disguised is not None:
            return brand.name, disguised
    return None, False


def _embedded_address(host: str) -> Optional[str]:
    """paypal.com.evil.xyz מציג כתובת רשמית שלמה בתחילת דומיין אחר"""
    for brand in BRANDS:
        if any(f".{domain}." in f".{host}." for domain in brand.domains):
            return brand.name
    return None


def _inspect_page_path(identity: SiteIdentity, path: str, owner: Optional[Brand] = None) -> None:
    """באירוח משותף גם שם הדף נבחר על ידי מי שפתח אותו"""
    parts = [part for part in re.split(r"[^a-z0-9-]+", path.lower()) if part]
    identity.lure_words = sorted({*identity.lure_words, *_words_from(parts, SUSPECT_PATH_WORDS)})
    identity.mentions = _find_brand(parts, False, [b for b in DISTINCTIVE_BRANDS if b is not owner])[0]


def _identify_host(host: str, path: str = "") -> SiteIdentity:
    host = host.lower().rstrip(".")
    identity = SiteIdentity()
    if not host or is_ip_host(host):
        return identity

    identity.shared_host = shared_host(host)
    brand = official_brand(host)
    if brand:
        if not identity.shared_host and not brand.user_content:
            identity.official_name = brand.name
        if identity.shared_host:
            _inspect_page_path(identity, path, owner=brand)
        return identity

    suffix = identity.shared_host or public_suffixes(host).suffix
    name = host[: -len(suffix) - 1] if suffix and host != suffix else ""
    labels = [label for label in _to_unicode(name).split(".") if label and label != "www"]
    if not labels:
        return identity

    # השם שבעל האתר בחר: הדומיין עצמו, או כל מה שלפני שירות האירוח
    chosen = labels if identity.shared_host else labels[-1:]
    rest = [] if identity.shared_host else labels[:-1]
    identity.lure_words = _words_from(chosen, SUSPECT_WORDS)
    identity.random_name = bool(identity.shared_host) and any(map(_looks_random, chosen))
    identity.imitates, identity.disguised = _find_brand(chosen, bool(_words_from(labels, LURE_WORDS)))
    if not identity.imitates:
        identity.imitates = _embedded_address(host)
    if identity.imitates:
        return identity

    if identity.shared_host:
        _inspect_page_path(identity, path)
    else:
        identity.mentions = _find_brand(rest, False, DISTINCTIVE_BRANDS)[0]
    return identity


def identify(urls: Iterable[str]) -> SiteIdentity:
    """
    הזהות של הקישור ושל כל תחנה שאליה הוא מפנה. "רשמי" רק אם כל התחנות
    שייכות לאותו מותג והכתובת רגילה. התחזות מספיקה בתחנה אחת.
    """
    urls = list(urls)
    identities = [_identify_host(get_host(url), _path(url)) for url in urls]
    if not identities:
        return SiteIdentity()
    result = identities[-1]
    for identity in identities:
        if identity.imitates:
            result.imitates, result.disguised = identity.imitates, identity.disguised
            break
    names = {identity.official_name for identity in identities}
    if len(names) != 1 or not all(map(_ordinary_address, urls)):
        result.official_name = None
    return result


def _path(url: str) -> str:
    try:
        return urlsplit(url).path
    except ValueError:
        return ""


def _ordinary_address(url: str) -> bool:
    """בלי פורט חריג ובלי שם משתמש לפני @"""
    try:
        parts = urlsplit(url)
        return parts.port in (None, 80, 443) and "@" not in parts.netloc and "%" not in parts.netloc
    except ValueError:
        return False


def may_forward(url: str, visited: bool) -> bool:
    """
    האם הכתובת יכולה להעביר לאתר אחר? אתרים רשמיים כוללים לפעמים דפי הפניה.
    בלי לפתוח את הקישור, כל פרמטר הוא אפשרות כזו. אחרי פתיחה, רק כתובת שמופיעה בתוך הכתובת.
    """
    parts = urlsplit(url)
    inside = unquote(unquote(f"{parts.path}?{parts.query}#{parts.fragment}")).lower()
    return "//" in inside or "http:" in inside or "https:" in inside or (not visited and bool(parts.query))
