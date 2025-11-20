"""Qdrant vector store integration for RAG system."""
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from loguru import logger

from config.settings import settings
from rag_system.embeddings import EmbeddingModel
from data_ingestion.storage import ChunkStorage


@dataclass
class SearchResult:
    """Result from vector search."""
    chunk_id: str
    source_url: str
    content: str
    hierarchy: Dict[str, str]
    metadata: Dict[str, Any]
    similarity_score: float
    content_type: str


class QdrantVectorStore:
    """Qdrant vector database for K8s documentation."""

    def __init__(self, embedding_model: Optional[EmbeddingModel] = None):
        """Initialize Qdrant vector store.

        Args:
            embedding_model: EmbeddingModel instance. Creates new if None
        """
        # Initialize embedding model
        self.embedding_model = embedding_model or EmbeddingModel()

        self.collection_name = settings.qdrant.collection_name
        self.vector_size = settings.qdrant.vector_size
        self.client = None

        # Try to connect to Qdrant
        logger.info(f"Attempting to connect to Qdrant at {settings.qdrant.host}:{settings.qdrant.port}")
        try:
            self.client = QdrantClient(
                host=settings.qdrant.host,
                port=settings.qdrant.port,
                prefer_grpc=False  # Use REST API instead of gRPC for reliability
            )

            # Verify connection
            self.client.get_collections()
            logger.info("Successfully connected to Qdrant")
        except Exception as e:
            logger.warning(f"Could not connect to Qdrant: {e}")
            logger.info("Continuing without vector store - queries will return empty results until indexed")
            self.client = None

    def create_collection(self, overwrite: bool = False) -> None:
        """Create vector collection in Qdrant.

        Args:
            overwrite: If True, delete existing collection first
        """
        if not self.client:
            logger.error("Qdrant client not connected")
            raise RuntimeError("Qdrant vector store not available")

        try:
            # Check if collection exists
            collections = self.client.get_collections()
            collection_names = [c.name for c in collections.collections]

            if self.collection_name in collection_names:
                if overwrite:
                    logger.warning(f"Deleting existing collection: {self.collection_name}")
                    self.client.delete_collection(self.collection_name)
                else:
                    logger.info(f"Collection {self.collection_name} already exists")
                    return

            # Create collection
            logger.info(f"Creating collection: {self.collection_name}")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE
                )
            )
            logger.info("Collection created successfully")

        except Exception as e:
            logger.error(f"Failed to create collection: {e}")
            raise

    def index_chunks(self, chunks: List[Any], batch_size: int = 32) -> int:
        """Index document chunks in vector store.

        Args:
            chunks: List of DocumentChunk objects
            batch_size: Batch size for embedding

        Returns:
            Number of chunks indexed
        """
        if not chunks:
            logger.warning("No chunks to index")
            return 0

        logger.info(f"Indexing {len(chunks)} chunks with batch size {batch_size}")

        # Ensure collection exists
        self.create_collection(overwrite=False)

        # Extract texts for embedding
        texts = [chunk.content for chunk in chunks]

        # Generate embeddings in batches
        logger.info("Generating embeddings...")
        embeddings = self.embedding_model.embed_batch(texts, show_progress_bar=True)

        # Prepare points for Qdrant
        points = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            point = PointStruct(
                id=hash(chunk.chunk_id) & 0x7FFFFFFF,  # Ensure positive integer
                vector=embedding.tolist(),
                payload={
                    'chunk_id': chunk.chunk_id,
                    'source_url': chunk.source_url,
                    'content': chunk.content,
                    'content_type': chunk.content_type.value,
                    'hierarchy': chunk.hierarchy,
                    'metadata': chunk.metadata,
                    'char_count': chunk.char_count,
                    'word_count': chunk.word_count,
                    'token_estimate': chunk.token_estimate
                }
            )
            points.append(point)

            if (i + 1) % batch_size == 0:
                logger.debug(f"Uploading batch of {batch_size} points")

        # Upload to Qdrant
        logger.info(f"Uploading {len(points)} vectors to Qdrant...")
        self.client.upsert(
            collection_name=self.collection_name,
            points=points
        )

        logger.info(f"Successfully indexed {len(chunks)} chunks")
        return len(chunks)

    def search(
        self,
        query: str,
        top_k: int = None,
        similarity_threshold: float = None,
        content_type_filter: Optional[str] = None,
        metadata_filters: Optional[Dict[str, Any]] = None
    ) -> List[SearchResult]:
        """Search for similar documents.

        Args:
            query: Query text
            top_k: Number of results to return. Defaults to settings
            similarity_threshold: Minimum similarity score. Defaults to settings
            content_type_filter: Filter by content type
            metadata_filters: Additional metadata filters

        Returns:
            List of SearchResult objects
        """
        if not self.client:
            logger.warning("No vector store available. Please ingest data first.")
            return []

        top_k = top_k or settings.retrieval.top_k
        similarity_threshold = similarity_threshold or settings.retrieval.similarity_threshold

        logger.debug(f"Searching for: {query[:100]}...")

        # Generate query embedding
        query_embedding = self.embedding_model.embed(query)

        # Build filter
        filter_obj = self._build_filter(content_type_filter, metadata_filters)

        # Search
        search_results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_embedding[0].tolist(),
            query_filter=filter_obj,
            limit=top_k * 2,  # Get extra results for filtering
            score_threshold=0.0  # Get all, filter by threshold later
        )

        # Convert to SearchResult objects
        results = []
        for scored_point in search_results:
            if scored_point.score < similarity_threshold:
                continue

            payload = scored_point.payload
            result = SearchResult(
                chunk_id=payload['chunk_id'],
                source_url=payload['source_url'],
                content=payload['content'],
                hierarchy=payload['hierarchy'],
                metadata=payload['metadata'],
                similarity_score=scored_point.score,
                content_type=payload['content_type']
            )
            results.append(result)

            if len(results) >= top_k:
                break

        logger.debug(f"Found {len(results)} relevant chunks")
        return results

    def hybrid_search(
        self,
        query: str,
        top_k: int = None,
        similarity_threshold: float = None,
        content_type_weights: Optional[Dict[str, float]] = None
    ) -> List[SearchResult]:
        """Perform hybrid search with content type weighting.

        Args:
            query: Query text
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score
            content_type_weights: Weights for different content types

        Returns:
            List of SearchResult objects, ordered by weighted score
        """
        top_k = top_k or settings.retrieval.top_k
        similarity_threshold = similarity_threshold or settings.retrieval.similarity_threshold

        # Get initial search results
        results = self.search(query, top_k=top_k * 3, similarity_threshold=similarity_threshold)

        # Apply content type weights if provided
        if content_type_weights:
            for result in results:
                weight = content_type_weights.get(result.content_type, 1.0)
                result.similarity_score *= weight

            # Sort by weighted score
            results.sort(key=lambda r: r.similarity_score, reverse=True)

        return results[:top_k]

    def _build_filter(
        self,
        content_type: Optional[str] = None,
        metadata_filters: Optional[Dict[str, Any]] = None
    ) -> Optional[Filter]:
        """Build Qdrant filter from conditions."""
        conditions = []

        if content_type:
            conditions.append(
                FieldCondition(
                    key="content_type",
                    match=MatchValue(value=content_type)
                )
            )

        if metadata_filters:
            for key, value in metadata_filters.items():
                conditions.append(
                    FieldCondition(
                        key=f"metadata.{key}",
                        match=MatchValue(value=value)
                    )
                )

        if not conditions:
            return None

        return Filter(must=conditions) if len(conditions) > 1 else conditions[0]

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        try:
            collection_info = self.client.get_collection(self.collection_name)
            return {
                'collection_name': self.collection_name,
                'vector_count': collection_info.points_count,
                'vector_size': self.vector_size,
                'distance_metric': 'cosine'
            }
        except Exception as e:
            logger.error(f"Failed to get collection stats: {e}")
            return {}

    def delete_collection(self) -> None:
        """Delete the collection."""
        try:
            self.client.delete_collection(self.collection_name)
            logger.info(f"Deleted collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Failed to delete collection: {e}")
            raise

    def clear_collection(self) -> None:
        """Delete and recreate collection (clear all data)."""
        try:
            self.delete_collection()
            self.create_collection(overwrite=False)
            logger.info(f"Cleared collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Failed to clear collection: {e}")
            raise
