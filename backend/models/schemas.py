"""
Pydantic models for Drug Adverse Mechanism Analyzer.

This module defines the data schemas used for API requests and responses,
as well as internal data structures for the analysis pipeline.
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class DrugAnalysisRequest(BaseModel):
    """Request model for drug analysis endpoint."""
    drug_name: str = Field(
        ..., 
        description="Name of the drug to analyze (in English)",
        min_length=1,
        max_length=200,
        examples=["ibuprofen", "aspirin", "metformin"]
    )


class TargetInfo(BaseModel):
    """Information about a molecular target of the drug."""
    target_id: Optional[str] = Field(default=None, description="ChEMBL target identifier")
    target_name: Optional[str] = Field(default=None, description="Human-readable target name")
    target_type: Optional[str] = Field(default=None, description="Type of target (e.g., protein, enzyme)")
    organism: Optional[str] = Field(default="Homo sapiens", description="Target organism")
    uniprot_id: Optional[str] = Field(default=None, description="UniProt accession number")
    action_type: Optional[str] = Field(default=None, description="Mechanism of action")
    # New fields for predicted targets (SwissTargetPrediction compatible)
    source: Literal["known", "predicted"] = Field(default="known", description="Source of target information")
    prediction_probability: Optional[float] = Field(default=None, description="Prediction probability (0-1) for predicted targets")
    common_name: Optional[str] = Field(default=None, description="Gene symbol / Common name (e.g., PTGS1, PTGS2)")
    chembl_id: Optional[str] = Field(default=None, description="ChEMBL ID for the target")
    target_class: Optional[str] = Field(default=None, description="Target class (e.g., Oxidoreductase, Enzyme)")
    # Phase 1 expansion fields
    binding_affinity: Optional[float] = Field(default=None, description="Binding affinity in nM")
    affinity_type: Optional[str] = Field(default=None, description="Type of affinity measurement (Ki, Kd, IC50, EC50)")
    affinity_classification: Optional[str] = Field(default=None, description="Affinity classification (very_high, high, moderate, low)")
    confidence_score: Optional[float] = Field(default=None, description="Unified confidence score (0-1)")
    data_sources: List[str] = Field(default_factory=list, description="List of supporting databases")
    
    @classmethod
    def is_valid_target(cls, target_data: dict) -> bool:
        """Check if target data has minimum required fields to be useful."""
        target_name = target_data.get("target_name")
        target_id = target_data.get("target_id")
        # At least one identifier should be present and non-empty
        return bool(target_name or target_id)


class ProteinInfo(BaseModel):
    """Protein functional information from UniProt."""
    uniprot_id: Optional[str] = Field(default="Unknown", description="UniProt accession number")
    protein_name: Optional[str] = Field(default="Unknown", description="Protein name")
    gene_name: Optional[str] = Field(default=None, description="Gene symbol")
    function: Optional[str] = Field(default=None, description="Protein function description")
    subcellular_location: Optional[str] = Field(default=None, description="Where the protein is located in the cell")
    tissue_specificity: Optional[str] = Field(default=None, description="Tissue distribution")
    involvement_in_disease: Optional[str] = Field(default=None, description="Associated diseases")
    
    @classmethod
    def is_valid_protein(cls, protein_data: dict) -> bool:
        """Check if protein data has minimum required fields to be useful."""
        uniprot_id = protein_data.get("uniprot_id")
        protein_name = protein_data.get("protein_name")
        return bool(uniprot_id or protein_name)


class PathwayInfo(BaseModel):
    """Biological pathway information from KEGG/Reactome."""
    pathway_id: Optional[str] = Field(default="Unknown", description="Pathway identifier")
    pathway_name: Optional[str] = Field(default="Unknown", description="Pathway name")
    source: Optional[str] = Field(default="Unknown", description="Data source (KEGG or Reactome)")
    description: Optional[str] = Field(default=None, description="Pathway description")
    url: Optional[str] = Field(default=None, description="Link to pathway details")
    pathway_source: Optional[str] = Field(default=None, description="Enriched pathway source info")
    confidence_score: Optional[float] = Field(default=None, description="Pathway confidence score (0-1)")
    
    @classmethod
    def is_valid_pathway(cls, pathway_data: dict) -> bool:
        """Check if pathway data has minimum required fields to be useful."""
        pathway_id = pathway_data.get("pathway_id")
        pathway_name = pathway_data.get("pathway_name")
        return bool(pathway_id or pathway_name)


class AdverseEventInfo(BaseModel):
    """Adverse drug reaction information from SIDER."""
    adverse_event: Optional[str] = Field(default="Unknown", description="Name of the adverse event")
    frequency: Optional[str] = Field(default=None, description="Frequency of occurrence")
    severity: Optional[str] = Field(default=None, description="Severity level")
    meddra_concept_type: Optional[str] = Field(default=None, description="MedDRA concept type")
    # Phase 2 expansion fields
    data_source: Optional[str] = Field(default=None, description="Source database (openfda, clinical_trials, fda_label, sider)")
    report_count: Optional[int] = Field(default=None, description="Number of reports")
    prr: Optional[float] = Field(default=None, description="Proportional Reporting Ratio")
    ror: Optional[float] = Field(default=None, description="Reporting Odds Ratio")
    signal_strength: Optional[str] = Field(default=None, description="Signal classification")
    confidence_score: Optional[float] = Field(default=None, description="Confidence score (0-1)")
    
    @classmethod
    def is_valid_event(cls, event_data: dict) -> bool:
        """Check if adverse event data has minimum required fields to be useful."""
        adverse_event = event_data.get("adverse_event")
        return bool(adverse_event)


class DrugAnalysisResponse(BaseModel):
    """Complete response model for drug analysis."""
    drug: str = Field(..., description="Analyzed drug name")
    smiles: Optional[str] = Field(default=None, description="SMILES chemical structure notation")
    pubchem_cid: Optional[str] = Field(default=None, description="PubChem Compound ID")
    chembl_id: Optional[str] = Field(default=None, description="ChEMBL compound ID")
    molecular_formula: Optional[str] = Field(default=None, description="Molecular formula")
    molecular_weight: Optional[float] = Field(default=None, description="Molecular weight in g/mol")
    targets: List[TargetInfo] = Field(default_factory=list, description="List of molecular targets")
    proteins: List[ProteinInfo] = Field(default_factory=list, description="List of protein information")
    pathways: List[PathwayInfo] = Field(default_factory=list, description="List of biological pathways")
    adverse_events: List[AdverseEventInfo] = Field(default_factory=list, description="List of adverse events")
    scientific_literature: List["ScientificArticle"] = Field(default_factory=list, description="Scientific articles from PubMed")
    mechanistic_summary: str = Field(default="", description="AI-generated mechanistic explanation")
    analysis_status: str = Field(default="complete", description="Status of the analysis")
    errors: List[str] = Field(default_factory=list, description="Any errors encountered during analysis")
    # Phase 1-3 expansion fields
    drug_description: Optional[str] = Field(default=None, description="Drug description from DrugBank/PubChem")
    drug_classification: Optional[str] = Field(default=None, description="Drug classification")
    clinical_trials: List[dict] = Field(default_factory=list, description="Clinical trial data")
    regulatory_info: Optional[dict] = Field(default=None, description="Regulatory safety information")
    protein_interactions: List[dict] = Field(default_factory=list, description="Protein-protein interactions")
    disease_associations: List[dict] = Field(default_factory=list, description="Disease associations from DisGeNET")
    signal_detection: Optional[dict] = Field(default=None, description="Signal detection metrics")
    network_analytics: Optional[dict] = Field(default=None, description="Network centrality and analytics")
    confidence_summary: Optional[dict] = Field(default=None, description="Overall confidence scoring summary")

    class Config:
        json_schema_extra = {
            "example": {
                "drug": "ibuprofen",
                "smiles": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
                "pubchem_cid": "3672",
                "chembl_id": "CHEMBL521",
                "molecular_formula": "C13H18O2",
                "molecular_weight": 206.28,
                "targets": [
                    {
                        "target_id": "CHEMBL2007",
                        "target_name": "Cyclooxygenase-2",
                        "target_type": "SINGLE PROTEIN",
                        "organism": "Homo sapiens",
                        "uniprot_id": "P35354",
                        "action_type": "INHIBITOR",
                        "source": "known",
                        "prediction_probability": None
                    }
                ],
                "proteins": [
                    {
                        "uniprot_id": "P35354",
                        "protein_name": "Prostaglandin G/H synthase 2",
                        "gene_name": "PTGS2",
                        "function": "Converts arachidonic acid to prostaglandin H2"
                    }
                ],
                "pathways": [
                    {
                        "pathway_id": "hsa00590",
                        "pathway_name": "Arachidonic acid metabolism",
                        "source": "KEGG"
                    }
                ],
                "adverse_events": [
                    {
                        "adverse_event": "Gastrointestinal bleeding",
                        "frequency": "Common"
                    }
                ],
                "mechanistic_summary": "Ibuprofen inhibits COX-2, reducing prostaglandin synthesis..."
            }
        }


# ============================================================================
# Report Generation Models
# ============================================================================

class ReportRequest(BaseModel):
    """Request model for report generation endpoint."""
    drug_name: str = Field(
        ..., 
        description="Name of the drug to generate report for",
        min_length=1,
        max_length=200,
        examples=["aspirin", "ibuprofen"]
    )
    format: Literal["pdf", "markdown"] = Field(
        default="pdf",
        description="Output format for the report"
    )


class ReportResponse(BaseModel):
    """Response model for report generation."""
    drug_name: str = Field(..., description="Drug name the report was generated for")
    format: str = Field(..., description="Report format (pdf or markdown)")
    filename: str = Field(..., description="Generated filename")
    content_base64: Optional[str] = Field(default=None, description="Base64 encoded content for PDF")
    markdown_content: Optional[str] = Field(default=None, description="Markdown content if format is markdown")
    generated_at: str = Field(..., description="Timestamp of report generation")


# ============================================================================
# Network Visualization Models
# ============================================================================

class NetworkNode(BaseModel):
    """A node in the pharmacological network."""
    id: str = Field(..., description="Unique node identifier")
    label: str = Field(..., description="Display label")
    node_type: Literal["drug", "target", "protein", "pathway", "adverse_event"] = Field(
        ..., description="Type of node"
    )
    properties: dict = Field(default_factory=dict, description="Additional node properties")


class NetworkEdge(BaseModel):
    """An edge connecting two nodes in the network."""
    source: str = Field(..., description="Source node ID")
    target: str = Field(..., description="Target node ID")
    edge_type: str = Field(..., description="Type of relationship")
    weight: float = Field(default=1.0, description="Edge weight")


class NetworkResponse(BaseModel):
    """Response model for network visualization data."""
    drug_name: str = Field(..., description="Drug the network is for")
    nodes: List[NetworkNode] = Field(default_factory=list, description="Network nodes")
    edges: List[NetworkEdge] = Field(default_factory=list, description="Network edges")
    html_visualization: Optional[str] = Field(default=None, description="HTML content for PyVis visualization")
    stats: dict = Field(default_factory=dict, description="Network statistics")


# ============================================================================
# Scientific Literature Models
# ============================================================================

class ScientificArticle(BaseModel):
    """A scientific article from PubMed."""
    pmid: str = Field(..., description="PubMed ID")
    title: str = Field(..., description="Article title")
    authors: List[str] = Field(default_factory=list, description="List of authors")
    journal: Optional[str] = Field(default=None, description="Journal name")
    publication_year: Optional[str] = Field(default=None, description="Year of publication")
    abstract: Optional[str] = Field(default=None, description="Article abstract")
    url: str = Field(..., description="Link to PubMed article")
    relevance: Optional[str] = Field(default=None, description="Relevance category (e.g., adverse_effects, mechanism, target:X)")


class LiteratureRequest(BaseModel):
    """Request model for literature search endpoint."""
    drug_name: str = Field(
        ...,
        description="Name of the drug to search literature for",
        min_length=1,
        max_length=200,
        examples=["aspirin", "ibuprofen"]
    )
    include_targets: bool = Field(default=True, description="Include target-related articles")
    include_pathways: bool = Field(default=True, description="Include pathway-related articles")
    max_articles: int = Field(default=10, ge=1, le=50, description="Maximum number of articles to return")


class LiteratureResponse(BaseModel):
    """Response model for literature search."""
    drug_name: str = Field(..., description="Drug name searched")
    total_articles: int = Field(default=0, description="Total number of articles found")
    articles: List[ScientificArticle] = Field(default_factory=list, description="List of scientific articles")
    search_timestamp: str = Field(..., description="Timestamp of the search")


# ============================================================================
# Phase 2-3 Expansion Models
# ============================================================================

class EvidenceSummaryResponse(BaseModel):
    """Response model for multi-source evidence summary."""
    drug_name: str = Field(..., description="Drug name")
    total_sources: int = Field(default=0, description="Number of contributing databases")
    sources: List[str] = Field(default_factory=list, description="List of data sources")
    targets_with_scores: List[dict] = Field(default_factory=list, description="Targets with confidence scores")
    pathways_with_scores: List[dict] = Field(default_factory=list, description="Pathways with confidence scores")
    adverse_events_with_scores: List[dict] = Field(default_factory=list, description="AEs with confidence and signal scores")
    overall_confidence: float = Field(default=0.0, description="Overall analysis confidence")
    timestamp: str = Field(..., description="Analysis timestamp")


class SignalDetectionResponse(BaseModel):
    """Response model for pharmacovigilance signal detection."""
    drug_name: str = Field(..., description="Drug name")
    signals: List[dict] = Field(default_factory=list, description="Detected signals with PRR/ROR")
    strong_signals: int = Field(default=0, description="Number of strong signals")
    moderate_signals: int = Field(default=0, description="Number of moderate signals")
    total_events_analyzed: int = Field(default=0, description="Total adverse events analyzed")
    timestamp: str = Field(..., description="Analysis timestamp")


class NetworkAnalysisResponse(BaseModel):
    """Response model for expanded network analysis."""
    drug_name: str = Field(..., description="Drug name")
    nodes: List[NetworkNode] = Field(default_factory=list, description="Network nodes")
    edges: List[NetworkEdge] = Field(default_factory=list, description="Network edges")
    centrality_analysis: dict = Field(default_factory=dict, description="Node centrality metrics")
    key_nodes: List[dict] = Field(default_factory=list, description="Most important nodes")
    community_structure: dict = Field(default_factory=dict, description="Community detection results")
    stats: dict = Field(default_factory=dict, description="Network statistics")
    html_visualization: Optional[str] = Field(default=None, description="HTML visualization")
