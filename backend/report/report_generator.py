"""
Scientific Safety Report Generator.

Generates structured scientific reports about drug mechanisms and adverse events.
Supports PDF and Markdown output formats.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import io
import base64

logger = logging.getLogger(__name__)


class SafetyReportGenerator:
    """
    Generates comprehensive scientific safety reports for drug analysis results.
    
    Report sections:
    1. Drug Overview
    2. Chemical Information
    3. Known Molecular Targets
    4. Predicted Molecular Targets
    5. Biological Pathways
    6. Associated Adverse Events
    7. Mechanistic Explanation
    8. Scientific Evidence from Literature
    9. Data Sources & References
    """
    
    def __init__(self):
        """Initialize the report generator."""
        self.report_date = None
    
    def generate_report(
        self,
        drug_data: Dict[str, Any],
        format: str = "pdf"
    ) -> Dict[str, Any]:
        """
        Generate a scientific safety report.
        
        Args:
            drug_data: Complete drug analysis data
            format: Output format ("pdf" or "markdown")
            
        Returns:
            Dictionary with report content and metadata
        """
        self.report_date = datetime.now()
        drug_name = drug_data.get("drug", "Unknown Drug")
        
        logger.info(f"Generating {format.upper()} report for {drug_name}")
        
        if format.lower() == "markdown":
            content = self._generate_markdown(drug_data)
            return {
                "drug_name": drug_name,
                "format": "markdown",
                "filename": f"{drug_name.lower().replace(' ', '_')}_safety_report.md",
                "markdown_content": content,
                "content_base64": None,
                "generated_at": self.report_date.isoformat()
            }
        else:  # PDF
            pdf_bytes = self._generate_pdf(drug_data)
            return {
                "drug_name": drug_name,
                "format": "pdf",
                "filename": f"{drug_name.lower().replace(' ', '_')}_safety_report.pdf",
                "content_base64": base64.b64encode(pdf_bytes).decode('utf-8'),
                "markdown_content": None,
                "generated_at": self.report_date.isoformat()
            }
    
    def _generate_markdown(self, data: Dict[str, Any]) -> str:
        """Generate report in Markdown format."""
        drug_name = data.get("drug", "Unknown Drug")
        
        md = []
        md.append(f"# Drug Safety Report: {drug_name.title()}")
        md.append(f"\n**Generated:** {self.report_date.strftime('%Y-%m-%d %H:%M:%S')}")
        md.append(f"\n**Analysis Status:** {data.get('analysis_status', 'Unknown')}")
        md.append("\n---\n")
        
        # Section 1: Drug Overview
        md.append("## 1. Drug Overview\n")
        md.append(f"**Drug Name:** {drug_name.title()}\n")
        if data.get("pubchem_cid"):
            md.append(f"**PubChem CID:** [{data['pubchem_cid']}](https://pubchem.ncbi.nlm.nih.gov/compound/{data['pubchem_cid']})\n")
        if data.get("chembl_id"):
            md.append(f"**ChEMBL ID:** [{data['chembl_id']}](https://www.ebi.ac.uk/chembl/compound_report_card/{data['chembl_id']}/)\n")
        md.append("\n")
        
        # Section 2: Chemical Information
        md.append("## 2. Chemical Information\n")
        if data.get("smiles"):
            md.append(f"**SMILES Notation:**\n```\n{data['smiles']}\n```\n")
        if data.get("molecular_formula"):
            md.append(f"**Molecular Formula:** {data['molecular_formula']}\n")
        if data.get("molecular_weight"):
            md.append(f"**Molecular Weight:** {data['molecular_weight']:.2f} g/mol\n")
        md.append("\n")
        
        # Section 3: Known Molecular Targets
        targets = data.get("targets", [])
        known_targets = [t for t in targets if t.get("source", "known") == "known"]
        
        md.append("## 3. Known Molecular Targets\n")
        if known_targets:
            md.append(f"*{len(known_targets)} known target(s) identified from ChEMBL database.*\n\n")
            md.append("| Target Name | Target ID | Type | Action | Organism |\n")
            md.append("|-------------|-----------|------|--------|----------|\n")
            for target in known_targets:
                md.append(
                    f"| {target.get('target_name', 'Unknown')} | "
                    f"{target.get('target_id', 'N/A')} | "
                    f"{target.get('target_type', 'N/A')} | "
                    f"{target.get('action_type', 'N/A')} | "
                    f"{target.get('organism', 'N/A')} |\n"
                )
        else:
            md.append("*No known targets found in the database.*\n")
        md.append("\n")
        
        # Section 4: Predicted Molecular Targets
        predicted_targets = [t for t in targets if t.get("source") == "predicted"]
        
        md.append("## 4. Predicted Molecular Targets\n")
        if predicted_targets:
            md.append(f"*{len(predicted_targets)} predicted target(s) from computational analysis.*\n\n")
            md.append("| Target Name | Probability | Type | Organism |\n")
            md.append("|-------------|-------------|------|----------|\n")
            for target in predicted_targets:
                prob = target.get("prediction_probability")
                prob_str = f"{prob:.1%}" if prob else "N/A"
                md.append(
                    f"| {target.get('target_name', 'Unknown')} | "
                    f"{prob_str} | "
                    f"{target.get('target_type', 'N/A')} | "
                    f"{target.get('organism', 'N/A')} |\n"
                )
            md.append("\n> **Note:** Predicted targets are computationally inferred and require experimental validation.\n")
        else:
            md.append("*No predicted targets available.*\n")
        md.append("\n")
        
        # Section 5: Biological Pathways
        pathways = data.get("pathways", [])
        
        md.append("## 5. Biological Pathways\n")
        if pathways:
            md.append(f"*{len(pathways)} biological pathway(s) identified.*\n\n")
            for pathway in pathways:
                md.append(f"### {pathway.get('pathway_name', 'Unknown Pathway')}\n")
                md.append(f"- **ID:** {pathway.get('pathway_id', 'N/A')}\n")
                md.append(f"- **Source:** {pathway.get('source', 'KEGG')}\n")
                if pathway.get("description"):
                    md.append(f"- **Description:** {pathway['description']}\n")
                if pathway.get("url"):
                    md.append(f"- **Reference:** [{pathway['pathway_id']}]({pathway['url']})\n")
                md.append("\n")
        else:
            md.append("*No pathway information available.*\n")
        md.append("\n")
        
        # Section 6: Associated Adverse Events
        adverse_events = data.get("adverse_events", [])
        
        md.append("## 6. Associated Adverse Events\n")
        if adverse_events:
            md.append(f"*{len(adverse_events)} adverse event(s) reported.*\n\n")
            
            # Group by severity
            severe = [e for e in adverse_events if e.get("severity") == "Severe"]
            moderate = [e for e in adverse_events if e.get("severity") == "Moderate"]
            mild = [e for e in adverse_events if e.get("severity") == "Mild"]
            unknown = [e for e in adverse_events if e.get("severity") not in ["Severe", "Moderate", "Mild"]]
            
            if severe:
                md.append("### ⚠️ Severe Adverse Events\n")
                for event in severe:
                    md.append(f"- **{event.get('adverse_event', 'Unknown')}** - {event.get('frequency', 'Frequency unknown')}\n")
                md.append("\n")
            
            if moderate:
                md.append("### ⚡ Moderate Adverse Events\n")
                for event in moderate:
                    md.append(f"- **{event.get('adverse_event', 'Unknown')}** - {event.get('frequency', 'Frequency unknown')}\n")
                md.append("\n")
            
            if mild:
                md.append("### ℹ️ Mild Adverse Events\n")
                for event in mild:
                    md.append(f"- {event.get('adverse_event', 'Unknown')} - {event.get('frequency', 'Frequency unknown')}\n")
                md.append("\n")
            
            if unknown:
                md.append("### Other Adverse Events\n")
                for event in unknown:
                    md.append(f"- {event.get('adverse_event', 'Unknown')}\n")
                md.append("\n")
        else:
            md.append("*No adverse event data available.*\n")
        md.append("\n")
        
        # Section 7: Mechanistic Explanation
        md.append("## 7. Mechanistic Explanation\n")
        summary = data.get("mechanistic_summary", "")
        if summary:
            md.append(f"{summary}\n")
        else:
            md.append("*No mechanistic explanation available.*\n")
        md.append("\n")
        
        # Section 7a: Regulatory Safety Information (Phase 2)
        regulatory = data.get("regulatory_info")
        if regulatory:
            md.append("## 7a. Regulatory Safety Information\n")
            if regulatory.get("boxed_warning"):
                md.append("### ⚠️ Boxed Warning\n")
                md.append(f"> {regulatory['boxed_warning'][:500]}\n\n")
            if regulatory.get("contraindications"):
                md.append("### Contraindications\n")
                md.append(f"{regulatory['contraindications'][:500]}\n\n")
            if regulatory.get("warnings"):
                md.append("### Warnings & Precautions\n")
                md.append(f"{regulatory['warnings'][:500]}\n\n")
            if regulatory.get("drug_interactions"):
                md.append("### Drug Interactions\n")
                md.append(f"{regulatory['drug_interactions'][:500]}\n\n")
        
        # Section 7b: Clinical Trial Adverse Events (Phase 2)
        clinical_trials = data.get("clinical_trials", [])
        if clinical_trials:
            md.append("## 7b. Clinical Trial Data\n")
            md.append(f"*{len(clinical_trials)} clinical trial(s) found.*\n\n")
            md.append("| Trial | Phase | Status | Conditions |\n")
            md.append("|-------|-------|--------|------------|\n")
            for trial in clinical_trials[:10]:
                conditions = ", ".join(trial.get("conditions", [])[:2])
                md.append(
                    f"| [{trial.get('nct_id', 'N/A')}]({trial.get('url', '')}) | "
                    f"{trial.get('phase', 'N/A')} | "
                    f"{trial.get('status', 'N/A')} | "
                    f"{conditions} |\n"
                )
            md.append("\n")
        
        # Section 7c: Signal Strength Analysis (Phase 2)
        confidence = data.get("confidence_summary")
        if confidence:
            md.append("## 7c. Signal Strength Analysis\n")
            md.append(f"- **Average Target Confidence:** {confidence.get('avg_target_confidence', 'N/A')}\n")
            md.append(f"- **Average Pathway Confidence:** {confidence.get('avg_pathway_confidence', 'N/A')}\n")
            md.append(f"- **Average AE Confidence:** {confidence.get('avg_ae_confidence', 'N/A')}\n")
            md.append(f"- **Total Data Sources:** {confidence.get('total_sources', 'N/A')}\n")
            md.append(f"- **Literature Support:** {confidence.get('literature_support', 0)} articles\n")
            md.append("\n")
        
        # Section 8: Scientific Evidence from Literature
        md.append("## 8. Scientific Evidence from Literature\n")
        articles = data.get("scientific_literature", [])
        
        if articles:
            md.append(f"*{len(articles)} relevant scientific article(s) found in PubMed.*\n\n")
            
            for i, article in enumerate(articles[:10], 1):
                md.append(f"### {i}. {article.get('title', 'No title')}\n")
                
                authors = article.get("authors", [])
                if authors:
                    author_str = ", ".join(authors[:3])
                    if len(authors) > 3:
                        author_str += " et al."
                    md.append(f"**Authors:** {author_str}\n")
                
                journal = article.get("journal", "Unknown")
                year = article.get("publication_year", "N/A")
                md.append(f"**Journal:** {journal} ({year})\n")
                
                pmid = article.get("pmid", "")
                url = article.get("url", f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/")
                md.append(f"**PubMed:** [{pmid}]({url})\n")
                
                relevance = article.get("relevance", "")
                if relevance:
                    md.append(f"**Relevance:** {relevance.replace(':', ' - ').replace('_', ' ').title()}\n")
                
                abstract = article.get("abstract", "")
                if abstract:
                    # Truncate abstract for readability
                    abstract_preview = abstract[:500] + "..." if len(abstract) > 500 else abstract
                    md.append(f"\n> {abstract_preview}\n")
                
                md.append("\n")
        else:
            md.append("*No scientific literature found for this drug.*\n")
        md.append("\n")
        
        # Section 9: Data Sources
        md.append("## 9. Data Sources & References\n")
        md.append("This report integrates data from the following sources:\n\n")
        md.append("- **PubChem** - Chemical structure and properties\n")
        md.append("  - https://pubchem.ncbi.nlm.nih.gov/\n")
        md.append("- **ChEMBL** - Drug-target relationships and bioactivity\n")
        md.append("  - https://www.ebi.ac.uk/chembl/\n")
        md.append("- **UniProt** - Protein functional information\n")
        md.append("  - https://www.uniprot.org/\n")
        md.append("- **KEGG** - Biological pathways\n")
        md.append("  - https://www.kegg.jp/\n")
        md.append("- **Reactome** - Pathway enrichment\n")
        md.append("  - https://reactome.org/\n")
        md.append("- **BindingDB** - Binding affinity data\n")
        md.append("  - https://www.bindingdb.org/\n")
        md.append("- **OpenFDA/FAERS** - Adverse event reports\n")
        md.append("  - https://open.fda.gov/\n")
        md.append("- **ClinicalTrials.gov** - Clinical trial data\n")
        md.append("  - https://clinicaltrials.gov/\n")
        md.append("- **DailyMed/FDA** - Drug labeling information\n")
        md.append("  - https://dailymed.nlm.nih.gov/\n")
        md.append("- **STRING** - Protein-protein interactions\n")
        md.append("  - https://string-db.org/\n")
        md.append("- **DisGeNET** - Gene-disease associations\n")
        md.append("  - https://www.disgenet.org/\n")
        md.append("- **SwissTargetPrediction** - Target prediction (if used)\n")
        md.append("  - http://www.swisstargetprediction.ch/\n")
        md.append("- **PubMed** - Scientific literature\n")
        md.append("  - https://pubmed.ncbi.nlm.nih.gov/\n")
        md.append("\n")
        
        # Disclaimer
        md.append("---\n")
        md.append("## Disclaimer\n")
        md.append("*This report is generated for educational and research purposes only. ")
        md.append("It should not be used as a substitute for professional medical advice, ")
        md.append("diagnosis, or treatment. Always consult healthcare professionals for ")
        md.append("medical decisions. The predictions and associations presented are ")
        md.append("computationally derived and may not reflect actual clinical outcomes.*\n")
        
        # Errors/warnings
        errors = data.get("errors", [])
        if errors:
            md.append("\n## Analysis Notes\n")
            md.append("The following data limitations were encountered:\n")
            for error in errors:
                md.append(f"- {error}\n")
        
        return "\n".join(md)
    
    def _generate_pdf(self, data: Dict[str, Any]) -> bytes:
        """Generate report in PDF format using ReportLab."""
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                PageBreak, ListFlowable, ListItem
            )
            from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
            
            return self._generate_pdf_reportlab(data)
            
        except ImportError:
            logger.warning("ReportLab not installed, generating simple PDF")
            return self._generate_simple_pdf(data)
    
    def _generate_pdf_reportlab(self, data: Dict[str, Any]) -> bytes:
        """Generate PDF using ReportLab library."""
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            PageBreak
        )
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
        
        buffer = io.BytesIO()
        drug_name = data.get("drug", "Unknown Drug")
        
        # Create document
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72
        )
        
        # Styles
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            name='TitleCustom',
            parent=styles['Title'],
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor('#2C3E50')
        ))
        styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=styles['Heading1'],
            fontSize=16,
            spaceAfter=12,
            spaceBefore=20,
            textColor=colors.HexColor('#34495E')
        ))
        styles.add(ParagraphStyle(
            name='SubSection',
            parent=styles['Heading2'],
            fontSize=12,
            spaceAfter=8,
            spaceBefore=12,
            textColor=colors.HexColor('#7F8C8D')
        ))
        styles.add(ParagraphStyle(
            name='BodyCustom',
            parent=styles['Normal'],
            fontSize=10,
            spaceAfter=8,
            alignment=TA_JUSTIFY
        ))
        
        # Build content
        story = []
        
        # Title
        story.append(Paragraph(f"Drug Safety Report: {drug_name.title()}", styles['TitleCustom']))
        story.append(Paragraph(
            f"Generated: {self.report_date.strftime('%Y-%m-%d %H:%M:%S')} | Status: {data.get('analysis_status', 'Unknown')}",
            styles['Normal']
        ))
        story.append(Spacer(1, 20))
        
        # Section 1: Drug Overview
        story.append(Paragraph("1. Drug Overview", styles['SectionHeader']))
        overview_data = [
            ["Property", "Value"],
            ["Drug Name", drug_name.title()],
            ["PubChem CID", data.get("pubchem_cid", "N/A")],
            ["ChEMBL ID", data.get("chembl_id", "N/A")],
        ]
        story.append(self._create_table(overview_data))
        story.append(Spacer(1, 12))
        
        # Section 2: Chemical Information
        story.append(Paragraph("2. Chemical Information", styles['SectionHeader']))
        chem_data = [
            ["Property", "Value"],
            ["Molecular Formula", data.get("molecular_formula", "N/A")],
            ["Molecular Weight", f"{data.get('molecular_weight', 'N/A')} g/mol" if data.get('molecular_weight') else "N/A"],
        ]
        story.append(self._create_table(chem_data))
        
        if data.get("smiles"):
            story.append(Spacer(1, 8))
            story.append(Paragraph(f"<b>SMILES:</b> {data['smiles'][:80]}{'...' if len(data.get('smiles', '')) > 80 else ''}", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 3: Known Molecular Targets
        story.append(Paragraph("3. Known Molecular Targets", styles['SectionHeader']))
        targets = data.get("targets", [])
        known_targets = [t for t in targets if t.get("source", "known") == "known"]
        
        if known_targets:
            target_data = [["Target Name", "Type", "Action", "Organism"]]
            for t in known_targets[:10]:
                target_data.append([
                    t.get("target_name", "Unknown")[:30],
                    t.get("target_type", "N/A")[:15],
                    t.get("action_type", "N/A") or "N/A",
                    t.get("organism", "N/A")[:15]
                ])
            story.append(self._create_table(target_data))
        else:
            story.append(Paragraph("No known targets found in the database.", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 4: Predicted Molecular Targets
        story.append(Paragraph("4. Predicted Molecular Targets", styles['SectionHeader']))
        predicted_targets = [t for t in targets if t.get("source") == "predicted"]
        
        if predicted_targets:
            pred_data = [["Target Name", "Probability", "Type"]]
            for t in predicted_targets[:10]:
                prob = t.get("prediction_probability")
                prob_str = f"{prob:.1%}" if prob else "N/A"
                pred_data.append([
                    t.get("target_name", "Unknown")[:35],
                    prob_str,
                    t.get("target_type", "N/A")[:20]
                ])
            story.append(self._create_table(pred_data))
            story.append(Spacer(1, 8))
            story.append(Paragraph(
                "<i>Note: Predicted targets are computationally inferred and require experimental validation.</i>",
                styles['BodyCustom']
            ))
        else:
            story.append(Paragraph("No predicted targets available.", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 5: Biological Pathways
        story.append(Paragraph("5. Biological Pathways", styles['SectionHeader']))
        pathways = data.get("pathways", [])
        
        if pathways:
            pathway_data = [["Pathway Name", "ID", "Source"]]
            for p in pathways[:10]:
                pathway_data.append([
                    p.get("pathway_name", "Unknown")[:40],
                    p.get("pathway_id", "N/A"),
                    p.get("source", "KEGG")
                ])
            story.append(self._create_table(pathway_data))
        else:
            story.append(Paragraph("No pathway information available.", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 6: Adverse Events
        story.append(PageBreak())
        story.append(Paragraph("6. Associated Adverse Events", styles['SectionHeader']))
        adverse_events = data.get("adverse_events", [])
        
        if adverse_events:
            # Group by severity
            for severity, label in [("Severe", "⚠ Severe"), ("Moderate", "Moderate"), ("Mild", "Mild")]:
                events = [e for e in adverse_events if e.get("severity") == severity]
                if events:
                    story.append(Paragraph(f"<b>{label} Events ({len(events)}):</b>", styles['SubSection']))
                    ae_data = [["Adverse Event", "Frequency"]]
                    for e in events[:8]:
                        ae_data.append([
                            e.get("adverse_event", "Unknown")[:40],
                            e.get("frequency", "Unknown")
                        ])
                    story.append(self._create_table(ae_data))
                    story.append(Spacer(1, 8))
        else:
            story.append(Paragraph("No adverse event data available.", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 7: Mechanistic Explanation
        story.append(Paragraph("7. Mechanistic Explanation", styles['SectionHeader']))
        summary = data.get("mechanistic_summary", "")
        if summary:
            # Split into paragraphs
            for para in summary.split('\n\n'):
                if para.strip():
                    story.append(Paragraph(para.strip(), styles['BodyCustom']))
                    story.append(Spacer(1, 6))
        else:
            story.append(Paragraph("No mechanistic explanation available.", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 8: Scientific Evidence from Literature
        story.append(PageBreak())
        story.append(Paragraph("8. Scientific Evidence from Literature", styles['SectionHeader']))
        articles = data.get("scientific_literature", [])
        
        if articles:
            story.append(Paragraph(
                f"<i>{len(articles)} relevant scientific article(s) found in PubMed.</i>",
                styles['BodyCustom']
            ))
            story.append(Spacer(1, 8))
            
            for i, article in enumerate(articles[:8], 1):  # Limit to 8 in PDF
                # Article title
                title = article.get("title", "No title")[:100]
                story.append(Paragraph(f"<b>{i}. {title}</b>", styles['BodyCustom']))
                
                # Authors and journal
                authors = article.get("authors", [])
                author_str = ", ".join(authors[:3])
                if len(authors) > 3:
                    author_str += " et al."
                
                journal = article.get("journal", "Unknown Journal")
                year = article.get("publication_year", "N/A")
                pmid = article.get("pmid", "")
                
                story.append(Paragraph(
                    f"{author_str} - <i>{journal}</i> ({year}) - PMID: {pmid}",
                    styles['BodyCustom']
                ))
                
                # Abstract preview
                abstract = article.get("abstract", "")
                if abstract:
                    abstract_preview = abstract[:300] + "..." if len(abstract) > 300 else abstract
                    story.append(Paragraph(
                        f"<font size='9' color='#666666'>{abstract_preview}</font>",
                        styles['BodyCustom']
                    ))
                
                story.append(Spacer(1, 8))
        else:
            story.append(Paragraph("No scientific literature found for this drug.", styles['BodyCustom']))
        story.append(Spacer(1, 12))
        
        # Section 9: Data Sources
        story.append(Paragraph("9. Data Sources", styles['SectionHeader']))
        sources = [
            "PubChem - Chemical structure and properties (pubchem.ncbi.nlm.nih.gov)",
            "ChEMBL - Drug-target relationships and bioactivity (www.ebi.ac.uk/chembl)",
            "UniProt - Protein functional information (www.uniprot.org)",
            "KEGG - Biological pathways (www.kegg.jp)",
            "Reactome - Pathway enrichment (reactome.org)",
            "BindingDB - Binding affinity data (bindingdb.org)",
            "OpenFDA/FAERS - Adverse event reports (open.fda.gov)",
            "ClinicalTrials.gov - Clinical trial data (clinicaltrials.gov)",
            "DailyMed/FDA - Drug labeling (dailymed.nlm.nih.gov)",
            "STRING - Protein-protein interactions (string-db.org)",
            "DisGeNET - Gene-disease associations (disgenet.org)",
            "PubMed - Scientific literature (pubmed.ncbi.nlm.nih.gov)",
        ]
        for source in sources:
            story.append(Paragraph(f"• {source}", styles['BodyCustom']))
        story.append(Spacer(1, 20))
        
        # Disclaimer
        story.append(Paragraph("Disclaimer", styles['SubSection']))
        story.append(Paragraph(
            "This report is generated for educational and research purposes only. "
            "It should not be used as a substitute for professional medical advice, "
            "diagnosis, or treatment. The predictions and associations presented are "
            "computationally derived and may not reflect actual clinical outcomes.",
            styles['BodyCustom']
        ))
        
        # Build PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
    
    def _create_table(self, data: List[List[str]]) -> "Table":
        """Create a styled table for PDF."""
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle
        from reportlab.lib.units import inch
        
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498DB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ECF0F1')),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#BDC3C7')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 1), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#ECF0F1'), colors.white])
        ]))
        return table
    
    def _generate_simple_pdf(self, data: Dict[str, Any]) -> bytes:
        """Generate a simple text-based PDF when ReportLab is not available."""
        # Generate markdown and convert to bytes
        # This is a fallback - in production, ReportLab should be installed
        markdown_content = self._generate_markdown(data)
        
        # Create a minimal PDF structure
        pdf_content = f"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length {len(markdown_content) + 100} >>
stream
BT
/F1 12 Tf
50 750 Td
(Drug Safety Report - {data.get('drug', 'Unknown')}) Tj
0 -20 Td
(Please install ReportLab for full PDF generation) Tj
0 -20 Td
(pip install reportlab) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000214 00000 n 
trailer
<< /Size 5 /Root 1 0 R >>
startxref
{400 + len(markdown_content)}
%%EOF"""
        
        return pdf_content.encode('utf-8')
