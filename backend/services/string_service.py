"""
STRING Database Service — Protein-Protein Interaction Data.

Retrieves protein-protein interaction (PPI) data from the STRING
database for network expansion and systems biology analysis.
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class STRINGService(BaseService):
    """
    Retrieves protein-protein interaction data from STRING database.
    
    STRING provides known and predicted protein-protein interactions
    with confidence scores based on:
    - Experimental evidence
    - Curated databases
    - Text mining
    - Co-expression
    - Gene neighborhood
    """
    
    BASE_URL = "https://string-db.org/api"
    SPECIES_HUMAN = 9606
    
    async def get_interactions(self, protein_ids: List[str], 
                                required_score: int = 400) -> Dict[str, Any]:
        """
        Get protein-protein interactions for given proteins.
        
        Args:
            protein_ids: List of protein identifiers (UniProt or gene names)
            required_score: Minimum combined score (0-1000, default 400=medium)
            
        Returns:
            Dictionary with interaction data
        """
        cache = get_cache()
        cache_key = "|".join(sorted(protein_ids[:10]))
        cached = await cache.get("string_interactions", cache_key)
        if cached:
            logger.info("STRING cache hit for interaction query")
            return cached
        
        result = {
            "found": False,
            "interactions": [],
            "proteins": [],
            "total_interactions": 0
        }
        
        if not protein_ids:
            return result
        
        try:
            # Get interactions via STRING API
            url = f"{self.BASE_URL}/json/network"
            params = {
                "identifiers": "%0d".join(protein_ids[:10]),  # STRING limit
                "species": self.SPECIES_HUMAN,
                "required_score": required_score,
                "caller_identity": "DrugAdverseAnalyzer"
            }
            
            data = await self.get(url, params=params)
            
            if data and isinstance(data, list):
                seen_pairs = set()
                
                for interaction in data:
                    prot_a = interaction.get("preferredName_A", interaction.get("stringId_A", ""))
                    prot_b = interaction.get("preferredName_B", interaction.get("stringId_B", ""))
                    score = interaction.get("score", 0)
                    
                    pair_key = tuple(sorted([prot_a, prot_b]))
                    if pair_key in seen_pairs:
                        continue
                    seen_pairs.add(pair_key)
                    
                    result["interactions"].append({
                        "protein_a": prot_a,
                        "protein_b": prot_b,
                        "combined_score": score,
                        "nscore": interaction.get("nscore", 0),          # Neighborhood
                        "fscore": interaction.get("fscore", 0),          # Fusion
                        "pscore": interaction.get("pscore", 0),          # Phylogenetic
                        "ascore": interaction.get("ascore", 0),          # Coexpression
                        "escore": interaction.get("escore", 0),          # Experimental
                        "dscore": interaction.get("dscore", 0),          # Database
                        "tscore": interaction.get("tscore", 0),          # Text mining
                        "source": "STRING"
                    })
                
                result["total_interactions"] = len(result["interactions"])
                result["found"] = len(result["interactions"]) > 0
                
        except Exception as e:
            logger.error(f"STRING interaction query failed: {e}")
        
        await cache.set("string_interactions", cache_key, result, ttl=7200)
        return result
    
    async def get_interaction_partners(self, protein_id: str, 
                                         limit: int = 10,
                                         required_score: int = 700) -> Dict[str, Any]:
        """
        Get interaction partners for a single protein.
        
        Args:
            protein_id: Protein identifier (gene name or UniProt ID)
            limit: Maximum number of partners
            required_score: Minimum confidence score
            
        Returns:
            Dictionary with interaction partners
        """
        cache = get_cache()
        cached = await cache.get("string_partners", protein_id)
        if cached:
            return cached
        
        result = {"found": False, "partners": [], "query_protein": protein_id}
        
        try:
            url = f"{self.BASE_URL}/json/interaction_partners"
            params = {
                "identifiers": protein_id,
                "species": self.SPECIES_HUMAN,
                "required_score": required_score,
                "limit": limit,
                "caller_identity": "DrugAdverseAnalyzer"
            }
            
            data = await self.get(url, params=params)
            
            if data and isinstance(data, list):
                for interaction in data:
                    partner_name = interaction.get("preferredName_B", "")
                    if partner_name == protein_id:
                        partner_name = interaction.get("preferredName_A", "")
                    
                    result["partners"].append({
                        "protein_name": partner_name,
                        "string_id": interaction.get("stringId_B", ""),
                        "combined_score": interaction.get("score", 0),
                        "experimental_score": interaction.get("escore", 0)
                    })
                
                result["found"] = len(result["partners"]) > 0
                
        except Exception as e:
            logger.warning(f"STRING partner query failed for {protein_id}: {e}")
        
        await cache.set("string_partners", protein_id, result, ttl=7200)
        return result
    
    async def get_enrichment(self, protein_ids: List[str]) -> Dict[str, Any]:
        """
        Get functional enrichment for a set of proteins.
        
        Args:
            protein_ids: List of protein identifiers
            
        Returns:
            Dictionary with enrichment results
        """
        if not protein_ids:
            return {"found": False, "enrichment": []}
        
        try:
            url = f"{self.BASE_URL}/json/enrichment"
            params = {
                "identifiers": "%0d".join(protein_ids[:20]),
                "species": self.SPECIES_HUMAN,
                "caller_identity": "DrugAdverseAnalyzer"
            }
            
            data = await self.get(url, params=params)
            
            if data and isinstance(data, list):
                enrichment = []
                for entry in data[:20]:
                    enrichment.append({
                        "category": entry.get("category", ""),
                        "term": entry.get("term", ""),
                        "description": entry.get("description", ""),
                        "p_value": entry.get("p_value", 1.0),
                        "fdr": entry.get("fdr", 1.0),
                        "number_of_genes": entry.get("number_of_genes", 0)
                    })
                
                return {"found": True, "enrichment": enrichment}
                
        except Exception as e:
            logger.warning(f"STRING enrichment query failed: {e}")
        
        return {"found": False, "enrichment": []}
