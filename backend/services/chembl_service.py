"""
ChEMBL API Service Client.

Retrieves drug-target relationships, mechanisms of action,
and bioactivity data from the ChEMBL database.

ChEMBL API Documentation: https://www.ebi.ac.uk/chembl/api/data/docs
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService

logger = logging.getLogger(__name__)


class ChEMBLService(BaseService):
    """
    Service client for ChEMBL REST API.
    
    Provides methods to:
    - Search molecules by name or structure
    - Retrieve drug-target interactions
    - Get mechanism of action data
    - Fetch bioactivity measurements
    """
    
    BASE_URL = "https://www.ebi.ac.uk/chembl/api/data"
    
    async def search_molecule(self, drug_name: str) -> Optional[Dict[str, Any]]:
        """
        Search for a molecule by name in ChEMBL.
        
        Args:
            drug_name: Name of the drug to search
            
        Returns:
            Dictionary with molecule data or None if not found
        """
        logger.info(f"Searching ChEMBL for molecule: {drug_name}")
        
        # Search by preferred name (pref_name)
        url = "/molecule/search.json"
        params = {
            "q": drug_name,
            "limit": 5
        }
        
        response = await self.get(url, params=params)
        
        if not response or "molecules" not in response:
            # Try alternative search
            return await self._search_by_synonym(drug_name)
        
        molecules = response.get("molecules", [])
        if not molecules:
            return await self._search_by_synonym(drug_name)
        
        # Find best match
        for mol in molecules:
            pref_name = mol.get("pref_name", "")
            if pref_name and pref_name.lower() == drug_name.lower():
                return self._parse_molecule(mol)
        
        # Return first result if no exact match
        return self._parse_molecule(molecules[0])
    
    async def _search_by_synonym(self, drug_name: str) -> Optional[Dict[str, Any]]:
        """Search by molecule synonyms."""
        url = "/molecule.json"
        params = {
            "molecule_synonyms__molecule_synonym__iexact": drug_name,
            "limit": 1
        }
        
        response = await self.get(url, params=params)
        
        if response and response.get("molecules"):
            return self._parse_molecule(response["molecules"][0])
        
        return None
    
    def _parse_molecule(self, mol: Dict) -> Dict[str, Any]:
        """Parse molecule data from ChEMBL response."""
        props = mol.get("molecule_properties", {}) or {}
        structures = mol.get("molecule_structures", {}) or {}
        
        return {
            "chembl_id": mol.get("molecule_chembl_id"),
            "pref_name": mol.get("pref_name"),
            "molecule_type": mol.get("molecule_type"),
            "max_phase": mol.get("max_phase"),  # 4 = approved drug
            "therapeutic_flag": mol.get("therapeutic_flag"),
            "natural_product": mol.get("natural_product"),
            "smiles": structures.get("canonical_smiles"),
            "molecular_weight": props.get("full_mwt"),
            "alogp": props.get("alogp"),
            "psa": props.get("psa"),
            "hba": props.get("hba"),
            "hbd": props.get("hbd"),
            "num_ro5_violations": props.get("num_ro5_violations")
        }
    
    async def get_targets(self, chembl_id: str) -> List[Dict[str, Any]]:
        """
        Get drug targets for a molecule from ChEMBL.
        
        Args:
            chembl_id: ChEMBL molecule ID
            
        Returns:
            List of target dictionaries
        """
        logger.info(f"Fetching targets for ChEMBL ID: {chembl_id}")
        
        # Use mechanism of action endpoint first (higher quality data)
        mechanisms = await self.get_mechanisms(chembl_id)
        
        if mechanisms:
            targets = []
            for mech in mechanisms:
                # Defensive null-safe extraction
                target_id = mech.get("target_chembl_id")
                target_name = mech.get("target_pref_name")
                
                # Skip entries with no usable identifier
                if not target_id and not target_name:
                    logger.warning(f"Skipping mechanism with no target identifier: {mech}")
                    continue
                
                target = {
                    "target_id": target_id or "Unknown",
                    "target_name": target_name or target_id or "Unknown",
                    "target_type": mech.get("target_type") or "Unknown",
                    "action_type": mech.get("action_type"),
                    "mechanism_of_action": mech.get("mechanism_of_action"),
                    "organism": mech.get("target_organism") or "Homo sapiens",
                    "source": "ChEMBL_mechanism"
                }
                targets.append(target)
            
            # Enrich with UniProt IDs
            for target in targets:
                if target.get("target_id") and target["target_id"] != "Unknown":
                    try:
                        uniprot_ids = await self._get_target_components(target["target_id"])
                        target["uniprot_ids"] = uniprot_ids if uniprot_ids else []
                    except Exception as e:
                        logger.warning(f"Failed to get UniProt IDs for {target['target_id']}: {e}")
                        target["uniprot_ids"] = []
                else:
                    target["uniprot_ids"] = []
            
            return targets
        
        # Fall back to bioactivity-based targets
        return await self._get_activity_targets(chembl_id)
    
    async def get_mechanisms(self, chembl_id: str) -> List[Dict[str, Any]]:
        """
        Get mechanism of action data for a drug.
        
        Args:
            chembl_id: ChEMBL molecule ID
            
        Returns:
            List of mechanism dictionaries
        """
        url = "/mechanism.json"
        params = {
            "molecule_chembl_id": chembl_id,
            "limit": 50
        }
        
        response = await self.get(url, params=params)
        
        if not response:
            return []
        
        return response.get("mechanisms", [])
    
    async def _get_activity_targets(
        self, chembl_id: str, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get targets based on bioactivity data.
        
        Args:
            chembl_id: ChEMBL molecule ID
            limit: Maximum number of targets to return
            
        Returns:
            List of target dictionaries
        """
        url = "/activity.json"
        params = {
            "molecule_chembl_id": chembl_id,
            "assay_type": "B",  # Binding assays
            "limit": 100,
            "pchembl_value__gte": 6  # Active compounds (pIC50 >= 6)
        }
        
        response = await self.get(url, params=params)
        
        if not response:
            return []
        
        activities = response.get("activities", [])
        
        # Deduplicate and organize by target
        seen_targets = {}
        for act in activities:
            target_id = act.get("target_chembl_id")
            target_name = act.get("target_pref_name")
            
            # Skip entries with no usable identifier
            if not target_id and not target_name:
                continue
                
            if target_id and target_id not in seen_targets:
                seen_targets[target_id] = {
                    "target_id": target_id or "Unknown",
                    "target_name": target_name or target_id or "Unknown",
                    "target_type": act.get("target_type") or "Unknown",
                    "organism": act.get("target_organism") or "Homo sapiens",
                    "pchembl_value": act.get("pchembl_value"),
                    "activity_type": act.get("standard_type"),
                    "source": "ChEMBL_activity",
                    "uniprot_ids": []
                }
        
        return list(seen_targets.values())[:limit]
    
    async def _get_target_components(self, target_id: str) -> List[str]:
        """
        Get UniProt accessions for a target.
        
        Args:
            target_id: ChEMBL target ID
            
        Returns:
            List of UniProt accession IDs
        """
        url = f"/target/{target_id}.json"
        response = await self.get(url)
        
        if not response:
            return []
        
        uniprot_ids = []
        components = response.get("target_components", [])
        
        for comp in components:
            xrefs = comp.get("target_component_xrefs", [])
            for xref in xrefs:
                if xref.get("xref_src_db") == "UniProt":
                    uniprot_ids.append(xref.get("xref_id"))
        
        return uniprot_ids
    
    async def get_drug_targets(self, drug_name: str) -> Dict[str, Any]:
        """
        Main method to get drug target information.
        
        Args:
            drug_name: Name of the drug to look up
            
        Returns:
            Dictionary with molecule and target data
        """
        result = {
            "source": "ChEMBL",
            "drug_name": drug_name,
            "found": False,
            "molecule": None,
            "targets": []
        }
        
        # First find the molecule
        molecule = await self.search_molecule(drug_name)
        
        if not molecule or not molecule.get("chembl_id"):
            logger.warning(f"No ChEMBL molecule found for: {drug_name}")
            return result
        
        result["found"] = True
        result["molecule"] = molecule
        
        # Get targets
        chembl_id = molecule["chembl_id"]
        targets = await self.get_targets(chembl_id)
        result["targets"] = targets
        
        logger.info(f"Found {len(targets)} targets for {drug_name}")
        
        return result
