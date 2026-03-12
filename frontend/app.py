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
    page_title="Drug Adverse Mechanism Analyzer",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded"
)


def main():
    """Main application entry point."""
    # Header
    st.title("💊 Drug Adverse Mechanism Analyzer")
    st.markdown("""
    Analyze drugs to understand the molecular mechanisms behind adverse drug reactions.
    This tool integrates data from PubChem, ChEMBL, UniProt, KEGG, OpenFDA, and includes
    **target prediction** and **interactive network visualization**.
    """)
    
    # Sidebar
    with st.sidebar:
        st.header("About")
        st.markdown("""
        This tool analyzes drugs by:
        1. Retrieving chemical structure
        2. Identifying known molecular targets
        3. **Predicting additional targets**
        4. Mapping to biological pathways
        5. Finding adverse events
        6. Generating mechanistic explanations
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
        """)
        
        st.header("New Features ✨")
        st.markdown("""
        - **Target Prediction**: AI-powered prediction of potential drug targets
        - **Network Visualization**: Interactive pharmacological network
        - **Safety Reports**: Downloadable PDF/Markdown reports
        - **📚 Scientific Literature**: PubMed article retrieval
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
    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "📊 Overview",
        "🎯 Targets",
        "🔗 Pathways",
        "⚠️ Adverse Events",
        "📚 Literature",
        "🌐 Network",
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
        display_literature(result)
    
    with tab6:
        display_network(result)
    
    with tab7:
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
        with metrics_col2:
            st.metric("Pathways", len(pathways))
            st.metric("Adverse Events", len(adverse_events))
    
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
            known_data.append({
                "Target": target.get("target_name", "Unknown")[:40],
                "Common Name": target.get("common_name", "-"),
                "UniProt ID": target.get("uniprot_id", "-"),
                "ChEMBL ID": target.get("target_id", "-"),
                "Target Class": target.get("target_type", "-"),
                "Action": target.get("action_type", "-")
            })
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
            pred_data.append({
                "Target": target.get("target_name", "Unknown")[:45],
                "Common Name": target.get("common_name", "-"),
                "UniProt ID": target.get("uniprot_id", "-"),
                "ChEMBL ID": target.get("target_id") or target.get("chembl_id", "-"),
                "Target Class": target.get("target_type", "-"),
                "Probability": prob
            })
        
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
    """Display adverse events tab content."""
    st.subheader("⚠️ Adverse Drug Reactions")
    
    adverse_events = result.get("adverse_events", [])
    
    if adverse_events:
        # Summary statistics
        col1, col2, col3 = st.columns(3)
        
        severity_counts = {}
        for event in adverse_events:
            sev = event.get("severity", "Unknown")
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        
        with col1:
            st.metric("Severe", severity_counts.get("Severe", 0))
        with col2:
            st.metric("Moderate", severity_counts.get("Moderate", 0))
        with col3:
            st.metric("Mild", severity_counts.get("Mild", 0))
        
        # Filter
        severity_filter = st.multiselect(
            "Filter by severity:",
            ["Severe", "Moderate", "Mild"],
            default=["Severe", "Moderate", "Mild"]
        )
        
        # Create DataFrame
        event_data = []
        for event in adverse_events:
            if event.get("severity") in severity_filter:
                event_data.append({
                    "Adverse Event": event.get("adverse_event", "Unknown"),
                    "Frequency": event.get("frequency", "N/A"),
                    "Severity": event.get("severity", "N/A")
                })
        
        if event_data:
            df = pd.DataFrame(event_data)
            
            # Color coding for severity
            def color_severity(val):
                if val == "Severe":
                    return "background-color: #ffcccc"
                elif val == "Moderate":
                    return "background-color: #fff3cd"
                else:
                    return "background-color: #d4edda"
            
            styled_df = df.style.map(
                color_severity, subset=["Severity"]
            )
            
            st.dataframe(styled_df)
        else:
            st.info("No events match the selected filters.")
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


def display_report_section(result: Dict[str, Any]):
    """Display report generation section."""
    st.subheader("📄 Safety Report Generation")
    st.markdown("""
    Generate a comprehensive scientific safety report including:
    - Drug overview and chemical information
    - Known and predicted molecular targets
    - Biological pathways
    - Associated adverse events
    - Mechanistic explanation
    - Data sources and references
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
        "Proteins": len(result.get("proteins", []))
    }
    
    cols = st.columns(len(metrics))
    for col, (name, value) in zip(cols, metrics.items()):
        col.metric(name, value)


if __name__ == "__main__":
    main()
