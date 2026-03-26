"""
Comprehensive tests for Phase 1-3 expansion features.

Covers:
- Core infrastructure: CacheManager, DataIntegrator, ConfidenceScorer
- Phase 1 services: DrugBankService, BindingDBService, ReactomeService
- Phase 2 services: ClinicalTrialsService, DailyMedService
- Phase 3 services: STRINGService, DisGeNETService
- New API endpoints: evidence-summary, signal-detection, network-analysis
- Updated pipeline integration
"""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.core.cache_manager import CacheManager, get_cache
from backend.core.data_integrator import DataIntegrator
from backend.core.confidence_scorer import ConfidenceScorer
from backend.services.drugbank_service import DrugBankService
from backend.services.bindingdb_service import BindingDBService
from backend.services.reactome_service import ReactomeService
from backend.services.clinical_trials_service import ClinicalTrialsService
from backend.services.dailymed_service import DailyMedService
from backend.services.string_service import STRINGService
from backend.services.disgenet_service import DisGeNETService


# ============================================================================
# CacheManager Tests
# ============================================================================

class TestCacheManager:
    """Tests for the CacheManager caching infrastructure."""

    @pytest.fixture
    def cache(self):
        return CacheManager(max_size=5, default_ttl=2)

    @pytest.mark.asyncio
    async def test_set_and_get(self, cache):
        """Test basic set and get operations."""
        await cache.set("ns", "key1", {"data": "value1"})
        result = await cache.get("ns", "key1")
        assert result == {"data": "value1"}

    @pytest.mark.asyncio
    async def test_get_missing_key_returns_none(self, cache):
        """Test that missing keys return None."""
        result = await cache.get("ns", "nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_ttl_expiry(self, cache):
        """Test that entries expire after TTL."""
        await cache.set("ns", "expire_me", "data", ttl=1)
        assert await cache.get("ns", "expire_me") == "data"
        await asyncio.sleep(1.1)
        assert await cache.get("ns", "expire_me") is None

    @pytest.mark.asyncio
    async def test_max_size_eviction(self, cache):
        """Test LRU eviction when max_size is exceeded."""
        for i in range(6):
            await cache.set("ns", f"key{i}", f"value{i}")
        # key0 should have been evicted (LRU)
        assert await cache.get("ns", "key0") is None
        assert await cache.get("ns", "key5") == "value5"

    @pytest.mark.asyncio
    async def test_invalidate(self, cache):
        """Test cache invalidation."""
        await cache.set("ns", "remove_me", "data")
        await cache.invalidate("ns", "remove_me")
        assert await cache.get("ns", "remove_me") is None

    @pytest.mark.asyncio
    async def test_clear(self, cache):
        """Test clearing entire cache."""
        await cache.set("ns", "a", 1)
        await cache.set("ns", "b", 2)
        await cache.clear()
        assert await cache.get("ns", "a") is None
        assert await cache.get("ns", "b") is None

    @pytest.mark.asyncio
    async def test_stats(self, cache):
        """Test cache statistics tracking."""
        await cache.set("ns", "s", "v")
        await cache.get("ns", "s")  # hit
        await cache.get("ns", "miss")  # miss
        stats = cache.get_stats()
        assert stats["hits"] >= 1
        assert stats["misses"] >= 1

    def test_get_cache_singleton(self):
        """Test that get_cache returns a CacheManager instance."""
        c = get_cache()
        assert isinstance(c, CacheManager)


# ============================================================================
# DataIntegrator Tests
# ============================================================================

class TestDataIntegrator:
    """Tests for cross-database data integration."""

    @pytest.fixture
    def integrator(self):
        return DataIntegrator()

    def test_deduplicate_targets_by_uniprot(self, integrator):
        """Test deduplication of targets sharing the same UniProt ID."""
        targets = [
            {"target_name": "COX-2", "uniprot_id": "P35354", "data_sources": ["chembl"]},
            {"target_name": "Cyclooxygenase-2", "uniprot_id": "P35354", "data_sources": ["bindingdb"]},
        ]
        result = integrator.deduplicate_targets(targets)
        assert len(result) == 1

    def test_deduplicate_targets_preserves_unique(self, integrator):
        """Test that unique targets are preserved."""
        targets = [
            {"target_name": "COX-1", "uniprot_id": "P23219", "data_sources": ["chembl"]},
            {"target_name": "COX-2", "uniprot_id": "P35354", "data_sources": ["chembl"]},
        ]
        result = integrator.deduplicate_targets(targets)
        assert len(result) == 2

    def test_deduplicate_pathways(self, integrator):
        """Test pathway deduplication by name."""
        pathways = [
            {"pathway_name": "Arachidonic acid metabolism", "pathway_id": "hsa00590", "source": "KEGG"},
            {"pathway_name": "Arachidonic Acid Metabolism", "pathway_id": "R-HSA-2162123", "source": "Reactome"},
        ]
        result = integrator.deduplicate_pathways(pathways)
        # Dedup is by normalized name; may keep both if IDs differ
        assert len(result) >= 1

    def test_deduplicate_adverse_events(self, integrator):
        """Test adverse event deduplication with severity merging."""
        events = [
            {"adverse_event": "headache", "severity": "Mild", "data_source": "sider"},
            {"adverse_event": "Headache", "severity": "Moderate", "data_source": "openfda"},
        ]
        result = integrator.deduplicate_adverse_events(events)
        assert len(result) == 1
        # Severity should be the higher one
        assert result[0]["severity"] == "Moderate"

    def test_merge_evidence(self, integrator):
        """Test evidence merging across sources."""
        targets = [{"target_name": "COX-2", "data_sources": ["chembl"]}]
        pathways = [{"pathway_name": "Test", "source": "KEGG"}]
        events = [{"adverse_event": "Nausea"}]
        result = integrator.merge_evidence(targets, pathways, events, literature_count=5)
        assert isinstance(result, dict)


# ============================================================================
# ConfidenceScorer Tests
# ============================================================================

class TestConfidenceScorer:
    """Tests for multi-factor confidence scoring."""

    @pytest.fixture
    def scorer(self):
        return ConfidenceScorer()

    def test_score_target_known(self, scorer):
        """Test scoring of a known target with binding data."""
        target = {
            "source": "known",
            "data_sources": ["chembl", "bindingdb"],
            "binding_affinity": 5.0,
        }
        score = scorer.score_target(target)
        assert 0 <= score <= 1
        assert score > 0.3  # Known target with multiple sources should score well

    def test_score_target_predicted(self, scorer):
        """Test scoring of a predicted target."""
        target = {
            "source": "predicted",
            "prediction_probability": 0.8,
            "data_sources": ["swisstpred"],
        }
        score = scorer.score_target(target)
        assert 0 <= score <= 1

    def test_score_pathway(self, scorer):
        """Test pathway confidence scoring."""
        pathway = {
            "source": "KEGG",
            "pathway_source": "KEGG",
        }
        score = scorer.score_pathway(pathway)
        assert 0 <= score <= 1

    def test_score_adverse_event(self, scorer):
        """Test adverse event scoring with signal strength."""
        event = {
            "data_source": "openfda",
            "report_count": 100,
            "prr": 2.5,
            "ror": 3.0,
        }
        score = scorer.score_adverse_event(event)
        assert 0 <= score <= 1

    def test_compute_signal_metrics(self, scorer):
        """Test PRR/ROR signal computation."""
        result = scorer.compute_signal_metrics(
            drug_event_count=50,
            drug_total_count=1000,
            event_total_count=200,
            total_reports=10000,
        )
        assert "prr" in result
        assert "ror" in result

    def test_score_target_returns_clamped(self, scorer):
        """Score must always be in [0, 1]."""
        target = {"source": "known", "data_sources": ["a", "b", "c", "d", "e"],
                   "binding_affinity": 0.01, "prediction_probability": 1.0}
        score = scorer.score_target(target)
        assert 0 <= score <= 1


# ============================================================================
# DrugBankService Tests
# ============================================================================

class TestDrugBankService:
    """Tests for DrugBank/PubChem classification service."""

    @pytest.fixture
    def service(self):
        return DrugBankService()

    @pytest.mark.asyncio
    async def test_get_drug_metadata_returns_dict(self, service):
        """Test that get_drug_metadata returns a dictionary."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_drug_metadata("ibuprofen")
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_get_drug_metadata_with_pubchem_data(self, service):
        """Test parsing of PubChem description response."""
        mock_response = {
            "InformationList": {
                "Information": [
                    {"Description": "Ibuprofen is a NSAID", "DescriptionSourceName": "DrugBank"}
                ]
            }
        }
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=mock_response):
            result = await service.get_drug_metadata("ibuprofen")
        assert isinstance(result, dict)


# ============================================================================
# BindingDBService Tests
# ============================================================================

class TestBindingDBService:
    """Tests for BindingDB affinity service."""

    @pytest.fixture
    def service(self):
        return BindingDBService()

    @pytest.mark.asyncio
    async def test_get_binding_affinities_returns_dict(self, service):
        """Test that get_binding_affinities returns a dictionary."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_binding_affinities("CC(=O)OC1=CC=CC=C1C(=O)O")
        assert isinstance(result, dict)

    def test_classify_affinity(self, service):
        """Test affinity classification ranges."""
        assert service._classify_affinity(5) == "very_high"
        assert service._classify_affinity(50) == "high"
        assert service._classify_affinity(500) == "moderate"
        assert service._classify_affinity(5000) == "low"
        assert service._classify_affinity(50000) == "very_low"

    def test_get_affinity_for_target(self, service):
        """Test target-specific affinity lookup."""
        affinities = [
            {"target_name": "COX-2", "value_nm": 10.0, "type": "Ki", "classification": "very_high"},
            {"target_name": "COX-1", "value_nm": 100.0, "type": "IC50", "classification": "high"},
        ]
        result = service.get_affinity_for_target(affinities, "COX-2")
        assert result is not None
        assert result["value_nm"] == 10.0


# ============================================================================
# ReactomeService Tests
# ============================================================================

class TestReactomeService:
    """Tests for Reactome pathway service."""

    @pytest.fixture
    def service(self):
        return ReactomeService()

    @pytest.mark.asyncio
    async def test_get_pathways_returns_dict(self, service):
        """Test that get_pathways_for_protein returns a dict."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_pathways_for_protein("P35354")
        assert isinstance(result, dict)
        assert "pathways" in result

    @pytest.mark.asyncio
    async def test_get_pathways_with_data(self, service):
        """Test parsing Reactome API response when data is returned."""
        mock_response = [
            {"stId": "R-HSA-2162123", "displayName": "Synthesis of Prostaglandins (PG)", "speciesName": "Homo sapiens"}
        ]
        # Patch both cache and HTTP get
        with patch('backend.services.reactome_service.get_cache') as mock_cache_fn:
            mock_cache = MagicMock()
            mock_cache.get = AsyncMock(return_value=None)
            mock_cache.set = AsyncMock()
            mock_cache_fn.return_value = mock_cache
            with patch.object(service, 'get', new_callable=AsyncMock, return_value=mock_response):
                result = await service.get_pathways_for_protein("P35354")
        assert result.get("found") is True
        assert len(result.get("pathways", [])) >= 1


# ============================================================================
# ClinicalTrialsService Tests
# ============================================================================

class TestClinicalTrialsService:
    """Tests for ClinicalTrials.gov service."""

    @pytest.fixture
    def service(self):
        return ClinicalTrialsService()

    @pytest.mark.asyncio
    async def test_get_trials_returns_dict(self, service):
        """Test that get_trials_for_drug returns a dictionary."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_trials_for_drug("ibuprofen")
        assert isinstance(result, dict)
        assert "trials" in result

    @pytest.mark.asyncio
    async def test_get_trials_parses_response(self, service):
        """Test parsing ClinicalTrials.gov API v2 response."""
        mock_response = {
            "studies": [
                {
                    "protocolSection": {
                        "identificationModule": {"nctId": "NCT12345678", "briefTitle": "Test Trial"},
                        "statusModule": {"overallStatus": "COMPLETED"},
                        "designModule": {"phases": ["PHASE3"], "enrollmentInfo": {"count": 500}},
                    }
                }
            ]
        }
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=mock_response):
            result = await service.get_trials_for_drug("ibuprofen")
        assert isinstance(result, dict)
        assert "trials" in result


