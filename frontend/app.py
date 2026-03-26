"""
Streamlit Frontend for Drug Adverse Mechanism Analyzer.

Provides a user-friendly interface for:
- Drug name input
- Analysis results display
- Predicted targets display
- Interactive network visualization with PyVis
- Downloadable safety reports
- Adverse event exploration
"""

import streamlit as st
import streamlit.components.v1 as components
import requests
import pandas as pd
import networkx as nx
import json
import base64
from typing import Dict, Any, Optional
import plotly.graph_objects as go


# Configuration
API_BASE_URL = "http://localhost:8000/api/v1"

# Page configuration
st.set_page_config(
    page_title="Multimodal Drug Safety Intelligence Platform",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded"
)


def main():
    """Main application entry point."""
    # Header
    st.title("💊 Multimodal Drug Safety Intelligence Platform")
    st.markdown("""
    Comprehensive drug safety analysis integrating **12+ databases** to trace:
    Drug → Targets → Pathways → Protein Networks → Adverse Events → Clinical Evidence → Regulatory Data → Scientific Literature.
    """)
    
    # Sidebar
    with st.sidebar:
        st.header("About")
        st.markdown("""
        This platform analyzes drugs by:
        1. Retrieving chemical structure & classification
        2. Identifying known & predicted targets
        3. Mapping binding affinities
        4. Tracing biological pathways
        5. Detecting safety signals (PRR/ROR)
        6. Querying clinical trial evidence
        7. Extracting regulatory label data
        8. Building protein interaction networks
        9. Identifying disease associations
        10. Scoring confidence across all evidence
        """)
        
        st.header("Example Drugs")
        example_drugs = [
            "ibuprofen", "aspirin", "metformin",
            "atorvastatin", "omeprazole", "sertraline"
        ]
        
        selected_example = st.selectbox(
            "Try an example:",
            ["Select..."] + example_drugs
        )
        
        st.header("Data Sources")
        st.markdown("""
        - [PubChem](https://pubchem.ncbi.nlm.nih.gov/)
        - [ChEMBL](https://www.ebi.ac.uk/chembl/)
        - [UniProt](https://www.uniprot.org/)
        - [KEGG](https://www.kegg.jp/)
        - [OpenFDA](https://open.fda.gov/)
        - [SwissTargetPrediction](http://www.swisstargetprediction.ch/)
        - [PubMed](https://pubmed.ncbi.nlm.nih.gov/)
        - [Reactome](https://reactome.org/)
        - [BindingDB](https://www.bindingdb.org/)
        - [ClinicalTrials.gov](https://clinicaltrials.gov/)
        - [DailyMed / FDA Labels](https://dailymed.nlm.nih.gov/)
        - [STRING](https://string-db.org/)
        - [DisGeNET](https://www.disgenet.org/)
        """)
        
        st.header("Platform Features ✨")
        st.markdown("""
        - **Signal Detection**: PRR/ROR pharmacovigilance metrics
        - **Confidence Scoring**: Multi-factor evidence scoring
        - **Regulatory Intelligence**: FDA label warnings & boxed warnings
        - **Clinical Evidence**: ClinicalTrials.gov integration
        - **Protein Networks**: STRING PPI interactions
        - **Disease Mapping**: DisGeNET gene-disease associations
        - **Safety Reports**: Downloadable PDF/Markdown reports
        """)
    
    # Main content
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Get drug name from input or example selection
        default_value = selected_example if selected_example != "Select..." else ""
        drug_name = st.text_input(
            "Enter drug name:",
            value=default_value,
            placeholder="e.g., ibuprofen",
            help="Enter the name of a drug in English"
        )
    
    with col2:
        st.write("")  # Spacing
        st.write("")
        analyze_button = st.button("🔍 Analyze Drug", type="primary")
    
    # Perform analysis
    if analyze_button and drug_name:
        with st.spinner(f"Analyzing {drug_name}... This may take 30-60 seconds."):
            result = analyze_drug(drug_name)
            
            if result:
                # Store result in session state
                st.session_state['analysis_result'] = result
                st.session_state['drug_name'] = drug_name
                display_results(result)
            else:
                st.error("Analysis failed. Please try again or check if the API is running.")
    
    elif analyze_button and not drug_name:
        st.warning("Please enter a drug name.")
    
    # Display cached results if available
    elif 'analysis_result' in st.session_state:
        display_results(st.session_state['analysis_result'])
    
    # Footer
    st.markdown("---")
    st.markdown(
        "Made with ❤️ for drug safety research. "
        "This tool is for educational and research purposes only."
    )


def analyze_drug(drug_name: str) -> Optional[Dict[str, Any]]:
    """
    Call the API to analyze a drug.
    
    Args:
        drug_name: Name of the drug to analyze
        
    Returns:
        Analysis result dictionary or None on error
    """
    try:
        response = requests.post(
            f"{API_BASE_URL}/analyze-drug",
            json={"drug_name": drug_name},
            timeout=120
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"API Error: {response.status_code} - {response.text}")
            return None
            
    except requests.exceptions.ConnectionError:
        st.error(
            "Could not connect to the API. "
            "Make sure the backend is running on http://localhost:8000"
        )
        return None
    except requests.exceptions.Timeout:
        st.error("Request timed out. The analysis is taking too long.")
        return None
    except Exception as e:
        st.error(f"Error: {str(e)}")
        return None


