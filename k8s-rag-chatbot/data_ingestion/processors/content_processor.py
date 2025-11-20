"""Content processor for chunking and preprocessing K8s documentation."""
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

from loguru import logger
from config.settings import settings


class ContentType(str, Enum):
    """Types of content chunks."""
    SECTION = "section"
    SUBSECTION = "subsection"
    PARAGRAPH = "paragraph"
    CODE_BLOCK = "code_block"
    TABLE = "table"
    LIST = "list"
    EXAMPLE = "example"


@dataclass
class DocumentChunk:
    """Represents a chunk of document content."""
    chunk_id: str
    source_url: str
    content: str
    content_type: ContentType
    hierarchy: Dict[str, str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    char_count: int = 0
    word_count: int = 0
    token_estimate: int = 0

    def __post_init__(self):
        """Calculate statistics."""
        self.char_count = len(self.content)
        self.word_count = len(self.content.split())
        # Rough token estimation: average 4 chars per token
        self.token_estimate = self.char_count // 4

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            'chunk_id': self.chunk_id,
            'source_url': self.source_url,
            'content': self.content,
            'content_type': self.content_type.value,
            'hierarchy': self.hierarchy,
            'metadata': self.metadata,
            'char_count': self.char_count,
            'word_count': self.word_count,
            'token_estimate': self.token_estimate
        }


