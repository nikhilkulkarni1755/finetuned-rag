"""Index previously ingested chunks into Qdrant vector database."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from loguru import logger
from rag_system.vector_store import QdrantVectorStore
from data_ingestion.storage import ChunkStorage
from config.settings import settings


def setup_logging():
    """Setup logging for the pipeline."""
    logger.add(
        settings.logs_dir / "index_vectors.log",
        rotation="500 MB",
        level=settings.log_level
    )


def main():
    """Index stored chunks into vector database."""
    setup_logging()
    logger.info("Vector Indexing Script Started")

    try:
        # Load chunks from storage
        logger.info("Loading chunks from storage...")
        storage = ChunkStorage()
        chunks = storage.get_all_chunks()
        logger.info(f"Loaded {len(chunks)} chunks from storage")

        if not chunks:
            print("\n❌ No chunks found in storage.")
            print("   Please run: python scripts/ingest_data.py")
            return 1

        # Initialize vector store
        logger.info("Initializing Qdrant vector store...")
        vector_store = QdrantVectorStore()

        if not vector_store.client:
            print("\n❌ Could not connect to Qdrant.")
            print("   Please start Qdrant first:")
            print("   docker run -p 6333:6333 qdrant/qdrant:latest")
            return 1

        # Create collection
        logger.info("Creating Qdrant collection...")
        vector_store.create_collection(overwrite=False)

        # Index chunks
        logger.info(f"Indexing {len(chunks)} chunks...")
        indexed = vector_store.index_chunks(chunks, batch_size=32)

        logger.info(f"Successfully indexed {indexed} chunks")
        print(f"\n✅ Successfully indexed {indexed} chunks into Qdrant!")
        print("   You can now run: python scripts/main.py")

        # Get stats
        stats = vector_store.get_collection_stats()
        print(f"\nCollection Statistics:")
        for key, value in stats.items():
            print(f"  {key}: {value}")

        return 0

    except Exception as e:
        logger.error(f"Indexing failed: {e}", exc_info=True)
        print(f"\n❌ Indexing failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
