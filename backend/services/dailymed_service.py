"""
DailyMed Service — FDA-approved Drug Labeling.

Retrieves drug label information from DailyMed/OpenFDA including
warnings, contraindications, and adverse reactions sections.
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class DailyMedService(BaseService):
    """
    Retrieves regulatory safety information from DailyMed/OpenFDA drug labels.
    
    FDA drug labels contain critical safety information including:
    - Boxed warnings
    - Contraindications
    - Warnings and precautions
    - Adverse reactions (from labeling)
    - Drug interactions
    """
    
    OPENFDA_BASE = "https://api.fda.gov/drug"
    
    async def get_drug_label(self, drug_name: str) -> Dict[str, Any]:
        """
        Get drug labeling information.
        
        Args:
            drug_name: Name of the drug
            
        Returns:
            Dictionary with labeling sections
        """
        cache = get_cache()
        cached = await cache.get("dailymed", drug_name)
        if cached:
            logger.info(f"DailyMed cache hit for {drug_name}")
            return cached
        
        result = {
            "found": False,
            "drug_name": drug_name,
            "boxed_warning": None,
            "contraindications": None,
            "warnings": None,
            "adverse_reactions": None,
            "drug_interactions": None,
            "indications_usage": None,
            "dosage_administration": None
        }
        
        try:
            url = f"{self.OPENFDA_BASE}/label.json"
            params = {
                "search": f'openfda.brand_name:"{drug_name}" OR openfda.generic_name:"{drug_name}"',
                "limit": 1
            }
            
            data = await self.get(url, params=params)
            
            if data and data.get("results"):
                label = data["results"][0]
                
                result["boxed_warning"] = self._clean_text(
                    label.get("boxed_warning", [None])[0] if label.get("boxed_warning") else None
                )
                result["contraindications"] = self._clean_text(
                    label.get("contraindications", [None])[0] if label.get("contraindications") else None
                )
                result["warnings"] = self._clean_text(
                    label.get("warnings_and_cautions", label.get("warnings", [None]))[0] 
                    if label.get("warnings_and_cautions") or label.get("warnings") else None
                )
                result["adverse_reactions"] = self._clean_text(
                    label.get("adverse_reactions", [None])[0] if label.get("adverse_reactions") else None
                )
                result["drug_interactions"] = self._clean_text(
                    label.get("drug_interactions", [None])[0] if label.get("drug_interactions") else None
                )
                result["indications_usage"] = self._clean_text(
                    label.get("indications_and_usage", [None])[0] if label.get("indications_and_usage") else None
                )
                
                result["found"] = True
                
        except Exception as e:
            logger.error(f"DailyMed/OpenFDA label lookup failed for {drug_name}: {e}")
        
        await cache.set("dailymed", drug_name, result, ttl=86400)  # 24h TTL for labels
        return result
    
    def _clean_text(self, text: Optional[str]) -> Optional[str]:
        """Clean and truncate label text."""
        if not text:
            return None
        # Remove excessive whitespace
        import re
        text = re.sub(r'\s+', ' ', text).strip()
        # Truncate very long sections
        if len(text) > 2000:
            text = text[:2000] + "..."
        return text
    
    async def get_adverse_reactions_from_label(self, drug_name: str) -> List[Dict[str, Any]]:
        """
        Extract structured adverse reactions from drug label.
        
        Args:
            drug_name: Drug name
            
        Returns:
            List of adverse event dictionaries
        """
        label_data = await self.get_drug_label(drug_name)
        
        if not label_data.get("found"):
            return []
        
        events = []
        ar_text = label_data.get("adverse_reactions", "")
        
        if not ar_text:
            return []
        
        # Common adverse reaction terms to look for
        common_terms = [
            "headache", "nausea", "dizziness", "fatigue", "diarrhea",
            "vomiting", "rash", "constipation", "abdominal pain",
            "insomnia", "cough", "back pain", "upper respiratory",
            "urinary tract infection", "nasopharyngitis", "arthralgia",
            "hypertension", "edema", "dyspepsia", "myalgia",
            "pruritus", "somnolence", "dry mouth", "anemia",
            "weight gain", "weight loss", "increased appetite",
            "decreased appetite", "anxiety", "depression"
        ]
        
        ar_lower = ar_text.lower()
        
        for term in common_terms:
            if term in ar_lower:
                events.append({
                    "adverse_event": term.title(),
                    "frequency": "Reported in labeling",
                    "severity": self._estimate_severity(term),
                    "data_source": "fda_label"
                })
        
        return events
    
    def _estimate_severity(self, event_name: str) -> str:
        """Estimate severity level from event name."""
        severe_terms = ["hemorrhage", "bleeding", "hepatic", "renal failure",
                       "anaphylaxis", "cardiac", "seizure", "death", "stroke"]
        moderate_terms = ["hypertension", "edema", "anemia", "infection",
                         "vomiting", "depression", "anxiety"]
        
        event_lower = event_name.lower()
        for term in severe_terms:
            if term in event_lower:
                return "Severe"
        for term in moderate_terms:
            if term in event_lower:
                return "Moderate"
        return "Mild"