class ContentProcessor:
    """Process and chunk extracted K8s documentation content."""

    def __init__(self):
        """Initialize the content processor."""
        self.chunk_size = settings.chunking.chunk_size
        self.chunk_overlap = settings.chunking.chunk_overlap
        self.min_chunk_size = settings.chunking.min_chunk_size
        logger.add(
            settings.logs_dir / "content_processing.log",
            rotation="500 MB",
            level=settings.log_level
        )

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text."""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove control characters
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        return text.strip()

    def _extract_sections(self, content: str) -> List[Tuple[str, int, int]]:
        """Extract section headings and their positions.

        Returns:
            List of tuples: (heading_text, level, position_in_content)
        """
        sections = []
        # Match markdown headers
        for match in re.finditer(r'^(#{1,6})\s+(.+)$', content, re.MULTILINE):
            level = len(match.group(1))
            heading = match.group(2).strip()
            position = match.start()
            sections.append((heading, level, position))

        return sections

    def _extract_code_blocks(self, content: str) -> List[Tuple[str, int, int]]:
        """Extract code blocks and their positions."""
        code_blocks = []
        # Match markdown code blocks
        pattern = r'```(\w+)?\n(.*?)\n```'
        for match in re.finditer(pattern, content, re.DOTALL):
            language = match.group(1) or 'text'
            code = match.group(2)
            position = match.start()
            code_blocks.append((code, position, len(code)))

        return code_blocks

    def _create_semantic_chunks(self, content: str, url: str, hierarchy: Dict) -> List[DocumentChunk]:
        """Create chunks respecting semantic boundaries (sections, code blocks)."""
        chunks = []
        chunk_id_counter = 0

        sections = self._extract_sections(content)
        code_blocks = self._extract_code_blocks(content)

        # If no sections found, fall back to size-based chunking
        if not sections:
            return self._create_size_based_chunks(content, url, hierarchy)

        # Process content between sections
        for i, (heading, level, pos) in enumerate(sections):
            # Get content for this section
            start_pos = pos
            end_pos = sections[i + 1][2] if i + 1 < len(sections) else len(content)

            section_content = content[start_pos:end_pos].strip()
            if len(section_content) < self.min_chunk_size:
                continue

            # Create chunk for section
            chunk_id = f"{url}#chunk_{chunk_id_counter}"
            chunk_id_counter += 1

            chunk_hierarchy = hierarchy.copy()
            chunk_hierarchy['heading'] = heading
            chunk_hierarchy['heading_level'] = level

            chunk = DocumentChunk(
                chunk_id=chunk_id,
                source_url=url,
                content=section_content,
                content_type=ContentType.SECTION,
                hierarchy=chunk_hierarchy,
                metadata={
                    'heading': heading,
                    'heading_level': level,
                    'position': start_pos
                }
            )
            chunks.append(chunk)

            logger.debug(f"Created section chunk: {heading} ({chunk.char_count} chars)")

        return chunks

    def _create_size_based_chunks(self, content: str, url: str, hierarchy: Dict) -> List[DocumentChunk]:
        """Create chunks based on size with overlap."""
        chunks = []
        chunk_id_counter = 0
        content = self._clean_text(content)

        # Split by sentences for better boundaries
        sentences = re.split(r'(?<=[.!?])\s+', content)

        current_chunk = ""
        current_chunk_start = 0

        for sentence in sentences:
            # Check if adding this sentence would exceed chunk size
            test_chunk = current_chunk + " " + sentence if current_chunk else sentence

            if len(test_chunk) > self.chunk_size and current_chunk:
                # Save current chunk
                chunk_id = f"{url}#chunk_{chunk_id_counter}"
                chunk_id_counter += 1

                chunk = DocumentChunk(
                    chunk_id=chunk_id,
                    source_url=url,
                    content=current_chunk.strip(),
                    content_type=ContentType.PARAGRAPH,
                    hierarchy=hierarchy,
                    metadata={'position': current_chunk_start}
                )
                chunks.append(chunk)
                logger.debug(f"Created size-based chunk {chunk_id_counter} ({chunk.char_count} chars)")

                # Create overlap for next chunk
                overlap_text = current_chunk[-self.chunk_overlap:] if len(current_chunk) > self.chunk_overlap else current_chunk
                current_chunk = overlap_text + " " + sentence
                current_chunk_start = len(overlap_text)
            else:
                current_chunk = test_chunk

        # Add remaining content
        if current_chunk.strip() and len(current_chunk) >= self.min_chunk_size:
            chunk_id = f"{url}#chunk_{chunk_id_counter}"
            chunk = DocumentChunk(
                chunk_id=chunk_id,
                source_url=url,
                content=current_chunk.strip(),
                content_type=ContentType.PARAGRAPH,
                hierarchy=hierarchy,
                metadata={'position': current_chunk_start}
            )
            chunks.append(chunk)

        return chunks

    def _create_code_block_chunks(self, extracted_content, url: str, hierarchy: Dict) -> List[DocumentChunk]:
        """Create dedicated chunks for code blocks."""
        chunks = []
        chunk_id_counter = 0

        for idx, code_block in enumerate(extracted_content.code_blocks):
            code = code_block.get('code', '')
            language = code_block.get('language', 'text')

            if len(code) < self.min_chunk_size:
                continue

            chunk_id = f"{url}#code_{chunk_id_counter}"
            chunk_id_counter += 1

            chunk_hierarchy = hierarchy.copy()
            chunk_hierarchy['code_language'] = language

            chunk = DocumentChunk(
                chunk_id=chunk_id,
                source_url=url,
                content=code,
                content_type=ContentType.CODE_BLOCK,
                hierarchy=chunk_hierarchy,
                metadata={
                    'language': language,
                    'code_index': idx
                }
            )
            chunks.append(chunk)
            logger.debug(f"Created code block chunk: {language} ({chunk.char_count} chars)")

        return chunks

    def process_extracted_content(self, extracted_content, strategy: str = "semantic") -> List[DocumentChunk]:
        """Process extracted content and create chunks.

        Args:
            extracted_content: ExtractedContent object from URLExtractor
            strategy: Chunking strategy - 'semantic', 'size_based', or 'hybrid'

        Returns:
            List of DocumentChunk objects
        """
        logger.info(f"Processing content from {extracted_content.url} using {strategy} strategy")

        all_chunks = []

        # Apply chosen strategy
        if strategy in ["semantic", "hybrid"]:
            chunks = self._create_semantic_chunks(
                extracted_content.content,
                extracted_content.url,
                extracted_content.hierarchy
            )
            all_chunks.extend(chunks)

        if strategy in ["size_based", "hybrid"] and not chunks:
            chunks = self._create_size_based_chunks(
                extracted_content.content,
                extracted_content.url,
                extracted_content.hierarchy
            )
            all_chunks.extend(chunks)

        # Always add code blocks separately if preserving them
        if settings.chunking.preserve_code_blocks:
            code_chunks = self._create_code_block_chunks(
                extracted_content,
                extracted_content.url,
                extracted_content.hierarchy
            )
            all_chunks.extend(code_chunks)

        logger.info(f"Created {len(all_chunks)} chunks from {extracted_content.url}")
        return all_chunks

    def process_batch(self, extracted_contents: List, strategy: str = "semantic") -> List[DocumentChunk]:
        """Process multiple extracted contents.

        Args:
            extracted_contents: List of ExtractedContent objects
            strategy: Chunking strategy

        Returns:
            List of all DocumentChunk objects
        """
        all_chunks = []

        for content in extracted_contents:
            if content is None:
                continue
            chunks = self.process_extracted_content(content, strategy=strategy)
            all_chunks.extend(chunks)

        logger.info(f"Processed batch: created {len(all_chunks)} total chunks")
        return all_chunks

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text."""
        # Rough estimation: ~4 characters per token
        return len(text) // 4

    def validate_chunks(self, chunks: List[DocumentChunk]) -> Dict[str, Any]:
        """Validate chunk quality and return statistics."""
        stats = {
            'total_chunks': len(chunks),
            'total_chars': sum(c.char_count for c in chunks),
            'total_words': sum(c.word_count for c in chunks),
            'total_tokens': sum(c.token_estimate for c in chunks),
            'avg_chunk_size': 0,
            'chunk_type_distribution': {},
            'issues': []
        }

        if chunks:
            stats['avg_chunk_size'] = stats['total_chars'] // len(chunks)

        # Count by type
        for chunk in chunks:
            content_type = chunk.content_type.value
            stats['chunk_type_distribution'][content_type] = \
                stats['chunk_type_distribution'].get(content_type, 0) + 1

            # Check for issues
            if chunk.char_count < self.min_chunk_size:
                stats['issues'].append(f"Chunk {chunk.chunk_id} too small ({chunk.char_count} chars)")

        logger.info(f"Chunk validation: {stats['total_chunks']} chunks, "
                   f"{stats['total_chars']} total chars")

        return stats
