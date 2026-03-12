"""
Base service class for external API integrations.

Provides common functionality like HTTP session management, 
retry logic, and error handling for all service clients.
"""

import logging
from typing import Optional, Dict, Any
import asyncio

import httpx

logger = logging.getLogger(__name__)


class BaseService:
    """
    Base class for all external API service clients.
    
    Provides:
    - Async HTTP client with connection pooling
    - Retry logic with exponential backoff
    - Standardized error handling
    - Request rate limiting
    """
    
    BASE_URL: str = ""
    DEFAULT_TIMEOUT: float = 30.0
    MAX_RETRIES: int = 3
    
    def __init__(self, timeout: Optional[float] = None):
        """
        Initialize the service.
        
        Args:
            timeout: Request timeout in seconds (default: 30)
        """
        self.timeout = timeout or self.DEFAULT_TIMEOUT
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create an async HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout),
                follow_redirects=True,
                headers={"User-Agent": "DrugAdverseAnalyzer/1.0"}
            )
        return self._client
    
    async def close(self):
        """Close the HTTP client."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
    
    async def _request(
        self, 
        method: str, 
        url: str, 
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Make an HTTP request with retry logic.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            url: Full URL or path (if BASE_URL is set)
            params: Query parameters
            json_data: JSON body for POST requests
            headers: Additional headers
            
        Returns:
            Response JSON or None if request failed
        """
        full_url = url if url.startswith("http") else f"{self.BASE_URL}{url}"
        client = await self._get_client()
        
        for attempt in range(self.MAX_RETRIES):
            try:
                response = await client.request(
                    method=method,
                    url=full_url,
                    params=params,
                    json=json_data,
                    headers=headers
                )
                
                if response.status_code == 200:
                    # Try to parse as JSON, fall back to text
                    try:
                        return response.json()
                    except Exception:
                        return {"text": response.text}
                elif response.status_code == 404:
                    logger.warning(f"Resource not found: {full_url}")
                    return None
                elif response.status_code == 429:
                    # Rate limited, wait and retry
                    wait_time = 2 ** attempt
                    logger.warning(f"Rate limited, waiting {wait_time}s...")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    logger.warning(
                        f"Request failed with status {response.status_code}: {full_url}"
                    )
                    
            except httpx.TimeoutException:
                logger.warning(f"Timeout on attempt {attempt + 1} for {full_url}")
            except httpx.RequestError as e:
                logger.error(f"Request error: {e}")
            
            # Exponential backoff between retries
            if attempt < self.MAX_RETRIES - 1:
                await asyncio.sleep(2 ** attempt)
        
        return None
    
    async def get(
        self, 
        url: str, 
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, Any]]:
        """Make a GET request."""
        return await self._request("GET", url, params=params, headers=headers)
    
    async def post(
        self, 
        url: str, 
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, Any]]:
        """Make a POST request."""
        return await self._request(
            "POST", url, params=params, json_data=json_data, headers=headers
        )
