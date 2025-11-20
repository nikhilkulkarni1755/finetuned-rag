"""Retrieval orchestration for RAG system."""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from loguru import logger
from rag_system.vector_store import QdrantVectorStore
from rag_system.embeddings import EmbeddingModel
from config.settings import settings


@dataclass
class RetrievalResult:
    """Result from retrieval operation."""
    query: str
    results: List[Dict[str, Any]]
    retrieval_strategy: str
    total_results: int
    average_similarity: float


class Retriever:
    """Orchestrate retrieval from vector store."""

    def __init__(self, vector_store: Optional[QdrantVectorStore] = None):
        """Initialize retriever.

        Args:
            vector_store: QdrantVectorStore instance. Creates new if None
        """
        self.vector_store = vector_store or QdrantVectorStore()
        logger.info("Retriever initialized")

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
        content_type_filter: Optional[str] = None
    ) -> RetrievalResult:
        """Retrieve documents using semantic search.

        Args:
            query: Query text
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score
            content_type_filter: Filter by content type (e.g., 'code_block', 'section')

        Returns:
            RetrievalResult object
        """
        logger.debug(f"Retrieving documents for query: {query[:100]}")

        # Perform search
        search_results = self.vector_store.search(
            query=query,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            content_type_filter=content_type_filter
        )

        # Convert to dictionaries
        results = [
            {
                'chunk_id': r.chunk_id,
                'source_url': r.source_url,
                'content': r.content,
                'similarity_score': r.similarity_score,
                'content_type': r.content_type,
                'hierarchy': r.hierarchy,
                'metadata': r.metadata
            }
            for r in search_results
        ]

        # Calculate average similarity
        avg_similarity = (
            sum(r['similarity_score'] for r in results) / len(results)
            if results else 0.0
        )

        return RetrievalResult(
            query=query,
            results=results,
            retrieval_strategy='semantic',
            total_results=len(results),
            average_similarity=avg_similarity
        )

    def retrieve_hybrid(
        self,
        query: str,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
        content_type_weights: Optional[Dict[str, float]] = None
    ) -> RetrievalResult:
        """Retrieve documents using hybrid search with content type weighting.

        Args:
            query: Query text
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score
            content_type_weights: Weights for different content types

        Returns:
            RetrievalResult object
        """
        logger.debug(f"Hybrid retrieving for query: {query[:100]}")

        # Use default weights if not provided
        if content_type_weights is None:
            content_type_weights = {
                'code_block': 1.5,  # Code examples are more specific
                'section': 1.2,      # Sections are good reference points
                'example': 1.3,      # Examples are valuable
                'paragraph': 1.0     # Regular paragraphs are baseline
            }

        # Perform hybrid search
        search_results = self.vector_store.hybrid_search(
            query=query,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            content_type_weights=content_type_weights
        )

        # Convert to dictionaries
        results = [
            {
                'chunk_id': r.chunk_id,
                'source_url': r.source_url,
                'content': r.content,
                'similarity_score': r.similarity_score,
                'content_type': r.content_type,
                'hierarchy': r.hierarchy,
                'metadata': r.metadata
            }
            for r in search_results
        ]

        # Calculate average similarity
        avg_similarity = (
            sum(r['similarity_score'] for r in results) / len(results)
            if results else 0.0
        )

        return RetrievalResult(
            query=query,
            results=results,
            retrieval_strategy='hybrid',
            total_results=len(results),
            average_similarity=avg_similarity
        )

    def retrieve_by_type(
        self,
        query: str,
        content_type: str,
        top_k: Optional[int] = None
    ) -> RetrievalResult:
        """Retrieve documents of specific type.

        Args:
            query: Query text
            content_type: Content type to filter by
            top_k: Number of results to return

        Returns:
            RetrievalResult object
        """
        logger.debug(f"Retrieving {content_type} documents for: {query[:100]}")

        return self.retrieve(
            query=query,
            top_k=top_k,
            content_type_filter=content_type
        )

    def multi_query_retrieve(
        self,
        queries: List[str],
        top_k: Optional[int] = None,
        merge_strategy: str = "union"
    ) -> RetrievalResult:
        """Retrieve documents using multiple query variations.

        Args:
            queries: List of query variations
            top_k: Number of results to return per query
            merge_strategy: How to merge results ('union', 'intersection', 'weighted_union')

        Returns:
            RetrievalResult with merged results
        """
        logger.debug(f"Multi-query retrieval with {len(queries)} queries")

        all_results = {}
        query_counts = {}

        # Retrieve for each query
        for query in queries:
            retrieval_result = self.retrieve(query, top_k=top_k)

            for result in retrieval_result.results:
                chunk_id = result['chunk_id']
                if chunk_id not in all_results:
                    all_results[chunk_id] = result.copy()
                    query_counts[chunk_id] = 1
                else:
                    query_counts[chunk_id] += 1
                    # Update score based on merge strategy
                    if merge_strategy == "weighted_union":
                        all_results[chunk_id]['similarity_score'] = max(
                            all_results[chunk_id]['similarity_score'],
                            result['similarity_score']
                        )

        # Apply merge strategy
        if merge_strategy == "intersection":
            # Keep only results from all queries
            all_results = {
                chunk_id: result
                for chunk_id, result in all_results.items()
                if query_counts[chunk_id] == len(queries)
            }
        elif merge_strategy == "weighted_union":
            # Weight by query count
            for chunk_id in all_results:
                weight = query_counts[chunk_id] / len(queries)
                all_results[chunk_id]['similarity_score'] *= weight

        # Sort by similarity
        results = sorted(
            all_results.values(),
            key=lambda x: x['similarity_score'],
            reverse=True
        )[:top_k or settings.retrieval.top_k]

        avg_similarity = (
            sum(r['similarity_score'] for r in results) / len(results)
            if results else 0.0
        )

        return RetrievalResult(
            query=" | ".join(queries),
            results=results,
            retrieval_strategy=f"multi_query_{merge_strategy}",
            total_results=len(results),
            average_similarity=avg_similarity
        )

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get vector store statistics."""
        return self.vector_store.get_collection_stats()
