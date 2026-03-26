"""
BindingDB Service — Binding Affinity Data Retrieval.

Retrieves binding affinity data (Ki, Kd, IC50, EC50) for drug-target
interactions from the BindingDB database.
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class BindingDBService(BaseService):
    """
    Retrieves binding affinity data from BindingDB.
    
    BindingDB contains measured binding affinities for
    drug-like molecules and their protein targets.
    """
    
    BASE_URL = "https://bindingdb.org/axis2/services/BDBService"
    
    # Affinity classification thresholds (in nM)
    AFFINITY_THRESHOLDS = {
        "very_high": 10,       # < 10 nM
        "high": 100,           # 10-100 nM
        "moderate": 1000,      # 100-1000 nM (1 µM)
        "low": 10000,          # 1-10 µM
        "very_low": 100000     # > 10 µM
    }
    
    async def get_binding_affinities(self, smiles: str, drug_name: str = "") -> Dict[str, Any]:
        """
        Get binding affinity data for a compound.
        
        Args:
            smiles: SMILES notation of the compound
            drug_name: Drug name for caching and logging
            
        Returns:
            Dictionary with binding affinity data
        """
        cache = get_cache()
        cache_key = drug_name or smiles[:50]
        cached = await cache.get("bindingdb", cache_key)
        if cached:
            logger.info(f"BindingDB cache hit for {cache_key}")
            return cached
        
        result = {
            "found": False,
            "drug_name": drug_name,
            "affinities": [],
            "total_measurements": 0
        }
        
        try:
            # Try BindingDB SMILES search
            affinities = await self._search_by_smiles(smiles)
            if affinities:
                result["found"] = True
                result["affinities"] = affinities
                result["total_measurements"] = len(affinities)
        except Exception as e:
            logger.warning(f"BindingDB search failed for {drug_name}: {e}")
        
        # Fallback: use ChEMBL bioactivity data for affinity
        if not result["found"]:
            try:
                chembl_affinities = await self._get_chembl_affinities(drug_name)
                if chembl_affinities:
                    result["found"] = True
                    result["affinities"] = chembl_affinities
                    result["total_measurements"] = len(chembl_affinities)
                    result["source"] = "chembl_bioactivity"
            except Exception as e:
                logger.warning(f"ChEMBL bioactivity fallback failed for {drug_name}: {e}")
        
        await cache.set("bindingdb", cache_key, result, ttl=7200)
        return result
    
    async def _search_by_smiles(self, smiles: str) -> List[Dict[str, Any]]:
        """Search BindingDB by SMILES with similarity."""
        # BindingDB REST-like endpoint
        url = f"{self.BASE_URL}/getLigandsBySmiles"
        params = {
            "smiles": smiles,
            "cutoff": "0.8",
            "response": "json"
        }
        
        data = await self.get(url, params=params)
        if not data or isinstance(data, dict) and data.get("text"):
            return []
        
        affinities = []
        entries = data if isinstance(data, list) else data.get("affinities", [])
        
        for entry in entries[:50]:
            affinity = self._parse_affinity_entry(entry)
            if affinity:
                affinities.append(affinity)
        
        return affinities
    
    async def _get_chembl_affinities(self, drug_name: str) -> List[Dict[str, Any]]:
        """Fallback: Get binding affinities from ChEMBL bioactivity data."""
        # First get ChEMBL molecule ID
        search_url = "https://www.ebi.ac.uk/chembl/api/data/molecule/search.json"
        data = await self.get(search_url, params={"q": drug_name, "limit": 1})
        
        if not data or not data.get("molecules"):
            return []
        
        chembl_id = data["molecules"][0].get("molecule_chembl_id")
        if not chembl_id:
            return []
        
        # Get bioactivity data
        activity_url = "https://www.ebi.ac.uk/chembl/api/data/activity.json"
        params = {
            "molecule_chembl_id": chembl_id,
            "limit": 50,
            "standard_type__in": "Ki,Kd,IC50,EC50"
        }
        
        act_data = await self.get(activity_url, params=params)
        if not act_data or not act_data.get("activities"):
            return []
        
        affinities = []
        for act in act_data["activities"]:
            std_value = act.get("standard_value")
            std_type = act.get("standard_type")
            std_units = act.get("standard_units")
            target_name = act.get("target_pref_name")
            target_chembl = act.get("target_chembl_id")
            
            if std_value and std_type:
                try:
                    value_nm = float(std_value)
                    if std_units == "uM":
                        value_nm *= 1000
                    
                    classification = self._classify_affinity(value_nm)
                    
                    affinities.append({
                        "target_name": target_name,
                        "target_id": target_chembl,
                        "affinity_type": std_type,
                        "affinity_value": value_nm,
                        "affinity_units": "nM",
                        "classification": classification,
                        "source": "ChEMBL"
                    })
                except (ValueError, TypeError):
                    continue
        
        return affinities
    
    def _parse_affinity_entry(self, entry: Dict) -> Optional[Dict[str, Any]]:
        """Parse a single BindingDB affinity entry."""
        try:
            target_name = entry.get("target_name") or entry.get("target")
            
            # Try different affinity fields
            affinity_value = None
            affinity_type = None
            
            for atype in ["Ki", "Kd", "IC50", "EC50"]:
                val = entry.get(atype.lower()) or entry.get(atype)
                if val:
                    try:
                        affinity_value = float(str(val).replace(">", "").replace("<", "").replace("=", "").strip())
                        affinity_type = atype
                        break
                    except ValueError:
                        continue
            
            if not affinity_value or not target_name:
                return None
            
            return {
                "target_name": target_name,
                "target_id": entry.get("uniprot_id") or entry.get("target_id"),
                "affinity_type": affinity_type,
                "affinity_value": affinity_value,
                "affinity_units": "nM",
                "classification": self._classify_affinity(affinity_value),
                "source": "BindingDB"
            }
        except Exception:
            return None
    
    def _classify_affinity(self, value_nm: float) -> str:
        """Classify binding affinity strength."""
        if value_nm < self.AFFINITY_THRESHOLDS["very_high"]:
            return "very_high"
        elif value_nm < self.AFFINITY_THRESHOLDS["high"]:
            return "high"
        elif value_nm < self.AFFINITY_THRESHOLDS["moderate"]:
            return "moderate"
        elif value_nm < self.AFFINITY_THRESHOLDS["low"]:
            return "low"
        else:
            return "very_low"
    
    def get_affinity_for_target(self, affinities: List[Dict], target_name: str) -> Optional[Dict]:
        """Find the best affinity measurement for a specific target."""
        matching = []
        target_lower = target_name.lower()
        
        for aff in affinities:
            aff_target = (aff.get("target_name") or "").lower()
            if target_lower in aff_target or aff_target in target_lower:
                matching.append(aff)
        
        if not matching:
            return None
        
        # Return the strongest (lowest value) affinity
        return min(matching, key=lambda x: x.get("affinity_value", float("inf")))
