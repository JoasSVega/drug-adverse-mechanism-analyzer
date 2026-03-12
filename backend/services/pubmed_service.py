"""
PubMed Service for Biomedical Literature Retrieval.

Uses NCBI E-utilities API to retrieve scientific publications related to:
- Drug names
- Molecular targets
- Pathways
- Adverse events

API Documentation: https://www.ncbi.nlm.nih.gov/books/NBK25500/
"""

import logging
import asyncio
import hashlib
import time
from typing import Dict, Any, List, Optional
import httpx

logger = logging.getLogger(__name__)


class PubMedService:
    """
    Service for retrieving biomedical literature from PubMed.
    
    Uses NCBI E-utilities API with proper rate limiting and caching.
    Respects PubMed usage policies (max 3 requests/second without API key).
    """
    
    BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize PubMed service.
        
        Args:
            api_key: Optional NCBI API key for higher rate limits
        """
        self.api_key = api_key
        self._client: Optional[httpx.AsyncClient] = None
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._cache_ttl = 3600  # 1 hour cache
        self._last_request_time = 0
        self._min_request_interval = 0.34  # ~3 requests per second
        
        # If API key provided, we can make more requests
        if api_key:
            self._min_request_interval = 0.1  # 10 requests per second with API key
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create httpx client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0),
                follow_redirects=True,
                headers={"User-Agent": "DrugAdverseAnalyzer/1.0"}
            )
        return self._client
    
    async def close(self):
        """Close the HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
    
    async def _rate_limit(self):
        """Implement rate limiting to respect PubMed policies."""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time
        
        if time_since_last < self._min_request_interval:
            await asyncio.sleep(self._min_request_interval - time_since_last)
        
        self._last_request_time = time.time()
    
    def _get_cache_key(self, query: str) -> str:
        """Generate cache key from query."""
        return hashlib.md5(query.encode()).hexdigest()
    
    def _is_cache_valid(self, cache_key: str) -> bool:
        """Check if cached data is still valid."""
        if cache_key not in self._cache:
            return False
        
        cached = self._cache[cache_key]
        cache_time = cached.get("_cache_time", 0)
        return (time.time() - cache_time) < self._cache_ttl
    
    async def search_articles(
        self,
        query: str,
        max_results: int = 10,
        sort: str = "relevance"
    ) -> Dict[str, Any]:
        """
        Search PubMed for articles matching the query.
        
        Args:
            query: Search query string
            max_results: Maximum number of results to return
            sort: Sort order ("relevance" or "date")
            
        Returns:
            Dictionary with PMIDs and search metadata
        """
        # Check cache
        cache_key = self._get_cache_key(f"search:{query}:{max_results}:{sort}")
        if self._is_cache_valid(cache_key):
            logger.debug(f"Cache hit for PubMed search: {query}")
            return self._cache[cache_key]
        
        await self._rate_limit()
        
        try:
            client = await self._get_client()
            
            # Build search URL
            params = {
                "db": "pubmed",
                "term": query,
                "retmax": max_results,
                "retmode": "json",
                "sort": sort
            }
            
            if self.api_key:
                params["api_key"] = self.api_key
            
            url = f"{self.BASE_URL}/esearch.fcgi"
            
            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                data = response.json()
                
                result = data.get("esearchresult", {})
                pmids = result.get("idlist", [])
                
                search_result = {
                    "found": len(pmids) > 0,
                    "query": query,
                    "total_count": int(result.get("count", 0)),
                    "pmids": pmids,
                    "_cache_time": time.time()
                }
                
                # Cache result
                self._cache[cache_key] = search_result
                
                logger.info(f"PubMed search '{query[:50]}...' returned {len(pmids)} articles")
                return search_result
            else:
                logger.warning(f"PubMed search failed with status {response.status_code}")
                return {"found": False, "query": query, "pmids": [], "error": f"HTTP {response.status_code}"}
                    
        except asyncio.TimeoutError:
            logger.error(f"PubMed search timeout for query: {query}")
            return {"found": False, "query": query, "pmids": [], "error": "Timeout"}
        except Exception as e:
            logger.error(f"PubMed search error: {e}")
            return {"found": False, "query": query, "pmids": [], "error": str(e)}
    
    async def fetch_article_details(
        self,
        pmid_list: List[str]
    ) -> Dict[str, Any]:
        """
        Fetch detailed information for a list of PubMed IDs.
        
        Args:
            pmid_list: List of PubMed IDs to fetch
            
        Returns:
            Dictionary with article details
        """
        if not pmid_list:
            return {"found": False, "articles": []}
        
        # Check cache
        pmids_str = ",".join(sorted(pmid_list))
        cache_key = self._get_cache_key(f"fetch:{pmids_str}")
        if self._is_cache_valid(cache_key):
            logger.debug(f"Cache hit for PubMed fetch: {len(pmid_list)} articles")
            return self._cache[cache_key]
        
        await self._rate_limit()
        
        try:
            client = await self._get_client()
            
            # Build fetch URL
            params = {
                "db": "pubmed",
                "id": ",".join(pmid_list),
                "retmode": "xml",
                "rettype": "abstract"
            }
            
            if self.api_key:
                params["api_key"] = self.api_key
            
            url = f"{self.BASE_URL}/efetch.fcgi"
            
            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                xml_content = response.text
                articles = self._parse_pubmed_xml(xml_content)
                
                result = {
                    "found": len(articles) > 0,
                    "articles": articles,
                    "_cache_time": time.time()
                }
                
                # Cache result
                self._cache[cache_key] = result
                
                logger.info(f"Fetched details for {len(articles)} articles")
                return result
            else:
                logger.warning(f"PubMed fetch failed with status {response.status_code}")
                return {"found": False, "articles": [], "error": f"HTTP {response.status_code}"}
                    
        except asyncio.TimeoutError:
            logger.error("PubMed fetch timeout")
            return {"found": False, "articles": [], "error": "Timeout"}
        except Exception as e:
            logger.error(f"PubMed fetch error: {e}")
            return {"found": False, "articles": [], "error": str(e)}
    
    def _parse_pubmed_xml(self, xml_content: str) -> List[Dict[str, Any]]:
        """
        Parse PubMed XML response into structured article data.
        
        Args:
            xml_content: XML string from PubMed API
            
        Returns:
            List of article dictionaries
        """
        articles = []
        
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(xml_content)
            
            for article_elem in root.findall(".//PubmedArticle"):
                article = self._parse_article_element(article_elem)
                if article:
                    articles.append(article)
                    
        except Exception as e:
            logger.error(f"Error parsing PubMed XML: {e}")
        
        return articles
    
    def _parse_article_element(self, elem) -> Optional[Dict[str, Any]]:
        """Parse a single PubmedArticle element."""
        try:
            import xml.etree.ElementTree as ET
            
            # Get PMID
            pmid_elem = elem.find(".//PMID")
            pmid = pmid_elem.text if pmid_elem is not None else None
            
            if not pmid:
                return None
            
            # Get article data
            medline = elem.find(".//MedlineCitation")
            article = medline.find(".//Article") if medline is not None else None
            
            if article is None:
                return None
            
            # Title
            title_elem = article.find(".//ArticleTitle")
            title = title_elem.text if title_elem is not None else "No title available"
            
            # Abstract
            abstract_elem = article.find(".//Abstract/AbstractText")
            abstract = ""
            if abstract_elem is not None:
                abstract = abstract_elem.text or ""
                # Handle structured abstracts
                if not abstract:
                    abstract_parts = article.findall(".//Abstract/AbstractText")
                    abstract = " ".join([
                        (p.text or "") for p in abstract_parts if p.text
                    ])
            
            # Authors
            authors = []
            author_list = article.find(".//AuthorList")
            if author_list is not None:
                for author_elem in author_list.findall("Author"):
                    lastname = author_elem.find("LastName")
                    firstname = author_elem.find("ForeName")
                    if lastname is not None and lastname.text:
                        name = lastname.text
                        if firstname is not None and firstname.text:
                            name = f"{lastname.text} {firstname.text[0]}"
                        authors.append(name)
            
            # Journal
            journal_elem = article.find(".//Journal/Title")
            journal = journal_elem.text if journal_elem is not None else "Unknown Journal"
            
            # Also try ISOAbbreviation if Title is empty
            if not journal or journal == "Unknown Journal":
                journal_abbrev = article.find(".//Journal/ISOAbbreviation")
                if journal_abbrev is not None and journal_abbrev.text:
                    journal = journal_abbrev.text
            
            # Publication year
            pub_date = article.find(".//Journal/JournalIssue/PubDate")
            year = None
            if pub_date is not None:
                year_elem = pub_date.find("Year")
                if year_elem is not None:
                    year = year_elem.text
                else:
                    # Try MedlineDate
                    medline_date = pub_date.find("MedlineDate")
                    if medline_date is not None and medline_date.text:
                        # Extract year from MedlineDate (e.g., "2023 Jan-Feb")
                        import re
                        year_match = re.search(r'\d{4}', medline_date.text)
                        if year_match:
                            year = year_match.group()
            
            return {
                "pmid": pmid,
                "title": title,
                "authors": authors[:5],  # Limit to first 5 authors
                "journal": journal,
                "publication_year": year,
                "abstract": abstract[:1500] if abstract else None,  # Limit abstract length
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
            }
            
        except Exception as e:
            logger.error(f"Error parsing article element: {e}")
            return None
    
    async def get_drug_literature(
        self,
        drug_name: str,
        targets: Optional[List[str]] = None,
        pathways: Optional[List[str]] = None,
        adverse_events: Optional[List[str]] = None,
        max_articles: int = 10
    ) -> Dict[str, Any]:
        """
        Get comprehensive literature for a drug analysis.
        
        Searches for articles related to:
        - Drug and adverse effects
        - Drug and specific targets
        - Drug and pathways
        
        Args:
            drug_name: Name of the drug
            targets: List of target names
            pathways: List of pathway names
            adverse_events: List of adverse event names
            max_articles: Maximum total articles to return
            
        Returns:
            Dictionary with categorized articles
        """
        logger.info(f"Retrieving literature for {drug_name}")
        
        all_articles = []
        seen_pmids = set()
        
        # Strategy 1: Drug + adverse effects (primary query)
        query1 = f'"{drug_name}"[Title/Abstract] AND "adverse effects"[MeSH Subheading]'
        result1 = await self.search_articles(query1, max_results=5)
        if result1.get("pmids"):
            details1 = await self.fetch_article_details(result1["pmids"])
            for article in details1.get("articles", []):
                if article["pmid"] not in seen_pmids:
                    article["relevance"] = "adverse_effects"
                    all_articles.append(article)
                    seen_pmids.add(article["pmid"])
        
        # Strategy 2: Drug + mechanism of action
        query2 = f'"{drug_name}"[Title/Abstract] AND ("mechanism of action"[Title/Abstract] OR "pharmacology"[MeSH Subheading])'
        result2 = await self.search_articles(query2, max_results=3)
        if result2.get("pmids"):
            details2 = await self.fetch_article_details(result2["pmids"])
            for article in details2.get("articles", []):
                if article["pmid"] not in seen_pmids:
                    article["relevance"] = "mechanism"
                    all_articles.append(article)
                    seen_pmids.add(article["pmid"])
        
        # Strategy 3: Drug + top targets (if provided)
        if targets and len(all_articles) < max_articles:
            for target in targets[:3]:  # Limit to top 3 targets
                if len(all_articles) >= max_articles:
                    break
                query3 = f'"{drug_name}"[Title/Abstract] AND "{target}"[Title/Abstract]'
                result3 = await self.search_articles(query3, max_results=2)
                if result3.get("pmids"):
                    details3 = await self.fetch_article_details(result3["pmids"])
                    for article in details3.get("articles", []):
                        if article["pmid"] not in seen_pmids:
                            article["relevance"] = f"target:{target}"
                            all_articles.append(article)
                            seen_pmids.add(article["pmid"])
        
        # Strategy 4: Drug + pathways (if provided)
        if pathways and len(all_articles) < max_articles:
            for pathway in pathways[:2]:  # Limit to top 2 pathways
                if len(all_articles) >= max_articles:
                    break
                # Clean pathway name for search
                pathway_clean = pathway.replace(" - Homo sapiens", "").strip()
                query4 = f'"{drug_name}"[Title/Abstract] AND "{pathway_clean}"[Title/Abstract]'
                result4 = await self.search_articles(query4, max_results=2)
                if result4.get("pmids"):
                    details4 = await self.fetch_article_details(result4["pmids"])
                    for article in details4.get("articles", []):
                        if article["pmid"] not in seen_pmids:
                            article["relevance"] = f"pathway:{pathway_clean}"
                            all_articles.append(article)
                            seen_pmids.add(article["pmid"])
        
        # Limit total articles
        all_articles = all_articles[:max_articles]
        
        return {
            "found": len(all_articles) > 0,
            "drug_name": drug_name,
            "total_articles": len(all_articles),
            "articles": all_articles
        }
    
    async def search_drug_adverse_events(
        self,
        drug_name: str,
        max_results: int = 5
    ) -> Dict[str, Any]:
        """
        Search for articles specifically about drug adverse events.
        
        Args:
            drug_name: Name of the drug
            max_results: Maximum number of results
            
        Returns:
            Dictionary with articles about adverse events
        """
        query = f'"{drug_name}"[Title/Abstract] AND ("adverse effects"[MeSH] OR "side effects"[Title/Abstract] OR "toxicity"[Title/Abstract])'
        
        result = await self.search_articles(query, max_results=max_results)
        
        if result.get("pmids"):
            details = await self.fetch_article_details(result["pmids"])
            return {
                "found": True,
                "drug_name": drug_name,
                "query": query,
                "articles": details.get("articles", [])
            }
        
        return {
            "found": False,
            "drug_name": drug_name,
            "query": query,
            "articles": []
        }
    
    async def search_drug_target_interaction(
        self,
        drug_name: str,
        target_name: str,
        max_results: int = 3
    ) -> Dict[str, Any]:
        """
        Search for articles about drug-target interaction.
        
        Args:
            drug_name: Name of the drug
            target_name: Name of the target
            max_results: Maximum number of results
            
        Returns:
            Dictionary with articles about drug-target interaction
        """
        query = f'"{drug_name}"[Title/Abstract] AND "{target_name}"[Title/Abstract]'
        
        result = await self.search_articles(query, max_results=max_results)
        
        if result.get("pmids"):
            details = await self.fetch_article_details(result["pmids"])
            return {
                "found": True,
                "drug_name": drug_name,
                "target_name": target_name,
                "query": query,
                "articles": details.get("articles", [])
            }
        
        return {
            "found": False,
            "drug_name": drug_name,
            "target_name": target_name,
            "query": query,
            "articles": []
        }
