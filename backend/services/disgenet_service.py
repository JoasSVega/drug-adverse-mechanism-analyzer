"""
DisGeNET Service — Gene-Disease Association Data.

Retrieves gene-disease associations from DisGeNET for linking
drug targets to disease phenotypes and adverse effects.
"""

import logging
from typing import Optional, Dict, Any, List

from .base_service import BaseService
from ..core.cache_manager import get_cache

logger = logging.getLogger(__name__)


class DisGeNETService(BaseService):
    """
    Retrieves gene-disease associations from DisGeNET.
    
    DisGeNET integrates data from:
    - Curated databases (UniProt, CTD, ClinVar)
    - GWAS studies
    - Animal models
    - Scientific literature
    
    Uses the public REST API (no API key required for limited queries).
    """
    
    BASE_URL = "https://www.disgenet.org/api"
    
    # Fallback: use DisGeNET data via SPARQL endpoint or local mapping
    GENE_DISEASE_FALLBACK = {
        "PTGS1": ["Gastrointestinal hemorrhage", "Peptic ulcer", "Platelet dysfunction"],
        "PTGS2": ["Inflammation", "Colorectal cancer", "Cardiovascular disease"],
        "ACE": ["Hypertension", "Heart failure", "Diabetic nephropathy"],
        "HMGCR": ["Hypercholesterolemia", "Cardiovascular disease", "Rhabdomyolysis"],
        "EGFR": ["Non-small cell lung cancer", "Colorectal cancer", "Glioblastoma"],
        "ERBB2": ["Breast cancer", "Gastric cancer"],
        "ADRB1": ["Hypertension", "Heart failure", "Arrhythmia"],
        "ADRB2": ["Asthma", "COPD"],
        "SLC6A4": ["Depression", "Anxiety", "OCD"],
        "HTR2A": ["Schizophrenia", "Depression", "Migraine"],
        "DRD2": ["Schizophrenia", "Parkinson disease", "Prolactinoma"],
        "OPRM1": ["Pain", "Opioid use disorder", "Respiratory depression"],
        "SLC22A2": ["Kidney disease", "Drug-induced nephrotoxicity"],
        "CYP3A4": ["Drug interactions", "Hepatotoxicity"],
        "CYP2D6": ["Drug metabolism disorders", "Drug toxicity"],
        "PPARG": ["Type 2 diabetes", "Obesity", "Metabolic syndrome"],
        "ATP1A1": ["Hypertension", "Heart failure"],
        "GABRA1": ["Epilepsy", "Anxiety disorders", "Insomnia"],
        "SCN5A": ["Long QT syndrome", "Brugada syndrome", "Sudden cardiac death"],
        "KCNH2": ["Long QT syndrome", "Arrhythmia"],
    }
    
    async def get_gene_diseases(self, gene_name: str) -> Dict[str, Any]:
        """
        Get disease associations for a gene.
        
        Args:
            gene_name: Gene symbol (e.g., PTGS2)
            
        Returns:
            Dictionary with disease associations
        """
        cache = get_cache()
        cached = await cache.get("disgenet_gene", gene_name)
        if cached:
            return cached
        
        result = {
            "found": False,
            "gene": gene_name,
            "diseases": [],
            "total_associations": 0
        }
        
        # Try API first
        try:
            url = f"{self.BASE_URL}/gda/gene/{gene_name}"
            params = {"source": "ALL", "format": "json"}
            headers = {"Accept": "application/json"}
            
            data = await self.get(url, params=params, headers=headers)
            
            if data and isinstance(data, list):
                seen = set()
                for assoc in data[:30]:
                    disease_name = assoc.get("disease_name", "")
                    if disease_name and disease_name.lower() not in seen:
                        seen.add(disease_name.lower())
                        result["diseases"].append({
                            "disease_name": disease_name,
                            "disease_id": assoc.get("diseaseid", ""),
                            "score": assoc.get("score", 0),
                            "evidence_index": assoc.get("ei", 0),
                            "n_pmids": assoc.get("pmid_count", 0),
                            "source": "DisGeNET"
                        })
                
                if result["diseases"]:
                    result["found"] = True
                    result["total_associations"] = len(result["diseases"])
                    
        except Exception as e:
            logger.warning(f"DisGeNET API call failed for {gene_name}: {e}")
        
        # Fallback to local mapping
        if not result["found"]:
            gene_upper = gene_name.upper()
            if gene_upper in self.GENE_DISEASE_FALLBACK:
                for disease in self.GENE_DISEASE_FALLBACK[gene_upper]:
                    result["diseases"].append({
                        "disease_name": disease,
                        "disease_id": "",
                        "score": 0.5,
                        "evidence_index": 0,
                        "n_pmids": 0,
                        "source": "curated_mapping"
                    })
                result["found"] = True
                result["total_associations"] = len(result["diseases"])
        
        await cache.set("disgenet_gene", gene_name, result, ttl=7200)
        return result
    
    async def get_diseases_for_genes(self, gene_names: List[str]) -> Dict[str, Any]:
        """
        Get disease associations for multiple genes.
        
        Args:
            gene_names: List of gene symbols
            
        Returns:
            Aggregated disease associations
        """
        all_diseases = []
        gene_disease_map = {}
        seen_diseases = set()
        
        for gene in gene_names[:15]:
            if not gene:
                continue
            
            result = await self.get_gene_diseases(gene)
            if result.get("found"):
                gene_disease_map[gene] = []
                for disease in result["diseases"]:
                    disease_name = disease.get("disease_name", "").lower()
                    if disease_name not in seen_diseases:
                        seen_diseases.add(disease_name)
                        disease["associated_genes"] = [gene]
                        all_diseases.append(disease)
                    else:
                        # Add gene to existing disease
                        for existing in all_diseases:
                            if existing.get("disease_name", "").lower() == disease_name:
                                existing.setdefault("associated_genes", []).append(gene)
                                # Update score to max
                                existing["score"] = max(existing.get("score", 0), disease.get("score", 0))
                                break
                    gene_disease_map[gene].append(disease.get("disease_name", ""))
        
        # Sort by score
        all_diseases.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return {
            "found": len(all_diseases) > 0,
            "diseases": all_diseases,
            "gene_disease_map": gene_disease_map,
            "total": len(all_diseases)
        }
