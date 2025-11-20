"""
Web Search Manager with proper exception handling
"""

from tavily import TavilyClient
import os
import logging
from langchain_community.utilities import GoogleSerperAPIWrapper
from dotenv import load_dotenv
import httpx

load_dotenv()
logger = logging.getLogger(__name__)

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
SERPER_API_KEY = os.getenv("SERPER_API_KEY")


class SearchManager:
    def __init__(self):
        """Initialize search clients with error handling"""
        try:
            if not TAVILY_API_KEY:
                logger.warning("TAVILY_API_KEY not found in environment variables")
                self.tavily = None
            else:
                self.tavily = TavilyClient(TAVILY_API_KEY)
                logger.info("Tavily client initialized")

            if not SERPER_API_KEY:
                logger.warning("SERPER_API_KEY not found in environment variables")
                self.google_serper = None
            else:
                self.google_serper = GoogleSerperAPIWrapper(serper_api_key=SERPER_API_KEY)
                logger.info("Google Serper client initialized")

        except Exception as e:
            logger.error(f"Error initializing SearchManager: {e}")
            self.tavily = None
            self.google_serper = None

    async def search(self, query: str, max_results: int = 10):
        """
        Search using both Tavily and Google Serper with fallback handling.

        Args:
            query: Search query string
            max_results: Maximum number of results per service

        Returns:
            dict: Combined search results from both services with metadata
        """
        if not query or not query.strip():
            logger.error("Empty search query provided")
            return {
                "success": False,
                "error": "EMPTY_QUERY",
                "message": "Search query cannot be empty",
                "results": []
            }

        tavily_results = []
        serper_results = []
        errors = []

        # Tavily Search
        if self.tavily:
            try:
                logger.info(f"Searching with Tavily: {query}")
                tavily_response = self.tavily.search(
                    query=query,
                    max_results=min(max_results // 2, 5),
                    search_depth="advanced",
                    include_answer=True,
                    include_raw_content=True
                )
                tavily_results = tavily_response.get("results", []) if isinstance(tavily_response, dict) else tavily_response
                logger.info(f"Tavily returned {len(tavily_results)} results")

            except Exception as e:
                error_msg = f"Tavily search failed: {str(e)}"
                logger.error(error_msg)
                errors.append({"service": "tavily", "error": str(e)})
        else:
            errors.append({"service": "tavily", "error": "Service not initialized"})

        # Google Serper Search
        if self.google_serper:
            try:
                logger.info(f"Searching with Google Serper: {query}")
                serper_response = self.google_serper.run(query)

                # Parse serper response (it returns a string or dict)
                if isinstance(serper_response, str):
                    serper_results = [{"content": serper_response, "source": "google_serper"}]
                elif isinstance(serper_response, dict):
                    serper_results = serper_response.get("organic", [])
                else:
                    serper_results = []

                logger.info(f"Google Serper returned {len(serper_results)} results")

            except Exception as e:
                error_msg = f"Google Serper search failed: {str(e)}"
                logger.error(error_msg)
                errors.append({"service": "google_serper", "error": str(e)})
        else:
            errors.append({"service": "google_serper", "error": "Service not initialized"})

        # Combine results
        all_results = []

        # Add Tavily results
        for result in tavily_results:
            all_results.append({
                "source": "tavily",
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "content": result.get("content", ""),
                "score": result.get("score", 0)
            })

        # Add Serper results
        for result in serper_results:
            all_results.append({
                "source": "google_serper",
                "title": result.get("title", ""),
                "url": result.get("link", result.get("url", "")),
                "content": result.get("snippet", result.get("content", "")),
                "score": 0
            })

        # Limit total results
        all_results = all_results[:max_results]

        return {
            "success": len(all_results) > 0,
            "query": query,
            "total_results": len(all_results),
            "results": all_results,
            "errors": errors if errors else None
        }

    async def fetch_url(self, url: str, timeout: int = 10):
        """
        Fetch data from URL with proper error handling.

        Args:
            url: URL to fetch
            timeout: Request timeout in seconds

        Returns:
            dict: Response data with success status
        """
        if not url or not url.strip():
            logger.error("Empty URL provided")
            return {
                "success": False,
                "error": "EMPTY_URL",
                "message": "URL cannot be empty",
                "content": None
            }

        # Validate URL format
        if not url.startswith(("http://", "https://")):
            logger.error(f"Invalid URL format: {url}")
            return {
                "success": False,
                "error": "INVALID_URL",
                "message": "URL must start with http:// or https://",
                "content": None
            }

        try:
            logger.info(f"Fetching URL: {url}")
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                response = await client.get(url)
                response.raise_for_status()

                content_type = response.headers.get("content-type", "")

                logger.info(f"Successfully fetched {url} - Status: {response.status_code}")

                return {
                    "success": True,
                    "url": url,
                    "status_code": response.status_code,
                    "content_type": content_type,
                    "content": response.text,
                    "content_length": len(response.text)
                }

        except httpx.TimeoutException:
            error_msg = f"Timeout fetching URL: {url}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "TIMEOUT",
                "message": f"Request timed out after {timeout} seconds",
                "url": url,
                "content": None
            }

        except httpx.HTTPStatusError as e:
            error_msg = f"HTTP error fetching {url}: {e.response.status_code}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "HTTP_ERROR",
                "message": f"HTTP {e.response.status_code}: {e.response.reason_phrase}",
                "url": url,
                "status_code": e.response.status_code,
                "content": None
            }

        except httpx.NetworkError as e:
            error_msg = f"Network error fetching {url}: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "NETWORK_ERROR",
                "message": "Network connection failed",
                "url": url,
                "content": None
            }

        except httpx.TooManyRedirects:
            error_msg = f"Too many redirects for URL: {url}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "TOO_MANY_REDIRECTS",
                "message": "Too many redirects",
                "url": url,
                "content": None
            }

        except Exception as e:
            error_msg = f"Unexpected error fetching {url}: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": "UNKNOWN_ERROR",
                "message": str(e),
                "url": url,
                "content": None
            }

    async def search_with_content(self, query: str, max_results: int = 5, fetch_content: bool = False):
        """
        Search and optionally fetch full content from URLs.

        Args:
            query: Search query
            max_results: Maximum number of results
            fetch_content: If True, fetch full content from result URLs

        Returns:
            dict: Search results with optional full content
        """
        try:
            # Perform search
            search_results = await self.search(query, max_results)

            if not search_results.get("success"):
                return search_results

            # Optionally fetch full content
            if fetch_content and search_results.get("results"):
                logger.info(f"Fetching content for {len(search_results['results'])} URLs")

                for result in search_results["results"]:
                    url = result.get("url")
                    if url:
                        content_data = await self.fetch_url(url, timeout=5)
                        result["full_content"] = content_data.get("content") if content_data.get("success") else None
                        result["fetch_error"] = content_data.get("error") if not content_data.get("success") else None

            return search_results

        except Exception as e:
            logger.error(f"Error in search_with_content: {e}")
            return {
                "success": False,
                "error": "SEARCH_ERROR",
                "message": str(e),
                "results": []
            }
