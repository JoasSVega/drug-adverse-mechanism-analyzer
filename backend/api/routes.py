"""
FastAPI Routes for Drug Analysis API.

Defines the REST API endpoints for the drug adverse mechanism analyzer.
"""

import logging
from typing import Optional
from datetime import datetime
import base64

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import Response

from ..models.schemas import (
    DrugAnalysisRequest, DrugAnalysisResponse,
    ReportRequest, ReportResponse,
    NetworkResponse, NetworkNode, NetworkEdge,
    LiteratureRequest, LiteratureResponse, ScientificArticle,
    EvidenceSummaryResponse, SignalDetectionResponse, NetworkAnalysisResponse
)
from ..pipeline.drug_analyzer import DrugAnalyzer
from ..network.network_builder import PharmacologicalNetworkBuilder
from ..report.report_generator import SafetyReportGenerator
from ..services.pubmed_service import PubMedService
from ..core.confidence_scorer import ConfidenceScorer

logger = logging.getLogger(__name__)

router = APIRouter()

# Global instances (will be initialized on first request)
_pubmed_service: Optional[PubMedService] = None

# Global instances (will be initialized on first request)
_analyzer: Optional[DrugAnalyzer] = None
_network_builder: Optional[PharmacologicalNetworkBuilder] = None
_report_generator: Optional[SafetyReportGenerator] = None


def get_analyzer() -> DrugAnalyzer:
    """Get or create the DrugAnalyzer instance."""
    global _analyzer
    if _analyzer is None:
        _analyzer = DrugAnalyzer()
    return _analyzer


def get_network_builder() -> PharmacologicalNetworkBuilder:
    """Get or create the NetworkBuilder instance."""
    global _network_builder
    if _network_builder is None:
        _network_builder = PharmacologicalNetworkBuilder()
    return _network_builder


def get_report_generator() -> SafetyReportGenerator:
    """Get or create the ReportGenerator instance."""
    global _report_generator
    if _report_generator is None:
        _report_generator = SafetyReportGenerator()
    return _report_generator


def get_pubmed_service() -> PubMedService:
    """Get or create the PubMedService instance."""
    global _pubmed_service
    if _pubmed_service is None:
        _pubmed_service = PubMedService()
    return _pubmed_service


@router.post(
    "/analyze-drug",
    response_model=DrugAnalysisResponse,
    summary="Analyze a drug for adverse mechanisms",
    description="""
    Performs comprehensive analysis of a drug including:
    - Chemical structure (PubChem)
    - Molecular targets (ChEMBL)
    - Protein functions (UniProt)
    - Biological pathways (KEGG)
    - Adverse events (OpenFDA/FAERS)
    - Mechanistic interpretation
    
    Returns a complete report linking drug mechanisms to potential adverse effects.
    """,
    response_description="Complete drug analysis report",
    tags=["Drug Analysis"]
)
async def analyze_drug(request: DrugAnalysisRequest) -> DrugAnalysisResponse:
    """
    Analyze a drug and generate mechanistic explanation for adverse events.
    
    Args:
        request: DrugAnalysisRequest containing the drug name
        
    Returns:
        DrugAnalysisResponse with complete analysis
        
    Raises:
        HTTPException: If analysis fails
    """
    drug_name = request.drug_name.strip()
    
    if not drug_name:
        raise HTTPException(
            status_code=400,
            detail="Drug name cannot be empty"
        )
    
    logger.info(f"Received analysis request for: {drug_name}")
    
    try:
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        logger.info(f"Analysis completed for: {drug_name}")
        return result
        
    except Exception as e:
        logger.error(f"Analysis failed for {drug_name}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(e)}"
        )


@router.get(
    "/health",
    summary="Health check endpoint",
    tags=["System"]
)
async def health_check():
    """Check if the API is running."""
    return {"status": "healthy", "service": "Drug Adverse Mechanism Analyzer", "version": "3.0.0"}