def display_results(result: Dict[str, Any]):
    """
    Display analysis results in the Streamlit interface.
    
    Args:
        result: Analysis result dictionary
    """
    drug_name = result.get("drug", "Unknown")
    
    # Status indicator
    status = result.get("analysis_status", "unknown")
    if status == "complete":
        st.success(f"✅ Analysis complete for **{drug_name}**")
    elif status == "partial":
        st.warning(f"⚠️ Partial analysis for **{drug_name}** (some data sources unavailable)")
    else:
        st.info(f"ℹ️ Limited data available for **{drug_name}**")
    
    # Display errors if any
    errors = result.get("errors", [])
    if errors:
        with st.expander("⚠️ Data Source Warnings", expanded=False):
            for error in errors:
                st.warning(error)
    
    # Tabs for different sections
    tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9, tab10 = st.tabs([
        "📊 Overview",
        "🎯 Targets",
        "🔗 Pathways",
        "⚠️ Adverse Events",
        "🛡️ Regulatory",
        "🏥 Clinical Trials",
        "📚 Literature",
        "🌐 Network",
        "🔬 Evidence Dashboard",
        "📄 Report"
    ])
    
    with tab1:
        display_overview(result)
    
    with tab2:
        display_targets(result)
    
    with tab3:
        display_pathways(result)
    
    with tab4:
        display_adverse_events(result)
    
    with tab5:
        display_regulatory(result)
    
    with tab6:
        display_clinical_trials(result)
    
    with tab7:
        display_literature(result)
    
    with tab8:
        display_network(result)
    
    with tab9:
        display_evidence_dashboard(result)
    
    with tab10:
        display_report_section(result)


def display_overview(result: Dict[str, Any]):
    """Display overview tab content."""
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Chemical Information")
        
        # Display molecular structure image from PubChem
        pubchem_cid = result.get("pubchem_cid")
        if pubchem_cid:
            structure_url = f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{pubchem_cid}/PNG?image_size=300x300"
            st.image(structure_url, caption="Molecular Structure (PubChem)", width=250)
        
        smiles = result.get("smiles")
        if smiles:
            st.code(smiles, language=None)
            st.caption("SMILES Notation")
        
        # Chemical properties table
        props = {
            "PubChem CID": result.get("pubchem_cid", "N/A"),
            "ChEMBL ID": result.get("chembl_id", "N/A"),
            "Molecular Formula": result.get("molecular_formula", "N/A"),
            "Molecular Weight": f"{result.get('molecular_weight', 'N/A')} g/mol" 
                              if result.get("molecular_weight") else "N/A"
        }
        
        for key, value in props.items():
            st.markdown(f"**{key}:** {value}")
        
        # Drug classification
        classification = result.get("drug_classification")
        if classification:
            st.markdown(f"**Classification:** {classification}")
    
    with col2:
        st.subheader("Analysis Summary")
        
        targets = result.get("targets", [])
        proteins = result.get("proteins", [])
        pathways = result.get("pathways", [])
        adverse_events = result.get("adverse_events", [])
        
        # Separate known and predicted targets
        known_targets = [t for t in targets if t.get("source", "known") == "known"]
        predicted_targets = [t for t in targets if t.get("source") == "predicted"]
        
        metrics_col1, metrics_col2 = st.columns(2)
        with metrics_col1:
            st.metric("Known Targets", len(known_targets))
            st.metric("Predicted Targets", len(predicted_targets))
            st.metric("Clinical Trials", len(result.get("clinical_trials", [])))
        with metrics_col2:
            st.metric("Pathways", len(pathways))
            st.metric("Adverse Events", len(adverse_events))
            st.metric("PPI Interactions", len(result.get("protein_interactions", [])))
        
        # Confidence summary
        confidence = result.get("confidence_summary")
        if confidence:
            st.subheader("Confidence Overview")
            avg = confidence.get("average_confidence", 0)
            st.progress(min(avg, 1.0), text=f"Overall Confidence: {avg:.0%}")
            
            detail_cols = st.columns(3)
            with detail_cols[0]:
                st.metric("Avg Target", f"{confidence.get('avg_target_confidence', 0):.0%}")
            with detail_cols[1]:
                st.metric("Avg Pathway", f"{confidence.get('avg_pathway_confidence', 0):.0%}")
            with detail_cols[2]:
                st.metric("Avg AE", f"{confidence.get('avg_ae_confidence', 0):.0%}")
    
    # Drug description
    description = result.get("drug_description")
    if description:
        st.subheader("Drug Description")
        st.markdown(description)
    
    # Mechanistic Summary
    st.subheader("Mechanistic Summary")
    summary = result.get("mechanistic_summary", "No summary available.")
    
    # Format the summary for better readability
    formatted_summary = format_mechanistic_summary(summary)
    st.markdown(formatted_summary)


def format_mechanistic_summary(summary: str) -> str:
    """Format mechanistic summary for better readability with proper lists and paragraphs."""
    if not summary:
        return "No summary available."
    
    # Split into lines and process
    lines = summary.split('\n')
    formatted_lines = []
    
    for line in lines:
        line = line.strip()
        if not line:
            formatted_lines.append("")
            continue
        
        # Handle bullet points (• or -)
        if line.startswith('•') or line.startswith('-'):
            # Clean up bullet points
            content = line.lstrip('•-').strip()
            formatted_lines.append(f"- {content}")
        # Handle section headers (bold text with **)
        elif line.startswith('**') and line.endswith('**'):
            formatted_lines.append(f"\n### {line.strip('*')}\n")
        elif line.startswith('**') and ':**' in line:
            # Section header with colon
            formatted_lines.append(f"\n**{line}**\n")
        else:
            # Regular paragraph
            formatted_lines.append(line)
    
    return '\n'.join(formatted_lines)


