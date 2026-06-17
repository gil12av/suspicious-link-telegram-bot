# =============================================================================
# ניהול הגדרות מערכת
# קובץ זה מכיל את כל ההגדרות והקונפיגורציה:
# - משתני סביבה (BOT_TOKEN)
# - נתיבי קבצים וספריות
# - timeouts ופרמטרי בטיחות
# - כתובות URL של מקורות איומים
# =============================================================================

from dataclasses import dataclass
from pathlib import Path
from os import getenv


@dataclass
class Config:
    """הגדרות מערכת מרכזיות"""
    # Telegram
    bot_token: str

    # נתיבים
    feeds_dir: Path
    model_path: Path
    data_path: Path

    # מקורות איומים
    openphish_url: str
    urlhaus_url: str

    # פרמטרי ביצועים ובטיחות
    ttl_seconds: int  # זמן חיים של קבצי feed
    request_timeout: int  # timeout לבקשות HTTP

    @classmethod
    def from_env(cls) -> 'Config':
        """יצירת Config מ-environment variables עם ברירת מחדל"""
        return cls(
            bot_token=getenv("BOT_TOKEN", ""),
            feeds_dir=Path(__file__).parent.parent / "feeds",
            openphish_url="https://openphish.com/feed.txt",
            urlhaus_url="https://urlhaus.abuse.ch/downloads/csv/",
            ttl_seconds=30 * 60,  # 30 minutes
            request_timeout=10,  # 10 seconds
            model_path=Path(__file__).parent.parent / "ml" / "models" / "text_clf.joblib",
            data_path=Path(__file__).parent.parent / "data" / "messages.jsonl"
        )


# Instance גלובלי של קונפיג
config = Config.from_env()
