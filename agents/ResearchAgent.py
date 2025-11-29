"""
Research Agent for automated web research and content analysis
"""

import logging
import json
import uuid
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from services.ContentService import ContentService
from services.LLMService import LLMService
from services.SearchService import SearchManager
from services.EmbeddingService import EmbeddingService
from utils.QdrantManager import QdrantManager

logger = logging.getLogger(__name__)


class ResearchAgent:
    """
    Research Agent that performs automated web research.

    Features:
    - Query generation using LLM
    - Multi-source web search
    - Content analysis and summarization
    - Vector storage for semantic search
    - Research history tracking
    """

    def __init__(self):
        """Initialize research agent with all required services."""
        try:
            self.search_service = SearchManager()
            self.content_service = ContentService()
            self.llm_service = LLMService()
            self.embedding_service = EmbeddingService()
            self.qdrant_client = QdrantManager()

            # Collection name for research embeddings
            self.collection_name = "research_embeddings"

            # Ensure collection exists
            self._ensure_collection()

            logger.info("ResearchAgent initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize ResearchAgent: {e}")
            raise

    def _ensure_collection(self):
        """Ensure Qdrant collection exists for research embeddings."""
        try:
            if not self.qdrant_client.collection_exists(self.collection_name):
                dimension = self.embedding_service.get_dimension()
                self.qdrant_client.create_collection(
                    collection_name=self.collection_name,
                    vector_size=dimension,
                    distance="Cosine"
                )
                logger.info(f"Created Qdrant collection: {self.collection_name}")
            else:
                logger.info(f"Qdrant collection already exists: {self.collection_name}")
        except Exception as e:
            logger.warning(f"Could not ensure Qdrant collection: {e}")

    async def research(self, topic: str, user_id: int, depth: str = "advanced") -> Dict[str, Any]:
        """
        Main research function that orchestrates the entire research process.

        Args:
            topic: Research topic/question
            user_id: User ID performing the research
            depth: Research depth ("basic", "advanced", "comprehensive")

        Returns:
            dict: Complete research results with analysis and metadata
        """
        if not topic or not topic.strip():
            logger.error("Empty topic provided to research")
            return {
                "success": False,
                "error": "EMPTY_TOPIC",
                "message": "Research topic cannot be empty",
                "research_data": None
            }

        try:
            logger.info(f"Starting research for topic: {topic[:100]}... (depth: {depth})")

            # Step 1: Get context from previous research (optional)
            context = await self._get_context(topic, user_id)

            # Step 2: Generate search queries using LLM
            queries_result = await self._generate_queries(topic, depth)
            if not queries_result.get("success"):
                return {
                    "success": False,
                    "error": "QUERY_GENERATION_FAILED",
                    "message": "Failed to generate search queries",
                    "details": queries_result
                }

            queries = queries_result.get("queries", [])
            logger.info(f"Generated {len(queries)} search queries")

            # Step 3: Search the web
            search_results = await self._search_web(queries)
            if not search_results.get("success"):
                return {
                    "success": False,
                    "error": "SEARCH_FAILED",
                    "message": "Web search failed",
                    "details": search_results
                }

            logger.info(f"Found {search_results.get('total_results', 0)} search results")

            # Step 4: Analyze results with LLM
            analysis_result = await self._analyze_results(search_results.get("results", []), topic, context)
            if not analysis_result.get("success"):
                return {
                    "success": False,
                    "error": "ANALYSIS_FAILED",
                    "message": "Failed to analyze search results",
                    "details": analysis_result
                }

            # Step 5: Prepare research data
            research_data = {
                "topic": topic,
                "depth": depth,
                "queries": queries,
                "total_sources": search_results.get("total_results", 0),
                "sources": search_results.get("results", [])[:10],  # Keep top 10 sources
                "analysis": analysis_result.get("analysis"),
                "summary": analysis_result.get("summary"),
                "key_findings": analysis_result.get("key_findings", []),
                "recommendations": analysis_result.get("recommendations", []),
                "related_topics": analysis_result.get("related_topics", []),
                "created_at": datetime.now().isoformat()
            }

            # Step 6: Save research to database
            save_result = await self._save_research(research_data, user_id)
            if not save_result.get("success"):
                logger.warning("Failed to save research to database")

            research_id = save_result.get("research_id")

            # Step 7: Store embedding in Qdrant for future context
            if research_id:
                await self._store_embedding(research_data, research_id, user_id)

            logger.info(f"Research completed successfully for topic: {topic[:50]}...")

            return {
                "success": True,
                "research_id": research_id,
                "research_data": research_data,
                "metadata": {
                    "queries_generated": len(queries),
                    "sources_found": search_results.get("total_results", 0),
                    "depth": depth,
                    "has_context": context is not None
                }
            }

        except Exception as e:
            logger.error(f"Error in research process: {e}")
            return {
                "success": False,
                "error": "RESEARCH_ERROR",
                "message": str(e),
                "research_data": None
            }

    async def _generate_queries(self, topic: str, depth: str = "advanced") -> Dict[str, Any]:
        """
        Generate search queries using LLM.

        Args:
            topic: Research topic
            depth: Research depth level

        Returns:
            dict: Generated queries list
        """
        try:
            # Determine number of queries based on depth
            query_count = {
                "basic": 3,
                "advanced": 5,
                "comprehensive": 8
            }.get(depth, 5)

            prompt = f"""Generate {query_count} diverse search queries to research the following topic comprehensively:

Topic: {topic}

Generate queries that:
1. Cover different aspects of the topic
2. Include specific and general perspectives
3. Look for recent developments and historical context
4. Include related concepts and applications

Provide a JSON response with the following structure:
{{
    "queries": [
        "search query 1",
        "search query 2",
        ...
    ]
}}"""

            system_prompt = "You are a research assistant specialized in generating effective search queries. Always respond with valid JSON."

            response = await self.llm_service.generate_content(
                system_prompt=system_prompt,
                prompt=prompt,
                options={"temperature": 0.7}
            )

            if not response.get("success"):
                return response

            # Parse JSON response
            try:
                content = response.get("content", "")
                # Try to extract JSON from markdown code blocks if present
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()

                result = json.loads(content)
                queries = result.get("queries", [])

                logger.info(f"Generated {len(queries)} queries for topic: {topic[:50]}...")

                return {
                    "success": True,
                    "queries": queries,
                    "count": len(queries)
                }

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse query generation response: {e}")
                # Fallback: use the topic as single query
                return {
                    "success": True,
                    "queries": [topic],
                    "count": 1,
                    "note": "Using fallback query"
                }

        except Exception as e:
            logger.error(f"Error generating queries: {e}")
            return {
                "success": False,
                "error": "QUERY_GENERATION_ERROR",
                "message": str(e),
                "queries": []
            }

    async def _search_web(self, queries: List[str]) -> Dict[str, Any]:
        """
        Search web using SearchService with multiple queries.

        Args:
            queries: List of search queries

        Returns:
            dict: Combined search results
        """
        try:
            all_results = []
            errors = []

            for i, query in enumerate(queries):
                try:
                    if i > 0:
                        await asyncio.sleep(0.5)
                    result = await self.search_service.search(query, max_results=5)

                    if result.get("success"):
                        all_results.extend(result.get("results", []))
                    else:
                        errors.append({
                            "query": query,
                            "error": result.get("error")
                        })

                except Exception as e:
                    logger.error(f"Error searching for query '{query}': {e}")
                    errors.append({
                        "query": query,
                        "error": str(e)
                    })

            # Remove duplicates based on URL
            seen_urls = set()
            unique_results = []
            for result in all_results:
                url = result.get("url")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    unique_results.append(result)

            logger.info(f"Collected {len(unique_results)} unique search results")

            return {
                "success": len(unique_results) > 0,
                "total_results": len(unique_results),
                "results": unique_results,
                "errors": errors if errors else None
            }

        except Exception as e:
            logger.error(f"Error in web search: {e}")
            return {
                "success": False,
                "error": "SEARCH_ERROR",
                "message": str(e),
                "results": []
            }

    async def _analyze_results(self, results: List[Dict[str, Any]], topic: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Analyze search results using LLM.

        Args:
            results: Search results to analyze
            topic: Original research topic
            context: Optional context from previous research

        Returns:
            dict: Analysis results with summary, findings, etc.
        """
        try:
            if not results:
                return {
                    "success": False,
                    "error": "NO_RESULTS",
                    "message": "No search results to analyze"
                }

            # Prepare results summary for LLM
            sources_text = "\n\n".join([
                f"Source {i+1}: {r.get('title', 'Untitled')}\nURL: {r.get('url', 'N/A')}\nContent: {r.get('content', '')[:500]}..."
                for i, r in enumerate(results[:10])  # Limit to top 10 to avoid token limits
            ])

            context_text = ""
            if context:
                context_text = f"\n\nPrevious Research Context:\n{context.get('summary', '')[:300]}"

            prompt = f"""Analyze the following research sources about: {topic}

{sources_text}{context_text}

Provide a comprehensive analysis in JSON format:
{{
    "summary": "A comprehensive 2-3 paragraph summary of the research findings",
    "key_findings": [
        "Key finding 1",
        "Key finding 2",
        ...
    ],
    "analysis": "Detailed analysis connecting the findings and identifying patterns",
    "recommendations": [
        "Recommendation 1",
        "Recommendation 2"
    ],
    "related_topics": [
        "Related topic 1",
        "Related topic 2"
    ],
    "confidence_level": "high/medium/low",
    "gaps": "Areas that need more research"
}}"""

            system_prompt = "You are a research analyst. Analyze the provided sources and create a comprehensive research report. Always respond with valid JSON."

            response = await self.llm_service.generate_content(
                prompt=prompt,
                options={"temperature": 0.5, "max_tokens": 2000}
            )

            if not response.get("success"):
                return response

            # Parse JSON response
            try:
                content = response.get("content", "")
                # Try to extract JSON from markdown code blocks if present
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()

                result = json.loads(content)

                logger.info("Research analysis completed successfully")

                return {
                    "success": True,
                    "summary": result.get("summary", ""),
                    "key_findings": result.get("key_findings", []),
                    "analysis": result.get("analysis", ""),
                    "recommendations": result.get("recommendations", []),
                    "related_topics": result.get("related_topics", []),
                    "confidence_level": result.get("confidence_level", "medium"),
                    "gaps": result.get("gaps", ""),
                    "model": response.get("model"),
                    "usage": response.get("usage")
                }

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse analysis response: {e}")
                # Return raw content as fallback
                return {
                    "success": True,
                    "summary": response.get("content", "")[:1000],
                    "key_findings": [],
                    "analysis": response.get("content", ""),
                    "recommendations": [],
                    "related_topics": [],
                    "note": "Fallback: JSON parsing failed"
                }

        except Exception as e:
            logger.error(f"Error analyzing results: {e}")
            return {
                "success": False,
                "error": "ANALYSIS_ERROR",
                "message": str(e)
            }

    async def _save_research(self, research_data: Dict[str, Any], user_id: int) -> Dict[str, Any]:
        """
        Save research to PostgreSQL database.

        Args:
            research_data: Research data to save
            user_id: User ID

        Returns:
            dict: Save result with research_id
        """
        try:
            # Generate unique research ID
            research_id = str(uuid.uuid4())

            # Prepare content data for storage
            content_data = {
                "title": f"Research: {research_data.get('topic', 'Untitled')[:100]}",
                "body": json.dumps(research_data),
                "status": "completed",
                "content_type": "research"
            }

            # Save as content
            result = self.content_service.create_content(user_id, content_data)

            if result.get("success"):
                content_id = result.get("content", {}).get("id")
                logger.info(f"Research saved with content_id: {content_id}")

                return {
                    "success": True,
                    "research_id": str(content_id),
                    "content": result.get("content")
                }
            else:
                logger.error(f"Failed to save research: {result}")
                return {
                    "success": False,
                    "error": "SAVE_FAILED",
                    "message": result.get("message", "Unknown error")
                }

        except Exception as e:
            logger.error(f"Error saving research: {e}")
            return {
                "success": False,
                "error": "SAVE_ERROR",
                "message": str(e)
            }

    async def _store_embedding(self, research_data: Dict[str, Any], research_id: str, user_id: int) -> bool:
        """
        Generate embedding and store in Qdrant for semantic search.

        Args:
            research_data: Research data
            research_id: Unique research ID
            user_id: User ID

        Returns:
            bool: True if successful
        """
        try:
            # Create text for embedding (topic + summary + key findings)
            embed_text = f"{research_data.get('topic', '')}\n\n{research_data.get('summary', '')}\n\n"
            embed_text += "\n".join(research_data.get('key_findings', []))

            # Generate embedding
            embedding = self.embedding_service.embed_text(embed_text)

            # Prepare payload
            payload = {
                "research_id": research_id,
                "user_id": user_id,
                "topic": research_data.get("topic", ""),
                "summary": research_data.get("summary", "")[:500],  # Truncate for storage
                "created_at": research_data.get("created_at", datetime.now().isoformat())
            }

            # Store in Qdrant
            success = self.qdrant_client.insert_vector(
                collection_name=self.collection_name,
                vector_id=int(research_id) if research_id.isdigit() else hash(research_id) % (10 ** 8),
                vector=embedding,
                payload=payload
            )

            if success:
                logger.info(f"Stored embedding for research_id: {research_id}")
            else:
                logger.warning(f"Failed to store embedding for research_id: {research_id}")

            return success

        except Exception as e:
            logger.error(f"Error storing embedding: {e}")
            return False

    async def _get_context(self, topic: str, user_id: int, limit: int = 3) -> Optional[Dict[str, Any]]:
        """
        Get similar past research from Qdrant for context.

        Args:
            topic: Current research topic
            user_id: User ID
            limit: Number of similar research to retrieve

        Returns:
            dict: Context from similar research or None
        """
        try:
            # Generate embedding for topic
            query_embedding = self.embedding_service.embed_query(topic)

            # Search for similar research
            results = self.qdrant_client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=0.7  # Only get highly similar results
            )

            if not results:
                logger.info("No similar past research found")
                return None

            # Filter by user_id if needed (optional - can also search across all users)
            user_results = [r for r in results if r.get("payload", {}).get("user_id") == user_id]

            if not user_results:
                logger.info("No similar research from this user found")
                return None

            # Combine summaries from top results
            context_summary = "\n\n".join([
                f"Previous research on '{r.get('payload', {}).get('topic', 'Unknown')}': {r.get('payload', {}).get('summary', '')}"
                for r in user_results[:2]  # Top 2 most similar
            ])

            logger.info(f"Found {len(user_results)} similar past research items")

            return {
                "summary": context_summary,
                "count": len(user_results),
                "topics": [r.get("payload", {}).get("topic") for r in user_results]
            }

        except Exception as e:
            logger.error(f"Error getting context: {e}")
            return None