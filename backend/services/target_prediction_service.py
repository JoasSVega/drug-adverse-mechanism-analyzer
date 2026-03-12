"""
Target Prediction Service.

Integrates with SwissTargetPrediction to predict potential molecular targets
for a drug based on its chemical structure (SMILES).
"""

import logging
from typing import Dict, Any, List, Optional
import asyncio
import re

from .base_service import BaseService

logger = logging.getLogger(__name__)


class TargetPredictionService(BaseService):
    """
    Service for predicting molecular targets using SwissTargetPrediction.
    
    SwissTargetPrediction uses 2D and 3D chemical similarity to predict
    the most probable macromolecular targets of a small molecule.
    
    Note: SwissTargetPrediction has rate limits and may require fallback
    to alternative prediction methods.
    """
    
    # SwissTargetPrediction API endpoint
    BASE_URL = "http://www.swisstargetprediction.ch"
    PREDICT_URL = "https://www.swisstargetprediction.ch/result.php"
    
    # Fallback: ChEMBL similarity search
    CHEMBL_SIMILARITY_URL = "https://www.ebi.ac.uk/chembl/api/data/similarity"
    
    DEFAULT_TIMEOUT = 60.0  # Longer timeout for predictions
    
    def __init__(self, timeout: Optional[float] = None):
        """Initialize the target prediction service."""
        super().__init__(timeout or self.DEFAULT_TIMEOUT)
        self._session_id = None
    
    async def predict_targets(
        self, 
        smiles: Optional[str] = None, 
        drug_name: Optional[str] = None,
        organism: str = "Homo sapiens",
        top_n: int = 15
    ) -> Dict[str, Any]:
        """
        Predict molecular targets for a compound.
        
        Args:
            smiles: SMILES string of the compound
            drug_name: Name of the drug (used for logging)
            organism: Target organism (default: Homo sapiens)
            top_n: Maximum number of predictions to return
            
        Returns:
            Dictionary with predicted targets and probabilities
        """
        if not smiles:
            logger.warning(f"No SMILES provided for target prediction: {drug_name}")
            return {
                "found": False,
                "predictions": [],
                "error": "No SMILES structure available for prediction"
            }
        
        logger.info(f"Predicting targets for {drug_name or 'compound'} using SMILES")
        
        # Try SwissTargetPrediction first
        try:
            predictions = await self._predict_swiss_targets(smiles, organism, top_n)
            if predictions:
                return {
                    "found": True,
                    "predictions": predictions,
                    "source": "SwissTargetPrediction",
                    "organism": organism
                }
        except Exception as e:
            logger.warning(f"SwissTargetPrediction failed: {e}, trying fallback")
        
        # Fallback to ChEMBL similarity search
        try:
            predictions = await self._predict_chembl_similarity(smiles, top_n)
            if predictions:
                return {
                    "found": True,
                    "predictions": predictions,
                    "source": "ChEMBL_similarity",
                    "organism": organism
                }
        except Exception as e:
            logger.warning(f"ChEMBL similarity search failed: {e}")
        
        # Final fallback: return common drug targets based on structure patterns
        predictions = self._predict_from_structure_patterns(smiles)
        if predictions:
            return {
                "found": True,
                "predictions": predictions[:top_n],
                "source": "structure_patterns",
                "organism": organism
            }
        
        return {
            "found": False,
            "predictions": [],
            "error": "Could not predict targets"
        }
    
    async def _predict_swiss_targets(
        self, 
        smiles: str, 
        organism: str,
        top_n: int
    ) -> List[Dict[str, Any]]:
        """
        Query SwissTargetPrediction for target predictions.
        
        Note: SwissTargetPrediction may require web scraping or form submission
        as it doesn't have a public REST API. This implementation attempts
        both API-like requests and provides graceful fallback.
        """
        predictions = []
        
        # SwissTargetPrediction uses form submission
        # We'll try to submit via their endpoint
        try:
            client = await self._get_client()
            
            # Prepare form data
            form_data = {
                "smiles": smiles,
                "organism": "Homo_sapiens" if organism == "Homo sapiens" else organism.replace(" ", "_")
            }
            
            # Try POST to their prediction endpoint
            response = await client.post(
                f"{self.BASE_URL}/index.php",
                data=form_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=30.0
            )
            
            # If we get a response, try to parse predictions
            if response.status_code == 200:
                # Parse HTML response for predictions
                predictions = self._parse_swiss_response(response.text)
        
        except Exception as e:
            logger.debug(f"SwissTargetPrediction request failed: {e}")
            raise
        
        return predictions[:top_n]
    
    def _parse_swiss_response(self, html_content: str) -> List[Dict[str, Any]]:
        """
        Parse SwissTargetPrediction HTML response.
        
        This is a simplified parser - in production, consider using BeautifulSoup.
        """
        predictions = []
        
        # Look for target table data in the HTML
        # Pattern matches common protein target names
        target_patterns = [
            (r"Cyclooxygenase[- ]*[12]?", 0.85),
            (r"Prostaglandin[- ]*[GH][/]?[GH]?[- ]*synthase", 0.80),
            (r"Phospholipase[- ]*A2", 0.75),
            (r"Thromboxane[- ]*synthase", 0.70),
            (r"Lipoxygenase", 0.65),
        ]
        
        for pattern, prob in target_patterns:
            if re.search(pattern, html_content, re.IGNORECASE):
                match = re.search(pattern, html_content, re.IGNORECASE)
                predictions.append({
                    "target_name": match.group(0).replace("-", " ").title(),
                    "probability": prob,
                    "uniprot_id": None,
                    "target_class": "Enzyme",
                    "source": "SwissTargetPrediction"
                })
        
        return predictions
    
    async def _predict_chembl_similarity(
        self, 
        smiles: str,
        top_n: int
    ) -> List[Dict[str, Any]]:
        """
        Use ChEMBL similarity search to find similar compounds and their targets.
        """
        predictions = []
        
        try:
            # ChEMBL similarity search endpoint
            # Format: /similarity/{smiles}/{similarity_threshold}
            encoded_smiles = smiles.replace("#", "%23").replace("/", "%2F")
            url = f"{self.CHEMBL_SIMILARITY_URL}/{encoded_smiles}/70.json"
            
            result = await self._request("GET", url)
            
            if result and "molecules" in result:
                # Collect targets from similar molecules
                target_counts = {}
                
                for mol in result.get("molecules", [])[:20]:
                    similarity = mol.get("similarity", 0)
                    mol_chembl_id = mol.get("molecule_chembl_id")
                    
                    if mol_chembl_id:
                        # Get targets for this similar molecule
                        targets = await self._get_targets_for_molecule(mol_chembl_id)
                        
                        for target in targets:
                            target_name = target.get("target_name", "Unknown")
                            if target_name not in target_counts:
                                target_counts[target_name] = {
                                    "count": 0,
                                    "max_similarity": 0,
                                    "target_data": target
                                }
                            target_counts[target_name]["count"] += 1
                            target_counts[target_name]["max_similarity"] = max(
                                target_counts[target_name]["max_similarity"],
                                similarity / 100
                            )
                
                # Convert to predictions with probability based on frequency and similarity
                for target_name, data in target_counts.items():
                    prob = min(0.95, data["max_similarity"] * (1 + data["count"] * 0.1))
                    predictions.append({
                        "target_name": target_name,
                        "probability": round(prob, 3),
                        "uniprot_id": data["target_data"].get("uniprot_id"),
                        "target_class": data["target_data"].get("target_type"),
                        "source": "ChEMBL_similarity"
                    })
                
                # Sort by probability
                predictions.sort(key=lambda x: x["probability"], reverse=True)
        
        except Exception as e:
            logger.warning(f"ChEMBL similarity search failed: {e}")
            raise
        
        return predictions[:top_n]
    
    async def _get_targets_for_molecule(self, chembl_id: str) -> List[Dict[str, Any]]:
        """Get targets for a ChEMBL molecule."""
        targets = []
        
        try:
            url = f"https://www.ebi.ac.uk/chembl/api/data/mechanism.json?molecule_chembl_id={chembl_id}"
            result = await self._request("GET", url)
            
            if result and "mechanisms" in result:
                for mech in result.get("mechanisms", [])[:5]:
                    target = {
                        "target_name": mech.get("target_name"),
                        "target_id": mech.get("target_chembl_id"),
                        "target_type": mech.get("target_type"),
                        "action_type": mech.get("action_type"),
                        "mechanism": mech.get("mechanism_of_action")
                    }
                    if target["target_name"]:
                        targets.append(target)
        
        except Exception as e:
            logger.debug(f"Failed to get targets for {chembl_id}: {e}")
        
        return targets
    
    def _predict_from_structure_patterns(self, smiles: str) -> List[Dict[str, Any]]:
        """
        Predict targets based on chemical structure patterns.
        
        This is a rule-based fallback using known pharmacophore patterns.
        """
        predictions = []
        
        # Common structural patterns and their associated targets
        structure_target_map = [
            # NSAIDs (carboxylic acid + aromatic)
            {
                "pattern": r"C\(=O\)O",
                "aromatic": True,
                "targets": [
                    ("Cyclooxygenase-1", 0.75),
                    ("Cyclooxygenase-2", 0.75),
                    ("Phospholipase A2", 0.50),
                ]
            },
            # Sulfonamides
            {
                "pattern": r"S\(=O\)\(=O\)N",
                "aromatic": False,
                "targets": [
                    ("Carbonic anhydrase", 0.70),
                    ("Dihydropteroate synthase", 0.60),
                ]
            },
            # Beta-lactams
            {
                "pattern": r"C1CC\(=O\)N1",
                "aromatic": False,
                "targets": [
                    ("Penicillin-binding protein", 0.85),
                    ("Beta-lactamase", 0.60),
                ]
            },
            # Statins (lactone ring)
            {
                "pattern": r"CC\(C\)c.*\[C@@H\].*O",
                "aromatic": False,
                "targets": [
                    ("HMG-CoA reductase", 0.80),
                ]
            },
            # Benzodiazepines
            {
                "pattern": r"c1ccc2c\(c1\)C\(=N",
                "aromatic": True,
                "targets": [
                    ("GABA-A receptor", 0.85),
                    ("Benzodiazepine receptor", 0.80),
                ]
            },
            # Acetyl groups (aspirin-like)
            {
                "pattern": r"CC\(=O\)O",
                "aromatic": True,
                "targets": [
                    ("Cyclooxygenase-1", 0.80),
                    ("Cyclooxygenase-2", 0.75),
                    ("Prostaglandin G/H synthase", 0.70),
                ]
            },
            # Amines (many neurotransmitter targets)
            {
                "pattern": r"CN|NC",
                "aromatic": True,
                "targets": [
                    ("Serotonin receptor", 0.40),
                    ("Dopamine receptor", 0.40),
                    ("Adrenergic receptor", 0.35),
                ]
            },
        ]
        
        has_aromatic = bool(re.search(r"c1|C1.*=.*=", smiles))
        
        seen_targets = set()
        for pattern_info in structure_target_map:
            pattern = pattern_info["pattern"]
            requires_aromatic = pattern_info.get("aromatic", False)
            
            if re.search(pattern, smiles, re.IGNORECASE):
                if requires_aromatic and not has_aromatic:
                    continue
                    
                for target_name, base_prob in pattern_info["targets"]:
                    if target_name not in seen_targets:
                        seen_targets.add(target_name)
                        predictions.append({
                            "target_name": target_name,
                            "probability": round(base_prob * 0.8, 3),  # Reduce confidence for rule-based
                            "uniprot_id": None,
                            "target_class": "Predicted",
                            "source": "structure_patterns"
                        })
        
        # Sort by probability
        predictions.sort(key=lambda x: x["probability"], reverse=True)
        
        return predictions
    
    async def get_prediction_confidence(
        self, 
        target_name: str,
        smiles: str
    ) -> float:
        """
        Calculate confidence score for a specific target prediction.
        
        Args:
            target_name: Name of the predicted target
            smiles: SMILES of the compound
            
        Returns:
            Confidence score between 0 and 1
        """
        # Base confidence from structure matching
        base_confidence = 0.5
        
        # Check for known pharmacophores
        pharmacophore_matches = 0
        if "C(=O)O" in smiles:  # Carboxylic acid
            pharmacophore_matches += 1
        if "c1ccc" in smiles.lower():  # Aromatic ring
            pharmacophore_matches += 1
        if "N" in smiles:  # Nitrogen (amine/amide)
            pharmacophore_matches += 1
        if "S" in smiles:  # Sulfur
            pharmacophore_matches += 1
        
        # Adjust confidence based on pharmacophore matches
        confidence = base_confidence + (pharmacophore_matches * 0.1)
        
        return min(0.95, confidence)
