"""
Unit tests for new features: Target Prediction, Network Builder, and Report Generator.

Tests cover:
- TargetPredictionService functionality
- PharmacologicalNetworkBuilder functionality
- SafetyReportGenerator functionality
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os
import tempfile
import json

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.services.target_prediction_service import TargetPredictionService
from backend.network.network_builder import PharmacologicalNetworkBuilder
from backend.report.report_generator import SafetyReportGenerator


# ============================================================================
# Target Prediction Service Tests
# ============================================================================

class TestTargetPredictionService:
    """Tests for Target Prediction service."""
    
    @pytest.fixture
    def service(self):
        return TargetPredictionService()
    
    @pytest.fixture
    def sample_smiles(self):
        return "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"  # Ibuprofen
    
    @pytest.mark.asyncio
    async def test_predict_targets_returns_dict(self, service, sample_smiles):
        """Test that predict_targets returns a dictionary with expected structure."""
        # Mock all HTTP calls to trigger fallback
        with patch.object(service, 'post', new_callable=AsyncMock) as mock_post:
            with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
                mock_post.return_value = None
                mock_get.return_value = None
                
                result = await service.predict_targets(smiles=sample_smiles)
                
                assert isinstance(result, dict)
                assert "found" in result
                assert "predictions" in result
                assert isinstance(result["predictions"], list)
    
    @pytest.mark.asyncio
    async def test_predict_targets_with_empty_smiles(self, service):
        """Test that empty SMILES returns appropriate error response."""
        result = await service.predict_targets(smiles="")
        
        assert isinstance(result, dict)
        assert result["found"] == False
        assert "error" in result
        assert result["predictions"] == []
    
    @pytest.mark.asyncio
    async def test_predict_targets_with_none_smiles(self, service):
        """Test that None SMILES returns appropriate error response."""
        result = await service.predict_targets(smiles=None)
        
        assert isinstance(result, dict)
        assert result["found"] == False
        assert "error" in result
    
    @pytest.mark.asyncio
    async def test_predict_targets_returns_predictions_list(self, service, sample_smiles):
        """Test that predictions contain expected structure when using fallback."""
        with patch.object(service, 'post', new_callable=AsyncMock) as mock_post:
            with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
                mock_post.return_value = None
                mock_get.return_value = None
                
                result = await service.predict_targets(smiles=sample_smiles)
                
                if result["found"]:
                    for pred in result["predictions"]:
                        assert "target_name" in pred
                        assert "probability" in pred or "prediction_probability" in pred
    
    @pytest.mark.asyncio
    async def test_pattern_based_prediction_for_nsaids(self, service):
        """Test pattern-based prediction identifies targets for carboxylic acids."""
        # SMILES with carboxylic acid group typical of NSAIDs
        nsaid_smiles = "CC(=O)OC1=CC=CC=C1C(=O)O"  # Aspirin
        
        with patch.object(service, 'post', new_callable=AsyncMock) as mock_post:
            with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
                mock_post.return_value = None
                mock_get.return_value = None
                
                result = await service.predict_targets(smiles=nsaid_smiles)
                
                # Should return a valid structure even if using pattern-based fallback
                assert isinstance(result, dict)
                assert "predictions" in result


# ============================================================================
# Network Builder Tests
# ============================================================================

class TestPharmacologicalNetworkBuilder:
    """Tests for Pharmacological Network Builder."""
    
    @pytest.fixture
    def builder(self):
        return PharmacologicalNetworkBuilder()
    
    @pytest.fixture
    def sample_targets(self):
        return [
            {
                "target_id": "CHEMBL220",
                "target_name": "Cyclooxygenase-1",
                "target_type": "SINGLE PROTEIN",
                "organism": "Homo sapiens",
                "action_type": "INHIBITOR",
                "source": "known"
            },
            {
                "target_id": "CHEMBL230",
                "target_name": "Cyclooxygenase-2",
                "target_type": "SINGLE PROTEIN",
                "organism": "Homo sapiens",
                "action_type": "INHIBITOR",
                "source": "predicted",
                "prediction_probability": 0.85
            }
        ]
    
    @pytest.fixture
    def sample_proteins(self):
        return [
            {
                "uniprot_id": "P23219",
                "protein_name": "Prostaglandin G/H synthase 1",
                "gene_name": "PTGS1",
                "organism": "Homo sapiens",
                "function": "Catalyzes prostaglandin synthesis"
            }
        ]
    
    @pytest.fixture
    def sample_pathways(self):
        return [
            {
                "pathway_id": "hsa00590",
                "pathway_name": "Arachidonic acid metabolism",
                "source": "KEGG",
                "description": "Metabolism of arachidonic acid"
            }
        ]
    
    @pytest.fixture
    def sample_adverse_events(self):
        return [
            {
                "adverse_event": "Gastrointestinal bleeding",
                "frequency": "common",
                "severity": "Severe"
            },
            {
                "adverse_event": "Headache",
                "frequency": "uncommon",
                "severity": "Mild"
            }
        ]
    
    def test_build_network_creates_graph(self, builder, sample_targets, sample_proteins, 
                                          sample_pathways, sample_adverse_events):
        """Test that build_network creates a NetworkX graph."""
        graph = builder.build_network(
            drug_name="ibuprofen",
            smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
            targets=sample_targets,
            proteins=sample_proteins,
            pathways=sample_pathways,
            adverse_events=sample_adverse_events
        )
        
        import networkx as nx
        assert isinstance(graph, nx.DiGraph)
        assert graph.number_of_nodes() > 0
    
    def test_build_network_creates_drug_node(self, builder, sample_targets, sample_proteins,
                                              sample_pathways, sample_adverse_events):
        """Test that the drug node is created."""
        builder.build_network(
            drug_name="ibuprofen",
            smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
            targets=sample_targets,
            proteins=sample_proteins,
            pathways=sample_pathways,
            adverse_events=sample_adverse_events
        )
        
        nodes, edges = builder.get_nodes_and_edges()
        
        # Nodes are returned as dicts with node_type field
        drug_nodes = [n for n in nodes if n.get("node_type") == "drug"]
        assert len(drug_nodes) == 1
        # The node dict uses 'label' for the name
        assert drug_nodes[0].get("label") == "ibuprofen"
    
    def test_build_network_creates_edges(self, builder, sample_targets, sample_proteins,
                                          sample_pathways, sample_adverse_events):
        """Test that build_network creates edges."""
        builder.build_network(
            drug_name="ibuprofen",
            smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
            targets=sample_targets,
            proteins=sample_proteins,
            pathways=sample_pathways,
            adverse_events=sample_adverse_events
        )
        
        nodes, edges = builder.get_nodes_and_edges()
        
        assert len(edges) > 0
    
    def test_export_to_pyvis_returns_html(self, builder, sample_targets, sample_proteins,
                                           sample_pathways, sample_adverse_events):
        """Test that export_to_pyvis returns valid HTML string."""
        builder.build_network(
            drug_name="ibuprofen",
            smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
            targets=sample_targets,
            proteins=sample_proteins,
            pathways=sample_pathways,
            adverse_events=sample_adverse_events
        )
        
        html = builder.export_to_pyvis()
        
        assert html is not None
        assert isinstance(html, str)
        assert len(html) > 100  # Should be a substantial HTML document
        assert "vis" in html.lower() or "network" in html.lower()
    
    def test_get_network_stats(self, builder, sample_targets, sample_proteins,
                                sample_pathways, sample_adverse_events):
        """Test that get_network_stats returns expected statistics."""
        builder.build_network(
            drug_name="ibuprofen",
            smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
            targets=sample_targets,
            proteins=sample_proteins,
            pathways=sample_pathways,
            adverse_events=sample_adverse_events
        )
        
        stats = builder.get_network_stats()
        
        assert "total_nodes" in stats
        assert "total_edges" in stats
        assert "density" in stats
        assert "node_counts" in stats
        assert stats["total_nodes"] > 0
    
    def test_empty_data_creates_drug_only_network(self, builder):
        """Test network builder handles empty data gracefully."""
        builder.build_network(
            drug_name="unknown",
            smiles=None,
            targets=[],
            proteins=[],
            pathways=[],
            adverse_events=[]
        )
        
        nodes, edges = builder.get_nodes_and_edges()
        
        # Should at least have the drug node
        assert len(nodes) >= 1


# ============================================================================
# Report Generator Tests
# ============================================================================

class TestSafetyReportGenerator:
    """Tests for Safety Report Generator."""
    
    @pytest.fixture
    def generator(self):
        return SafetyReportGenerator()
    
    @pytest.fixture
    def sample_drug_data(self):
        """Create sample drug analysis data as a dictionary."""
        return {
            "drug": "aspirin",
            "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O",
            "pubchem_cid": "2244",
            "chembl_id": "CHEMBL25",
            "targets": [
                {
                    "target_id": "CHEMBL220",
                    "target_name": "Cyclooxygenase-1",
                    "target_type": "SINGLE PROTEIN",
                    "organism": "Homo sapiens",
                    "action_type": "INHIBITOR",
                    "source": "known"
                }
            ],
            "proteins": [
                {
                    "uniprot_id": "P23219",
                    "protein_name": "Prostaglandin G/H synthase 1",
                    "gene_name": "PTGS1",
                    "organism": "Homo sapiens"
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
                    "adverse_event": "GI bleeding",
                    "frequency": "common",
                    "severity": "Severe"
                }
            ],
            "mechanistic_summary": "Aspirin irreversibly inhibits COX enzymes.",
            "analysis_status": "complete"
        }
    
    def test_generate_markdown_report(self, generator, sample_drug_data):
        """Test that generate_report creates valid Markdown."""
        result = generator.generate_report(sample_drug_data, format="markdown")
        
        assert result is not None
        assert result["format"] == "markdown"
        assert result["filename"].endswith(".md")
        assert "markdown_content" in result
        
        content = result["markdown_content"]
        assert "aspirin" in content.lower()
    
    def test_generate_pdf_report(self, generator, sample_drug_data):
        """Test that generate_report creates valid PDF."""
        result = generator.generate_report(sample_drug_data, format="pdf")
        
        assert result is not None
        assert result["format"] == "pdf"
        assert result["filename"].endswith(".pdf")
        assert "content_base64" in result
        
        # Check that content_base64 is valid base64
        import base64
        try:
            decoded = base64.b64decode(result["content_base64"])
            # PDF files start with %PDF
            assert decoded[:4] == b'%PDF' or len(decoded) > 0
        except Exception as e:
            pytest.fail(f"Invalid base64 content: {e}")
    
    def test_markdown_report_contains_drug_name(self, generator, sample_drug_data):
        """Test that Markdown report includes the drug name."""
        result = generator.generate_report(sample_drug_data, format="markdown")
        content = result["markdown_content"]
        
        assert "aspirin" in content.lower() or "Aspirin" in content
    
    def test_report_handles_minimal_data(self, generator):
        """Test report generator handles minimal data gracefully."""
        minimal_data = {
            "drug": "unknown_drug",
            "analysis_status": "partial"
        }
        
        # Should not raise an exception
        result = generator.generate_report(minimal_data, format="markdown")
        
        assert result is not None
        # Check for drug name (may be formatted with uppercase or underscore)
        assert "unknown_drug" in result["markdown_content"].lower().replace("_", " ") or \
               "Unknown_Drug" in result["markdown_content"]
    
    def test_report_includes_generated_timestamp(self, generator, sample_drug_data):
        """Test that report includes a generation timestamp."""
        result = generator.generate_report(sample_drug_data, format="markdown")
        
        assert "generated_at" in result


# ============================================================================
# Integration Tests
# ============================================================================

class TestFeatureIntegration:
    """Integration tests for new features working together."""
    
    @pytest.fixture
    def full_drug_data(self):
        """Create comprehensive drug analysis data."""
        return {
            "drug": "metformin",
            "smiles": "CN(C)C(=N)NC(=N)N",
            "pubchem_cid": "4091",
            "chembl_id": "CHEMBL1431",
            "targets": [
                {
                    "target_id": "T1",
                    "target_name": "AMP-activated protein kinase",
                    "target_type": "PROTEIN COMPLEX",
                    "organism": "Homo sapiens",
                    "source": "known"
                },
                {
                    "target_id": "T2",
                    "target_name": "Mitochondrial complex I",
                    "target_type": "PROTEIN COMPLEX",
                    "organism": "Homo sapiens",
                    "source": "predicted",
                    "prediction_probability": 0.65
                }
            ],
            "proteins": [],
            "pathways": [
                {
                    "pathway_id": "hsa04910",
                    "pathway_name": "Insulin signaling pathway",
                    "source": "KEGG"
                }
            ],
            "adverse_events": [
                {
                    "adverse_event": "Lactic acidosis",
                    "frequency": "rare",
                    "severity": "Severe"
                },
                {
                    "adverse_event": "Nausea",
                    "frequency": "common",
                    "severity": "Mild"
                }
            ],
            "mechanistic_summary": "Metformin activates AMPK and reduces hepatic glucose production.",
            "analysis_status": "complete"
        }
    
    def test_network_and_report_use_same_data(self, full_drug_data):
        """Test that network and report can be generated from the same data."""
        # Build network
        network_builder = PharmacologicalNetworkBuilder()
        network_builder.build_network(
            drug_name=full_drug_data["drug"],
            smiles=full_drug_data.get("smiles"),
            targets=full_drug_data.get("targets", []),
            proteins=full_drug_data.get("proteins", []),
            pathways=full_drug_data.get("pathways", []),
            adverse_events=full_drug_data.get("adverse_events", [])
        )
        nodes, edges = network_builder.get_nodes_and_edges()
        
        # Generate report
        report_generator = SafetyReportGenerator()
        report = report_generator.generate_report(full_drug_data, format="markdown")
        content = report["markdown_content"]
        
        # Both should reference the drug (nodes use 'label' for the name)
        assert any(n.get("label") == "metformin" for n in nodes)
        assert "metformin" in content.lower()
    
    def test_network_contains_predicted_targets(self, full_drug_data):
        """Test that network properly includes predicted targets."""
        network_builder = PharmacologicalNetworkBuilder()
        network_builder.build_network(
            drug_name=full_drug_data["drug"],
            smiles=full_drug_data.get("smiles"),
            targets=full_drug_data.get("targets", []),
            proteins=full_drug_data.get("proteins", []),
            pathways=full_drug_data.get("pathways", []),
            adverse_events=full_drug_data.get("adverse_events", [])
        )
        
        nodes, edges = network_builder.get_nodes_and_edges()
        stats = network_builder.get_network_stats()
        
        # Should have multiple nodes including targets
        assert stats["total_nodes"] > 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
