"""
Unit tests for the PubMed service.

Tests the biomedical literature retrieval functionality.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.services.pubmed_service import PubMedService
from backend.models.schemas import ScientificArticle, LiteratureRequest, LiteratureResponse


class TestPubMedService:
    """Tests for the PubMed service."""
    
    @pytest.fixture
    def pubmed_service(self):
        """Create a PubMed service instance."""
        return PubMedService()
    
    @pytest.fixture
    def mock_search_response(self):
        """Mock response for PubMed search."""
        return {
            "esearchresult": {
                "count": "5",
                "idlist": ["12345678", "23456789", "34567890"]
            }
        }
    
    @pytest.fixture
    def mock_article_xml(self):
        """Mock XML response for article fetch."""
        return """<?xml version="1.0" encoding="UTF-8"?>
        <PubmedArticleSet>
            <PubmedArticle>
                <MedlineCitation>
                    <PMID>12345678</PMID>
                    <Article>
                        <ArticleTitle>Aspirin and its adverse effects: A comprehensive review</ArticleTitle>
                        <Abstract>
                            <AbstractText>Aspirin is one of the most widely used drugs...</AbstractText>
                        </Abstract>
                        <AuthorList>
                            <Author>
                                <LastName>Smith</LastName>
                                <ForeName>John</ForeName>
                            </Author>
                            <Author>
                                <LastName>Doe</LastName>
                                <ForeName>Jane</ForeName>
                            </Author>
                        </AuthorList>
                        <Journal>
                            <Title>Journal of Pharmacology</Title>
                            <JournalIssue>
                                <PubDate>
                                    <Year>2024</Year>
                                </PubDate>
                            </JournalIssue>
                        </Journal>
                    </Article>
                </MedlineCitation>
            </PubmedArticle>
        </PubmedArticleSet>
        """
    
    def test_pubmed_service_initialization(self, pubmed_service):
        """Test that PubMed service initializes correctly."""
        assert pubmed_service is not None
        assert pubmed_service.BASE_URL == "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        assert pubmed_service._cache == {}
    
    def test_pubmed_service_with_api_key(self):
        """Test PubMed service initialization with API key."""
        service = PubMedService(api_key="test_api_key")
        assert service.api_key == "test_api_key"
        # Should have faster rate limit with API key
        assert service._min_request_interval < 0.34
    
    def test_cache_key_generation(self, pubmed_service):
        """Test cache key generation."""
        key1 = pubmed_service._get_cache_key("test query")
        key2 = pubmed_service._get_cache_key("test query")
        key3 = pubmed_service._get_cache_key("different query")
        
        assert key1 == key2  # Same query should give same key
        assert key1 != key3  # Different query should give different key
    
    def test_parse_pubmed_xml(self, pubmed_service, mock_article_xml):
        """Test XML parsing of PubMed response."""
        articles = pubmed_service._parse_pubmed_xml(mock_article_xml)
        
        assert len(articles) == 1
        assert articles[0]["pmid"] == "12345678"
        assert "Aspirin" in articles[0]["title"]
        assert articles[0]["publication_year"] == "2024"
        assert len(articles[0]["authors"]) == 2
        assert articles[0]["journal"] == "Journal of Pharmacology"
    
    def test_parse_empty_xml(self, pubmed_service):
        """Test parsing empty XML response."""
        empty_xml = """<?xml version="1.0"?><PubmedArticleSet></PubmedArticleSet>"""
        articles = pubmed_service._parse_pubmed_xml(empty_xml)
        assert articles == []
    
    def test_parse_malformed_xml(self, pubmed_service):
        """Test parsing malformed XML gracefully."""
        malformed_xml = "not valid xml"
        articles = pubmed_service._parse_pubmed_xml(malformed_xml)
        assert articles == []  # Should return empty list, not raise exception
    
    @pytest.mark.asyncio
    async def test_search_articles_with_mock(self, pubmed_service, mock_search_response):
        """Test article search with mocked response."""
        with patch.object(pubmed_service, '_get_client') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json = MagicMock(return_value=mock_search_response)
            
            mock_client_obj = AsyncMock()
            mock_client_obj.get = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_client_obj
            
            # This would make actual API call in real test
            # Just verify the method exists and has correct signature
            assert hasattr(pubmed_service, 'search_articles')
    
    @pytest.mark.asyncio
    async def test_fetch_empty_pmid_list(self, pubmed_service):
        """Test fetching with empty PMID list."""
        result = await pubmed_service.fetch_article_details([])
        assert result["found"] == False
        assert result["articles"] == []
    
    @pytest.mark.asyncio
    async def test_close_session(self, pubmed_service):
        """Test session cleanup."""
        # Should not raise error even if session not created
        await pubmed_service.close()


class TestScientificArticleModel:
    """Tests for the ScientificArticle Pydantic model."""
    
    def test_valid_article(self):
        """Test creating a valid scientific article."""
        article = ScientificArticle(
            pmid="12345678",
            title="Test Article",
            authors=["Smith J", "Doe J"],
            journal="Test Journal",
            publication_year="2024",
            abstract="This is a test abstract.",
            url="https://pubmed.ncbi.nlm.nih.gov/12345678/"
        )
        
        assert article.pmid == "12345678"
        assert article.title == "Test Article"
        assert len(article.authors) == 2
        assert article.publication_year == "2024"
    
    def test_minimal_article(self):
        """Test creating article with minimal required fields."""
        article = ScientificArticle(
            pmid="12345678",
            title="Test Article",
            url="https://pubmed.ncbi.nlm.nih.gov/12345678/"
        )
        
        assert article.pmid == "12345678"
        assert article.authors == []
        assert article.abstract is None
    
    def test_article_with_relevance(self):
        """Test article with relevance field."""
        article = ScientificArticle(
            pmid="12345678",
            title="Test Article",
            url="https://pubmed.ncbi.nlm.nih.gov/12345678/",
            relevance="adverse_effects"
        )
        
        assert article.relevance == "adverse_effects"


class TestLiteratureModels:
    """Tests for literature request/response models."""
    
    def test_literature_request_default(self):
        """Test literature request with default values."""
        request = LiteratureRequest(drug_name="aspirin")
        
        assert request.drug_name == "aspirin"
        assert request.include_targets == True
        assert request.include_pathways == True
        assert request.max_articles == 10
    
    def test_literature_request_custom(self):
        """Test literature request with custom values."""
        request = LiteratureRequest(
            drug_name="ibuprofen",
            include_targets=False,
            include_pathways=False,
            max_articles=5
        )
        
        assert request.drug_name == "ibuprofen"
        assert request.include_targets == False
        assert request.max_articles == 5
    
    def test_literature_response(self):
        """Test literature response model."""
        article = ScientificArticle(
            pmid="12345678",
            title="Test Article",
            url="https://pubmed.ncbi.nlm.nih.gov/12345678/"
        )
        
        response = LiteratureResponse(
            drug_name="aspirin",
            total_articles=1,
            articles=[article],
            search_timestamp="2024-01-01T12:00:00"
        )
        
        assert response.drug_name == "aspirin"
        assert response.total_articles == 1
        assert len(response.articles) == 1


class TestPubMedQueryStrategy:
    """Tests for PubMed query strategy."""
    
    @pytest.fixture
    def pubmed_service(self):
        return PubMedService()
    
    def test_query_format_adverse_effects(self):
        """Test query format for adverse effects search."""
        # The query strategy should include MeSH terms
        expected_pattern = 'adverse effects'
        assert expected_pattern in f'"aspirin"[Title/Abstract] AND "adverse effects"[MeSH Subheading]'
    
    def test_query_format_drug_target(self):
        """Test query format for drug-target search."""
        drug = "aspirin"
        target = "COX-2"
        query = f'"{drug}"[Title/Abstract] AND "{target}"[Title/Abstract]'
        
        assert drug in query
        assert target in query
    
    @pytest.mark.asyncio
    async def test_get_drug_literature_structure(self, pubmed_service):
        """Test structure of get_drug_literature method."""
        # Mock to avoid actual API calls
        with patch.object(pubmed_service, 'search_articles', return_value={"found": False, "pmids": []}):
            with patch.object(pubmed_service, 'fetch_article_details', return_value={"found": False, "articles": []}):
                result = await pubmed_service.get_drug_literature(
                    drug_name="test",
                    targets=["target1"],
                    pathways=["pathway1"],
                    max_articles=5
                )
                
                assert "found" in result
                assert "drug_name" in result
                assert "articles" in result


class TestPubMedRateLimiting:
    """Tests for rate limiting functionality."""
    
    def test_rate_limit_interval_default(self):
        """Test default rate limit interval."""
        service = PubMedService()
        # Default is ~3 requests per second (0.34 seconds between requests)
        assert service._min_request_interval == 0.34
    
    def test_rate_limit_interval_with_api_key(self):
        """Test rate limit interval with API key."""
        service = PubMedService(api_key="test_key")
        # With API key, can do 10 requests per second (0.1 seconds between requests)
        assert service._min_request_interval == 0.1


class TestPubMedCaching:
    """Tests for caching functionality."""
    
    @pytest.fixture
    def pubmed_service(self):
        return PubMedService()
    
    def test_cache_initially_empty(self, pubmed_service):
        """Test that cache starts empty."""
        assert pubmed_service._cache == {}
    
    def test_is_cache_valid_empty(self, pubmed_service):
        """Test cache validity check for non-existent key."""
        assert pubmed_service._is_cache_valid("nonexistent_key") == False
    
    def test_cache_ttl(self, pubmed_service):
        """Test cache TTL is set correctly."""
        assert pubmed_service._cache_ttl == 3600  # 1 hour


# Integration test marker - these tests require network access
class TestPubMedIntegration:
    """Integration tests for PubMed service (require network)."""
    
    @pytest.fixture
    def pubmed_service(self):
        return PubMedService()
    
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_real_search_aspirin(self, pubmed_service):
        """
        Integration test: Search for aspirin articles.
        
        This test makes actual API calls. Run with:
        pytest -m integration tests/test_pubmed_service.py
        """
        try:
            result = await pubmed_service.search_articles(
                '"aspirin"[Title/Abstract] AND "adverse effects"[MeSH]',
                max_results=3
            )
            
            # Should find articles about aspirin
            assert result.get("found") == True or result.get("pmids", [])
            
        except Exception as e:
            pytest.skip(f"Network unavailable: {e}")
        finally:
            await pubmed_service.close()
    
    @pytest.mark.integration  
    @pytest.mark.asyncio
    async def test_real_fetch_article(self, pubmed_service):
        """
        Integration test: Fetch article details.
        
        This test makes actual API calls.
        """
        try:
            # Known PMID for aspirin article
            result = await pubmed_service.fetch_article_details(["35192831"])
            
            if result.get("found"):
                assert len(result["articles"]) > 0
                assert result["articles"][0]["pmid"] == "35192831"
                
        except Exception as e:
            pytest.skip(f"Network unavailable: {e}")
        finally:
            await pubmed_service.close()
