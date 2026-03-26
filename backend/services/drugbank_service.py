"""
DrugBank Service — Drug Metadata Retrieval.

Retrieves comprehensive drug metadata including description,
classification, pharmacology, and identifiers via DrugBank-like
open data through the DailyMed/OpenFDA fallback approach.
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class DrugBankService(BaseService):
    """
    Retrieves drug metadata from open sources.
    
    Uses a combination of:
    - PubChem extended properties
    - ChEMBL drug metadata
    - OpenFDA drug labeling
    to approximate DrugBank-level drug information.
    """
    
    # PubChem REST API for extended drug data
    PUBCHEM_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
    CHEMBL_BASE = "https://www.ebi.ac.uk/chembl/api/data"
    
    async def get_drug_metadata(self, drug_name: str) -> Dict[str, Any]:
        """
        Retrieve comprehensive drug metadata.
        
        Args:
            drug_name: Name of the drug
            
        Returns:
            Dictionary with drug description, classification, pharmacology
        """
        cache = get_cache()
        cached = await cache.get("drugbank", drug_name)
        if cached:
            logger.info(f"DrugBank cache hit for {drug_name}")
            return cached
        
        result = {
            "found": False,
            "drug_name": drug_name,
            "description": None,
            "pharmacology": None,
            "classification": None,
            "categories": [],
            "half_life": None,
            "indication": None,
            "mechanism_of_action": None,
            "toxicity": None,
            "interactions": []
        }
        
        # Try PubChem compound description
        try:
            pubchem_data = await self._get_pubchem_description(drug_name)
            if pubchem_data:
                result.update(pubchem_data)
                result["found"] = True
        except Exception as e:
            logger.warning(f"PubChem description lookup failed for {drug_name}: {e}")
        
        # Try ChEMBL drug data
        try:
            chembl_data = await self._get_chembl_drug_data(drug_name)
            if chembl_data:
                for key, val in chembl_data.items():
                    if val and not result.get(key):
                        result[key] = val
                result["found"] = True
        except Exception as e:
            logger.warning(f"ChEMBL drug data lookup failed for {drug_name}: {e}")
        
        await cache.set("drugbank", drug_name, result, ttl=7200)
        return result
    
    async def _get_pubchem_description(self, drug_name: str) -> Optional[Dict[str, Any]]:
        """Get drug description from PubChem."""
        # Get CID first
        url = f"{self.PUBCHEM_BASE}/compound/name/{drug_name}/description/JSON"
        data = await self.get(url)
        
        if not data:
            return None
        
        info_list = data.get("InformationList", {}).get("Information", [])
        if not info_list:
            return None
        
        result = {}
        for info in info_list:
            desc = info.get("Description")
            if desc and not result.get("description"):
                result["description"] = desc
            title = info.get("Title")
            if title and not result.get("classification"):
                result["classification"] = title
        
        return result if result else None
    
    async def _get_chembl_drug_data(self, drug_name: str) -> Optional[Dict[str, Any]]:
        """Get drug data from ChEMBL."""
        url = f"{self.CHEMBL_BASE}/molecule/search.json"
        params = {"q": drug_name, "limit": 1}
        data = await self.get(url, params=params)
        
        if not data:
            return None
        
        molecules = data.get("molecules", [])
        if not molecules:
            return None
        
        mol = molecules[0]
        mol_props = mol.get("molecule_properties") or {}
        
        result = {}
        
        # Max phase indicates clinical status
        max_phase = mol.get("max_phase")
        if max_phase:
            phases = {4: "Approved", 3: "Phase III", 2: "Phase II", 1: "Phase I", 0: "Preclinical"}
            result["classification"] = phases.get(max_phase, f"Phase {max_phase}")
        
        # Molecule type
        mol_type = mol.get("molecule_type")
        if mol_type:
            result["pharmacology"] = f"Molecule type: {mol_type}"
        
        # Therapeutic flag
        if mol.get("therapeutic_flag"):
            result["indication"] = "Therapeutic agent"
        
        # Oral/parenteral
        if mol.get("oral"):
            result["categories"] = ["Oral drug"]
        
        return result if result else None
