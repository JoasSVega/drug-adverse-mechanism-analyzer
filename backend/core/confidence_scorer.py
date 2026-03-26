"""
Confidence Scoring System.

Computes unified confidence scores for targets, pathways, and adverse events
based on multi-source evidence.
"""

import logging
import math
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class ConfidenceScorer:
    """
    Calculates confidence scores for pharmacovigilance entities.
    
    Scoring is based on:
    - Number of supporting databases
    - Binding affinity strength  
    - Literature evidence count
    - Pharmacovigilance signal strength (PRR, ROR)
    - Prediction probability (for predicted targets)
    
    Final score is normalized to [0.0, 1.0].
    """
    
    # Weights for each evidence dimension
    WEIGHTS = {
        "database_support": 0.25,
        "binding_affinity": 0.20,
        "literature_support": 0.20,
        "signal_strength": 0.20,
        "prediction_confidence": 0.15
    }
    
    def score_target(self, target: Dict[str, Any], literature_count: int = 0) -> float:
        """
        Compute confidence score for a target.
        
        Args:
            target: Target data dictionary
            literature_count: Number of supporting literature references
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        scores = {}
        
        # Database support score
        sources = target.get("data_sources", [target.get("source", "unknown")])
        n_sources = len(set(sources)) if isinstance(sources, list) else 1
        scores["database_support"] = min(n_sources / 4.0, 1.0)  # Max out at 4 sources
        
        # Binding affinity score (nanomolar range is best)
        affinity = target.get("binding_affinity")
        if affinity and isinstance(affinity, (int, float)) and affinity > 0:
            # Log scale: nM range (1-100) → high score, µM range → lower
            log_affinity = -math.log10(affinity * 1e-9)  # Convert nM to M
            scores["binding_affinity"] = min(max(log_affinity / 10.0, 0), 1.0)
        else:
            scores["binding_affinity"] = 0.3 if target.get("source") == "known" else 0.0
        
        # Literature support
        scores["literature_support"] = min(literature_count / 10.0, 1.0)
        
        # Signal strength (for targets linked to adverse events)
        scores["signal_strength"] = 0.5 if target.get("source") == "known" else 0.2
        
        # Prediction confidence
        prob = target.get("prediction_probability")
        if prob is not None:
            scores["prediction_confidence"] = float(prob)
        else:
            scores["prediction_confidence"] = 0.8 if target.get("source") == "known" else 0.0
        
        # Weighted sum
        total = sum(scores[k] * self.WEIGHTS[k] for k in self.WEIGHTS)
        return round(min(max(total, 0.0), 1.0), 3)
    
    def score_pathway(self, pathway: Dict[str, Any], 
                      n_targets_in_pathway: int = 1,
                      literature_count: int = 0) -> float:
        """
        Compute confidence score for a pathway.
        
        Args:
            pathway: Pathway data dictionary
            n_targets_in_pathway: Number of drug targets in this pathway
            literature_count: Supporting literature references
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        score = 0.0
        
        # Source diversity
        sources = pathway.get("sources", [pathway.get("source", "unknown")])
        n_sources = len(set(sources)) if isinstance(sources, list) else 1
        score += 0.3 * min(n_sources / 3.0, 1.0)
        
        # Target coverage
        score += 0.3 * min(n_targets_in_pathway / 5.0, 1.0)
        
        # Literature support
        score += 0.2 * min(literature_count / 5.0, 1.0)
        
        # Source quality bonus
        source_str = str(sources).lower()
        if "reactome" in source_str or "kegg" in source_str:
            score += 0.2
        else:
            score += 0.1
        
        return round(min(max(score, 0.0), 1.0), 3)
    
    def score_adverse_event(self, event: Dict[str, Any],
                            prr: Optional[float] = None,
                            ror: Optional[float] = None,
                            literature_count: int = 0) -> float:
        """
        Compute confidence score for an adverse event association.
        
        Args:
            event: Adverse event data
            prr: Proportional Reporting Ratio
            ror: Reporting Odds Ratio
            literature_count: Supporting literature
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        score = 0.0
        
        # Source diversity
        sources = event.get("data_sources", ["openfda"])
        n_sources = len(set(sources)) if isinstance(sources, list) else 1
        score += 0.2 * min(n_sources / 3.0, 1.0)
        
        # Signal strength via PRR
        if prr is not None and prr > 0:
            # PRR > 2 is generally considered a signal
            score += 0.25 * min(prr / 5.0, 1.0)
        else:
            score += 0.05
        
        # Signal strength via ROR
        if ror is not None and ror > 0:
            score += 0.25 * min(ror / 5.0, 1.0)
        else:
            score += 0.05
        
        # Literature support
        score += 0.15 * min(literature_count / 5.0, 1.0)
        
        # Report count
        report_count = event.get("report_count") or 0
        if report_count > 0:
            score += 0.15 * min(math.log10(report_count + 1) / 4.0, 1.0)
        
        return round(min(max(score, 0.0), 1.0), 3)
    
    def compute_signal_metrics(self, 
                                drug_event_count: int,
                                drug_total_count: int,
                                event_total_count: int,
                                total_reports: int) -> Dict[str, Optional[float]]:
        """
        Compute pharmacovigilance signal detection metrics.
        
        Args:
            drug_event_count: Reports with both this drug and this event
            drug_total_count: Total reports for this drug
            event_total_count: Total reports for this event
            total_reports: Total reports in database
            
        Returns:
            Dictionary with PRR, ROR, and signal classification
        """
        result = {"prr": None, "ror": None, "signal": "insufficient_data"}
        
        if total_reports == 0 or drug_total_count == 0 or event_total_count == 0:
            return result
        
        # PRR = (a / (a+b)) / (c / (c+d))  
        # where a=drug_event, b=drug_noevent, c=nodrug_event, d=nodrug_noevent
        a = drug_event_count
        b = drug_total_count - a
        c = event_total_count - a
        d = total_reports - drug_total_count - c
        
        if (a + b) > 0 and (c + d) > 0 and c > 0:
            prr = (a / (a + b)) / (c / (c + d)) if (c + d) > 0 else None
            result["prr"] = round(prr, 3) if prr is not None else None
        
        # ROR = (a*d) / (b*c)
        if b > 0 and c > 0:
            ror = (a * d) / (b * c)
            result["ror"] = round(ror, 3)
        
        # Signal classification
        prr_val = result.get("prr")
        if prr_val is not None:
            if prr_val >= 2.0 and a >= 3:
                result["signal"] = "strong_signal"
            elif prr_val >= 1.5:
                result["signal"] = "moderate_signal"
            elif prr_val >= 1.0:
                result["signal"] = "weak_signal"
            else:
                result["signal"] = "no_signal"
        
        return result
