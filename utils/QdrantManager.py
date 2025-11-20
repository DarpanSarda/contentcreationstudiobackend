"""
Qdrant Manager - A generalized vector database manager for Qdrant
"""

import logging
import os
from typing import Any, Dict, List, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    SearchRequest,
    UpdateStatus
)
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class QdrantManager:
    """
    A generalized Qdrant vector database manager.

    Features:
    - Collection management
    - Vector storage and retrieval
    - Semantic search
    - Metadata filtering
    - Batch operations
    """

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        url: Optional[str] = None,
        api_key: Optional[str] = None,
        prefer_grpc: bool = False
    ):
        """
        Initialize Qdrant client.

        Args:
            host: Qdrant host (defaults to env var QDRANT_HOST or 'localhost')
            port: Qdrant port (defaults to env var QDRANT_PORT or 6333)
            url: Full Qdrant URL (overrides host/port if provided)
            api_key: API key for Qdrant Cloud (defaults to env var QDRANT_API_KEY)
            prefer_grpc: Use gRPC instead of HTTP (default: False)
        """
        self.host = host or os.getenv('QDRANT_HOST', 'localhost')
        self.port = port or int(os.getenv('QDRANT_PORT', 6333))
        self.url = url or os.getenv('QDRANT_URL')

        try:
            if self.url:
                self.client = QdrantClient(
                    url=self.url,
                )
                logger.info(f"Qdrant connected via URL: {self.url}")
            else:
                self.client = QdrantClient(
                    host=self.host,
                    port=self.port,
                )
                logger.info(f"Qdrant connected: {self.host}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to connect to Qdrant: {e}")
            raise

    def create_collection(
        self,
        collection_name: str,
        vector_size: int,
        distance: str = "Cosine",
    ) -> bool:
        """
        Create a new collection.

        Args:
            collection_name: Name of the collection
            vector_size: Dimension of the vectors
            distance: Distance metric ("Cosine", "Euclid", or "Dot")
            on_disk: Store vectors on disk (default: False)

        Returns:
            bool: True if successful
        """
        try:
            distance_map = {
                "Cosine": Distance.COSINE,
                "Euclid": Distance.EUCLID,
                "Dot": Distance.DOT
            }

            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=distance_map.get(distance, Distance.COSINE)
                )
            )
            logger.info(f"Collection created: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Error creating collection {collection_name}: {e}")
            return False

    def collection_exists(self, collection_name: str) -> bool:
        """
        Check if a collection exists.

        Args:
            collection_name: Name of the collection

        Returns:
            bool: True if collection exists
        """
        try:
            collections = self.client.get_collections().collections
            return any(c.name == collection_name for c in collections)
        except Exception as e:
            logger.error(f"Error checking collection {collection_name}: {e}")
            return False

    def delete_collection(self, collection_name: str) -> bool:
        """
        Delete a collection.

        Args:
            collection_name: Name of the collection

        Returns:
            bool: True if successful
        """
        try:
            self.client.delete_collection(collection_name=collection_name)
            logger.info(f"Collection deleted: {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Error deleting collection {collection_name}: {e}")
            return False

    def insert_vector(
        self,
        collection_name: str,
        vector_id: int,
        vector: List[float],
        payload: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Insert a single vector into a collection.

        Args:
            collection_name: Name of the collection
            vector_id: Unique ID for the vector
            vector: The vector embedding
            payload: Optional metadata

        Returns:
            bool: True if successful
        """
        try:
            point = PointStruct(
                id=vector_id,
                vector=vector,
                payload=payload or {}
            )

            result = self.client.upsert(
                collection_name=collection_name,
                points=[point]
            )

            if result.status == UpdateStatus.COMPLETED:
                logger.debug(f"Vector inserted: {vector_id} in {collection_name}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error inserting vector {vector_id}: {e}")
            return False

    def insert_vectors(
        self,
        collection_name: str,
        vectors: List[List[float]],
        ids: List[int],
        payloads: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        Insert multiple vectors into a collection.

        Args:
            collection_name: Name of the collection
            vectors: List of vector embeddings
            ids: List of unique IDs
            payloads: Optional list of metadata dictionaries

        Returns:
            bool: True if successful
        """
        try:
            if len(vectors) != len(ids):
                logger.error("Vectors and IDs must have the same length")
                return False

            if payloads and len(payloads) != len(vectors):
                logger.error("Payloads must have the same length as vectors")
                return False

            points = [
                PointStruct(
                    id=ids[i],
                    vector=vectors[i],
                    payload=payloads[i] if payloads else {}
                )
                for i in range(len(vectors))
            ]

            result = self.client.upsert(
                collection_name=collection_name,
                points=points
            )

            if result.status == UpdateStatus.COMPLETED:
                logger.info(f"Inserted {len(vectors)} vectors in {collection_name}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error inserting vectors: {e}")
            return False

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 10,
        score_threshold: Optional[float] = None,
        filter_conditions: Optional[Filter] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors.

        Args:
            collection_name: Name of the collection
            query_vector: The query vector
            limit: Maximum number of results (default: 10)
            score_threshold: Minimum similarity score
            filter_conditions: Optional Qdrant filter object

        Returns:
            List of search results with id, score, and payload
        """
        try:
            results = self.client.search(
                collection_name=collection_name,
                query_vector=query_vector,
                limit=limit,
                score_threshold=score_threshold,
                query_filter=filter_conditions
            )

            return [
                {
                    "id": result.id,
                    "score": result.score,
                    "payload": result.payload
                }
                for result in results
            ]
        except Exception as e:
            logger.error(f"Error searching in {collection_name}: {e}")
            return []

    def get_vector(
        self,
        collection_name: str,
        vector_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve a vector by ID.

        Args:
            collection_name: Name of the collection
            vector_id: The vector ID

        Returns:
            Dictionary with vector data or None
        """
        try:
            result = self.client.retrieve(
                collection_name=collection_name,
                ids=[vector_id]
            )

            if result:
                point = result[0]
                return {
                    "id": point.id,
                    "vector": point.vector,
                    "payload": point.payload
                }
            return None
        except Exception as e:
            logger.error(f"Error retrieving vector {vector_id}: {e}")
            return None

    def delete_vector(
        self,
        collection_name: str,
        vector_id: int
    ) -> bool:
        """
        Delete a vector by ID.

        Args:
            collection_name: Name of the collection
            vector_id: The vector ID

        Returns:
            bool: True if successful
        """
        try:
            self.client.delete(
                collection_name=collection_name,
                points_selector=[vector_id]
            )
            logger.debug(f"Vector deleted: {vector_id} from {collection_name}")
            return True
        except Exception as e:
            logger.error(f"Error deleting vector {vector_id}: {e}")
            return False

    def update_payload(
        self,
        collection_name: str,
        vector_id: int,
        payload: Dict[str, Any]
    ) -> bool:
        """
        Update the payload of a vector.

        Args:
            collection_name: Name of the collection
            vector_id: The vector ID
            payload: New payload data

        Returns:
            bool: True if successful
        """
        try:
            self.client.set_payload(
                collection_name=collection_name,
                payload=payload,
                points=[vector_id]
            )
            logger.debug(f"Payload updated for vector {vector_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating payload for vector {vector_id}: {e}")
            return False

    def count_vectors(self, collection_name: str) -> int:
        """
        Get the total number of vectors in a collection.

        Args:
            collection_name: Name of the collection

        Returns:
            int: Number of vectors
        """
        try:
            info = self.client.get_collection(collection_name=collection_name)
            return info.points_count
        except Exception as e:
            logger.error(f"Error counting vectors in {collection_name}: {e}")
            return 0

    def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a collection.

        Args:
            collection_name: Name of the collection

        Returns:
            Dictionary with collection information
        """
        try:
            info = self.client.get_collection(collection_name=collection_name)
            return {
                "name": collection_name,
                "points_count": info.points_count,
                "vector_size": info.config.params.vectors.size,
                "distance": info.config.params.vectors.distance.name,
                "status": info.status.name
            }
        except Exception as e:
            logger.error(f"Error getting info for {collection_name}: {e}")
            return None
