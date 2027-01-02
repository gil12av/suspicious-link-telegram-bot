# =============================================================================
# סכמות נתונים מובנות עבור מערכת בדיקת קישורים
# קובץ זה מגדיר את מבני הנתונים המרכזיים:
# - UrlResult: תוצאת ניתוח קישור יחיד
# - MlResult: תוצאת סיווג ML
# - AnalysisResult: תוצאה מלאה הכוללת ניתוח טכני ו-ML
# =============================================================================

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from services.site_identity import SiteIdentity


class Verdict(Enum):
    """התשובה למשתמש"""
    OFFICIAL = "official"
    DANGEROUS = "dangerous"
    SUSPICIOUS = "suspicious"
    NO_FINDINGS = "no_findings"
    INCOMPLETE = "incomplete"


@dataclass
class UrlResult:
    """תוצאת ניתוח טכני של קישור יחיד"""
    original_url: str
    normalized_url: str
    domain: str
    domain_age_days: Optional[int]
    ssl_valid: Optional[bool]  # True=valid, False=invalid, None=unknown
    num_redirects: Optional[int]
    feeds_hit: List[str]  # רשימת מקורות שהתאימו (OpenPhish, URLhaus)
    feeds_unavailable: List[str] = field(default_factory=list)  # רשימות שלא נבדקו
    feeds_similar: List[str] = field(default_factory=list)  # אותו דף עם פרמטרים אחרים
    identity: SiteIdentity = field(default_factory=SiteIdentity)
    verdict: Verdict = Verdict.INCOMPLETE
    reasons: List[str] = field(default_factory=list)  # הסיבות למסקנה


@dataclass
class MlResult:
    """תוצאת סיווג למידת מכונה"""
    label: str  # "phishing", "impersonation", "legit"
    confidence: Optional[float]  # רמת ביטחון (0-1)
    proba_vector: Optional[List[float]]  # וקטור הסתברויות מלא
    reasons: List[str]  # סיבות לסיווג (עתידי)


@dataclass
class AnalysisResult:
    """תוצאה מלאה של ניתוח קישור כולל ML"""
    url_result: UrlResult
    ml_result: MlResult


@dataclass
class MessageAnalysis:
    """ניתוח מלא של הודעה כולל כל הקישורים"""
    original_text: str
    extracted_urls: List[str]
    results: List[AnalysisResult]