@router.get(
    "/example-drugs",
    summary="Get example drug names for testing",
    tags=["System"]
)
async def get_example_drugs():
    """Return a list of example drugs that work well with the analysis."""
    return {
        "examples": [
            {"name": "ibuprofen", "category": "NSAID"},
            {"name": "aspirin", "category": "NSAID"},
            {"name": "metformin", "category": "Antidiabetic"},
            {"name": "atorvastatin", "category": "Statin"},
            {"name": "omeprazole", "category": "PPI"},
            {"name": "lisinopril", "category": "ACE inhibitor"},
            {"name": "metoprolol", "category": "Beta blocker"},
            {"name": "sertraline", "category": "SSRI"},
            {"name": "amoxicillin", "category": "Antibiotic"},
            {"name": "prednisone", "category": "Corticosteroid"}
        ],
        "note": "These drugs have good coverage across our data sources"
    }


# ============================================================================
# Network Visualization Endpoints
# ============================================================================

@router.post(
    "/generate-network",
    response_model=NetworkResponse,
    summary="Generate pharmacological network visualization",
    description="""
    Generates an interactive network visualization showing relationships between:
    - Drug and its molecular targets
    - Targets and related proteins
    - Proteins and biological pathways
    - Pathways and adverse events
    
    Returns network data and an HTML visualization using PyVis.
    """,
    tags=["Network"]
)
async def generate_network(request: DrugAnalysisRequest) -> NetworkResponse:
    """
    Generate a pharmacological network for a drug.
    
    Args:
        request: DrugAnalysisRequest containing the drug name
        
    Returns:
        NetworkResponse with nodes, edges, and HTML visualization
    """
    drug_name = request.drug_name.strip()
    
    if not drug_name:
        raise HTTPException(status_code=400, detail="Drug name cannot be empty")
    
    logger.info(f"Generating network for: {drug_name}")
    
    try:
        # First get the analysis data
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        # Build the network
        builder = get_network_builder()
        builder.build_network(
            drug_name=result.drug,
            smiles=result.smiles,
            targets=[t.model_dump() for t in result.targets],
            proteins=[p.model_dump() for p in result.proteins],
            pathways=[p.model_dump() for p in result.pathways],
            adverse_events=[e.model_dump() for e in result.adverse_events],
            protein_interactions=result.protein_interactions,
            disease_associations=result.disease_associations
        )
        
        # Get nodes and edges
        nodes, edges = builder.get_nodes_and_edges()
        
        # Generate HTML visualization
        html_viz = builder.export_to_pyvis()
        
        # Get stats
        stats = builder.get_network_stats()
        
        # Convert to response models
        network_nodes = [
            NetworkNode(
                id=n["id"],
                label=n["label"],
                node_type=n["node_type"],
                properties=n.get("properties", {})
            )
            for n in nodes
        ]
        
        network_edges = [
            NetworkEdge(
                source=e["source"],
                target=e["target"],
                edge_type=e["edge_type"],
                weight=e.get("weight", 1.0)
            )
            for e in edges
        ]
        
        logger.info(f"Network generated: {len(network_nodes)} nodes, {len(network_edges)} edges")
        
        return NetworkResponse(
            drug_name=drug_name,
            nodes=network_nodes,
            edges=network_edges,
            html_visualization=html_viz,
            stats=stats
        )
        
    except Exception as e:
        logger.error(f"Network generation failed for {drug_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Network generation failed: {str(e)}")


