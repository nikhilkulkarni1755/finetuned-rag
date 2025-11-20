"""Unit tests for content processor."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from data_ingestion.processors import ContentProcessor, ContentType
from data_ingestion.extractors import ExtractedContent


class TestContentProcessor:
    """Test content processor and chunking."""

    @pytest.fixture
    def processor(self):
        """Create processor instance."""
        return ContentProcessor()

    @pytest.fixture
    def sample_content(self):
        """Create sample extracted content."""
        return ExtractedContent(
            url="https://kubernetes.io/docs/concepts/workloads/pods/",
            title="Pods",
            content="""
            # Pods

            Pods are the smallest deployable units of computing that you can create and manage in Kubernetes.

            A Pod is a wrapper around one or more containers.

            ## Creating Pods

            You can create pods using kubectl or declaratively using manifests.

            ```yaml
            apiVersion: v1
            kind: Pod
            metadata:
              name: nginx
            spec:
              containers:
              - name: nginx
                image: nginx:1.14.2
            ```

            ## Pod Lifecycle

            Pods follow a well-defined lifecycle. They can be in different states.
            """,
            code_blocks=[
                {
                    'language': 'yaml',
                    'code': 'apiVersion: v1\nkind: Pod\nmetadata:\n  name: nginx'
                }
            ],
            hierarchy={
                'section': 'concepts',
                'subsection': 'workloads'
            }
        )

    def test_process_content(self, processor, sample_content):
        """Test basic content processing."""
        chunks = processor.process_extracted_content(sample_content)
        assert len(chunks) > 0, "Should create at least one chunk"

    def test_chunk_sizes(self, processor, sample_content):
        """Test chunk size limits."""
        chunks = processor.process_extracted_content(sample_content)

        for chunk in chunks:
            assert chunk.char_count >= processor.min_chunk_size, \
                f"Chunk too small: {chunk.char_count}"

    def test_semantic_chunking(self, processor, sample_content):
        """Test semantic boundary preservation."""
        chunks = processor.process_extracted_content(
            sample_content,
            strategy='semantic'
        )

        # Check that sections are preserved
        section_chunks = [c for c in chunks if c.content_type == ContentType.SECTION]
        code_chunks = [c for c in chunks if c.content_type == ContentType.CODE_BLOCK]

        assert len(section_chunks) > 0, "Should have section chunks"
        assert len(code_chunks) > 0, "Should have code block chunks"

    def test_code_block_preservation(self, processor, sample_content):
        """Test code block extraction."""
        chunks = processor.process_extracted_content(
            sample_content,
            strategy='semantic'
        )

        code_chunks = [c for c in chunks if c.content_type == ContentType.CODE_BLOCK]
        assert len(code_chunks) > 0, "Should extract code blocks"

        # Verify code content is preserved
        code_content = code_chunks[0].content
        assert 'apiVersion' in code_content, "YAML structure should be preserved"

    def test_hierarchy_preservation(self, processor, sample_content):
        """Test hierarchy metadata preservation."""
        chunks = processor.process_extracted_content(sample_content)

        for chunk in chunks:
            assert 'section' in chunk.hierarchy or 'heading' in chunk.hierarchy, \
                "Hierarchy should be preserved"

    def test_batch_processing(self, processor, sample_content):
        """Test batch processing."""
        contents = [sample_content, sample_content]
        chunks = processor.process_batch(contents)

        # Should process both
        assert len(chunks) > 0, "Should process batch"

    def test_chunk_validation(self, processor, sample_content):
        """Test chunk validation."""
        chunks = processor.process_extracted_content(sample_content)
        stats = processor.validate_chunks(chunks)

        assert stats['total_chunks'] > 0, "Should have chunks"
        assert stats['total_chars'] > 0, "Should have content"
        assert len(stats['chunk_type_distribution']) > 0, "Should have type distribution"

    def test_token_estimation(self, processor):
        """Test token estimation."""
        text = "This is a sample text " * 10  # ~50 tokens
        estimated = processor.estimate_tokens(text)

        # Rough check: should be in reasonable range
        assert estimated > 0, "Should estimate tokens"
        assert estimated < len(text), "Tokens should be fewer than chars"
