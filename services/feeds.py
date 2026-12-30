# =============================================================================
# רשימות איומים: OpenPhish ו-URLhaus
# - הורדה עם cache מקומי
# - השוואה לפי דומיין ונתיב, לא לפי תחילת טקסט
# - רשימה שלא נבדקה מדווחת כ-"לא זמינה" ולא כ-"לא נמצא"
# =============================================================================

import csv
import io
import logging
import os
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Tuple
from urllib.parse import urlsplit

import requests

from core.config import config
from .url_utils import normalize_url

logger = logging.getLogger(__name__)

_DEFAULT_PORTS = {"http": 80, "https": 443}
RETRY_AFTER_FAILURE_SECONDS = 5 * 60

FeedIndex = Dict[str, List[Tuple[str, str]]]


class FeedUnavailable(Exception):
    """לא ניתן לבדוק מול הרשימה. ההודעה נכתבת ללוג, ולכן אסור שתכיל מפתח."""


@dataclass
class FeedCheck:
    hits: List[str] = field(default_factory=list)
    similar: List[str] = field(default_factory=list)
    unavailable: List[str] = field(default_factory=list)


def _url_key(url: str) -> Tuple[str, str, str]:
    """(מארח ופורט, נתיב, פרמטרים). הסכימה ו-www לא משנים את זהות האתר."""
    parts = urlsplit(normalize_url(url))
    host = (parts.hostname or "").removeprefix("www.")
    port = parts.port
    if port and port != _DEFAULT_PORTS.get(parts.scheme):
        host = f"{host}:{port}"
    return host, parts.path.rstrip("/"), parts.query


def build_index(urls: Iterable[str]) -> FeedIndex:
    index: FeedIndex = {}
    for url in urls:
        try:
            host, path, query = _url_key(url)
        except ValueError:
            continue
        if host:
            index.setdefault(host, []).append((path, query))
    return index


def is_listed(url: str, index: FeedIndex) -> bool:
    try:
        host, path, query = _url_key(url)
    except ValueError:
        return False
    for listed_path, listed_query in index.get(host, []):
        if listed_query:
            if path == listed_path and query == listed_query:
                return True
        elif path == listed_path or path.startswith(f"{listed_path}/"):
            return True
    return False


def is_similar(url: str, index: FeedIndex) -> bool:
    """
    אותו דף כמו ברשימה, עם פרמטרים אחרים. זה חשד ולא ודאות: לרוב זה אותו דף
    פישינג עם מזהה אחר, אבל זה יכול להיות גם שירות הפניות משותף.
    """
    try:
        host, path, _ = _url_key(url)
    except ValueError:
        return False
    return any(path == listed_path for listed_path, _ in index.get(host, []))


def parse_openphish(content: bytes) -> List[str]:
    lines = content.decode("utf-8", errors="ignore").splitlines()
    return [line.strip() for line in lines if line.strip().startswith(("http://", "https://"))]


def parse_urlhaus(content: bytes) -> List[str]:
    if content.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            content = archive.read(archive.namelist()[0])
    rows = csv.reader(io.StringIO(content.decode("utf-8", errors="ignore")))
    urls = []
    for row in rows:
        if row and not row[0].startswith("#"):
            # העמודה הראשונה שנראית כמו URL היא הקישור הזדוני, הבאות הן קישורי מידע
            url = next((c for c in row if c.startswith(("http://", "https://"))), None)
            if url:
                urls.append(url)
    return urls


class Feed:
    def __init__(self, name: str, filename: str, get_url: Callable[[], str],
                 parse: Callable[[bytes], List[str]]):
        self.name = name
        self.filename = filename
        self.get_url = get_url
        self.parse = parse
        self._index: FeedIndex = {}
        self._index_mtime = None
        self._failed_at = None

    @property
    def path(self) -> Path:
        return config.feeds_dir / self.filename

    def _age(self) -> float:
        return time.time() - self.path.stat().st_mtime if self.path.exists() else float("inf")

    def _download(self) -> None:
        url = self.get_url()
        try:
            response = requests.get(url, timeout=config.request_timeout + 10)
            status = response.status_code
        except requests.RequestException as exc:
            # הכתובת עלולה להכיל מפתח, ולכן לא מצרפים את השגיאה המקורית
            raise FeedUnavailable(f"download failed ({type(exc).__name__})") from None
        if status != 200:
            raise FeedUnavailable(f"HTTP {status}")
        try:
            urls = self.parse(response.content)
        except (csv.Error, zipfile.BadZipFile, IndexError) as exc:
            raise FeedUnavailable(f"unreadable content ({type(exc).__name__})") from None
        if not urls:
            raise FeedUnavailable("no URLs in content")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_bytes(response.content)
        os.replace(temp, self.path)

    def _refresh(self) -> None:
        """מוריד מחדש, אבל לא מנסה שוב מיד אחרי כשל כדי לא לעכב כל הודעה"""
        if self._failed_at and time.time() - self._failed_at < RETRY_AFTER_FAILURE_SECONDS:
            raise FeedUnavailable("recent download failure")
        try:
            self._download()
        except FeedUnavailable:
            self._failed_at = time.time()
            raise
        self._failed_at = None

    def index(self) -> FeedIndex:
        """האינדקס העדכני. זורק FeedUnavailable אם אין מידע טרי מספיק."""
        if self._age() >= config.ttl_seconds:
            try:
                self._refresh()
            except FeedUnavailable:
                # עותק מהיממה האחרונה עדיף על אי-בדיקה
                if self._age() >= config.feed_max_age_seconds:
                    raise
        mtime = self.path.stat().st_mtime
        if mtime != self._index_mtime:
            try:
                self._index = build_index(self.parse(self.path.read_bytes()))
            except (csv.Error, zipfile.BadZipFile, IndexError) as exc:
                raise FeedUnavailable(f"unreadable cache ({type(exc).__name__})") from None
            self._index_mtime = mtime
        return self._index


def _urlhaus_url() -> str:
    if not config.urlhaus_auth_key:
        raise FeedUnavailable("URLHAUS_AUTH_KEY is not set")
    return config.urlhaus_url.format(key=config.urlhaus_auth_key)


FEEDS = [
    Feed("OpenPhish", "openphish.txt", lambda: config.openphish_url, parse_openphish),
    Feed("URLhaus", "urlhaus.csv", _urlhaus_url, parse_urlhaus),
]


def feed_names() -> List[str]:
    return [feed.name for feed in FEEDS]


def check_feeds(urls: Iterable[str]) -> FeedCheck:
    """בודק את כל הכתובות (המקור וכל הפניה) מול כל הרשימות"""
    urls = list(urls)
    result = FeedCheck()
    for feed in FEEDS:
        try:
            index = feed.index()
        except (FeedUnavailable, OSError) as exc:
            reason = exc if isinstance(exc, FeedUnavailable) else type(exc).__name__
            logger.warning("Feed %s unavailable: %s", feed.name, reason)
            result.unavailable.append(feed.name)
            continue
        if any(is_listed(url, index) for url in urls):
            result.hits.append(feed.name)
        elif any(is_similar(url, index) for url in urls):
            result.similar.append(feed.name)
    return result