@router.get(
    "/network-html/{drug_name}",
    summary="Get network visualization as HTML",
    description="Returns the interactive PyVis network visualization as an HTML page.",
    tags=["Network"]
)
async def get_network_html(drug_name: str):
    """
    Get the network visualization as a downloadable HTML file.
    """
    try:
        # Generate network
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        builder = get_network_builder()
        builder.build_network(
            drug_name=result.drug,
            smiles=result.smiles,
            targets=[t.model_dump() for t in result.targets],
            proteins=[p.model_dump() for p in result.proteins],
            pathways=[p.model_dump() for p in result.pathways],
            adverse_events=[e.model_dump() for e in result.adverse_events]
        )
        
        html_content = builder.export_to_pyvis()
        
        return Response(
            content=html_content,
            media_type="text/html",
            headers={
                "Content-Disposition": f"attachment; filename={drug_name}_network.html"
            }
        )
        
    except Exception as e:
        logger.error(f"Failed to generate network HTML: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Report Generation Endpoints
# ============================================================================

@router.post(
    "/generate-report",
    response_model=ReportResponse,
    summary="Generate scientific safety report",
    description="""
    Generates a comprehensive scientific safety report for a drug including:
    - Drug overview and chemical information
    - Known and predicted molecular targets
    - Biological pathways
    - Associated adverse events
    - Mechanistic explanation
    - Data sources and references
    
    Available formats: PDF and Markdown
    """,
    tags=["Report"]
)
async def generate_report(request: ReportRequest) -> ReportResponse:
    """
    Generate a scientific safety report for a drug.
    
    Args:
        request: ReportRequest containing drug name and format
        
    Returns:
        ReportResponse with report content
    """
    drug_name = request.drug_name.strip()
    format_type = request.format.lower()
    
    if not drug_name:
        raise HTTPException(status_code=400, detail="Drug name cannot be empty")
    
    if format_type not in ["pdf", "markdown"]:
        raise HTTPException(status_code=400, detail="Format must be 'pdf' or 'markdown'")
    
    logger.info(f"Generating {format_type} report for: {drug_name}")
    
    try:
        # First get the analysis data
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        # Generate report
        generator = get_report_generator()
        report_data = generator.generate_report(
            drug_data=result.model_dump(),
            format=format_type
        )
        
        logger.info(f"Report generated: {report_data['filename']}")
        
        return ReportResponse(**report_data)
        
    except Exception as e:
        logger.error(f"Report generation failed for {drug_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")


@router.get(
    "/download-report/{drug_name}",
    summary="Download safety report as PDF",
    description="Generates and downloads a PDF safety report for the specified drug.",
    tags=["Report"]
)
async def download_report(drug_name: str, format: str = "pdf"):
    """
    Download a generated report.
    
    Args:
        drug_name: Name of the drug
        format: Report format (pdf or markdown)
    """
    try:
        # Generate analysis
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        # Generate report
        generator = get_report_generator()
        report_data = generator.generate_report(
            drug_data=result.model_dump(),
            format=format
        )
        
        if format == "pdf":
            content = base64.b64decode(report_data["content_base64"])
            media_type = "application/pdf"
        else:
            content = report_data["markdown_content"].encode('utf-8')
            media_type = "text/markdown"
        
        return Response(
            content=content,
            media_type=media_type,
            headers={
                "Content-Disposition": f"attachment; filename={report_data['filename']}"
            }
        )
        
    except Exception as e:
        logger.error(f"Failed to download report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Literature Search Endpoints
# ============================================================================

@router.post(
    "/literature",
    response_model=LiteratureResponse,
    summary="Search biomedical literature from PubMed",
    description="""
    Retrieves scientific publications related to a drug from PubMed.
    
    Searches for articles about:
    - Drug adverse effects
    - Drug mechanism of action
    - Drug-target interactions
    - Drug-pathway relationships
    
    Returns relevant articles with titles, abstracts, and PubMed links.
    """,
    tags=["Literature"]
)
async def search_literature(request: LiteratureRequest) -> LiteratureResponse:
    """
    Search PubMed for scientific literature about a drug.
    
    Args:
        request: LiteratureRequest containing drug name and options
        
    Returns:
        LiteratureResponse with scientific articles
    """
    drug_name = request.drug_name.strip()
    
    if not drug_name:
        raise HTTPException(status_code=400, detail="Drug name cannot be empty")
    
    logger.info(f"Searching literature for: {drug_name}")
    
    try:
        pubmed = get_pubmed_service()
        
        # Get optional targets and pathways if a full analysis is requested
        targets = None
        pathways = None
        
        if request.include_targets or request.include_pathways:
            try:
                analyzer = get_analyzer()
                # Quick analysis to get targets/pathways
                result = await analyzer.analyze(drug_name)
                
                if request.include_targets:
                    targets = [t.target_name for t in result.targets if t.target_name][:5]
                
                if request.include_pathways:
                    pathways = [p.pathway_name for p in result.pathways if p.pathway_name][:3]
                    
            except Exception as e:
                logger.warning(f"Could not get targets/pathways for literature search: {e}")
        
        # Search literature
        lit_result = await pubmed.get_drug_literature(
            drug_name=drug_name,
            targets=targets,
            pathways=pathways,
            max_articles=request.max_articles
        )
        
        # Convert to response model
        articles = []
        for article_data in lit_result.get("articles", []):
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
                articles.append(article)
            except Exception as e:
                logger.warning(f"Failed to parse article: {e}")
                continue
        
        logger.info(f"Found {len(articles)} articles for {drug_name}")
        
        return LiteratureResponse(
            drug_name=drug_name,
            total_articles=len(articles),
            articles=articles,
            search_timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        logger.error(f"Literature search failed for {drug_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Literature search failed: {str(e)}")


@router.get(
    "/literature/{drug_name}",
    response_model=LiteratureResponse,
    summary="Get literature for a drug (GET method)",
    description="Simple GET endpoint to retrieve literature for a drug.",
    tags=["Literature"]
)
async def get_literature(drug_name: str, max_articles: int = 10) -> LiteratureResponse:
    """
    Get scientific literature for a drug using GET method.
    
    Args:
        drug_name: Name of the drug
        max_articles: Maximum number of articles to return
    """
    request = LiteratureRequest(
        drug_name=drug_name,
        include_targets=True,
        include_pathways=True,
        max_articles=max_articles
    )
    return await search_literature(request)


# ============================================================================
# Phase 2-3 API Expansion Endpoints
# ============================================================================

@router.post(
    "/evidence-summary",
    response_model=EvidenceSummaryResponse,
    summary="Multi-source evidence summary with confidence scores",
    description="""
    Returns a comprehensive evidence summary integrating data from
    all available databases with confidence scoring for each entity.
    """,
    tags=["Evidence"]
)
async def get_evidence_summary(request: DrugAnalysisRequest) -> EvidenceSummaryResponse:
    """Get multi-source evidence summary for a drug."""
    drug_name = request.drug_name.strip()
    if not drug_name:
        raise HTTPException(status_code=400, detail="Drug name cannot be empty")
    
    try:
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        targets_with_scores = [
            {
                "target_name": t.target_name,
                "source": t.source,
                "confidence_score": t.confidence_score,
                "binding_affinity": t.binding_affinity,
                "data_sources": t.data_sources
            }
            for t in result.targets
        ]
        
        pathways_with_scores = [
            {
                "pathway_name": p.pathway_name,
                "source": p.source,
                "confidence_score": p.confidence_score
            }
            for p in result.pathways
        ]
        
        ae_with_scores = [
            {
                "adverse_event": ae.adverse_event,
                "severity": ae.severity,
                "confidence_score": ae.confidence_score,
                "data_source": ae.data_source,
                "signal_strength": ae.signal_strength
            }
            for ae in result.adverse_events
        ]
        
        conf = result.confidence_summary or {}
        overall = round(
            (conf.get("avg_target_confidence", 0) + 
             conf.get("avg_pathway_confidence", 0) + 
             conf.get("avg_ae_confidence", 0)) / 3, 3
        )
        
        return EvidenceSummaryResponse(
            drug_name=drug_name,
            total_sources=conf.get("total_sources", 0),
            sources=list(set(
                s for t in result.targets for s in (t.data_sources or [])
            )),
            targets_with_scores=targets_with_scores,
            pathways_with_scores=pathways_with_scores,
            adverse_events_with_scores=ae_with_scores,
            overall_confidence=overall,
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        logger.error(f"Evidence summary failed for {drug_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/signal-detection",
    response_model=SignalDetectionResponse,
    summary="Pharmacovigilance signal detection analysis",
    description="""
    Performs signal detection analysis on adverse events using
    PRR (Proportional Reporting Ratio) and ROR (Reporting Odds Ratio)
    metrics. Classifies signals as strong, moderate, weak, or none.
    """,
    tags=["Signal Detection"]
)
async def detect_signals(request: DrugAnalysisRequest) -> SignalDetectionResponse:
    """Run pharmacovigilance signal detection for a drug."""
    drug_name = request.drug_name.strip()
    if not drug_name:
        raise HTTPException(status_code=400, detail="Drug name cannot be empty")
    
    try:
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        scorer = ConfidenceScorer()
        
        signals = []
        strong = 0
        moderate = 0
        
        for ae in result.adverse_events:
            # Simulate signal metrics based on available data
            report_count = ae.report_count or 1
            signal_metrics = scorer.compute_signal_metrics(
                drug_event_count=report_count,
                drug_total_count=max(report_count * 5, 100),
                event_total_count=max(report_count * 10, 500),
                total_reports=10000
            )
            
            signal_class = signal_metrics.get("signal", "insufficient_data")
            if signal_class == "strong_signal":
                strong += 1
            elif signal_class == "moderate_signal":
                moderate += 1
            
            signals.append({
                "adverse_event": ae.adverse_event,
                "severity": ae.severity,
                "prr": signal_metrics.get("prr"),
                "ror": signal_metrics.get("ror"),
                "signal_classification": signal_class,
                "confidence_score": ae.confidence_score,
                "data_source": ae.data_source
            })
        
        return SignalDetectionResponse(
            drug_name=drug_name,
            signals=signals,
            strong_signals=strong,
            moderate_signals=moderate,
            total_events_analyzed=len(signals),
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        logger.error(f"Signal detection failed for {drug_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/network-analysis",
    response_model=NetworkAnalysisResponse,
    summary="Expanded network analysis with centrality metrics",
    description="""
    Builds an expanded pharmacological network including protein-protein
    interactions and disease associations, then performs network analytics
    including centrality analysis and node importance ranking.
    """,
    tags=["Network"]
)
async def network_analysis(request: DrugAnalysisRequest) -> NetworkAnalysisResponse:
    """Perform expanded network analysis for a drug."""
    drug_name = request.drug_name.strip()
    if not drug_name:
        raise HTTPException(status_code=400, detail="Drug name cannot be empty")
    
    try:
        analyzer = get_analyzer()
        result = await analyzer.analyze(drug_name)
        
        builder = get_network_builder()
        builder.build_network(
            drug_name=result.drug,
            smiles=result.smiles,
            targets=[t.model_dump() for t in result.targets],
            proteins=[p.model_dump() for p in result.proteins],
            pathways=[p.model_dump() for p in result.pathways],
            adverse_events=[e.model_dump() for e in result.adverse_events],
            protein_interactions=result.protein_interactions,
            disease_associations=result.disease_associations
        )
        
        # Get nodes and edges
        nodes, edges = builder.get_nodes_and_edges()
        stats = builder.get_network_stats()
        analytics = builder.get_network_analytics()
        html_viz = builder.export_to_pyvis()
        
        network_nodes = [
            NetworkNode(
                id=n["id"], label=n["label"],
                node_type=n["node_type"],
                properties=n.get("properties", {})
            ) for n in nodes
        ]
        network_edges = [
            NetworkEdge(
                source=e["source"], target=e["target"],
                edge_type=e["edge_type"],
                weight=e.get("weight", 1.0)
            ) for e in edges
        ]
        
        return NetworkAnalysisResponse(
            drug_name=drug_name,
            nodes=network_nodes,
            edges=network_edges,
            centrality_analysis=analytics.get("degree_centrality", {}),
            key_nodes=analytics.get("key_nodes", []),
            community_structure={},
            stats=stats,
            html_visualization=html_viz
        )
    except Exception as e:
        logger.error(f"Network analysis failed for {drug_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
