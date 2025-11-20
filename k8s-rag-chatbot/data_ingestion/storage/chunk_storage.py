"""Storage for document chunks."""
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import sqlite3

from loguru import logger
from data_ingestion.processors import DocumentChunk
from config.settings import settings


class ChunkStorage:
    """Store and retrieve document chunks."""

    def __init__(self, db_path: Optional[Path] = None):
        """Initialize chunk storage.

        Args:
            db_path: Path to SQLite database. Defaults to data_dir/chunks.db
        """
        self.db_path = db_path or settings.data_dir / "chunks.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_db()
        logger.add(
            settings.logs_dir / "chunk_storage.log",
            rotation="500 MB",
            level=settings.log_level
        )

    def _initialize_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    source_url TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    hierarchy TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    char_count INTEGER,
                    word_count INTEGER,
                    token_estimate INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_source_url ON chunks(source_url)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_content_type ON chunks(content_type)
            ''')
            conn.commit()
            logger.debug("Database initialized")

    def save_chunk(self, chunk: DocumentChunk) -> None:
        """Save a single chunk to storage.

        Args:
            chunk: DocumentChunk to save
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO chunks
                    (chunk_id, source_url, content, content_type, hierarchy, metadata,
                     char_count, word_count, token_estimate)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    chunk.chunk_id,
                    chunk.source_url,
                    chunk.content,
                    chunk.content_type.value,
                    json.dumps(chunk.hierarchy),
                    json.dumps(chunk.metadata),
                    chunk.char_count,
                    chunk.word_count,
                    chunk.token_estimate
                ))
                conn.commit()
                logger.debug(f"Saved chunk: {chunk.chunk_id}")
            except Exception as e:
                logger.error(f"Failed to save chunk {chunk.chunk_id}: {e}")
                raise

    def save_chunks(self, chunks: List[DocumentChunk]) -> None:
        """Save multiple chunks to storage.

        Args:
            chunks: List of DocumentChunks to save
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            try:
                for chunk in chunks:
                    cursor.execute('''
                        INSERT OR REPLACE INTO chunks
                        (chunk_id, source_url, content, content_type, hierarchy, metadata,
                         char_count, word_count, token_estimate)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        chunk.chunk_id,
                        chunk.source_url,
                        chunk.content,
                        chunk.content_type.value,
                        json.dumps(chunk.hierarchy),
                        json.dumps(chunk.metadata),
                        chunk.char_count,
                        chunk.word_count,
                        chunk.token_estimate
                    ))
                conn.commit()
                logger.info(f"Saved {len(chunks)} chunks")
            except Exception as e:
                logger.error(f"Failed to save chunks: {e}")
                raise

    def get_chunk(self, chunk_id: str) -> Optional[DocumentChunk]:
        """Retrieve a chunk by ID.

        Args:
            chunk_id: ID of chunk to retrieve

        Returns:
            DocumentChunk or None if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.row_factory = sqlite3.Row
            cursor.execute('SELECT * FROM chunks WHERE chunk_id = ?', (chunk_id,))
            row = cursor.fetchone()

            if not row:
                return None

            return DocumentChunk(
                chunk_id=row['chunk_id'],
                source_url=row['source_url'],
                content=row['content'],
                content_type=row['content_type'],
                hierarchy=json.loads(row['hierarchy']),
                metadata=json.loads(row['metadata']),
                char_count=row['char_count'],
                word_count=row['word_count'],
                token_estimate=row['token_estimate']
            )

    def get_chunks_by_url(self, source_url: str) -> List[DocumentChunk]:
        """Retrieve all chunks from a specific URL.

        Args:
            source_url: Source URL to filter by

        Returns:
            List of DocumentChunks
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.row_factory = sqlite3.Row
            cursor.execute('SELECT * FROM chunks WHERE source_url = ?', (source_url,))
            rows = cursor.fetchall()

            chunks = []
            for row in rows:
                chunk = DocumentChunk(
                    chunk_id=row['chunk_id'],
                    source_url=row['source_url'],
                    content=row['content'],
                    content_type=row['content_type'],
                    hierarchy=json.loads(row['hierarchy']),
                    metadata=json.loads(row['metadata']),
                    char_count=row['char_count'],
                    word_count=row['word_count'],
                    token_estimate=row['token_estimate']
                )
                chunks.append(chunk)

            return chunks

    def get_chunks_by_type(self, content_type: str) -> List[DocumentChunk]:
        """Retrieve all chunks of a specific type.

        Args:
            content_type: Type of content to filter by

        Returns:
            List of DocumentChunks
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.row_factory = sqlite3.Row
            cursor.execute('SELECT * FROM chunks WHERE content_type = ?', (content_type,))
            rows = cursor.fetchall()

            chunks = []
            for row in rows:
                chunk = DocumentChunk(
                    chunk_id=row['chunk_id'],
                    source_url=row['source_url'],
                    content=row['content'],
                    content_type=row['content_type'],
                    hierarchy=json.loads(row['hierarchy']),
                    metadata=json.loads(row['metadata']),
                    char_count=row['char_count'],
                    word_count=row['word_count'],
                    token_estimate=row['token_estimate']
                )
                chunks.append(chunk)

            return chunks

    def get_all_chunks(self) -> List[DocumentChunk]:
        """Retrieve all chunks.

        Returns:
            List of all DocumentChunks
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.row_factory = sqlite3.Row
            cursor.execute('SELECT * FROM chunks')
            rows = cursor.fetchall()

            chunks = []
            for row in rows:
                chunk = DocumentChunk(
                    chunk_id=row['chunk_id'],
                    source_url=row['source_url'],
                    content=row['content'],
                    content_type=row['content_type'],
                    hierarchy=json.loads(row['hierarchy']),
                    metadata=json.loads(row['metadata']),
                    char_count=row['char_count'],
                    word_count=row['word_count'],
                    token_estimate=row['token_estimate']
                )
                chunks.append(chunk)

            return chunks

    def get_statistics(self) -> Dict[str, Any]:
        """Get storage statistics.

        Returns:
            Dictionary with storage statistics
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Total chunks
            cursor.execute('SELECT COUNT(*) FROM chunks')
            total_chunks = cursor.fetchone()[0]

            # Total content size
            cursor.execute('SELECT SUM(char_count) FROM chunks')
            total_chars = cursor.fetchone()[0] or 0

            # By content type
            cursor.execute('''
                SELECT content_type, COUNT(*) as count
                FROM chunks
                GROUP BY content_type
            ''')
            type_distribution = dict(cursor.fetchall())

            # By source URL
            cursor.execute('''
                SELECT source_url, COUNT(*) as count
                FROM chunks
                GROUP BY source_url
            ''')
            url_distribution = dict(cursor.fetchall())

            return {
                'total_chunks': total_chunks,
                'total_chars': total_chars,
                'total_tokens': total_chars // 4,  # Rough estimation
                'type_distribution': type_distribution,
                'url_distribution': url_distribution
            }

    def delete_chunks_by_url(self, source_url: str) -> int:
        """Delete all chunks from a specific URL.

        Args:
            source_url: URL to delete chunks from

        Returns:
            Number of chunks deleted
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM chunks WHERE source_url = ?', (source_url,))
            conn.commit()
            deleted = cursor.rowcount
            logger.info(f"Deleted {deleted} chunks from {source_url}")
            return deleted

    def clear_all(self) -> None:
        """Clear all chunks from storage."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM chunks')
            conn.commit()
            logger.warning("Cleared all chunks from storage")

    def export_chunks(self, output_path: Path) -> None:
        """Export all chunks to JSON file.

        Args:
            output_path: Path to write JSON export
        """
        chunks = self.get_all_chunks()
        data = {
            'metadata': self.get_statistics(),
            'chunks': [chunk.to_dict() for chunk in chunks]
        }

        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2)

        logger.info(f"Exported {len(chunks)} chunks to {output_path}")
