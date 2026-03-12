"""
UniProt API Service Client.

Retrieves protein functional information including:
- Protein names and descriptions
- Gene information
- Biological functions
- Subcellular localization
- Disease associations
- Pathway involvement

UniProt API Documentation: https://www.uniprot.org/help/api
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService

logger = logging.getLogger(__name__)


class UniProtService(BaseService):
    """
    Service client for UniProt REST API.
    
    Provides methods to:
    - Retrieve protein data by accession ID
    - Get functional annotations
    - Fetch GO term associations
    - Get pathway cross-references
    """
    
    BASE_URL = "https://rest.uniprot.org/uniprotkb"
    
    async def get_protein(self, uniprot_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve protein information by UniProt accession.
        
        Args:
            uniprot_id: UniProt accession ID (e.g., P35354)
            
        Returns:
            Dictionary with protein data or None if not found
        """
        logger.info(f"Fetching UniProt data for: {uniprot_id}")
        
        url = f"/{uniprot_id}.json"
        response = await self.get(url)
        
        if not response:
            logger.warning(f"No UniProt entry found for: {uniprot_id}")
            return None
        
        return self._parse_protein_entry(response)
    
    def _parse_protein_entry(self, entry: Dict) -> Dict[str, Any]:
        """
        Parse UniProt JSON entry into structured data.
        
        Args:
            entry: Raw UniProt JSON response
            
        Returns:
            Parsed protein information dictionary
        """
        # Extract protein names
        protein_desc = entry.get("proteinDescription", {})
        rec_name = protein_desc.get("recommendedName", {})
        full_name = rec_name.get("fullName", {}).get("value", "")
        short_names = [n.get("value") for n in rec_name.get("shortNames", [])]
        
        # Extract gene names
        genes = entry.get("genes", [])
        gene_name = ""
        gene_synonyms = []
        if genes:
            primary_gene = genes[0]
            gene_name = primary_gene.get("geneName", {}).get("value", "")
            gene_synonyms = [
                syn.get("value") for syn in primary_gene.get("synonyms", [])
            ]
        
        # Extract function from comments
        function = ""
        subcellular_location = ""
        tissue_specificity = ""
        involvement_in_disease = ""
        
        comments = entry.get("comments", [])
        for comment in comments:
            comment_type = comment.get("commentType", "")
            
            if comment_type == "FUNCTION":
                texts = comment.get("texts", [])
                if texts:
                    function = texts[0].get("value", "")
            
            elif comment_type == "SUBCELLULAR LOCATION":
                locations = comment.get("subcellularLocations", [])
                loc_names = []
                for loc in locations:
                    loc_val = loc.get("location", {}).get("value")
                    if loc_val:
                        loc_names.append(loc_val)
                subcellular_location = "; ".join(loc_names)
            
            elif comment_type == "TISSUE SPECIFICITY":
                texts = comment.get("texts", [])
                if texts:
                    tissue_specificity = texts[0].get("value", "")
            
            elif comment_type == "DISEASE":
                disease_info = comment.get("disease", {})
                disease_name = disease_info.get("diseaseId", "")
                if disease_name and disease_name not in involvement_in_disease:
                    if involvement_in_disease:
                        involvement_in_disease += f"; {disease_name}"
                    else:
                        involvement_in_disease = disease_name
        
        # Extract organism
        organism = entry.get("organism", {})
        organism_name = organism.get("scientificName", "")
        
        # Extract cross-references for pathways
        xrefs = entry.get("uniProtKBCrossReferences", [])
        kegg_ids = []
        reactome_ids = []
        pdb_ids = []
        go_terms = []
        
        for xref in xrefs:
            db = xref.get("database", "")
            ref_id = xref.get("id", "")
            
            if db == "KEGG":
                kegg_ids.append(ref_id)
            elif db == "Reactome":
                reactome_ids.append(ref_id)
            elif db == "PDB":
                pdb_ids.append(ref_id)
            elif db == "GO":
                properties = xref.get("properties", [])
                go_term = {"id": ref_id}
                for prop in properties:
                    if prop.get("key") == "GoTerm":
                        go_term["term"] = prop.get("value", "")
                    elif prop.get("key") == "GoEvidenceType":
                        go_term["evidence"] = prop.get("value", "")
                go_terms.append(go_term)
        
        # Build result
        return {
            "uniprot_id": entry.get("primaryAccession", ""),
            "entry_name": entry.get("uniProtkbId", ""),
            "protein_name": full_name,
            "short_names": short_names,
            "gene_name": gene_name,
            "gene_synonyms": gene_synonyms,
            "organism": organism_name,
            "function": function,
            "subcellular_location": subcellular_location,
            "tissue_specificity": tissue_specificity,
            "involvement_in_disease": involvement_in_disease,
            "sequence_length": entry.get("sequence", {}).get("length"),
            "kegg_ids": kegg_ids,
            "reactome_ids": reactome_ids,
            "pdb_ids": pdb_ids,
            "go_terms": go_terms
        }
    
    async def get_proteins_batch(
        self, uniprot_ids: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """
        Retrieve multiple proteins by their UniProt accessions.
        
        Args:
            uniprot_ids: List of UniProt accession IDs
            
        Returns:
            Dictionary mapping accession IDs to protein data
        """
        results = {}
        
        # Process in batches to avoid overwhelming the API
        for uniprot_id in uniprot_ids[:20]:  # Limit to 20 proteins
            protein_data = await self.get_protein(uniprot_id)
            if protein_data:
                results[uniprot_id] = protein_data
        
        return results
    
    async def search_protein_by_gene(
        self, 
        gene_name: str, 
        organism: str = "Homo sapiens"
    ) -> Optional[Dict[str, Any]]:
        """
        Search for a protein by gene name.
        
        Args:
            gene_name: Gene symbol to search
            organism: Organism name (default: human)
            
        Returns:
            First matching protein or None
        """
        url = "/search"
        params = {
            "query": f"(gene:{gene_name}) AND (organism_name:{organism})",
            "format": "json",
            "size": 1
        }
        
        response = await self.get(url, params=params)
        
        if not response or "results" not in response:
            return None
        
        results = response.get("results", [])
        if results:
            return self._parse_protein_entry(results[0])
        
        return None
    
    async def get_protein_info(self, uniprot_ids: List[str]) -> Dict[str, Any]:
        """
        Main method to get protein information for drug targets.
        
        Args:
            uniprot_ids: List of UniProt accession IDs
            
        Returns:
            Dictionary with protein data
        """
        result = {
            "source": "UniProt",
            "proteins": [],
            "found_count": 0,
            "requested_count": len(uniprot_ids)
        }
        
        proteins = await self.get_proteins_batch(uniprot_ids)
        
        for uniprot_id, protein_data in proteins.items():
            result["proteins"].append(protein_data)
        
        result["found_count"] = len(result["proteins"])
        
        logger.info(
            f"Found {result['found_count']}/{result['requested_count']} "
            f"proteins in UniProt"
        )
        
        return result
