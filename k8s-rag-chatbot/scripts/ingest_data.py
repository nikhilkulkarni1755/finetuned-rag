"""Data ingestion pipeline for K8s documentation."""
import sys
from pathlib import Path
from typing import List

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from loguru import logger
from data_ingestion.extractors import URLExtractor
from data_ingestion.processors import ContentProcessor
from data_ingestion.storage import ChunkStorage
from config.kubernetes_urls import KUBERNETES_DOCUMENTATION_URLS
from config.settings import settings


def setup_logging():
    """Setup logging for the pipeline."""
    logger.add(
        settings.logs_dir / "ingest_data.log",
        rotation="500 MB",
        level=settings.log_level
    )


def ingest_urls(
    urls: List[str],
    use_cache: bool = True,
    chunking_strategy: str = "semantic",
    batch_size: int = 5
) -> int:
    """Ingest URLs and store chunks.

    Args:
        urls: List of URLs to ingest
        use_cache: Whether to use cached content
        chunking_strategy: Strategy for chunking (semantic, size_based, hybrid)
        batch_size: Batch size for extraction

    Returns:
        Number of chunks created
    """
    logger.info(f"Starting data ingestion for {len(urls)} URLs")
    logger.info(f"Chunking strategy: {chunking_strategy}")

    # Initialize components
    extractor = URLExtractor(cache_dir=settings.cache_dir)
    processor = ContentProcessor()
    storage = ChunkStorage(db_path=settings.data_dir / "chunks.db")

    # Extract content
    logger.info("Extracting content from URLs...")
    extracted_contents = []

    for i, url in enumerate(urls, 1):
        logger.info(f"Extracting [{i}/{len(urls)}]: {url}")
        content = extractor.extract(url, use_cache=use_cache)

        if content:
            extracted_contents.append(content)
            logger.info(f"Successfully extracted: {len(content.content)} chars")
        else:
            logger.warning(f"Failed to extract: {url}")

    logger.info(f"Extracted {len(extracted_contents)} URLs successfully")

    # Process chunks
    logger.info("Processing content into chunks...")
    all_chunks = processor.process_batch(extracted_contents, strategy=chunking_strategy)

    logger.info(f"Created {len(all_chunks)} chunks")

    # Validate chunks
    logger.info("Validating chunks...")
    validation_stats = processor.validate_chunks(all_chunks)
    logger.info(f"Validation stats: {validation_stats}")

    # Store chunks
    logger.info("Storing chunks...")
    storage.save_chunks(all_chunks)

    # Index chunks in vector database
    logger.info("Indexing chunks in Qdrant...")
    from rag_system.vector_store import QdrantVectorStore
    try:
        vector_store = QdrantVectorStore()
        if vector_store.client:
            vector_store.create_collection(overwrite=False)
            indexed = vector_store.index_chunks(all_chunks)
            logger.info(f"Indexed {indexed} chunks in vector database")
        else:
            logger.warning("Qdrant not available - skipping vector indexing")
    except Exception as e:
        logger.error(f"Failed to index chunks: {e}")
        logger.warning("Chunks stored but not indexed - try running again when Qdrant is available")

    # Get final statistics
    storage_stats = storage.get_statistics()
    logger.info(f"Storage statistics: {storage_stats}")

    return len(all_chunks)


def ingest_all_kubernetes_docs(
    use_cache: bool = True,
    chunking_strategy: str = "semantic"
) -> int:
    """Ingest all Kubernetes documentation URLs.

    Args:
        use_cache: Whether to use cached content
        chunking_strategy: Strategy for chunking

    Returns:
        Total number of chunks created
    """
    urls = list(KUBERNETES_DOCUMENTATION_URLS.values())
    logger.info(f"Ingesting {len(urls)} Kubernetes documentation URLs")

    return ingest_urls(urls, use_cache=use_cache, chunking_strategy=chunking_strategy)


def main():
    """Main entry point."""
    setup_logging()
    logger.info("K8s Documentation Ingestion Pipeline Started")
    logger.info(f"Project: {settings.project_name}")
    logger.info(f"Data directory: {settings.data_dir}")

    try:
        # Ingest all Kubernetes documentation
        total_chunks = ingest_all_kubernetes_docs(
            use_cache=True,
            chunking_strategy="semantic"
        )

        logger.info(f"Successfully ingested {total_chunks} chunks")
        print(f"\nIngestion complete! Created {total_chunks} document chunks.")

    except Exception as e:
        logger.error(f"Ingestion pipeline failed: {e}", exc_info=True)
        print(f"\nIngestion failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
