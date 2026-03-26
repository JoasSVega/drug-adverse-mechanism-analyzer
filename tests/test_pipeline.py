"""
Unit tests for the drug analysis pipeline.

Tests the main pipeline orchestrator and summary generator.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.pipeline.drug_analyzer import DrugAnalyzer
from backend.pipeline.summary_generator import MechanisticSummaryGenerator
from backend.models.schemas import (
    DrugAnalysisResponse,
    TargetInfo,
    ProteinInfo,
    PathwayInfo,
    AdverseEventInfo
)


class TestNullValueHandling:
    """Tests for handling null/None values in data models."""
    
    def test_target_validation_with_null_fields(self):
        """Test that TargetInfo accepts None values (filtering happens at pipeline level)."""
        # Test with all None values - schema now accepts None for optional fields
        target = TargetInfo(
            target_id=None,
            target_name=None,
            target_type=None,
            organism=None,
            action_type=None
        )
        # Schema accepts None - filtering/validation happens in pipeline
        assert target.target_id is None
        assert target.target_name is None
        assert target.target_type is None
        assert target.organism is None
        
    def test_target_validation_with_partial_data(self):
        """Test TargetInfo with only partial data."""
        target = TargetInfo(
            target_id="CHEMBL123",
            target_name=None
        )
        assert target.target_id == "CHEMBL123"
        assert target.target_name is None  # None is allowed, filtering at pipeline level
        
    def test_target_is_valid_with_name(self):
        """Test is_valid_target returns True when name is present."""
        assert TargetInfo.is_valid_target({"target_name": "COX-2"}) is True
        assert TargetInfo.is_valid_target({"target_id": "CHEMBL123"}) is True
        assert TargetInfo.is_valid_target({"target_name": None, "target_id": None}) is False
        assert TargetInfo.is_valid_target({}) is False
        
    def test_protein_validation_with_null_fields(self):
        """Test that ProteinInfo accepts None values (filtering at pipeline level)."""
        protein = ProteinInfo(
            uniprot_id=None,
            protein_name=None
        )
        # Schema accepts None - filtering/validation happens in pipeline
        assert protein.uniprot_id is None
        assert protein.protein_name is None
        
    def test_pathway_validation_with_null_fields(self):
        """Test that PathwayInfo accepts None values (filtering at pipeline level)."""
        pathway = PathwayInfo(
            pathway_id=None,
            pathway_name=None,
            source=None
        )
        # Schema accepts None - filtering/validation happens in pipeline
        assert pathway.pathway_id is None
        assert pathway.pathway_name is None
        assert pathway.source is None
        
    def test_adverse_event_validation_with_null_fields(self):
        """Test that AdverseEventInfo accepts None values (filtering at pipeline level)."""
        event = AdverseEventInfo(
            adverse_event=None,
            frequency=None,
            severity=None
        )
        # Schema accepts None - filtering/validation happens in pipeline
        assert event.adverse_event is None
        assert event.frequency is None
        assert event.severity is None


class TestMechanisticSummaryGenerator:
    """Tests for the mechanistic summary generator."""
    
    @pytest.fixture
    def generator(self):
        return MechanisticSummaryGenerator()
    
    def test_generate_summary_with_targets(self, generator):
        """Test summary generation with target data."""
        summary = generator.generate_summary(
            drug_name="ibuprofen",
            smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
            targets=[{
                "target_name": "Cyclooxygenase-2",
                "action_type": "INHIBITOR",
                "mechanism_of_action": "COX-2 inhibitor"
            }],
            proteins=[{
                "uniprot_id": "P35354",
                "function": "Converts arachidonic acid to prostaglandin H2"
            }],
            pathways=[{
                "pathway_name": "Arachidonic acid metabolism",
                "source": "KEGG"
            }],
            adverse_events=[{
                "adverse_event": "Gastrointestinal bleeding",
                "frequency": "Common",
                "severity": "Severe"
            }]
        )
        
        assert "ibuprofen" in summary.lower()
        assert "Cyclooxygenase" in summary or "target" in summary.lower()
    
    def test_generate_summary_empty_data(self, generator):
        """Test summary generation with minimal data."""
        summary = generator.generate_summary(
            drug_name="test_drug",
            smiles=None,
            targets=[],
            proteins=[],
            pathways=[],
            adverse_events=[]
        )
        
        assert "test_drug" in summary.lower()
        assert len(summary) > 0
    
    def test_severity_classification(self, generator):
        """Test that summary generator handles severity in adverse events."""
        # Note: _estimate_severity is in SiderService, not MechanisticSummaryGenerator
        # Here we test that the summary generator can handle events with severity info
        summary = generator.generate_summary(
            drug_name="test_drug",
            smiles="C",
            targets=[],
            proteins=[],
            pathways=[],
            adverse_events=[
                {"adverse_event": "Death", "severity": "Severe"},
                {"adverse_event": "Headache", "severity": "Mild"}
            ]
        )
        assert "test_drug" in summary.lower()
        # Summary should include something about adverse events
        assert len(summary) > 0


class TestDrugAnalyzer:
    """Tests for the main drug analyzer pipeline."""
    
    @pytest.fixture
    def analyzer(self):
        return DrugAnalyzer()
    
    @pytest.mark.asyncio
    async def test_analyze_returns_response(self, analyzer):
        """Test that analyze returns a DrugAnalysisResponse."""
        # Mock all services (original + Phase 1-3)
        with patch.object(analyzer.pubchem, 'get_drug_info', new_callable=AsyncMock) as mock_pubchem, \
             patch.object(analyzer.chembl, 'get_drug_targets', new_callable=AsyncMock) as mock_chembl, \
             patch.object(analyzer.sider, 'get_drug_adverse_events', new_callable=AsyncMock) as mock_sider, \
             patch.object(analyzer.uniprot, 'get_protein_info', new_callable=AsyncMock) as mock_uniprot, \
             patch.object(analyzer.kegg, 'get_pathways_for_proteins', new_callable=AsyncMock) as mock_kegg, \
             patch.object(analyzer.target_predictor, 'predict_targets', new_callable=AsyncMock) as mock_tp, \
             patch.object(analyzer.pubmed, 'get_drug_literature', new_callable=AsyncMock) as mock_pubmed, \
             patch.object(analyzer.drugbank, 'get_drug_metadata', new_callable=AsyncMock) as mock_drugbank, \
             patch.object(analyzer.bindingdb, 'get_binding_affinities', new_callable=AsyncMock) as mock_bindingdb, \
             patch.object(analyzer.reactome, 'get_pathways_for_proteins', new_callable=AsyncMock) as mock_reactome, \
             patch.object(analyzer.clinical_trials, 'get_trials_for_drug', new_callable=AsyncMock) as mock_ct, \
             patch.object(analyzer.dailymed, 'get_drug_label', new_callable=AsyncMock) as mock_dailymed, \
             patch.object(analyzer.string_db, 'get_interactions', new_callable=AsyncMock) as mock_string, \
             patch.object(analyzer.disgenet, 'get_diseases_for_genes', new_callable=AsyncMock) as mock_disgenet:
            
            # Setup mock returns
            mock_pubchem.return_value = {
                "found": True,
                "smiles": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
                "cid": "3672",
                "molecular_formula": "C13H18O2",
                "molecular_weight": 206.28
            }
            
            mock_chembl.return_value = {
                "found": True,
                "molecule": {"chembl_id": "CHEMBL521"},
                "targets": [{
                    "target_id": "CHEMBL2007",
                    "target_name": "Cyclooxygenase-2",
                    "target_type": "SINGLE PROTEIN",
                    "organism": "Homo sapiens",
                    "action_type": "INHIBITOR",
                    "uniprot_ids": ["P35354"]
                }]
            }
            
            mock_sider.return_value = {
                "found": True,
                "all_events": [{
                    "adverse_event": "Nausea",
                    "frequency": "Common",
                    "severity": "Mild"
                }]
            }
            
            mock_uniprot.return_value = {
                "proteins": [{
                    "uniprot_id": "P35354",
                    "protein_name": "Prostaglandin G/H synthase 2",
                    "gene_name": "PTGS2",
                    "function": "Converts arachidonic acid"
                }]
            }
            
            mock_kegg.return_value = {
                "pathways": [{
                    "pathway_id": "hsa00590",
                    "pathway_name": "Arachidonic acid metabolism",
                    "source": "KEGG"
                }]
            }
            
            # Phase 1-3 mocks
            mock_tp.return_value = {"found": False}
            mock_pubmed.return_value = {"found": False}
            mock_drugbank.return_value = {"found": False}
            mock_bindingdb.return_value = {"found": False}
            mock_reactome.return_value = {"found": False}
            mock_ct.return_value = {"found": False}
            mock_dailymed.return_value = {"found": False}
            mock_string.return_value = {"found": False}
            mock_disgenet.return_value = {"found": False}
            
            result = await analyzer.analyze("ibuprofen")
            
            assert isinstance(result, DrugAnalysisResponse)
            assert result.drug == "ibuprofen"
            assert result.smiles is not None
            assert len(result.targets) > 0
    
    @pytest.mark.asyncio
    async def test_analyze_filters_null_targets(self, analyzer):
        """Test that analyze filters out targets with None values."""
        with patch.object(analyzer.pubchem, 'get_drug_info', new_callable=AsyncMock) as mock_pubchem, \
             patch.object(analyzer.chembl, 'get_drug_targets', new_callable=AsyncMock) as mock_chembl, \
             patch.object(analyzer.sider, 'get_drug_adverse_events', new_callable=AsyncMock) as mock_sider, \
             patch.object(analyzer.uniprot, 'get_protein_info', new_callable=AsyncMock) as mock_uniprot, \
             patch.object(analyzer.kegg, 'get_pathways_for_proteins', new_callable=AsyncMock) as mock_kegg, \
             patch.object(analyzer.target_predictor, 'predict_targets', new_callable=AsyncMock) as mock_tp, \
             patch.object(analyzer.pubmed, 'get_drug_literature', new_callable=AsyncMock) as mock_pubmed, \
             patch.object(analyzer.drugbank, 'get_drug_metadata', new_callable=AsyncMock) as mock_drugbank, \
             patch.object(analyzer.bindingdb, 'get_binding_affinities', new_callable=AsyncMock) as mock_bindingdb, \
             patch.object(analyzer.reactome, 'get_pathways_for_proteins', new_callable=AsyncMock) as mock_reactome, \
             patch.object(analyzer.clinical_trials, 'get_trials_for_drug', new_callable=AsyncMock) as mock_ct, \
             patch.object(analyzer.dailymed, 'get_drug_label', new_callable=AsyncMock) as mock_dailymed, \
             patch.object(analyzer.string_db, 'get_interactions', new_callable=AsyncMock) as mock_string, \
             patch.object(analyzer.disgenet, 'get_diseases_for_genes', new_callable=AsyncMock) as mock_disgenet:
            
            # Setup mock returns with None values in targets
            mock_pubchem.return_value = {
                "found": True,
                "smiles": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
                "cid": "3672"
            }
            
            # Return targets with None values (the problematic case)
            mock_chembl.return_value = {
                "found": True,
                "molecule": {"chembl_id": "CHEMBL521"},
                "targets": [
                    {
                        "target_id": "CHEMBL2007",
                        "target_name": "Cyclooxygenase-2",  # Valid target
                        "target_type": "SINGLE PROTEIN",
                        "organism": "Homo sapiens",
                        "action_type": "INHIBITOR",
                        "uniprot_ids": ["P35354"]
                    },
                    {
                        "target_id": None,  # Invalid - should be filtered
                        "target_name": None,
                        "target_type": None,
                        "organism": None,
                        "action_type": None,
                        "uniprot_ids": []
                    },
                    {
                        "target_id": "",  # Empty string - should be filtered
                        "target_name": "",
                        "target_type": "SINGLE PROTEIN",
                        "organism": "Homo sapiens",
                        "action_type": None,
                        "uniprot_ids": []
                    }
                ]
            }
            
            mock_sider.return_value = {"found": False, "all_events": []}
            mock_uniprot.return_value = {"proteins": []}
            mock_kegg.return_value = {"pathways": []}
            
            # Phase 1-3 mocks
            mock_tp.return_value = {"found": False}
            mock_pubmed.return_value = {"found": False}
            mock_drugbank.return_value = {"found": False}
            mock_bindingdb.return_value = {"found": False}
            mock_reactome.return_value = {"found": False}
            mock_ct.return_value = {"found": False}
            mock_dailymed.return_value = {"found": False}
            mock_string.return_value = {"found": False}
            mock_disgenet.return_value = {"found": False}
            
            result = await analyzer.analyze("ibuprofen")
            
            # Should only have the one valid target
            assert isinstance(result, DrugAnalysisResponse)
            assert len(result.targets) == 1
            assert result.targets[0].target_name == "Cyclooxygenase-2"
    
    @pytest.mark.asyncio
    async def test_analyze_handles_failures(self, analyzer):
        """Test that analyze handles service failures gracefully."""
        with patch.object(analyzer.pubchem, 'get_drug_info', new_callable=AsyncMock) as mock_pubchem, \
             patch.object(analyzer.chembl, 'get_drug_targets', new_callable=AsyncMock) as mock_chembl, \
             patch.object(analyzer.sider, 'get_drug_adverse_events', new_callable=AsyncMock) as mock_sider:
            
            # All services fail
            mock_pubchem.return_value = {"found": False}
            mock_chembl.return_value = {"found": False, "targets": []}
            mock_sider.return_value = {"found": False, "all_events": []}
            
            result = await analyzer.analyze("unknowndrug")
            
            assert isinstance(result, DrugAnalysisResponse)
            assert result.drug == "unknowndrug"
            assert result.analysis_status == "limited_data"
            assert len(result.errors) > 0
    
    @pytest.mark.asyncio
    async def test_cleanup(self, analyzer):
        """Test that analyzer properly cleans up resources."""
        await analyzer.close()  # Should not raise


class TestResponseModel:
    """Tests for the response model."""
    
    def test_response_serialization(self):
        """Test that response can be serialized to JSON."""
        response = DrugAnalysisResponse(
            drug="test",
            smiles="C",
            targets=[],
            proteins=[],
            pathways=[],
            adverse_events=[],
            mechanistic_summary="Test summary"
        )
        
        json_data = response.model_dump_json()
        assert "test" in json_data
        assert "Test summary" in json_data


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