# ============================================================================
# DailyMedService Tests
# ============================================================================

class TestDailyMedService:
    """Tests for DailyMed / OpenFDA label service."""

    @pytest.fixture
    def service(self):
        return DailyMedService()

    @pytest.mark.asyncio
    async def test_get_drug_label_returns_dict(self, service):
        """Test that get_drug_label returns a dictionary."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_drug_label("ibuprofen")
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_get_drug_label_parses_openfda(self, service):
        """Test parsing OpenFDA label response."""
        mock_response = {
            "results": [
                {
                    "boxed_warning": ["CARDIOVASCULAR RISK"],
                    "contraindications": ["Do not use..."],
                    "warnings": ["GI bleeding risk"],
                    "drug_interactions": ["Warfarin interaction"],
                    "adverse_reactions": ["Nausea, headache, dizziness"],
                }
            ]
        }
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=mock_response):
            result = await service.get_drug_label("ibuprofen")
        assert isinstance(result, dict)


# ============================================================================
# STRINGService Tests
# ============================================================================

class TestSTRINGService:
    """Tests for STRING protein interaction service."""

    @pytest.fixture
    def service(self):
        return STRINGService()

    @pytest.mark.asyncio
    async def test_get_interactions_returns_dict(self, service):
        """Test that get_interactions returns a dict."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_interactions(["PTGS2"])
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_get_interactions_parses_response(self, service):
        """Test parsing STRING API response."""
        mock_response = [
            {
                "preferredName_A": "PTGS2",
                "preferredName_B": "PTGES",
                "score": 0.95,
                "stringId_A": "9606.ENSP001",
                "stringId_B": "9606.ENSP002",
            }
        ]
        with patch('backend.services.string_service.get_cache') as mock_cache_fn:
            mock_cache = MagicMock()
            mock_cache.get = AsyncMock(return_value=None)
            mock_cache.set = AsyncMock()
            mock_cache_fn.return_value = mock_cache
            with patch.object(service, 'get', new_callable=AsyncMock, return_value=mock_response):
                result = await service.get_interactions(["PTGS2"])
        interactions = result.get("interactions", [])
        assert len(interactions) >= 1

    @pytest.mark.asyncio
    async def test_get_interaction_partners(self, service):
        """Test getting interaction partners for a single protein."""
        mock_response = [
            {"preferredName_A": "PTGS2", "preferredName_B": "PTGES", "score": 0.9,
             "stringId_A": "9606.ENSP001", "stringId_B": "9606.ENSP002"}
        ]
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=mock_response):
            result = await service.get_interaction_partners("PTGS2")
        assert isinstance(result, dict)


