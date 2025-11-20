"""Configuration settings for the K8s RAG chatbot system."""
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class QdrantSettings(BaseSettings):
    """Qdrant vector database configuration."""
    host: str = "localhost"
    port: int = 6333
    prefer_grpc: bool = True
    collection_name: str = "kubernetes_docs"
    vector_size: int = 384


class EmbeddingSettings(BaseSettings):
    """Embedding model configuration."""
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_cache_dir: Optional[str] = None
    batch_size: int = 32
    device: str = "cpu"


class ChunkingSettings(BaseSettings):
    """Document chunking configuration."""
    chunk_size: int = 512
    chunk_overlap: int = 64
    min_chunk_size: int = 100
    preserve_code_blocks: bool = True
    preserve_tables: bool = True


class RetrievalSettings(BaseSettings):
    """Retrieval configuration."""
    top_k: int = 5
    similarity_threshold: float = 0.5
    use_hybrid_search: bool = True
    metadata_weights: dict = Field(
        default={
            "content_type": 1.0,
            "hierarchy_level": 0.5,
            "recency": 0.3
        }
    )


class AgentSettings(BaseSettings):
    """Agent framework configuration."""
    model_name: str = "claude-3-5-sonnet-20241022"
    temperature: float = 0.3
    max_retries: int = 3
    timeout: int = 30


class ConfidenceSettings(BaseSettings):
    """Confidence scoring configuration."""
    relevance_threshold: float = 0.6
    citation_confidence_threshold: float = 0.7
    out_of_scope_threshold: float = 0.3
    require_multiple_sources: bool = True


class Settings(BaseSettings):
    """Main settings class."""
    project_name: str = "K8s RAG Chatbot"
    debug: bool = False
    log_level: str = "INFO"

    # Component settings
    qdrant: QdrantSettings = Field(default_factory=QdrantSettings)
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)
    chunking: ChunkingSettings = Field(default_factory=ChunkingSettings)
    retrieval: RetrievalSettings = Field(default_factory=RetrievalSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    confidence: ConfidenceSettings = Field(default_factory=ConfidenceSettings)

    # Paths
    data_dir: Path = Path(__file__).parent.parent / "data"
    cache_dir: Path = Path(__file__).parent.parent / ".cache"
    logs_dir: Path = Path(__file__).parent.parent / "logs"

    class Config:
        env_file = ".env"
        env_nested_delimiter = "__"

    def __post_init__(self):
        """Create necessary directories."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
