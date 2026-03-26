"""
ClinicalTrials.gov Service — Clinical Trial Data Retrieval.

Retrieves clinical trial information including adverse events
reported during clinical studies via the ClinicalTrials.gov API v2.
"""

import logging
from typing import Optional, Dict, Any, List
from urllib.parse import quote

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class ClinicalTrialsService(BaseService):
    """
    Retrieves clinical trial data from ClinicalTrials.gov.
    
    Provides:
    - Active/completed trials for a drug
    - Reported adverse events from trial results
    - Trial phase and status information
    """
    
    BASE_URL = "https://clinicaltrials.gov/api/v2"
    
    async def get_trials_for_drug(self, drug_name: str, max_trials: int = 20) -> Dict[str, Any]:
        """
        Get clinical trials for a drug.
        
        Args:
            drug_name: Name of the drug
            max_trials: Maximum number of trials to return
            
        Returns:
            Dictionary with trial data
        """
        cache = get_cache()
        cached = await cache.get("clinical_trials", drug_name)
        if cached:
            logger.info(f"ClinicalTrials cache hit for {drug_name}")
            return cached
        
        result = {
            "found": False,
            "drug_name": drug_name,
            "trials": [],
            "total_count": 0,
            "adverse_events": [],
            "phase_distribution": {}
        }
        
        try:
            url = f"{self.BASE_URL}/studies"
            params = {
                "query.intr": drug_name,
                "pageSize": min(max_trials, 50),
                "format": "json",
                "fields": "NCTId,BriefTitle,Phase,OverallStatus,Condition,StartDate,CompletionDate,EnrollmentCount,InterventionName"
            }
            
            data = await self.get(url, params=params)
            
            if data and data.get("studies"):
                studies = data["studies"]
                result["total_count"] = data.get("totalCount", len(studies))
                
                phase_dist = {}
                
                for study in studies:
                    protocol = study.get("protocolSection", {})
                    id_module = protocol.get("identificationModule", {})
                    status_module = protocol.get("statusModule", {})
                    design_module = protocol.get("designModule", {})
                    conditions_module = protocol.get("conditionsModule", {})
                    
                    nct_id = id_module.get("nctId", "")
                    title = id_module.get("briefTitle", "Unknown")
                    phases = design_module.get("phases", [])
                    phase = phases[0] if phases else "Not specified"
                    status = status_module.get("overallStatus", "Unknown")
                    conditions = conditions_module.get("conditions", [])
                    
                    # Count phases
                    phase_dist[phase] = phase_dist.get(phase, 0) + 1
                    
                    trial_info = {
                        "nct_id": nct_id,
                        "title": title,
                        "phase": phase,
                        "status": status,
                        "conditions": conditions[:5],
                        "url": f"https://clinicaltrials.gov/study/{nct_id}"
                    }
                    
                    # Extract enrollment
                    enrollment_info = design_module.get("enrollmentInfo", {})
                    if enrollment_info:
                        trial_info["enrollment"] = enrollment_info.get("count")
                    
                    result["trials"].append(trial_info)
                
                result["phase_distribution"] = phase_dist
                result["found"] = True
                
                # Extract adverse events from completed trials with results
                ae_list = await self._get_trial_adverse_events(drug_name)
                if ae_list:
                    result["adverse_events"] = ae_list
                
        except Exception as e:
            logger.error(f"ClinicalTrials.gov search failed for {drug_name}: {e}")
        
        await cache.set("clinical_trials", drug_name, result, ttl=3600)
        return result
    
    async def _get_trial_adverse_events(self, drug_name: str) -> List[Dict[str, Any]]:
        """Extract adverse events from trial results."""
        try:
            url = f"{self.BASE_URL}/studies"
            params = {
                "query.intr": drug_name,
                "filter.overallStatus": "COMPLETED",
                "filter.resultsReported": "true",
                "pageSize": 10,
                "format": "json",
                "fields": "NCTId,ResultsSection"
            }
            
            data = await self.get(url, params=params)
            if not data or not data.get("studies"):
                return []
            
            adverse_events = []
            seen_events = set()
            
            for study in data["studies"]:
                results = study.get("resultsSection", {})
                ae_module = results.get("adverseEventsModule", {})
                
                # Serious adverse events
                serious_events = ae_module.get("seriousEvents", [])
                for event in serious_events:
                    term = event.get("term", "").strip()
                    if term and term.lower() not in seen_events:
                        seen_events.add(term.lower())
                        adverse_events.append({
                            "adverse_event": term,
                            "severity": "Severe",
                            "frequency": "Reported in clinical trials",
                            "data_source": "clinical_trials",
                            "event_type": "serious"
                        })
                
                # Other adverse events
                other_events = ae_module.get("otherEvents", [])
                for event in other_events:
                    term = event.get("term", "").strip()
                    if term and term.lower() not in seen_events:
                        seen_events.add(term.lower())
                        adverse_events.append({
                            "adverse_event": term,
                            "severity": "Mild",
                            "frequency": "Reported in clinical trials",
                            "data_source": "clinical_trials",
                            "event_type": "other"
                        })
            
            return adverse_events[:30]
            
        except Exception as e:
            logger.warning(f"Could not extract trial AEs for {drug_name}: {e}")
            return []
