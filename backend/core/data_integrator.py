"""
Data Integrator — Cross-database Entity Resolution and Evidence Merging.

Responsibilities:
- Deduplicate entities across databases
- Normalize identifiers (gene, protein, drug)
- Resolve naming inconsistencies
- Merge evidence from multiple sources
- Assign confidence scores
"""

import logging
import re
from typing import Dict, Any, List, Optional, Set

logger = logging.getLogger(__name__)


class DataIntegrator:
    """
    Integrates and deduplicates data from multiple biomedical databases.
    
    Normalizes identifiers and merges overlapping evidence to provide
    a single, consistent view of drug-target-pathway-adverse event relationships.
    """
    
    # Common gene name aliases
    GENE_ALIASES = {
        "cox-1": "PTGS1", "cox-2": "PTGS2", "cox1": "PTGS1", "cox2": "PTGS2",
        "cyclooxygenase-1": "PTGS1", "cyclooxygenase-2": "PTGS2",
        "ace": "ACE", "ace2": "ACE2",
        "hmgcr": "HMGCR", "hmg-coa reductase": "HMGCR",
        "egfr": "EGFR", "her2": "ERBB2", "erbb2": "ERBB2",
    }
    
    def __init__(self):
        self._entity_map: Dict[str, Dict[str, Any]] = {}
    
    def normalize_gene_name(self, name: str) -> str:
        """Normalize a gene/protein name to a canonical form."""
        if not name:
            return name
        clean = name.strip().lower()
        return self.GENE_ALIASES.get(clean, name.strip().upper() if len(name) <= 10 else name.strip())
    
    def normalize_drug_name(self, name: str) -> str:
        """Normalize drug name to lowercase canonical form."""
        if not name:
            return name
        return name.strip().lower()
    
    def normalize_uniprot_id(self, uid: str) -> Optional[str]:
        """Validate and normalize UniProt accession."""
        if not uid:
            return None
        uid = uid.strip()
        if re.match(r'^[A-Z][0-9][A-Z0-9]{3}[0-9]$', uid) or re.match(r'^[A-Z][0-9][A-Z0-9]{3}[0-9]-\d+$', uid):
            return uid
        # Try matching longer UniProt format
        if re.match(r'^[A-Z0-9]{6,10}$', uid):
            return uid
        return uid
    
    def deduplicate_targets(self, targets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Deduplicate targets from multiple sources.
        
        Merges targets that refer to the same entity based on:
        - UniProt ID match
        - Gene name match
        - Target name similarity
        """
        seen: Dict[str, Dict[str, Any]] = {}
        result = []
        
        for target in targets:
            # Primary key: uniprot_id, fallback to normalized name
            uniprot_id = target.get("uniprot_id")
            gene_name = target.get("common_name") or target.get("gene_name")
            target_name = target.get("target_name", "")
            
            key = None
            if uniprot_id:
                key = f"uniprot:{self.normalize_uniprot_id(uniprot_id)}"
            elif gene_name:
                key = f"gene:{self.normalize_gene_name(gene_name)}"
            else:
                key = f"name:{target_name.lower().strip()}"
            
            if key in seen:
                # Merge: keep higher confidence source
                existing = seen[key]
                existing = self._merge_target_data(existing, target)
                seen[key] = existing
            else:
                seen[key] = dict(target)
                result.append(seen[key])
        
        return result
    
    def _merge_target_data(self, existing: Dict, new: Dict) -> Dict:
        """Merge two target records, preferring non-null values and known sources."""
        merged = dict(existing)
        
        # Prefer "known" source over "predicted"
        if new.get("source") == "known" and existing.get("source") == "predicted":
            merged["source"] = "known"
            merged["prediction_probability"] = None
        
        # Fill in missing fields from new data
        for key in ["uniprot_id", "target_id", "action_type", "target_type", "common_name",
                     "binding_affinity", "chembl_id"]:
            if not merged.get(key) and new.get(key):
                merged[key] = new[key]
        
        # Merge data sources
        existing_sources = set(merged.get("data_sources", [merged.get("source", "unknown")]))
        new_sources = set(new.get("data_sources", [new.get("source", "unknown")]))
        merged["data_sources"] = list(existing_sources | new_sources)
        
        return merged
    
    def deduplicate_pathways(self, pathways: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Deduplicate pathways by ID and name."""
        seen: Dict[str, Dict[str, Any]] = {}
        result = []
        
        for pathway in pathways:
            pid = pathway.get("pathway_id", "")
            pname = pathway.get("pathway_name", "").lower().strip()
            
            key = pid if pid and pid != "Unknown" else pname
            
            if key in seen:
                existing = seen[key]
                # Merge sources
                existing_sources = existing.get("sources", [existing.get("source", "unknown")])
                new_source = pathway.get("source", "unknown")
                if new_source not in existing_sources:
                    existing_sources.append(new_source)
                existing["sources"] = existing_sources
                if not existing.get("description") and pathway.get("description"):
                    existing["description"] = pathway["description"]
            else:
                seen[key] = dict(pathway)
                result.append(seen[key])
        
        return result
    
    def deduplicate_adverse_events(self, events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Deduplicate adverse events by normalized name."""
        seen: Dict[str, Dict[str, Any]] = {}
        result = []
        
        for event in events:
            name = (event.get("adverse_event") or "").lower().strip()
            if not name:
                continue
            
            if name in seen:
                existing = seen[name]
                # Merge: keep most severe classification
                severity_order = {"Severe": 3, "Moderate": 2, "Mild": 1}
                existing_sev = severity_order.get(existing.get("severity", ""), 0)
                new_sev = severity_order.get(event.get("severity", ""), 0)
                if new_sev > existing_sev:
                    existing["severity"] = event["severity"]
                # Merge data sources
                existing_sources = set(existing.get("data_sources", ["openfda"]))
                new_source = event.get("data_source", "openfda")
                existing_sources.add(new_source)
                existing["data_sources"] = list(existing_sources)
                # Merge evidence counts
                existing["report_count"] = existing.get("report_count", 0) + event.get("report_count", 0)
            else:
                seen[name] = dict(event)
                result.append(seen[name])
        
        return result
    
    def merge_evidence(
        self,
        targets: List[Dict],
        pathways: List[Dict],
        adverse_events: List[Dict],
        literature_count: int = 0
    ) -> Dict[str, Any]:
        """
        Merge and reconcile evidence from all sources.
        
        Returns a unified evidence summary.
        """
        deduped_targets = self.deduplicate_targets(targets)
        deduped_pathways = self.deduplicate_pathways(pathways)
        deduped_events = self.deduplicate_adverse_events(adverse_events)
        
        # Collect all data sources
        all_sources: Set[str] = set()
        for t in deduped_targets:
            for s in t.get("data_sources", [t.get("source", "unknown")]):
                all_sources.add(s)
        for p in deduped_pathways:
            for s in p.get("sources", [p.get("source", "unknown")]):
                all_sources.add(s)
        for e in deduped_events:
            for s in e.get("data_sources", ["openfda"]):
                all_sources.add(s)
        
        return {
            "targets": deduped_targets,
            "pathways": deduped_pathways,
            "adverse_events": deduped_events,
            "total_sources": len(all_sources),
            "sources": list(all_sources),
            "literature_support": literature_count
        }
