"""
Reactome Service — Pathway Enrichment Data.

Retrieves pathway data from the Reactome database for pathway
enrichment analysis and biological context.
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class ReactomeService(BaseService):
    """
    Retrieves pathway data from the Reactome Pathway Database.
    
    Reactome provides curated, peer-reviewed pathway data
    for human biological processes.
    """
    
    BASE_URL = "https://reactome.org/ContentService"
    
    async def get_pathways_for_protein(self, uniprot_id: str) -> Dict[str, Any]:
        """
        Get Reactome pathways for a given UniProt protein.
        
        Args:
            uniprot_id: UniProt accession number
            
        Returns:
            Dictionary with pathway data
        """
        cache = get_cache()
        cached = await cache.get("reactome_protein", uniprot_id)
        if cached:
            return cached
        
        result = {"found": False, "pathways": [], "protein_id": uniprot_id}
        
        try:
            url = f"{self.BASE_URL}/data/pathways/low/entity/UniProt:{uniprot_id}"
            data = await self.get(url)
            
            if data and isinstance(data, list):
                for pathway in data[:20]:
                    pathway_info = {
                        "pathway_id": pathway.get("stId", ""),
                        "pathway_name": pathway.get("displayName", "Unknown"),
                        "source": "Reactome",
                        "species": pathway.get("speciesName", "Homo sapiens"),
                        "description": pathway.get("displayName", ""),
                        "url": f"https://reactome.org/content/detail/{pathway.get('stId', '')}"
                    }
                    result["pathways"].append(pathway_info)
                
                if result["pathways"]:
                    result["found"] = True
                    
        except Exception as e:
            logger.warning(f"Reactome pathway lookup failed for {uniprot_id}: {e}")
        
        await cache.set("reactome_protein", uniprot_id, result, ttl=7200)
        return result
    
    async def get_pathways_for_proteins(self, uniprot_ids: List[str]) -> Dict[str, Any]:
        """
        Get Reactome pathways for multiple proteins.
        
        Args:
            uniprot_ids: List of UniProt accession numbers
            
        Returns:
            Dictionary with aggregated pathway data
        """
        all_pathways = []
        seen_ids = set()
        
        for uid in uniprot_ids[:15]:
            if not uid:
                continue
            
            result = await self.get_pathways_for_protein(uid)
            if result.get("found"):
                for pathway in result["pathways"]:
                    pid = pathway.get("pathway_id")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        pathway["protein_ids"] = [uid]
                        all_pathways.append(pathway)
                    elif pid in seen_ids:
                        # Add protein to existing pathway
                        for existing in all_pathways:
                            if existing.get("pathway_id") == pid:
                                existing.setdefault("protein_ids", []).append(uid)
                                break
        
        return {
            "found": len(all_pathways) > 0,
            "pathways": all_pathways,
            "total": len(all_pathways)
        }
    
    async def get_pathway_details(self, pathway_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a specific Reactome pathway.
        
        Args:
            pathway_id: Reactome stable identifier (e.g., R-HSA-109582)
            
        Returns:
            Pathway details or None
        """
        cache = get_cache()
        cached = await cache.get("reactome_detail", pathway_id)
        if cached:
            return cached
        
        url = f"{self.BASE_URL}/data/query/{pathway_id}"
        data = await self.get(url)
        
        if not data or not isinstance(data, dict):
            return None
        
        result = {
            "pathway_id": data.get("stId", pathway_id),
            "pathway_name": data.get("displayName", "Unknown"),
            "source": "Reactome",
            "description": data.get("summation", [{}])[0].get("text", "") if data.get("summation") else "",
            "species": data.get("speciesName", "Homo sapiens"),
            "is_disease": data.get("isDisease", False),
            "url": f"https://reactome.org/content/detail/{pathway_id}",
            "has_diagram": data.get("hasDiagram", False)
        }
        
        await cache.set("reactome_detail", pathway_id, result, ttl=7200)
        return result