def display_targets(result: Dict[str, Any]):
    """Display targets tab with known and predicted targets in SwissTargetPrediction format."""
    targets = result.get("targets", [])
    proteins = result.get("proteins", [])
    
    # Separate known and predicted targets
    known_targets = [t for t in targets if t.get("source", "known") == "known"]
    predicted_targets = [t for t in targets if t.get("source") == "predicted"]
    
    # Known Targets Section
    st.subheader("🎯 Known Molecular Targets")
    st.caption("Targets from ChEMBL database with experimental evidence")
    
    if known_targets:
        known_data = []
        for target in known_targets:
            row = {
                "Target": target.get("target_name", "Unknown")[:40],
                "Common Name": target.get("common_name", "-"),
                "UniProt ID": target.get("uniprot_id", "-"),
                "ChEMBL ID": target.get("target_id", "-"),
                "Target Class": target.get("target_type", "-"),
                "Action": target.get("action_type", "-"),
            }
            affinity = target.get("binding_affinity")
            if affinity is not None:
                row["Affinity (nM)"] = f"{affinity:.1f}"
                row["Affinity Type"] = target.get("affinity_type", "-")
                row["Affinity Class"] = target.get("affinity_classification", "-")
            conf = target.get("confidence_score")
            if conf is not None:
                row["Confidence"] = f"{conf:.0%}"
            sources = target.get("data_sources", [])
            if sources:
                row["Sources"] = ", ".join(sources)
            known_data.append(row)
        df_known = pd.DataFrame(known_data)
        st.dataframe(df_known, hide_index=True)
    else:
        st.info("No known targets found for this drug.")
    
    # Predicted Targets Section - SwissTargetPrediction Style Table
    st.subheader("🔮 Predicted Molecular Targets")
    st.caption("Computationally predicted targets (compatible with SwissTargetPrediction format)")
    
    if predicted_targets:
        # Create DataFrame for predicted targets
        pred_data = []
        for target in predicted_targets:
            prob = target.get("prediction_probability", 0)
            row = {
                "Target": target.get("target_name", "Unknown")[:45],
                "Common Name": target.get("common_name", "-"),
                "UniProt ID": target.get("uniprot_id", "-"),
                "ChEMBL ID": target.get("target_id") or target.get("chembl_id", "-"),
                "Target Class": target.get("target_type", "-"),
                "Probability": prob,
            }
            conf = target.get("confidence_score")
            if conf is not None:
                row["Confidence"] = conf
            pred_data.append(row)
        
        df_pred = pd.DataFrame(pred_data)
        
        # Sort by probability
        df_pred = df_pred.sort_values("Probability", ascending=False)
        
        # Style the probability column with color gradient
        def color_probability(val):
            if isinstance(val, (int, float)):
                if val >= 0.8:
                    return 'background-color: #4CAF50; color: white'  # Green
                elif val >= 0.6:
                    return 'background-color: #8BC34A; color: black'  # Light green
                elif val >= 0.4:
                    return 'background-color: #FFC107; color: black'  # Yellow
                elif val >= 0.2:
                    return 'background-color: #FF9800; color: black'  # Orange
                else:
                    return 'background-color: #f44336; color: white'  # Red
            return ''
        
        # Format probability as percentage
        df_display = df_pred.copy()
        df_display["Probability"] = df_pred["Probability"].apply(lambda x: f"{x:.1%}" if pd.notna(x) else "-")
        
        # Apply styling
        styled_df = df_pred.style.map(
            color_probability, subset=["Probability"]
        ).format({"Probability": "{:.1%}"})
        
        st.dataframe(styled_df, hide_index=True)
        
        # Summary stats
        col1, col2, col3 = st.columns(3)
        with col1:
            high_conf = len([t for t in predicted_targets if (t.get("prediction_probability") or 0) >= 0.6])
            st.metric("High Confidence (≥60%)", high_conf)
        with col2:
            med_conf = len([t for t in predicted_targets if 0.4 <= (t.get("prediction_probability") or 0) < 0.6])
            st.metric("Medium Confidence (40-60%)", med_conf)
        with col3:
            low_conf = len([t for t in predicted_targets if (t.get("prediction_probability") or 0) < 0.4])
            st.metric("Lower Confidence (<40%)", low_conf)
        
        # Download option
        csv = df_display.to_csv(index=False)
        st.download_button(
            label="📥 Download Predicted Targets (CSV)",
            data=csv,
            file_name=f"{result.get('drug', 'drug')}_predicted_targets.csv",
            mime="text/csv"
        )
        
        st.info("⚠️ Predicted targets require experimental validation. Probability indicates computational confidence based on chemical structure similarity.")
    else:
        st.warning("No predicted targets available. Ensure SMILES structure is available for prediction.")
    
    # Protein Information
    st.subheader("🧬 Protein Information")
    
    if proteins:
        # Remove duplicates based on uniprot_id
        seen_ids = set()
        unique_proteins = []
        for p in proteins:
            uid = p.get("uniprot_id", "")
            if uid and uid not in seen_ids:
                seen_ids.add(uid)
                unique_proteins.append(p)
        
        for protein in unique_proteins:
            protein_name = protein.get("protein_name", "Unknown Protein")
            with st.expander(f"**{protein_name}**"):
                col1, col2 = st.columns([1, 2])
                
                with col1:
                    uniprot_id = protein.get('uniprot_id', 'N/A')
                    st.markdown(f"**UniProt ID:** [{uniprot_id}](https://www.uniprot.org/uniprotkb/{uniprot_id})")
                    st.markdown(f"**Gene:** {protein.get('gene_name', 'N/A')}")
                    
                    location = protein.get("subcellular_location")
                    if location:
                        st.markdown(f"**Location:** {location}")
                
                with col2:
                    function = protein.get("function")
                    if function:
                        st.markdown("**Function:**")
                        # Show full function text in a scrollable container
                        st.markdown(f"<div style='max-height: 200px; overflow-y: auto; padding: 10px; background-color: #f0f2f6; border-radius: 5px; font-size: 0.9em;'>{function}</div>", unsafe_allow_html=True)
                
                disease = protein.get("involvement_in_disease")
                if disease:
                    st.markdown(f"**Disease Association:** {disease}")
    else:
        st.info("No protein information available.")


