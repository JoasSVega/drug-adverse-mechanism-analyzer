"""
KEGG API Service Client.

Retrieves biological pathway information from the KEGG database.
Maps proteins to metabolic, signaling, and disease pathways.

KEGG REST API Documentation: https://www.kegg.jp/kegg/rest/keggapi.html
"""

import logging
from typing import Optional, Dict, Any, List
import re

from .base_service import BaseService

logger = logging.getLogger(__name__)


class KEGGService(BaseService):
    """
    Service client for KEGG REST API.
    
    Provides methods to:
    - Search for pathways by gene/protein
    - Retrieve pathway details
    - Map genes to pathways
    - Get pathway descriptions
    """
    
    BASE_URL = "https://rest.kegg.jp"
    
    async def get_pathways_for_gene(
        self, gene_id: str, organism: str = "hsa"
    ) -> List[Dict[str, Any]]:
        """
        Get pathways associated with a gene.
        
        Args:
            gene_id: KEGG gene ID (e.g., hsa:5743 for PTGS2)
            organism: KEGG organism code (default: hsa = Homo sapiens)
            
        Returns:
            List of pathway dictionaries
        """
        logger.info(f"Fetching KEGG pathways for gene: {gene_id}")
        
        # Normalize gene ID format
        if not gene_id.startswith(organism):
            gene_id = f"{organism}:{gene_id}"
        
        url = f"/link/pathway/{gene_id}"
        response = await self.get(url)
        
        if not response or "text" not in response:
            return []
        
        pathways = self._parse_link_response(response["text"])
        
        # Fetch details for each pathway
        pathway_details = []
        for pathway_id in pathways[:10]:  # Limit to 10 pathways
            details = await self.get_pathway_info(pathway_id)
            if details:
                pathway_details.append(details)
        
        return pathway_details
    
    async def get_pathways_by_uniprot(self, uniprot_id: str) -> List[Dict[str, Any]]:
        """
        Get pathways for a protein using UniProt ID conversion.
        
        Args:
            uniprot_id: UniProt accession ID
            
        Returns:
            List of pathway dictionaries
        """
        logger.info(f"Fetching KEGG pathways for UniProt: {uniprot_id}")
        
        # Convert UniProt ID to KEGG gene ID
        url = f"/conv/genes/uniprot:{uniprot_id}"
        response = await self.get(url)
        
        if not response or "text" not in response:
            # Try alternative search
            return await self._search_pathways_by_name(uniprot_id)
        
        # Parse the conversion response
        text = response.get("text", "")
        kegg_ids = []
        
        for line in text.strip().split("\n"):
            if line:
                parts = line.split("\t")
                if len(parts) >= 2:
                    kegg_ids.append(parts[1])
        
        # Get pathways for each KEGG gene ID
        all_pathways = []
        seen_pathway_ids = set()
        
        for kegg_id in kegg_ids[:3]:  # Limit conversions
            pathways = await self.get_pathways_for_gene(kegg_id)
            for pathway in pathways:
                if pathway["pathway_id"] not in seen_pathway_ids:
                    seen_pathway_ids.add(pathway["pathway_id"])
                    all_pathways.append(pathway)
        
        return all_pathways
    
    async def _search_pathways_by_name(
        self, query: str
    ) -> List[Dict[str, Any]]:
        """
        Search pathways by keyword.
        
        Args:
            query: Search term
            
        Returns:
            List of pathway dictionaries
        """
        url = f"/find/pathway/{query}"
        response = await self.get(url)
        
        if not response or "text" not in response:
            return []
        
        pathways = []
        text = response.get("text", "")
        
        for line in text.strip().split("\n")[:5]:  # Limit results
            if line:
                parts = line.split("\t")
                if len(parts) >= 2:
                    pathway_id = parts[0].replace("map:", "path:hsa")
                    pathway_name = parts[1]
                    pathways.append({
                        "pathway_id": pathway_id,
                        "pathway_name": pathway_name,
                        "source": "KEGG"
                    })
        
        return pathways
    
    async def get_pathway_info(self, pathway_id: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a pathway.
        
        Args:
            pathway_id: KEGG pathway ID (e.g., hsa00590)
            
        Returns:
            Dictionary with pathway details
        """
        # Normalize pathway ID
        if pathway_id.startswith("path:"):
            pathway_id = pathway_id.replace("path:", "")
        
        url = f"/get/{pathway_id}"
        response = await self.get(url)
        
        if not response or "text" not in response:
            return None
        
        return self._parse_pathway_entry(pathway_id, response["text"])
    
    def _parse_pathway_entry(
        self, pathway_id: str, text: str
    ) -> Dict[str, Any]:
        """
        Parse KEGG pathway flat file format.
        
        Args:
            pathway_id: KEGG pathway ID
            text: Raw KEGG entry text
            
        Returns:
            Parsed pathway dictionary
        """
        result = {
            "pathway_id": pathway_id,
            "pathway_name": "",
            "description": "",
            "source": "KEGG",
            "url": f"https://www.kegg.jp/pathway/{pathway_id}",
            "class": "",
            "genes": []
        }
        
        current_field = ""
        
        for line in text.split("\n"):
            if not line:
                continue
            
            # New field
            if not line.startswith(" ") and not line.startswith("\t"):
                parts = line.split(maxsplit=1)
                if parts:
                    current_field = parts[0]
                    value = parts[1] if len(parts) > 1 else ""
                    
                    if current_field == "NAME":
                        result["pathway_name"] = value.rstrip(" - Homo sapiens (human)")
                    elif current_field == "DESCRIPTION":
                        result["description"] = value
                    elif current_field == "CLASS":
                        result["class"] = value
            
            # Continuation of previous field
            elif current_field == "DESCRIPTION":
                result["description"] += " " + line.strip()
        
        return result
    
    def _parse_link_response(self, text: str) -> List[str]:
        """
        Parse KEGG link response to extract IDs.
        
        Args:
            text: Raw KEGG link response
            
        Returns:
            List of pathway IDs
        """
        pathway_ids = []
        
        for line in text.strip().split("\n"):
            if line:
                parts = line.split("\t")
                if len(parts) >= 2:
                    pathway_id = parts[1]
                    if pathway_id.startswith("path:"):
                        pathway_ids.append(pathway_id.replace("path:", ""))
        
        return pathway_ids
    
    async def get_pathways_for_proteins(
        self, uniprot_ids: List[str]
    ) -> Dict[str, Any]:
        """
        Main method to get pathway information for a list of proteins.
        
        Args:
            uniprot_ids: List of UniProt accession IDs
            
        Returns:
            Dictionary with pathway data
        """
        result = {
            "source": "KEGG",
            "pathways": [],
            "protein_pathway_map": {}
        }
        
        seen_pathway_ids = set()
        
        for uniprot_id in uniprot_ids[:10]:  # Limit to 10 proteins
            pathways = await self.get_pathways_by_uniprot(uniprot_id)
            
            protein_pathways = []
            for pathway in pathways:
                pathway_id = pathway["pathway_id"]
                protein_pathways.append(pathway_id)
                
                if pathway_id not in seen_pathway_ids:
                    seen_pathway_ids.add(pathway_id)
                    result["pathways"].append(pathway)
            
            result["protein_pathway_map"][uniprot_id] = protein_pathways
        
        logger.info(f"Found {len(result['pathways'])} unique pathways")
        
        return result
