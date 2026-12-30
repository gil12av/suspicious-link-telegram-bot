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
    urlhaus_url: str  # {key} מוחלף במפתח
    urlhaus_auth_key: str

    # פרמטרי ביצועים ובטיחות
    ttl_seconds: int  # זמן חיים של קבצי feed
    feed_max_age_seconds: int  # גיל מרבי לשימוש בעותק ישן כשההורדה נכשלת
    visit_sites: bool  # האם מותר לפתוח את הקישורים שנשלחים. רק בשרת מבודד
    request_timeout: int  # timeout לבקשות HTTP

    @classmethod
    def from_env(cls) -> 'Config':
        """יצירת Config מ-environment variables עם ברירת מחדל"""
        return cls(
            bot_token=getenv("BOT_TOKEN", ""),
            feeds_dir=Path(__file__).parent.parent / "feeds",
            openphish_url="https://openphish.com/feed.txt",
            urlhaus_url="https://urlhaus-api.abuse.ch/v2/files/exports/{key}/recent.csv",
            urlhaus_auth_key=getenv("URLHAUS_AUTH_KEY", "").strip(),
            ttl_seconds=30 * 60,  # 30 minutes
            feed_max_age_seconds=24 * 60 * 60,  # 24 hours
            visit_sites=getenv("VISIT_SITES", "").strip() == "1",
            request_timeout=10,  # 10 seconds
            model_path=Path(__file__).parent.parent / "ml" / "models" / "text_clf.joblib",
            data_path=Path(__file__).parent.parent / "data" / "messages.jsonl"
        )


# Instance גלובלי של קונפיג
config = Config.from_env()