def display_pathways(result: Dict[str, Any]):
    """Display pathways tab content with full text visibility."""
    st.subheader("🔗 Biological Pathways")
    
    pathways = result.get("pathways", [])
    
    if pathways:
        # Summary metrics
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Pathways", len(pathways))
        with col2:
            sources = set(p.get("source", "Unknown") for p in pathways)
            st.metric("Data Sources", ", ".join(sources))
        
        st.markdown("---")
        
        # Display pathways as expandable cards instead of truncated table
        for i, pathway in enumerate(pathways):
            pathway_name = pathway.get("pathway_name", "Unknown Pathway")
            pathway_id = pathway.get("pathway_id", "N/A")
            source = pathway.get("source", "N/A")
            description = pathway.get("description", "")
            url = pathway.get("url", "")
            
            with st.expander(f"**{pathway_name}** ({pathway_id})", expanded=(i < 3)):
                col1, col2 = st.columns([1, 3])
                
                with col1:
                    st.markdown(f"**ID:** `{pathway_id}`")
                    st.markdown(f"**Source:** {source}")
                    if url:
                        st.markdown(f"[🔗 View in {source}]({url})")
                
                with col2:
                    if description:
                        st.markdown("**Description:**")
                        st.markdown(f"<div style='padding: 10px; background-color: #f8f9fa; border-radius: 5px; border-left: 3px solid #4CAF50;'>{description}</div>", unsafe_allow_html=True)
                    else:
                        st.markdown("_No description available_")
        
        # Also provide a simple table view option
        with st.expander("📊 View as Table"):
            pathway_data = []
            for p in pathways:
                pathway_data.append({
                    "Pathway Name": p.get("pathway_name", "Unknown"),
                    "ID": p.get("pathway_id", "N/A"),
                    "Source": p.get("source", "N/A"),
                })
            df = pd.DataFrame(pathway_data)
            st.dataframe(df, hide_index=True)
    else:
        st.info("No pathway information available.")


def display_adverse_events(result: Dict[str, Any]):
    """Display adverse events tab content with signal detection."""
    st.subheader("⚠️ Adverse Drug Reactions")
    
    adverse_events = result.get("adverse_events", [])
    
    if adverse_events:
        # Summary statistics
        col1, col2, col3, col4 = st.columns(4)
        
        severity_counts = {}
        signal_counts = {"strong_signal": 0, "moderate_signal": 0, "weak_signal": 0}
        for event in adverse_events:
            sev = event.get("severity", "Unknown")
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
            sig = event.get("signal_strength", "")
            if sig in signal_counts:
                signal_counts[sig] += 1
        
        with col1:
            st.metric("Severe", severity_counts.get("Severe", 0))
        with col2:
            st.metric("Moderate", severity_counts.get("Moderate", 0))
        with col3:
            st.metric("Mild", severity_counts.get("Mild", 0))
        with col4:
            st.metric("Strong Signals", signal_counts["strong_signal"])
        
        # Filters
        filter_col1, filter_col2 = st.columns(2)
        with filter_col1:
            severity_filter = st.multiselect(
                "Filter by severity:",
                ["Severe", "Moderate", "Mild"],
                default=["Severe", "Moderate", "Mild"]
            )
        with filter_col2:
            source_options = list(set(e.get("data_source", "Unknown") for e in adverse_events if e.get("data_source")))
            source_filter = st.multiselect(
                "Filter by source:",
                source_options,
                default=source_options
            ) if source_options else None
        
        # Create DataFrame
        event_data = []
        for event in adverse_events:
            sev_match = event.get("severity") in severity_filter
            src_match = source_filter is None or event.get("data_source") in source_filter
            if sev_match and src_match:
                row = {
                    "Adverse Event": event.get("adverse_event", "Unknown"),
                    "Frequency": event.get("frequency", "N/A"),
                    "Severity": event.get("severity", "N/A"),
                }
                if event.get("data_source"):
                    row["Source"] = event["data_source"]
                if event.get("report_count") is not None:
                    row["Reports"] = event["report_count"]
                if event.get("prr") is not None:
                    row["PRR"] = f"{event['prr']:.2f}"
                if event.get("ror") is not None:
                    row["ROR"] = f"{event['ror']:.2f}"
                if event.get("signal_strength"):
                    row["Signal"] = event["signal_strength"]
                if event.get("confidence_score") is not None:
                    row["Confidence"] = f"{event['confidence_score']:.0%}"
                event_data.append(row)
        
        if event_data:
            df = pd.DataFrame(event_data)
            
            # Color coding for severity
            def color_severity(val):
                if val == "Severe":
                    return "background-color: #ffcccc"
                elif val == "Moderate":
                    return "background-color: #fff3cd"
                elif val == "Mild":
                    return "background-color: #d4edda"
                return ""
            
            styled_df = df.style.map(
                color_severity, subset=["Severity"]
            )
            
            st.dataframe(styled_df)
        else:
            st.info("No events match the selected filters.")
        
        # Signal detection summary
        signal_data = result.get("signal_detection")
        if signal_data:
            st.subheader("📡 Signal Detection Summary")
            sig_col1, sig_col2, sig_col3 = st.columns(3)
            with sig_col1:
                st.metric("Strong Signals", signal_data.get("strong_signals", 0))
            with sig_col2:
                st.metric("Moderate Signals", signal_data.get("moderate_signals", 0))
            with sig_col3:
                st.metric("Events Analyzed", signal_data.get("total_events_analyzed", len(adverse_events)))
    else:
        st.info("No adverse event data available.")


