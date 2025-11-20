"""Embedding model wrapper for technical documentation."""
from typing import List, Union
import numpy as np
from sentence_transformers import SentenceTransformer
from loguru import logger
from config.settings import settings


class EmbeddingModel:
    """Wrapper around sentence transformer for embeddings."""

    def __init__(self, model_name: str = None, device: str = None):
        """Initialize embedding model.

        Args:
            model_name: Name of sentence transformer model. Defaults to settings
            device: Device to use (cpu, cuda, etc). Defaults to settings
        """
        self.model_name = model_name or settings.embedding.model_name
        self.device = device or settings.embedding.device
        self.batch_size = settings.embedding.batch_size

        logger.info(f"Loading embedding model: {self.model_name} on {self.device}")
        self.model = SentenceTransformer(self.model_name, device=self.device)
        self.embedding_dim = self.model.get_sentence_embedding_dimension()

        logger.info(f"Model loaded. Embedding dimension: {self.embedding_dim}")

    def embed(self, texts: Union[str, List[str]], show_progress_bar: bool = False) -> np.ndarray:
        """Generate embeddings for text(s).

        Args:
            texts: Single text or list of texts
            show_progress_bar: Whether to show progress bar

        Returns:
            numpy array of embeddings. Shape (n_texts, embedding_dim)
        """
        if isinstance(texts, str):
            texts = [texts]

        embeddings = self.model.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=show_progress_bar,
            convert_to_numpy=True
        )

        return embeddings

    def embed_batch(self, texts: List[str], show_progress_bar: bool = True) -> np.ndarray:
        """Embed a batch of texts efficiently.

        Args:
            texts: List of texts to embed
            show_progress_bar: Whether to show progress bar

        Returns:
            numpy array of embeddings
        """
        return self.embed(texts, show_progress_bar=show_progress_bar)

    def __call__(self, texts: Union[str, List[str]]) -> np.ndarray:
        """Allow direct calling of embed method."""
        return self.embed(texts)
