"""
Embedding Service using FastEmbed for vector generation
"""

import logging
from typing import List
import numpy as np
from fastembed import TextEmbedding

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Generate Embedding using FastEmbed with BGE models.

    Features:
    - Fast inference using ONNX runtime
    - Automatic normalization
    - Batch processing support
    - CPU/GPU support
    """

    def __init__(self, model_name: str = "BAAI/bge-base-en-v1.5"):
        """
        Initialize the embedding model.

        Args:
            model_name: Name of the embedding model (default: BAAI/bge-base-en-v1.5)
        """
        try:
            # Load model with FastEmbed
            self.model = TextEmbedding(model_name=model_name)
            self.model_name = model_name

            # Set dimension based on model
            if "bge-base" in model_name:
                self.dimension = 768
            elif "bge-small" in model_name:
                self.dimension = 384
            elif "bge-large" in model_name:
                self.dimension = 1024
            else:
                self.dimension = 768  # Default fallback

            logger.info(f"EmbeddingService initialized with model: {model_name} (dim: {self.dimension})")

        except Exception as e:
            logger.error(f"Failed to initialize EmbeddingService: {e}")
            raise

    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for text (for storage).

        Args:
            text: Text to embed

        Returns:
            List[float]: Normalized embedding vector
        """
        if not text or not text.strip():
            logger.warning("Empty text provided to embed_text")
            return [0.0] * self.dimension

        try:
            # Add prefix for better retrieval performance
            prefixed_text = f"Represent this text for retrieval: {text}"

            # Generate embedding (FastEmbed returns generator)
            embeddings = list(self.model.embed([prefixed_text]))

            if not embeddings:
                logger.error("No embeddings generated")
                return [0.0] * self.dimension

            # Get first embedding and normalize
            embedding = embeddings[0]
            normalized = self._normalize(embedding)

            logger.debug(f"Generated embedding for text: {text[:50]}...")
            return normalized.tolist()

        except Exception as e:
            logger.error(f"Error generating text embedding: {e}")
            return [0.0] * self.dimension

    def embed_query(self, query: str) -> List[float]:
        """
        Generate embedding for query (for search).

        Args:
            query: Search query to embed

        Returns:
            List[float]: Normalized embedding vector
        """
        if not query or not query.strip():
            logger.warning("Empty query provided to embed_query")
            return [0.0] * self.dimension

        try:
            # Add prefix optimized for search queries
            prefixed_query = f"Represent this query for searching: {query}"

            # Generate embedding
            embeddings = list(self.model.embed([prefixed_query]))

            if not embeddings:
                logger.error("No embeddings generated for query")
                return [0.0] * self.dimension

            # Get first embedding and normalize
            embedding = embeddings[0]
            normalized = self._normalize(embedding)

            logger.debug(f"Generated embedding for query: {query[:50]}...")
            return normalized.tolist()

        except Exception as e:
            logger.error(f"Error generating query embedding: {e}")
            return [0.0] * self.dimension

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts (faster batch processing).

        Args:
            texts: List of texts to embed

        Returns:
            List[List[float]]: List of normalized embedding vectors
        """
        if not texts:
            logger.warning("Empty texts list provided to embed_batch")
            return []

        try:
            # Add prefix to all texts
            prefixed_texts = [f"Represent this text for retrieval: {text}" for text in texts]

            # Batch encode (more efficient, especially on GPU)
            embeddings = list(self.model.embed(prefixed_texts))

            if not embeddings:
                logger.error("No embeddings generated for batch")
                return [[0.0] * self.dimension] * len(texts)

            # Normalize all embeddings
            normalized_embeddings = [self._normalize(emb).tolist() for emb in embeddings]

            logger.info(f"Generated {len(normalized_embeddings)} embeddings in batch")
            return normalized_embeddings

        except Exception as e:
            logger.error(f"Error generating batch embeddings: {e}")
            return [[0.0] * self.dimension] * len(texts)

    def embed_batch_queries(self, queries: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple queries (optimized for search).

        Args:
            queries: List of search queries to embed

        Returns:
            List[List[float]]: List of normalized embedding vectors
        """
        if not queries:
            logger.warning("Empty queries list provided to embed_batch_queries")
            return []

        try:
            # Add query prefix to all queries
            prefixed_queries = [f"Represent this query for searching: {query}" for query in queries]

            # Batch encode
            embeddings = list(self.model.embed(prefixed_queries))

            if not embeddings:
                logger.error("No embeddings generated for batch queries")
                return [[0.0] * self.dimension] * len(queries)

            # Normalize all embeddings
            normalized_embeddings = [self._normalize(emb).tolist() for emb in embeddings]

            logger.info(f"Generated {len(normalized_embeddings)} query embeddings in batch")
            return normalized_embeddings

        except Exception as e:
            logger.error(f"Error generating batch query embeddings: {e}")
            return [[0.0] * self.dimension] * len(queries)

    def get_dimension(self) -> int:
        """
        Get embedding dimension.

        Returns:
            int: Vector dimension (768 for bge-base, 384 for bge-small, 1024 for bge-large)
        """
        return self.dimension

    def _normalize(self, embedding: np.ndarray) -> np.ndarray:
        """
        Normalize embedding vector to unit length.

        Args:
            embedding: Input embedding vector

        Returns:
            np.ndarray: Normalized embedding
        """
        try:
            # Convert to numpy array if needed
            if not isinstance(embedding, np.ndarray):
                embedding = np.array(embedding)

            # Calculate L2 norm
            norm = np.linalg.norm(embedding)

            # Avoid division by zero
            if norm == 0:
                logger.warning("Zero norm detected, returning original embedding")
                return embedding

            # Normalize
            return embedding / norm

        except Exception as e:
            logger.error(f"Error normalizing embedding: {e}")
            return embedding

    def get_model_info(self) -> dict:
        """
        Get information about the current embedding model.

        Returns:
            dict: Model information
        """
        return {
            "model_name": self.model_name,
            "dimension": self.dimension,
            "supports_batch": True,
            "normalized": True
        }