def display_literature(result: Dict[str, Any]):
    """Display scientific literature from PubMed."""
    st.subheader("📚 Scientific Evidence from Literature")
    st.markdown("""
    Relevant scientific publications from PubMed supporting the mechanistic analysis.
    Articles are retrieved based on:
    - Drug and adverse effects
    - Drug and molecular targets
    - Drug and biological pathways
    """)
    
    articles = result.get("scientific_literature", [])
    
    if articles:
        st.success(f"Found **{len(articles)}** relevant scientific article(s)")
        
        # Group by relevance category
        categories = {}
        for article in articles:
            relevance = article.get("relevance", "general")
            if relevance not in categories:
                categories[relevance] = []
            categories[relevance].append(article)
        
        # Display articles by category
        for category, cat_articles in categories.items():
            # Format category name
            cat_display = category.replace("_", " ").replace(":", " - ").title()
            
            with st.expander(f"📖 {cat_display} ({len(cat_articles)} articles)", expanded=True):
                for i, article in enumerate(cat_articles, 1):
                    # Article card
                    st.markdown(f"""
                    <div style="
                        padding: 15px; 
                        margin: 10px 0; 
                        background-color: #f8f9fa; 
                        border-radius: 8px; 
                        border-left: 4px solid #007bff;
                    ">
                        <h4 style="margin: 0 0 10px 0; color: #333;">
                            {article.get('title', 'No title')}
                        </h4>
                    """, unsafe_allow_html=True)
                    
                    # Authors
                    authors = article.get("authors", [])
                    if authors:
                        author_str = ", ".join(authors[:3])
                        if len(authors) > 3:
                            author_str += " et al."
                        st.markdown(f"**Authors:** {author_str}")
                    
                    # Journal and year
                    journal = article.get("journal", "Unknown Journal")
                    year = article.get("publication_year", "N/A")
                    st.markdown(f"**Journal:** *{journal}* ({year})")
                    
                    # PubMed link
                    pmid = article.get("pmid", "")
                    url = article.get("url", f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/")
                    st.markdown(f"**PubMed ID:** [{pmid}]({url})")
                    
                    # Abstract preview
                    abstract = article.get("abstract", "")
                    if abstract:
                        # Truncate if too long
                        if len(abstract) > 500:
                            abstract_preview = abstract[:500] + "..."
                        else:
                            abstract_preview = abstract
                        
                        with st.container():
                            st.markdown("**Abstract:**")
                            st.markdown(f"""
                            <div style="
                                padding: 10px; 
                                background-color: #ffffff; 
                                border-radius: 5px; 
                                font-size: 0.9em;
                                color: #555;
                                max-height: 150px;
                                overflow-y: auto;
                            ">
                                {abstract_preview}
                            </div>
                            """, unsafe_allow_html=True)
                    
                    st.markdown("</div>", unsafe_allow_html=True)
                    st.markdown("---")
        
        # Quick reference table
        with st.expander("📊 View as Table"):
            table_data = []
            for article in articles:
                authors = article.get("authors", [])
                author_str = authors[0] + " et al." if len(authors) > 1 else (authors[0] if authors else "Unknown")
                table_data.append({
                    "Title": article.get("title", "No title")[:80] + "..." if len(article.get("title", "")) > 80 else article.get("title", "No title"),
                    "Authors": author_str,
                    "Journal": article.get("journal", "Unknown"),
                    "Year": article.get("publication_year", "N/A"),
                    "PMID": article.get("pmid", "N/A")
                })
            
            df = pd.DataFrame(table_data)
            st.dataframe(df, hide_index=True, use_container_width=True)
    else:
        st.info("No scientific literature found for this drug.")
        st.markdown("""
        **Tips:**
        - Try a more common drug name
        - Check the drug spelling
        - Some newer drugs may have limited literature
        """)
        
        # Option to search manually
        drug_name = result.get("drug", "")
        if drug_name:
            pubmed_search_url = f"https://pubmed.ncbi.nlm.nih.gov/?term={drug_name}+adverse+effects"
            st.markdown(f"[🔍 Search PubMed directly for '{drug_name}']({pubmed_search_url})")


def display_network(result: Dict[str, Any]):
    """Display interactive network visualization."""
    st.subheader("🌐 Pharmacological Network")
    st.markdown("""
    Interactive visualization showing relationships between:
    - **Drug** (red diamond) → **Targets** (teal circles)
    - **Targets** → **Proteins** (blue) → **Pathways** (green squares)
    - **Pathways** → **Adverse Events** (yellow/red triangles)
    - **PPI Partners** (purple dots) — protein-protein interactions from STRING
    - **Diseases** (pink stars) — disease associations from DisGeNET
    
    *Dashed lines indicate predicted relationships.*
    """)
    
    drug_name = result.get("drug", "Drug")
    
    # Try to get PyVis visualization from API
    try:
        response = requests.post(
            f"{API_BASE_URL}/generate-network",
            json={"drug_name": drug_name},
            timeout=60
        )
        
        if response.status_code == 200:
            network_data = response.json()
            html_viz = network_data.get("html_visualization")
            stats = network_data.get("stats", {})
            
            # Display stats
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Nodes", stats.get("total_nodes", 0))
            with col2:
                st.metric("Total Edges", stats.get("total_edges", 0))
            with col3:
                st.metric("Network Density", f"{stats.get('density', 0):.3f}")
            with col4:
                node_counts = stats.get("node_counts", {})
                st.metric("Drug Targets", node_counts.get("target", 0))
            
            # Display interactive visualization
            if html_viz:
                components.html(html_viz, height=650, scrolling=True)
                
                # Download button
                st.download_button(
                    label="📥 Download Network HTML",
                    data=html_viz,
                    file_name=f"{drug_name}_network.html",
                    mime="text/html"
                )
            else:
                # Fallback to Plotly visualization
                display_fallback_network(result)
        else:
            st.warning("Could not load interactive network. Showing simplified view.")
            display_fallback_network(result)
            
    except Exception as e:
        st.warning(f"Network API unavailable. Showing simplified visualization.")
        display_fallback_network(result)
    
    # Network analytics
    analytics = result.get("network_analytics")
    if analytics:
        st.subheader("📈 Network Analytics")
        col1, col2 = st.columns(2)
        with col1:
            key_nodes = analytics.get("key_nodes", [])
            if key_nodes:
                st.markdown("**Most Central Nodes:**")
                for node in key_nodes[:10]:
                    name = node.get("node", "?")
                    score = node.get("centrality", 0)
                    st.markdown(f"- **{name}** (centrality: {score:.3f})")
        with col2:
            degree = analytics.get("degree_centrality", {})
            if degree:
                top_degree = sorted(degree.items(), key=lambda x: x[1], reverse=True)[:10]
                st.markdown("**Degree Centrality (Top 10):**")
                for name, score in top_degree:
                    st.markdown(f"- **{name}**: {score:.3f}")
    
    # Protein interactions summary
    ppi = result.get("protein_interactions", [])
    if ppi:
        st.subheader("🔗 Protein-Protein Interactions (STRING)")
        ppi_data = []
        for interaction in ppi[:20]:
            ppi_data.append({
                "Protein A": interaction.get("protein_a", "N/A"),
                "Protein B": interaction.get("protein_b", "N/A"),
                "Score": f"{interaction.get('score', 0):.3f}" if interaction.get("score") else "N/A",
            })
        st.dataframe(pd.DataFrame(ppi_data), hide_index=True)


def display_fallback_network(result: Dict[str, Any]):
    """Display network visualization using Plotly as fallback."""
    drug_name = result.get("drug", "Drug")
    targets = result.get("targets", [])
    pathways = result.get("pathways", [])
    adverse_events = result.get("adverse_events", [])
    
    if not targets and not pathways:
        st.info("Not enough data to generate network visualization.")
        return
    
    # Build network
    G = nx.Graph()
    
    # Add drug node
    G.add_node(drug_name, node_type="drug")
    
    # Add target nodes
    for target in targets[:10]:
        target_name = target.get("target_name", "Unknown")[:30]
        is_predicted = target.get("source") == "predicted"
        G.add_node(target_name, node_type="target_predicted" if is_predicted else "target")
        G.add_edge(drug_name, target_name)
    
    # Add pathway nodes
    for pathway in pathways[:8]:
        pathway_name = pathway.get("pathway_name", "Unknown")[:30]
        G.add_node(pathway_name, node_type="pathway")
        
        # Connect pathways to targets
        for target in targets[:5]:
            target_name = target.get("target_name", "Unknown")[:30]
            if target_name in G.nodes():
                G.add_edge(target_name, pathway_name)
                break
    
    # Add adverse event nodes
    for event in adverse_events[:6]:
        event_name = event.get("adverse_event", "Unknown")[:25]
        G.add_node(event_name, node_type="adverse_event")
        G.add_edge(drug_name, event_name)
    
    # Create visualization using Plotly
    pos = nx.spring_layout(G, k=2, iterations=50)
    
    # Create edge trace
    edge_x = []
    edge_y = []
    for edge in G.edges():
        x0, y0 = pos[edge[0]]
        x1, y1 = pos[edge[1]]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])
    
    edge_trace = go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=1, color='#888'),
        hoverinfo='none',
        mode='lines'
    )
    
    # Create node traces by type
    node_traces = []
    
    colors = {
        "drug": "#FF6B6B",
        "target": "#4ECDC4",
        "target_predicted": "#FFA07A",
        "pathway": "#45B7D1",
        "adverse_event": "#FFEAA7"
    }
    symbols = {
        "drug": "diamond",
        "target": "circle",
        "target_predicted": "circle",
        "pathway": "square",
        "adverse_event": "triangle-up"
    }
    
    for node_type, color in colors.items():
        node_x = []
        node_y = []
        node_text = []
        
        for node in G.nodes():
            if G.nodes[node].get("node_type") == node_type:
                x, y = pos[node]
                node_x.append(x)
                node_y.append(y)
                node_text.append(node)
        
        if node_x:
            trace = go.Scatter(
                x=node_x, y=node_y,
                mode='markers+text',
                hoverinfo='text',
                text=node_text,
                textposition="top center",
                name=node_type.replace("_", " ").title(),
                marker=dict(
                    color=color,
                    size=20 if node_type == "drug" else 15,
                    symbol=symbols.get(node_type, "circle"),
                    line=dict(width=2, color='white')
                )
            )
            node_traces.append(trace)
    
    # Create figure
    fig = go.Figure(
        data=[edge_trace] + node_traces,
        layout=go.Layout(
            title=dict(
                text=f"Drug-Target-Pathway Network for {drug_name}",
                font=dict(size=16)
            ),
            showlegend=True,
            hovermode='closest',
            margin=dict(b=20, l=5, r=5, t=40),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            height=500
        )
    )
    
    st.plotly_chart(fig)
    
    # Legend
    st.markdown("""
    **Legend:**
    - 🔴 Drug | 🟢 Known Target | 🟠 Predicted Target | 🔵 Pathway | 🟡 Adverse Event
    """)