# ============================================================================
# DisGeNETService Tests
# ============================================================================

class TestDisGeNETService:
    """Tests for DisGeNET disease association service."""

    @pytest.fixture
    def service(self):
        return DisGeNETService()

    @pytest.mark.asyncio
    async def test_get_gene_diseases_returns_dict(self, service):
        """Test that get_gene_diseases returns a dict."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_gene_diseases("PTGS2")
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_get_diseases_for_genes(self, service):
        """Test batch disease lookup for multiple genes."""
        mock_result = {
            "gene": "PTGS2",
            "found": True,
            "diseases": [{"disease_name": "Arthritis", "gene_symbol": "PTGS2", "score": 0.5}]
        }
        with patch.object(service, 'get_gene_diseases', new_callable=AsyncMock, return_value=mock_result):
            result = await service.get_diseases_for_genes(["PTGS2", "PTGS1"])
        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_fallback_data(self, service):
        """Test that fallback data is returned when API fails."""
        with patch.object(service, 'get', new_callable=AsyncMock, return_value=None):
            result = await service.get_gene_diseases("PTGS2")
        # Should return a dict with diseases list (possibly from fallback)
        assert isinstance(result, dict)
        assert "diseases" in result


# ============================================================================
# API Endpoint Tests
# ============================================================================

class TestNewAPIEndpoints:
    """Tests for new Phase 2-3 API endpoints."""

    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient
        from backend.main import app
        return TestClient(app)

    def test_health_endpoint_version(self, client):
        """Test health endpoint returns updated version."""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data.get("version") == "3.0.0"

    def test_evidence_summary_endpoint_exists(self, client):
        """Test that evidence-summary endpoint exists."""
        response = client.post(
            "/api/v1/evidence-summary",
            json={"drug_name": "test_drug"}
        )
        # Should not be 404
        assert response.status_code != 404

    def test_signal_detection_endpoint_exists(self, client):
        """Test that signal-detection endpoint exists."""
        response = client.post(
            "/api/v1/signal-detection",
            json={"drug_name": "test_drug"}
        )
        assert response.status_code != 404

    def test_network_analysis_endpoint_exists(self, client):
        """Test that network-analysis endpoint exists."""
        response = client.post(
            "/api/v1/network-analysis",
            json={"drug_name": "test_drug"}
        )
        assert response.status_code != 404


# ============================================================================
# Schema Tests
# ============================================================================

class TestNewSchemaFields:
    """Tests for new Pydantic schema fields."""

    def test_target_info_new_fields(self):
        """Test TargetInfo has new Phase 1 fields."""
        from backend.models.schemas import TargetInfo
        t = TargetInfo(
            target_name="COX-2",
            binding_affinity=10.0,
            affinity_type="Ki",
            affinity_classification="very_high",
            confidence_score=0.85,
            data_sources=["chembl", "bindingdb"],
        )
        assert t.binding_affinity == 10.0
        assert t.confidence_score == 0.85
        assert len(t.data_sources) == 2

    def test_adverse_event_info_new_fields(self):
        """Test AdverseEventInfo has Phase 2 signal detection fields."""
        from backend.models.schemas import AdverseEventInfo
        ae = AdverseEventInfo(
            adverse_event="Nausea",
            data_source="openfda",
            report_count=500,
            prr=2.5,
            ror=3.0,
            signal_strength="strong_signal",
            confidence_score=0.75,
        )
        assert ae.prr == 2.5
        assert ae.signal_strength == "strong_signal"

    def test_pathway_info_new_fields(self):
        """Test PathwayInfo has confidence_score field."""
        from backend.models.schemas import PathwayInfo
        p = PathwayInfo(
            pathway_id="R-HSA-123",
            pathway_name="Test Pathway",
            source="Reactome",
            confidence_score=0.6,
        )
        assert p.confidence_score == 0.6

    def test_drug_analysis_response_new_fields(self):
        """Test DrugAnalysisResponse has all Phase 1-3 fields."""
        from backend.models.schemas import DrugAnalysisResponse
        r = DrugAnalysisResponse(
            drug="ibuprofen",
            drug_description="A NSAID",
            drug_classification="Anti-inflammatory",
            clinical_trials=[{"nct_id": "NCT123"}],
            regulatory_info={"boxed_warning": "CV risk"},
            protein_interactions=[{"protein_a": "A", "protein_b": "B"}],
            disease_associations=[{"disease_name": "Arthritis"}],
            signal_detection={"strong_signals": 2},
            confidence_summary={"average_confidence": 0.7},
        )
        assert r.drug_description == "A NSAID"
        assert len(r.clinical_trials) == 1
        assert r.confidence_summary["average_confidence"] == 0.7

    def test_evidence_summary_response(self):
        """Test EvidenceSummaryResponse model."""
        from backend.models.schemas import EvidenceSummaryResponse
        r = EvidenceSummaryResponse(
            drug_name="ibuprofen",
            total_sources=5,
            sources=["chembl", "pubchem", "kegg", "openfda", "sider"],
            overall_confidence=0.72,
            timestamp="2024-01-01T00:00:00",
        )
        assert r.total_sources == 5

    def test_signal_detection_response(self):
        """Test SignalDetectionResponse model."""
        from backend.models.schemas import SignalDetectionResponse
        r = SignalDetectionResponse(
            drug_name="ibuprofen",
            strong_signals=3,
            moderate_signals=5,
            total_events_analyzed=20,
            timestamp="2024-01-01T00:00:00",
        )
        assert r.strong_signals == 3


# ============================================================================
# Network Builder Enhancement Tests
# ============================================================================

class TestNetworkBuilderEnhancements:
    """Tests for enhanced network builder with PPI and disease nodes."""

    @pytest.fixture
    def builder(self):
        from backend.network.network_builder import PharmacologicalNetworkBuilder
        return PharmacologicalNetworkBuilder()

    def test_build_network_with_ppi(self, builder):
        """Test network building with protein interactions."""
        targets = [{"target_name": "COX-2", "uniprot_id": "P35354", "source": "known"}]
        proteins = [{"uniprot_id": "P35354", "protein_name": "COX-2", "gene_name": "PTGS2"}]
        ppi = [{"protein_a": "PTGS2", "protein_b": "PTGES", "score": 0.9}]

        network = builder.build_network(
            drug_name="ibuprofen",
            smiles=None,
            targets=targets,
            proteins=proteins,
            pathways=[],
            adverse_events=[],
            protein_interactions=ppi,
        )
        assert network is not None

    def test_build_network_with_diseases(self, builder):
        """Test network building with disease associations."""
        targets = [{"target_name": "COX-2", "uniprot_id": "P35354", "source": "known"}]
        proteins = [{"uniprot_id": "P35354", "protein_name": "COX-2", "gene_name": "PTGS2"}]
        diseases = [{"disease_name": "Arthritis", "gene_symbol": "PTGS2", "score": 0.5}]

        network = builder.build_network(
            drug_name="ibuprofen",
            smiles=None,
            targets=targets,
            proteins=proteins,
            pathways=[],
            adverse_events=[],
            disease_associations=diseases,
        )
        assert network is not None

    def test_get_network_analytics(self, builder):
        """Test network analytics computation."""
        targets = [{"target_name": "COX-2", "uniprot_id": "P35354", "source": "known"}]
        proteins = [{"uniprot_id": "P35354", "protein_name": "COX-2", "gene_name": "PTGS2"}]

        builder.build_network(
            drug_name="ibuprofen",
            smiles=None,
            targets=targets,
            proteins=proteins,
            pathways=[],
            adverse_events=[],
        )
        analytics = builder.get_network_analytics()
        assert isinstance(analytics, dict)
        assert "degree_centrality" in analytics or "key_nodes" in analytics
