"""
PubChem API Service Client.

Retrieves chemical structure data including SMILES notation,
molecular formula, and molecular weight from PubChem database.

PubChem API Documentation: https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest
"""

import logging
from typing import Optional, Dict, Any

from .base_service import BaseService

logger = logging.getLogger(__name__)


class PubChemService(BaseService):
    """
    Service client for PubChem PUG REST API.
    
    Provides methods to:
    - Search compounds by name
    - Retrieve SMILES notation
    - Get molecular properties (formula, weight)
    - Fetch compound synonyms and identifiers
    """
    
    BASE_URL = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
    
    async def search_by_name(self, drug_name: str) -> Optional[Dict[str, Any]]:
        """
        Search for a compound by name and retrieve its PubChem CID.
        
        Args:
            drug_name: Name of the drug/compound to search
            
        Returns:
            Dictionary with compound data or None if not found
        """
        logger.info(f"Searching PubChem for: {drug_name}")
        
        # First, get the CID (Compound ID) by name
        url = f"/compound/name/{drug_name}/cids/JSON"
        response = await self.get(url)
        
        if not response:
            logger.warning(f"No PubChem results for: {drug_name}")
            return None
        
        try:
            cids = response.get("IdentifierList", {}).get("CID", [])
            if not cids:
                return None
            
            # Use the first (most relevant) CID
            cid = cids[0]
            logger.info(f"Found PubChem CID: {cid} for {drug_name}")
            
            # Now fetch detailed compound properties
            return await self.get_compound_properties(str(cid))
            
        except (KeyError, IndexError) as e:
            logger.error(f"Error parsing PubChem response: {e}")
            return None
    
    async def get_compound_properties(self, cid: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve compound properties by PubChem CID.
        
        Args:
            cid: PubChem Compound ID
            
        Returns:
            Dictionary with compound properties
        """
        # Request multiple properties in a single call
        properties = [
            "MolecularFormula",
            "MolecularWeight", 
            "CanonicalSMILES",
            "IsomericSMILES",
            "InChI",
            "InChIKey",
            "IUPACName",
            "XLogP",
            "TPSA",
            "HBondDonorCount",
            "HBondAcceptorCount",
            "RotatableBondCount"
        ]
        
        url = f"/compound/cid/{cid}/property/{','.join(properties)}/JSON"
        response = await self.get(url)
        
        if not response:
            return None
        
        try:
            props = response.get("PropertyTable", {}).get("Properties", [{}])[0]
            
            # PubChem returns SMILES under different field names depending on the query
            # Try multiple possible field names
            smiles = (
                props.get("CanonicalSMILES") or 
                props.get("SMILES") or 
                props.get("ConnectivitySMILES") or
                props.get("IsomericSMILES")
            )
            
            return {
                "cid": str(cid),
                "smiles": smiles,
                "isomeric_smiles": props.get("IsomericSMILES") or props.get("SMILES"),
                "molecular_formula": props.get("MolecularFormula"),
                "molecular_weight": props.get("MolecularWeight"),
                "inchi": props.get("InChI"),
                "inchi_key": props.get("InChIKey"),
                "iupac_name": props.get("IUPACName"),
                "xlogp": props.get("XLogP"),
                "tpsa": props.get("TPSA"),
                "hbond_donors": props.get("HBondDonorCount"),
                "hbond_acceptors": props.get("HBondAcceptorCount"),
                "rotatable_bonds": props.get("RotatableBondCount")
            }
            
        except (KeyError, IndexError) as e:
            logger.error(f"Error parsing compound properties: {e}")
            return None
    
    async def get_synonyms(self, cid: str) -> Optional[list]:
        """
        Get synonyms for a compound by CID.
        
        Args:
            cid: PubChem Compound ID
            
        Returns:
            List of synonym names
        """
        url = f"/compound/cid/{cid}/synonyms/JSON"
        response = await self.get(url)
        
        if not response:
            return None
        
        try:
            info_list = response.get("InformationList", {}).get("Information", [])
            if info_list:
                return info_list[0].get("Synonym", [])[:20]  # Limit to first 20
            return None
        except (KeyError, IndexError):
            return None
    
    async def get_drug_info(self, drug_name: str) -> Dict[str, Any]:
        """
        Main method to get comprehensive drug chemical information.
        
        Args:
            drug_name: Name of the drug to look up
            
        Returns:
            Dictionary with all available chemical data
        """
        result = {
            "source": "PubChem",
            "drug_name": drug_name,
            "found": False
        }
        
        compound_data = await self.search_by_name(drug_name)
        
        if compound_data:
            result.update(compound_data)
            result["found"] = True
            
            # Also get synonyms
            if compound_data.get("cid"):
                synonyms = await self.get_synonyms(compound_data["cid"])
                if synonyms:
                    result["synonyms"] = synonyms
        
        return result