def display_regulatory(result: Dict[str, Any]):
    """Display regulatory safety information from FDA labels."""
    st.subheader("🛡️ Regulatory Safety Information")
    
    reg = result.get("regulatory_info")
    if not reg:
        st.info("No regulatory label data available for this drug.")
        return
    
    # Boxed warning (most critical)
    boxed = reg.get("boxed_warning")
    if boxed:
        st.error("⬛ **BOXED WARNING (Black Box)**")
        st.markdown(f"""
        <div style="padding: 15px; background-color: #fff0f0; border: 3px solid #d32f2f; 
                    border-radius: 8px; margin-bottom: 15px;">
            {boxed[:2000]}
        </div>
        """, unsafe_allow_html=True)
    
    # Contraindications
    contras = reg.get("contraindications")
    if contras:
        with st.expander("🚫 Contraindications", expanded=True):
            st.markdown(contras[:3000])
    
    # Warnings
    warnings_text = reg.get("warnings")
    if warnings_text:
        with st.expander("⚠️ Warnings and Precautions", expanded=False):
            st.markdown(warnings_text[:3000])
    
    # Drug interactions
    interactions = reg.get("drug_interactions")
    if interactions:
        with st.expander("💊 Drug Interactions", expanded=False):
            st.markdown(interactions[:3000])
    
    # Adverse reactions from label
    adverse = reg.get("adverse_reactions")
    if adverse:
        with st.expander("📋 Adverse Reactions (Label)", expanded=False):
            st.markdown(adverse[:3000])


