"""
Drug Analysis Pipeline.

Main orchestrator that coordinates all service clients to perform
comprehensive drug analysis from input name to mechanistic output.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional

from ..services.pubchem_service import PubChemService
from ..services.chembl_service import ChEMBLService
from ..services.uniprot_service import UniProtService
from ..services.kegg_service import KEGGService
from ..services.sider_service import SIDERService
from ..services.target_prediction_service import TargetPredictionService
from ..services.pubmed_service import PubMedService
from ..models.schemas import (
    DrugAnalysisResponse,
    TargetInfo,
    ProteinInfo,
    PathwayInfo,
    AdverseEventInfo,
    ScientificArticle
)
from .summary_generator import MechanisticSummaryGenerator

logger = logging.getLogger(__name__)


class DrugAnalyzer:
    """
    Main analysis pipeline for drug adverse mechanism analysis.
    
    Orchestrates the following workflow:
    1. Query PubChem for chemical structure
    2. Query ChEMBL for drug-target relationships
    3. Predict additional targets using SwissTargetPrediction
    4. Query UniProt for protein functional data
    5. Query KEGG for biological pathways
    6. Query SIDER/OpenFDA for adverse events
    7. Query PubMed for scientific literature
    8. Generate mechanistic summary
    
    All database queries run concurrently where possible to minimize
    total analysis time.
    """
    
    def __init__(self, enable_target_prediction: bool = True, enable_pubmed: bool = True):
        """
        Initialize service clients.
        
        Args:
            enable_target_prediction: Whether to enable target prediction (default True)
            enable_pubmed: Whether to enable PubMed literature retrieval (default True)
        """
        self.pubchem = PubChemService()
        self.chembl = ChEMBLService()
        self.uniprot = UniProtService()
        self.kegg = KEGGService()
        self.sider = SIDERService()
        self.target_predictor = TargetPredictionService()
        self.pubmed = PubMedService()
        self.summary_generator = MechanisticSummaryGenerator()
        
        self.enable_target_prediction = enable_target_prediction
        self.enable_pubmed = enable_pubmed
        
        self._services = [
            self.pubchem, self.chembl, self.uniprot,
            self.kegg, self.sider, self.target_predictor, self.pubmed
        ]
    
    async def close(self):
        """Close all service client connections."""
        for service in self._services:
            await service.close()
    
    async def analyze(self, drug_name: str) -> DrugAnalysisResponse:
        """
        Perform comprehensive drug analysis.
        
        Args:
            drug_name: Name of the drug to analyze
            
        Returns:
            DrugAnalysisResponse with all collected data
        """
        logger.info(f"Starting analysis for drug: {drug_name}")
        errors = []
        
        # Step 1 & 2: Get chemical data and targets concurrently
        pubchem_task = asyncio.create_task(
            self._safe_call(self.pubchem.get_drug_info, drug_name)
        )
        chembl_task = asyncio.create_task(
            self._safe_call(self.chembl.get_drug_targets, drug_name)
        )
        sider_task = asyncio.create_task(
            self._safe_call(self.sider.get_drug_adverse_events, drug_name)
        )
        
        # Wait for initial results
        pubchem_result, chembl_result, sider_result = await asyncio.gather(
            pubchem_task, chembl_task, sider_task
        )
        
        # Extract chemical data
        smiles = None
        pubchem_cid = None
        molecular_formula = None
        molecular_weight = None
        chembl_id = None
        
        if pubchem_result and pubchem_result.get("found"):
            smiles = pubchem_result.get("smiles")
            pubchem_cid = pubchem_result.get("cid")
            molecular_formula = pubchem_result.get("molecular_formula")
            molecular_weight = pubchem_result.get("molecular_weight")
        else:
            errors.append("PubChem: No chemical data found")
        
        # Extract known targets with defensive filtering
        targets = []
        uniprot_ids = set()
        skipped_targets = 0
        known_target_names = set()  # Track known targets to avoid duplicates with predictions
        
        if chembl_result and chembl_result.get("found"):
            molecule = chembl_result.get("molecule", {}) or {}
            chembl_id = molecule.get("chembl_id")
            
            for target_data in chembl_result.get("targets", []):
                # Defensive validation - skip targets with no usable identifiers
                if not TargetInfo.is_valid_target(target_data):
                    skipped_targets += 1
                    logger.warning(f"Skipping invalid target entry: {target_data}")
                    continue
                
                try:
                    # Safe extraction with defaults
                    target_id = target_data.get("target_id") or "Unknown"
                    target_name = target_data.get("target_name") or target_id or "Unknown"
                    target_type = target_data.get("target_type") or "Unknown"
                    organism = target_data.get("organism") or "Homo sapiens"
                    action_type = target_data.get("action_type")
                    
                    target_info = TargetInfo(
                        target_id=target_id,
                        target_name=target_name,
                        target_type=target_type,
                        organism=organism,
                        action_type=action_type,
                        source="known",  # Mark as known target
                        prediction_probability=None
                    )
                    
                    # Collect UniProt IDs for later queries
                    target_uniprot_ids = target_data.get("uniprot_ids") or []
                    if target_uniprot_ids and isinstance(target_uniprot_ids, list):
                        valid_ids = [uid for uid in target_uniprot_ids if uid and isinstance(uid, str)]
                        if valid_ids:
                            target_info.uniprot_id = valid_ids[0]
                            uniprot_ids.update(valid_ids)
                    
                    targets.append(target_info)
                    known_target_names.add(target_name.lower())
                    
                except Exception as e:
                    skipped_targets += 1
                    logger.warning(f"Failed to create TargetInfo: {e}, data: {target_data}")
                    continue
            
            if skipped_targets > 0:
                logger.info(f"Skipped {skipped_targets} invalid target entries")
        else:
            errors.append("ChEMBL: No target data found")
        
        # Step 2.5: Predict additional targets if enabled and SMILES available
        predicted_targets = []
        if self.enable_target_prediction and smiles:
            logger.info(f"Running target prediction for {drug_name}")
            try:
                prediction_result = await self._safe_call(
                    self.target_predictor.predict_targets,
                    smiles=smiles,
                    drug_name=drug_name,
                    top_n=25  # Request more predictions
                )
                
                if prediction_result and prediction_result.get("found"):
                    for pred in prediction_result.get("predictions", []):
                        pred_name = pred.get("target_name", "")
                        
                        # Skip if already a known target
                        if pred_name.lower() in known_target_names:
                            logger.debug(f"Skipping predicted target '{pred_name}' - already known")
                            continue
                        
                        # Skip very low-probability predictions (lowered threshold)
                        prob = pred.get("probability", 0)
                        if prob < 0.20:  # Lower threshold to include more targets
                            continue
                        
                        try:
                            pred_target = TargetInfo(
                                target_id=pred.get("chembl_id") or pred.get("target_id"),
                                target_name=pred_name,
                                target_type=pred.get("target_class", "Predicted"),
                                organism="Homo sapiens",
                                uniprot_id=pred.get("uniprot_id"),
                                action_type=None,
                                source="predicted",
                                prediction_probability=prob,
                                common_name=pred.get("common_name")  # Add common name
                            )
                            predicted_targets.append(pred_target)
                            
                            # Add UniProt ID if available
                            if pred.get("uniprot_id"):
                                uniprot_ids.add(pred["uniprot_id"])
                                
                        except Exception as e:
                            logger.warning(f"Failed to create predicted target: {e}")
                            continue
                    
                    logger.info(f"Added {len(predicted_targets)} predicted targets")
                else:
                    errors.append("Target Prediction: No predictions available")
                    
            except Exception as e:
                logger.error(f"Target prediction failed: {e}")
                errors.append(f"Target Prediction: Service error")
        
        # Merge known and predicted targets
        # Known targets first, then predicted (sorted by probability)
        predicted_targets.sort(key=lambda x: x.prediction_probability or 0, reverse=True)
        targets.extend(predicted_targets[:20])  # Increased limit to 20 predicted targets
        
        # Step 3 & 4: Get protein data and pathways based on targets
        proteins = []
        pathways = []
        
        if uniprot_ids:
            uniprot_list = list(uniprot_ids)
            
            # Run UniProt and KEGG queries concurrently
            uniprot_task = asyncio.create_task(
                self._safe_call(self.uniprot.get_protein_info, uniprot_list)
            )
            kegg_task = asyncio.create_task(
                self._safe_call(self.kegg.get_pathways_for_proteins, uniprot_list)
            )
            
            uniprot_result, kegg_result = await asyncio.gather(
                uniprot_task, kegg_task
            )
            
            # Process protein data with defensive filtering
            skipped_proteins = 0
            if uniprot_result and uniprot_result.get("proteins"):
                for protein_data in uniprot_result["proteins"]:
                    # Defensive validation
                    if not ProteinInfo.is_valid_protein(protein_data):
                        skipped_proteins += 1
                        logger.warning(f"Skipping invalid protein entry: {protein_data}")
                        continue
                    
                    try:
                        protein_info = ProteinInfo(
                            uniprot_id=protein_data.get("uniprot_id") or "Unknown",
                            protein_name=protein_data.get("protein_name") or "Unknown",
                            gene_name=protein_data.get("gene_name"),
                            function=protein_data.get("function"),
                            subcellular_location=protein_data.get("subcellular_location"),
                            tissue_specificity=protein_data.get("tissue_specificity"),
                            involvement_in_disease=protein_data.get("involvement_in_disease")
                        )
                        proteins.append(protein_info)
                    except Exception as e:
                        skipped_proteins += 1
                        logger.warning(f"Failed to create ProteinInfo: {e}, data: {protein_data}")
                        continue
                
                if skipped_proteins > 0:
                    logger.info(f"Skipped {skipped_proteins} invalid protein entries")
            else:
                errors.append("UniProt: No protein data found")
            
            # Process pathway data with defensive filtering
            skipped_pathways = 0
            if kegg_result and kegg_result.get("pathways"):
                for pathway_data in kegg_result["pathways"]:
                    # Defensive validation
                    if not PathwayInfo.is_valid_pathway(pathway_data):
                        skipped_pathways += 1
                        logger.warning(f"Skipping invalid pathway entry: {pathway_data}")
                        continue
                    
                    try:
                        pathway_info = PathwayInfo(
                            pathway_id=pathway_data.get("pathway_id") or "Unknown",
                            pathway_name=pathway_data.get("pathway_name") or "Unknown",
                            source=pathway_data.get("source") or "KEGG",
                            description=pathway_data.get("description"),
                            url=pathway_data.get("url")
                        )
                        pathways.append(pathway_info)
                    except Exception as e:
                        skipped_pathways += 1
                        logger.warning(f"Failed to create PathwayInfo: {e}, data: {pathway_data}")
                        continue
                
                if skipped_pathways > 0:
                    logger.info(f"Skipped {skipped_pathways} invalid pathway entries")
            else:
                errors.append("KEGG: No pathway data found")
        
        # Step 5: Process adverse events (already fetched) with defensive filtering
        adverse_events = []
        skipped_events = 0
        
        if sider_result and sider_result.get("found"):
            for event_data in sider_result.get("all_events", [])[:30]:
                # Defensive validation
                if not AdverseEventInfo.is_valid_event(event_data):
                    skipped_events += 1
                    logger.warning(f"Skipping invalid adverse event entry: {event_data}")
                    continue
                
                try:
                    event_info = AdverseEventInfo(
                        adverse_event=event_data.get("adverse_event") or "Unknown",
                        frequency=event_data.get("frequency"),
                        severity=event_data.get("severity"),
                        meddra_concept_type=event_data.get("meddra_concept_type")
                    )
                    adverse_events.append(event_info)
                except Exception as e:
                    skipped_events += 1
                    logger.warning(f"Failed to create AdverseEventInfo: {e}, data: {event_data}")
                    continue
            
            if skipped_events > 0:
                logger.info(f"Skipped {skipped_events} invalid adverse event entries")
        else:
            errors.append("SIDER/OpenFDA: No adverse event data found")
        
        # Step 6: Generate mechanistic summary
        mechanistic_summary = self.summary_generator.generate_summary(
            drug_name=drug_name,
            smiles=smiles,
            targets=[t.model_dump() for t in targets],
            proteins=[p.model_dump() for p in proteins],
            pathways=[p.model_dump() for p in pathways],
            adverse_events=[e.model_dump() for e in adverse_events]
        )
        
        # Step 7: Retrieve PubMed scientific literature
        scientific_literature = []
        if self.enable_pubmed:
            try:
                # Prepare target and pathway names for literature search
                target_names = [t.target_name for t in targets if t.target_name][:5]
                pathway_names = [p.pathway_name for p in pathways if p.pathway_name][:3]
                
                pubmed_result = await self._safe_call(
                    self.pubmed.get_drug_literature,
                    drug_name=drug_name,
                    targets=target_names,
                    pathways=pathway_names,
                    max_articles=10
                )
                
                if pubmed_result and pubmed_result.get("found"):
                    for article_data in pubmed_result.get("articles", []):
                        try:
                            article = ScientificArticle(
                                pmid=article_data.get("pmid", ""),
                                title=article_data.get("title", "No title"),
                                authors=article_data.get("authors", []),
                                journal=article_data.get("journal"),
                                publication_year=article_data.get("publication_year"),
                                abstract=article_data.get("abstract"),
                                url=article_data.get("url", f"https://pubmed.ncbi.nlm.nih.gov/{article_data.get('pmid', '')}/"),
                                relevance=article_data.get("relevance")
                            )
                            scientific_literature.append(article)
                        except Exception as e:
                            logger.warning(f"Failed to create ScientificArticle: {e}")
                            continue
                    
                    logger.info(f"Retrieved {len(scientific_literature)} scientific articles for {drug_name}")
                else:
                    errors.append("PubMed: No literature found (non-critical)")
                    
            except Exception as e:
                logger.error(f"PubMed retrieval failed: {e}")
                errors.append("PubMed: Service error (non-critical)")
        
        # Determine analysis status
        if not targets and not adverse_events:
            analysis_status = "limited_data"
        elif errors:
            analysis_status = "partial"
        else:
            analysis_status = "complete"
        
        logger.info(
            f"Analysis complete for {drug_name}: "
            f"{len(targets)} targets, {len(proteins)} proteins, "
            f"{len(pathways)} pathways, {len(adverse_events)} adverse events, "
            f"{len(scientific_literature)} articles"
        )
        
        return DrugAnalysisResponse(
            drug=drug_name,
            smiles=smiles,
            pubchem_cid=pubchem_cid,
            chembl_id=chembl_id,
            molecular_formula=molecular_formula,
            molecular_weight=molecular_weight,
            targets=targets,
            proteins=proteins,
            pathways=pathways,
            adverse_events=adverse_events,
            scientific_literature=scientific_literature,
            mechanistic_summary=mechanistic_summary,
            analysis_status=analysis_status,
            errors=errors
        )
    
    async def _safe_call(self, func, *args, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Safely call an async function with error handling.
        
        Args:
            func: Async function to call
            *args: Positional arguments
            **kwargs: Keyword arguments
            
        Returns:
            Function result or None on error
        """
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error in {func.__name__}: {e}")
            return None
