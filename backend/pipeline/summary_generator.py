"""
Mechanistic Summary Generator.

Generates human-readable explanations of how a drug's molecular
targets and pathways may relate to observed adverse events.
"""

from typing import List, Dict, Any, Optional


class MechanisticSummaryGenerator:
    """
    Generates mechanistic explanations linking:
    Drug → Targets → Pathways → Adverse Events
    
    Uses rule-based heuristics and known pharmacological relationships
    to create interpretable summaries.
    """
    
    # Known pathway-adverse event associations
    PATHWAY_ADVERSE_ASSOCIATIONS = {
        "arachidonic acid": [
            "gastrointestinal", "bleeding", "ulcer", "platelet",
            "inflammation", "pain", "cardiovascular"
        ],
        "prostaglandin": [
            "gastrointestinal", "renal", "cardiovascular", "bleeding",
            "ulcer", "hypertension"
        ],
        "coagulation": [
            "bleeding", "haemorrhage", "hemorrhage", "thrombosis",
            "stroke", "bruising"
        ],
        "cytochrome p450": [
            "hepatic", "liver", "drug interaction", "toxicity"
        ],
        "serotonin": [
            "nausea", "headache", "dizziness", "anxiety", "insomnia",
            "sexual dysfunction", "serotonin syndrome"
        ],
        "dopamine": [
            "movement disorder", "parkinson", "psychosis", "nausea",
            "hypotension", "prolactin"
        ],
        "gaba": [
            "sedation", "drowsiness", "respiratory depression",
            "confusion", "dependence"
        ],
        "histamine": [
            "sedation", "weight gain", "dry mouth", "constipation",
            "urinary retention"
        ],
        "calcium channel": [
            "hypotension", "bradycardia", "edema", "constipation",
            "headache", "flushing"
        ],
        "potassium channel": [
            "arrhythmia", "qt prolongation", "cardiac"
        ],
        "sodium channel": [
            "arrhythmia", "cardiac", "seizure"
        ],
        "ace inhibitor": [
            "cough", "angioedema", "hypotension", "hyperkalemia",
            "renal"
        ],
        "beta adrenergic": [
            "bradycardia", "fatigue", "hypotension", "bronchospasm",
            "cold extremities"
        ],
        "opioid": [
            "constipation", "nausea", "sedation", "respiratory depression",
            "dependence", "tolerance"
        ],
        "immune": [
            "infection", "immunosuppression", "hypersensitivity",
            "autoimmune"
        ],
        "apoptosis": [
            "cytotoxicity", "bone marrow", "hair loss", "mucositis"
        ],
        "cell cycle": [
            "bone marrow suppression", "neutropenia", "anemia", "infection"
        ]
    }
    
    # Target type to function mapping
    TARGET_FUNCTION_TEMPLATES = {
        "INHIBITOR": "inhibits",
        "ANTAGONIST": "blocks",
        "AGONIST": "activates",
        "MODULATOR": "modulates",
        "BLOCKER": "blocks",
        "PARTIAL AGONIST": "partially activates",
        "ACTIVATOR": "activates",
        "SUBSTRATE": "is metabolized by",
        "POSITIVE ALLOSTERIC MODULATOR": "enhances activity of",
        "NEGATIVE ALLOSTERIC MODULATOR": "reduces activity of"
    }
    
    def generate_summary(
        self,
        drug_name: str,
        smiles: Optional[str],
        targets: List[Dict[str, Any]],
        proteins: List[Dict[str, Any]],
        pathways: List[Dict[str, Any]],
        adverse_events: List[Dict[str, Any]]
    ) -> str:
        """
        Generate a comprehensive mechanistic summary.
        
        Args:
            drug_name: Name of the drug
            smiles: SMILES structure (optional)
            targets: List of molecular targets
            proteins: List of protein information
            pathways: List of biological pathways
            adverse_events: List of adverse events
            
        Returns:
            Human-readable mechanistic explanation
        """
        # Handle empty or None inputs defensively
        targets = targets or []
        proteins = proteins or []
        pathways = pathways or []
        adverse_events = adverse_events or []
        
        sections = []
        
        # Introduction
        intro = self._generate_introduction(drug_name, targets)
        sections.append(intro)
        
        # Target-based mechanisms
        if targets:
            target_section = self._explain_targets(drug_name, targets, proteins)
            sections.append(target_section)
        else:
            sections.append(
                "**Molecular Targets:**\n"
                "No validated molecular targets were retrieved from available databases. "
                "This may indicate limited data availability for this compound or "
                "that the drug acts through mechanisms not well characterized in current databases."
            )
        
        # Pathway involvement
        if pathways:
            pathway_section = self._explain_pathways(pathways)
            sections.append(pathway_section)
        else:
            sections.append(
                "**Biological Pathways:**\n"
                "No biological pathway associations were identified for this drug's targets. "
                "Further research may be needed to characterize the pathway-level effects."
            )
        
        # Adverse event mechanisms
        if adverse_events:
            if targets or pathways:
                adverse_section = self._explain_adverse_mechanisms(
                    targets, pathways, adverse_events
                )
            else:
                adverse_section = self._explain_adverse_events_only(adverse_events)
            sections.append(adverse_section)
        else:
            sections.append(
                "**Adverse Events:**\n"
                "No adverse event data was retrieved from available databases. "
                "This does not necessarily mean the drug is without side effects, "
                "but that reporting data may be limited or unavailable."
            )
        
        # Clinical implications
        clinical = self._generate_clinical_implications(targets, adverse_events)
        if clinical:
            sections.append(clinical)
        
        return "\n\n".join(sections)
    
    def _explain_adverse_events_only(self, adverse_events: List[Dict]) -> str:
        """Generate adverse event section when no target/pathway data available."""
        lines = ["**Reported Adverse Events:**"]
        lines.append(
            "The following adverse events have been reported in post-marketing surveillance, "
            "though the mechanistic basis could not be determined from available target data:"
        )
        
        for event in adverse_events[:10]:
            event_name = event.get("adverse_event", "Unknown")
            frequency = event.get("frequency", "")
            severity = event.get("severity", "")
            
            freq_str = f" ({frequency})" if frequency else ""
            sev_str = f" - {severity}" if severity else ""
            lines.append(f"• **{event_name}**{freq_str}{sev_str}")
        
        return "\n".join(lines)
    
    def _generate_introduction(
        self, drug_name: str, targets: List[Dict]
    ) -> str:
        """Generate introduction section."""
        if targets:
            primary_targets = [t.get("target_name", "Unknown") for t in targets[:3]]
            target_str = ", ".join(primary_targets)
            return (
                f"**{drug_name.title()}** is a pharmaceutical compound that primarily "
                f"interacts with {target_str}. The following analysis explores the "
                f"molecular mechanisms underlying its therapeutic effects and "
                f"potential adverse reactions."
            )
        else:
            return (
                f"**{drug_name.title()}** is a pharmaceutical compound. "
                f"This analysis examines available data on its biological "
                f"activity and associated adverse events."
            )
    
    def _explain_targets(
        self, 
        drug_name: str, 
        targets: List[Dict], 
        proteins: List[Dict]
    ) -> str:
        """Generate target mechanism explanations."""
        lines = ["**Molecular Targets and Mechanisms:**"]
        
        # Create protein lookup
        protein_lookup = {
            p.get("uniprot_id"): p for p in proteins
        }
        
        for target in targets[:5]:  # Limit to top 5 targets
            target_name = target.get("target_name", "Unknown target")
            action_type = target.get("action_type", "")
            mechanism = target.get("mechanism_of_action", "")
            
            action_verb = self.TARGET_FUNCTION_TEMPLATES.get(
                action_type.upper() if action_type else "", "affects"
            )
            
            # Get protein function if available
            uniprot_ids = target.get("uniprot_ids", [])
            protein_function = ""
            for uid in uniprot_ids:
                if uid in protein_lookup:
                    protein_function = protein_lookup[uid].get("function", "")
                    break
            
            line = f"• {drug_name.title()} {action_verb} **{target_name}**"
            
            if mechanism:
                line += f" ({mechanism})"
            
            if protein_function:
                # Truncate long function descriptions
                func_summary = protein_function[:200]
                if len(protein_function) > 200:
                    func_summary += "..."
                line += f". This protein {func_summary.lower()}"
            
            lines.append(line)
        
        return "\n".join(lines)
    
    def _explain_pathways(self, pathways: List[Dict]) -> str:
        """Generate pathway explanation section."""
        lines = ["**Affected Biological Pathways:**"]
        
        for pathway in pathways[:5]:  # Limit to top 5 pathways
            pathway_name = pathway.get("pathway_name", "Unknown pathway")
            description = pathway.get("description", "")
            source = pathway.get("source", "")
            
            line = f"• **{pathway_name}** ({source})"
            
            if description:
                desc_summary = description[:150]
                if len(description) > 150:
                    desc_summary += "..."
                line += f": {desc_summary}"
            
            lines.append(line)
        
        return "\n".join(lines)
    
    def _explain_adverse_mechanisms(
        self,
        targets: List[Dict],
        pathways: List[Dict],
        adverse_events: List[Dict]
    ) -> str:
        """Generate mechanistic explanations for adverse events."""
        lines = ["**Mechanistic Basis for Adverse Events:**"]
        
        # Collect pathway names for matching
        pathway_names = [
            p.get("pathway_name", "").lower() for p in pathways
        ]
        pathway_text = " ".join(pathway_names)
        
        # Collect target names
        target_names = [
            t.get("target_name", "").lower() for t in targets
        ]
        target_text = " ".join(target_names)
        
        combined_context = pathway_text + " " + target_text
        
        # Find mechanistic links for top adverse events
        explained_events = []
        
        for event in adverse_events[:10]:
            event_name = event.get("adverse_event", "")
            event_lower = event_name.lower()
            frequency = event.get("frequency", "")
            
            # Find matching pathway associations
            explanations = []
            for pathway_key, associated_terms in self.PATHWAY_ADVERSE_ASSOCIATIONS.items():
                # Check if pathway is relevant
                if pathway_key in combined_context:
                    # Check if adverse event matches
                    for term in associated_terms:
                        if term in event_lower:
                            explanations.append(
                                f"related to {pathway_key} pathway modulation"
                            )
                            break
            
            if explanations:
                freq_str = f" ({frequency})" if frequency else ""
                explanation = "; ".join(set(explanations[:2]))
                lines.append(
                    f"• **{event_name}**{freq_str}: Likely {explanation}"
                )
                explained_events.append(event_name)
        
        # Add unexplained high-frequency events
        for event in adverse_events[:5]:
            event_name = event.get("adverse_event", "")
            if event_name not in explained_events:
                frequency = event.get("frequency", "")
                if frequency in ["Very Common", "Common"]:
                    freq_str = f" ({frequency})" if frequency else ""
                    lines.append(
                        f"• **{event_name}**{freq_str}: "
                        f"Mechanism requires further investigation"
                    )
        
        if len(lines) == 1:
            lines.append(
                "• No direct mechanistic links could be established "
                "between the identified pathways and reported adverse events. "
                "Further research may be needed."
            )
        
        return "\n".join(lines)
    
    def _generate_clinical_implications(
        self,
        targets: List[Dict],
        adverse_events: List[Dict]
    ) -> Optional[str]:
        """Generate clinical implications section."""
        severe_events = [
            e for e in adverse_events 
            if e.get("severity") == "Severe"
        ]
        
        if not severe_events:
            return None
        
        lines = ["**Clinical Considerations:**"]
        
        severe_names = [e.get("adverse_event", "") for e in severe_events[:5]]
        
        lines.append(
            f"Based on the analysis, healthcare providers should monitor for "
            f"potential serious adverse events including: {', '.join(severe_names)}. "
            f"Patient-specific risk factors should be considered when prescribing."
        )
        
        return "\n".join(lines)