def display_clinical_trials(result: Dict[str, Any]):
    """Display clinical trial data from ClinicalTrials.gov."""
    st.subheader("🏥 Clinical Trial Evidence")
    
    trials = result.get("clinical_trials", [])
    if not trials:
        st.info("No clinical trial data available for this drug.")
        return
    
    st.success(f"Found **{len(trials)}** clinical trial(s)")
    
    # Phase distribution
    phases = {}
    statuses = {}
    for trial in trials:
        phase = trial.get("phase", "Unknown")
        phases[phase] = phases.get(phase, 0) + 1
        status = trial.get("status", "Unknown")
        statuses[status] = statuses.get(status, 0) + 1
    
    col1, col2 = st.columns(2)
    with col1:
        if phases:
            fig_phase = go.Figure(data=[go.Pie(
                labels=list(phases.keys()),
                values=list(phases.values()),
                hole=0.4
            )])
            fig_phase.update_layout(title="Trial Phase Distribution", height=300, margin=dict(t=40, b=20))
            st.plotly_chart(fig_phase, use_container_width=True)
    
    with col2:
        if statuses:
            fig_status = go.Figure(data=[go.Bar(
                x=list(statuses.keys()),
                y=list(statuses.values()),
                marker_color="#4ECDC4"
            )])
            fig_status.update_layout(title="Trial Status Distribution", height=300, margin=dict(t=40, b=20))
            st.plotly_chart(fig_status, use_container_width=True)
    
    # Trials table
    trial_data = []
    for trial in trials:
        trial_data.append({
            "NCT ID": trial.get("nct_id", "N/A"),
            "Title": (trial.get("title", "N/A") or "N/A")[:80],
            "Phase": trial.get("phase", "N/A"),
            "Status": trial.get("status", "N/A"),
            "Enrollment": trial.get("enrollment", "N/A"),
            "Start": trial.get("start_date", "N/A"),
        })
    
    df = pd.DataFrame(trial_data)
    st.dataframe(df, hide_index=True, use_container_width=True)
    
    # Expandable details
    for trial in trials[:10]:
        nct = trial.get("nct_id", "Unknown")
        title = trial.get("title", "No title")
        with st.expander(f"**{nct}** — {(title or '')[:60]}"):
            st.markdown(f"**Phase:** {trial.get('phase', 'N/A')}")
            st.markdown(f"**Status:** {trial.get('status', 'N/A')}")
            st.markdown(f"**Enrollment:** {trial.get('enrollment', 'N/A')}")
            conditions = trial.get("conditions", [])
            if conditions:
                st.markdown(f"**Conditions:** {', '.join(str(c) for c in conditions[:5])}")
            interventions = trial.get("interventions", [])
            if interventions:
                st.markdown(f"**Interventions:** {', '.join(str(i) for i in interventions[:5])}")


