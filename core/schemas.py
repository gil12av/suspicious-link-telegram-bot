# =============================================================================
# סכמות נתונים מובנות עבור מערכת בדיקת קישורים
# קובץ זה מגדיר את מבני הנתונים המרכזיים:
# - UrlResult: תוצאת ניתוח קישור יחיד
# - MlResult: תוצאת סיווג ML
# - AnalysisResult: תוצאה מלאה הכוללת ניתוח טכני ו-ML
# =============================================================================

from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from pathlib import Path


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
    recommendation: str  # המלצה טקסטואלית מבוססת כללים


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
