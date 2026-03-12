"""
SIDER Database Service Client.

Retrieves adverse drug reaction (ADR) information from SIDER.
SIDER (Side Effect Resource) contains information about marketed medicines
and their recorded adverse drug reactions.

Note: SIDER data is typically accessed via downloadable files.
This service provides a fallback using OpenFDA for adverse event data.

SIDER: http://sideeffects.embl.de/
OpenFDA: https://open.fda.gov/apis/drug/event/
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService

logger = logging.getLogger(__name__)


class SIDERService(BaseService):
    """
    Service client for adverse drug reaction data.
    
    Primary data source: OpenFDA Drug Adverse Events API
    This provides similar data to SIDER with better API access.
    
    Provides methods to:
    - Search adverse events by drug name
    - Get frequency information
    - Retrieve serious adverse events
    """
    
    BASE_URL = "https://api.fda.gov/drug"
    
    async def get_adverse_events(
        self, 
        drug_name: str, 
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get adverse events reported for a drug.
        
        Args:
            drug_name: Name of the drug
            limit: Maximum number of adverse event types to return
            
        Returns:
            List of adverse event dictionaries
        """
        logger.info(f"Fetching adverse events for: {drug_name}")
        
        # Query OpenFDA for adverse event reports
        url = "/event.json"
        params = {
            "search": f'patient.drug.medicinalproduct:"{drug_name}"',
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": limit
        }
        
        response = await self.get(url, params=params)
        
        if not response or "results" not in response:
            # Try alternative search with generic name
            return await self._search_by_generic_name(drug_name, limit)
        
        return self._parse_adverse_events(response["results"])
    
    async def _search_by_generic_name(
        self, drug_name: str, limit: int
    ) -> List[Dict[str, Any]]:
        """
        Search adverse events by generic drug name.
        
        Args:
            drug_name: Generic drug name
            limit: Maximum results
            
        Returns:
            List of adverse event dictionaries
        """
        url = "/event.json"
        params = {
            "search": f'patient.drug.openfda.generic_name:"{drug_name}"',
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": limit
        }
        
        response = await self.get(url, params=params)
        
        if not response or "results" not in response:
            return []
        
        return self._parse_adverse_events(response["results"])
    
    def _parse_adverse_events(
        self, results: List[Dict]
    ) -> List[Dict[str, Any]]:
        """
        Parse OpenFDA adverse event results.
        
        Args:
            results: Raw OpenFDA results
            
        Returns:
            List of parsed adverse event dictionaries
        """
        adverse_events = []
        
        for item in results:
            event_name = item.get("term", "")
            count = item.get("count", 0)
            
            # Categorize frequency based on report count
            if count >= 1000:
                frequency = "Very Common"
            elif count >= 500:
                frequency = "Common"
            elif count >= 100:
                frequency = "Uncommon"
            elif count >= 10:
                frequency = "Rare"
            else:
                frequency = "Very Rare"
            
            adverse_events.append({
                "adverse_event": event_name,
                "report_count": count,
                "frequency": frequency,
                "severity": self._estimate_severity(event_name),
                "meddra_concept_type": "Preferred Term",
                "source": "OpenFDA/FAERS"
            })
        
        return adverse_events
    
    def _estimate_severity(self, event_name: str) -> str:
        """
        Estimate severity based on event name keywords.
        
        Args:
            event_name: Name of the adverse event
            
        Returns:
            Estimated severity level
        """
        event_lower = event_name.lower()
        
        # High severity keywords
        severe_keywords = [
            "death", "fatal", "haemorrhage", "hemorrhage", "infarction",
            "stroke", "arrest", "failure", "anaphylactic", "sepsis",
            "shock", "coma", "respiratory", "cardiac", "hepatic",
            "renal failure", "thrombosis", "embolism", "perforation"
        ]
        
        # Moderate severity keywords
        moderate_keywords = [
            "pain", "inflammation", "infection", "bleeding", "ulcer",
            "dysfunction", "disorder", "impairment", "toxicity",
            "hypertension", "hypotension", "arrhythmia"
        ]
        
        for keyword in severe_keywords:
            if keyword in event_lower:
                return "Severe"
        
        for keyword in moderate_keywords:
            if keyword in event_lower:
                return "Moderate"
        
        return "Mild"
    
    async def get_serious_events(
        self, drug_name: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Get serious adverse events specifically.
        
        Args:
            drug_name: Name of the drug
            limit: Maximum results
            
        Returns:
            List of serious adverse event dictionaries
        """
        url = "/event.json"
        params = {
            "search": (
                f'patient.drug.medicinalproduct:"{drug_name}" '
                'AND serious:1'
            ),
            "count": "patient.reaction.reactionmeddrapt.exact",
            "limit": limit
        }
        
        response = await self.get(url, params=params)
        
        if not response or "results" not in response:
            return []
        
        events = self._parse_adverse_events(response["results"])
        
        # Mark all as serious
        for event in events:
            event["is_serious"] = True
        
        return events
    
    async def get_drug_adverse_events(self, drug_name: str) -> Dict[str, Any]:
        """
        Main method to get comprehensive adverse event data.
        
        Args:
            drug_name: Name of the drug to look up
            
        Returns:
            Dictionary with adverse event data
        """
        result = {
            "source": "OpenFDA/FAERS",
            "drug_name": drug_name,
            "found": False,
            "all_events": [],
            "serious_events": [],
            "total_reports": 0,
            "event_categories": {}
        }
        
        # Get all adverse events
        all_events = await self.get_adverse_events(drug_name)
        
        if all_events:
            result["found"] = True
            result["all_events"] = all_events
            result["total_reports"] = sum(e.get("report_count", 0) for e in all_events)
            
            # Categorize events by severity
            for event in all_events:
                severity = event.get("severity", "Unknown")
                if severity not in result["event_categories"]:
                    result["event_categories"][severity] = []
                result["event_categories"][severity].append(event)
        
        # Get serious events specifically
        serious_events = await self.get_serious_events(drug_name)
        result["serious_events"] = serious_events
        
        logger.info(
            f"Found {len(all_events)} adverse events for {drug_name}, "
            f"{len(serious_events)} serious"
        )
        
        return result