def display_evidence_dashboard(result: Dict[str, Any]):
    """Display evidence dashboard with confidence scoring and signal summary."""
    st.subheader("🔬 Evidence Dashboard")
    
    # Confidence summary
    confidence = result.get("confidence_summary")
    if confidence:
        st.markdown("### Confidence Scoring")
        st.markdown("""
        Multi-factor confidence scores computed from database support, binding affinity,
        literature evidence, signal strength, and prediction confidence.
        """)
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            avg = confidence.get("average_confidence", 0)
            st.metric("Overall", f"{avg:.0%}")
        with col2:
            st.metric("Targets", f"{confidence.get('avg_target_confidence', 0):.0%}")
        with col3:
            st.metric("Pathways", f"{confidence.get('avg_pathway_confidence', 0):.0%}")
        with col4:
            st.metric("Adverse Events", f"{confidence.get('avg_ae_confidence', 0):.0%}")
        
        # Confidence bar chart for targets
        targets = result.get("targets", [])
        scored_targets = [t for t in targets if t.get("confidence_score") is not None]
        if scored_targets:
            sorted_targets = sorted(scored_targets, key=lambda t: t.get("confidence_score", 0), reverse=True)[:15]
            names = [t.get("common_name") or t.get("target_name", "?")[:20] for t in sorted_targets]
            scores = [t.get("confidence_score", 0) for t in sorted_targets]
            colors = ["#4CAF50" if s >= 0.7 else "#FFC107" if s >= 0.4 else "#f44336" for s in scores]
            
            fig = go.Figure(data=[go.Bar(
                x=scores, y=names, orientation="h",
                marker_color=colors
            )])
            fig.update_layout(
                title="Target Confidence Scores",
                xaxis_title="Confidence", yaxis_title="",
                height=max(300, len(names) * 30),
                margin=dict(l=150, t=40, b=40),
                yaxis=dict(autorange="reversed")
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Confidence scoring data not available.")
    
    # Signal detection
    signal = result.get("signal_detection")
    if signal:
        st.markdown("### Pharmacovigilance Signal Detection")
        sig_col1, sig_col2, sig_col3 = st.columns(3)
        with sig_col1:
            st.metric("Strong Signals", signal.get("strong_signals", 0))
        with sig_col2:
            st.metric("Moderate Signals", signal.get("moderate_signals", 0))
        with sig_col3:
            st.metric("Total Analyzed", signal.get("total_events_analyzed", 0))
        
        signals_list = signal.get("signals", [])
        if signals_list:
            sig_data = []
            for s in signals_list:
                sig_data.append({
                    "Adverse Event": s.get("adverse_event", "Unknown"),
                    "PRR": f"{s.get('prr', 0):.2f}" if s.get("prr") else "N/A",
                    "ROR": f"{s.get('ror', 0):.2f}" if s.get("ror") else "N/A",
                    "Signal": s.get("signal_strength", "N/A"),
                    "Reports": s.get("report_count", "N/A"),
                })
            st.dataframe(pd.DataFrame(sig_data), hide_index=True)
    
    # Data source coverage
    st.markdown("### Data Source Coverage")
    source_items = {
        "PubChem": bool(result.get("pubchem_cid")),
        "ChEMBL": bool(result.get("chembl_id")),
        "Targets": bool(result.get("targets")),
        "Pathways": bool(result.get("pathways")),
        "Adverse Events": bool(result.get("adverse_events")),
        "Regulatory Info": bool(result.get("regulatory_info")),
        "Clinical Trials": bool(result.get("clinical_trials")),
        "PPI Interactions": bool(result.get("protein_interactions")),
        "Disease Associations": bool(result.get("disease_associations")),
        "Literature": bool(result.get("scientific_literature")),
    }
    
    available = sum(1 for v in source_items.values() if v)
    st.progress(available / len(source_items), text=f"{available}/{len(source_items)} data sources populated")
    
    coverage_cols = st.columns(5)
    for i, (name, present) in enumerate(source_items.items()):
        with coverage_cols[i % 5]:
            icon = "✅" if present else "❌"
            st.markdown(f"{icon} {name}")
    
    # Disease associations
    diseases = result.get("disease_associations", [])
    if diseases:
        st.markdown("### Disease Associations (DisGeNET)")
        disease_data = []
        for d in diseases[:20]:
            disease_data.append({
                "Disease": d.get("disease_name", "Unknown"),
                "Gene": d.get("gene_symbol", "N/A"),
                "Score": f"{d.get('score', 0):.3f}" if d.get("score") else "N/A",
                "Source": d.get("source", "N/A"),
            })
        st.dataframe(pd.DataFrame(disease_data), hide_index=True)


def display_report_section(result: Dict[str, Any]):
    """Display report generation section."""
    st.subheader("📄 Safety Report Generation")
    st.markdown("""
    Generate a comprehensive scientific safety report including:
    - Drug overview and chemical classification
    - Known and predicted molecular targets with confidence scores
    - Biological pathways (KEGG + Reactome)
    - Associated adverse events with signal detection metrics
    - Regulatory safety information (FDA labels)
    - Clinical trial evidence
    - Mechanistic explanation
    - Data sources and references (12+ databases)
    """)
    
    drug_name = result.get("drug", "Unknown")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### PDF Report")
        st.caption("Professional formatted report suitable for printing")
        
        if st.button("📥 Generate PDF Report", key="pdf_btn"):
            with st.spinner("Generating PDF report..."):
                try:
                    response = requests.post(
                        f"{API_BASE_URL}/generate-report",
                        json={"drug_name": drug_name, "format": "pdf"},
                        timeout=60
                    )
                    
                    if response.status_code == 200:
                        report_data = response.json()
                        pdf_content = base64.b64decode(report_data["content_base64"])
                        
                        st.download_button(
                            label="⬇️ Download PDF",
                            data=pdf_content,
                            file_name=report_data["filename"],
                            mime="application/pdf"
                        )
                        st.success("PDF report ready for download!")
                    else:
                        st.error(f"Failed to generate PDF: {response.text}")
                except Exception as e:
                    st.error(f"Error generating PDF: {e}")
    
    with col2:
        st.markdown("### Markdown Report")
        st.caption("Text-based report for documentation and sharing")
        
        if st.button("📥 Generate Markdown Report", key="md_btn"):
            with st.spinner("Generating Markdown report..."):
                try:
                    response = requests.post(
                        f"{API_BASE_URL}/generate-report",
                        json={"drug_name": drug_name, "format": "markdown"},
                        timeout=60
                    )
                    
                    if response.status_code == 200:
                        report_data = response.json()
                        md_content = report_data["markdown_content"]
                        
                        st.download_button(
                            label="⬇️ Download Markdown",
                            data=md_content,
                            file_name=report_data["filename"],
                            mime="text/markdown"
                        )
                        
                        # Show preview
                        with st.expander("📖 Preview Report"):
                            st.markdown(md_content)
                        
                        st.success("Markdown report ready for download!")
                    else:
                        st.error(f"Failed to generate Markdown: {response.text}")
                except Exception as e:
                    st.error(f"Error generating Markdown: {e}")
    
    # Quick stats
    st.markdown("---")
    st.markdown("### Report Contents Summary")
    
    targets = result.get("targets", [])
    known = len([t for t in targets if t.get("source", "known") == "known"])
    predicted = len([t for t in targets if t.get("source") == "predicted"])
    
    metrics = {
        "Known Targets": known,
        "Predicted Targets": predicted,
        "Pathways": len(result.get("pathways", [])),
        "Adverse Events": len(result.get("adverse_events", [])),
        "Clinical Trials": len(result.get("clinical_trials", [])),
        "PPI Interactions": len(result.get("protein_interactions", [])),
        "Proteins": len(result.get("proteins", []))
    }
    
    cols = st.columns(len(metrics))
    for col, (name, value) in zip(cols, metrics.items()):
        col.metric(name, value)


if __name__ == "__main__":
    main()
