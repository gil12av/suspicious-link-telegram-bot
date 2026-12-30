# =============================================================================
# שירות ניהול מסדי איומים
# קובץ זה מכיל פונקציות לניהול והורדת מסדי איומים:
# - הורדת והתעדכנות של OpenPhish ו-URLhaus
# - בדיקה מקומית מול מסדי איומים שהורדו
# - ניהול cache עם TTL
# =============================================================================

import os
import time
import csv
import requests

from core.config import config
from .url_utils import normalize_url


def _fresh(path: str, ttl: int) -> bool:
    """בודק אם הקובץ עדכני (לא עבר ה-TTL)"""
    return os.path.exists(path) and (time.time() - os.path.getmtime(path) < ttl)


def refresh_openphish(ttl: int = config.ttl_seconds) -> str:
    """מרענן את מסד OpenPhish אם נדרש"""
    path = config.feeds_dir / "openphish.txt"
    if not _fresh(str(path), ttl):
        r = requests.get(config.openphish_url, timeout=config.request_timeout + 5)  # +5 for larger feeds
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(r.text)
    return str(path)


def refresh_urlhaus(ttl: int = config.ttl_seconds) -> str:
    """מרענן את מסד URLhaus אם נדרש"""
    path = config.feeds_dir / "urlhaus.csv"
    if not _fresh(str(path), ttl):
        r = requests.get(config.urlhaus_url, timeout=config.request_timeout + 10)  # +10 for very large CSV
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(r.text)
    return str(path)


def check_in_openphish(url: str) -> bool:
    """בודק אם ה-URL נמצא במסד OpenPhish"""
    path = refresh_openphish()
    norm = normalize_url(url)
    # OpenPhish הוא רשימת URLים מלאים – נשווה גם על בסיס התחלה (יש לפעמים query שונים)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            u = line.strip()
            if not u:
                continue
            u_norm = normalize_url(u)
            if norm == u_norm or norm.startswith(u_norm):
                return True
    return False


def check_in_urlhaus(url: str) -> bool:
    """בודק אם ה-URL נמצא במסד URLhaus"""
    path = refresh_urlhaus()
    norm = normalize_url(url)
    # URLhaus CSV – עמודה "url" לרוב בעמודה 2/3 (הפורמט משתנה, נטפל גמיש)
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or row[0].startswith("#"):
                continue
            # נסה למצוא עמודה שנראית כמו URL
            candidates = [c for c in row if c.startswith("http://") or c.startswith("https://")]
            for c in candidates:
                if norm == normalize_url(c) or norm.startswith(normalize_url(c)):
                    return True
    return False


def check_local_feeds(url: str) -> list[str]:
    """מחזיר רשימת מקורות שבהם נמצא ה-URL (אם בכלל)"""
    hits = []
    try:
        if check_in_openphish(url):
            hits.append("OpenPhish")
    except Exception:
        pass
    try:
        if check_in_urlhaus(url):
            hits.append("URLhaus")
    except Exception:
        pass
    return hits
