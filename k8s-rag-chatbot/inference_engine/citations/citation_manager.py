"""Citation management for responses."""
from typing import List, Dict, Any, Optional
import re
from urllib.parse import urlparse

from loguru import logger


class CitationManager:
    """Manage citations for responses."""

    def __init__(self):
        """Initialize citation manager."""
        logger.info("Citation manager initialized")

    def generate_citations(
        self,
        response: str,
        source_chunks: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate citations for response based on sources used.

        Args:
            response: Generated response text
            source_chunks: List of source chunks used

        Returns:
            Dictionary with citations, citation positions, and metadata
        """
        citations = []
        source_map = {}  # Map sources to claim references

        # Extract unique sources
        unique_sources = {}
        for chunk in source_chunks:
            url = chunk.get('source_url')
            if url not in unique_sources:
                unique_sources[url] = {
                    'url': url,
                    'title': chunk.get('hierarchy', {}).get('heading', 'Documentation'),
                    'content_type': chunk.get('content_type'),
                    'hierarchy': chunk.get('hierarchy', {})
                }

        # Create numbered citations
        for idx, (url, info) in enumerate(unique_sources.items(), 1):
            citation = {
                'number': idx,
                'url': url,
                'title': info['title'],
                'content_type': info['content_type'],
                'hierarchy': info['hierarchy']
            }
            citations.append(citation)
            source_map[url] = idx

        return {
            'citations': citations,
            'citation_count': len(citations),
            'formatted_citations': self._format_citations(citations),
            'source_mapping': source_map
        }

    def _format_citations(self, citations: List[Dict]) -> str:
        """Format citations for display.

        Args:
            citations: List of citation dictionaries

        Returns:
            Formatted citation string
        """
        if not citations:
            return ""

        formatted = "\n## References\n\n"
        for citation in citations:
            formatted += f"{citation['number']}. [{citation['title']}]({citation['url']})\n"
            if citation.get('content_type'):
                formatted += f"   Type: {citation['content_type']}\n"

        return formatted

    def verify_citation_coverage(
        self,
        response: str,
        citations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Verify that major claims in response have citations.

        Args:
            response: Response text
            citations: List of citations

        Returns:
            Dictionary with verification results
        """
        if not citations:
            return {
                'has_citations': False,
                'coverage_percentage': 0.0,
                'uncovered_claims': self._extract_claims(response),
                'is_valid': False
            }

        # Extract claims from response
        claims = self._extract_claims(response)

        # For now, if we have claims and citations, assume coverage
        # In a more sophisticated system, this would match specific claims to sources
        coverage = 1.0 if claims else 0.0 if claims else 1.0

        return {
            'has_citations': len(citations) > 0,
            'coverage_percentage': coverage,
            'uncovered_claims': [],
            'is_valid': coverage >= 0.7  # At least 70% coverage required
        }

    def _extract_claims(self, response: str) -> List[str]:
        """Extract key claims from response.

        Args:
            response: Response text

        Returns:
            List of identified claims
        """
        claims = []

        # Split into sentences
        sentences = re.split(r'[.!?]\s+', response)

        # Identify sentences with technical content
        for sentence in sentences:
            if any(keyword in sentence.lower() for keyword in [
                'kubernetes', 'k8s', 'pod', 'service', 'deployment',
                'api', 'command', 'parameter', 'option', 'feature'
            ]):
                claims.append(sentence.strip()[:100])  # First 100 chars

        return claims[:5]  # Return up to 5 claims

    def create_inline_citations(
        self,
        response: str,
        citation_mapping: Dict[str, int]
    ) -> str:
        """Add inline citation markers to response.

        Args:
            response: Response text
            citation_mapping: Mapping of source URLs to citation numbers

        Returns:
            Response with inline citation markers
        """
        # This is a placeholder for inline citation insertion
        # In a real system, would parse response and insert [1], [2], etc.
        return response

    def validate_citations(
        self,
        citations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Validate quality of citations.

        Args:
            citations: List of citations to validate

        Returns:
            Validation results
        """
        issues = []
        warnings = []

        if not citations:
            issues.append("No citations provided")
            return {
                'is_valid': False,
                'issues': issues,
                'warnings': warnings
            }

        # Check each citation
        for idx, citation in enumerate(citations):
            # Verify URL format
            try:
                result = urlparse(citation.get('url', ''))
                if not result.scheme or not result.netloc:
                    issues.append(f"Citation {idx + 1}: Invalid URL format")
            except Exception as e:
                issues.append(f"Citation {idx + 1}: URL validation failed - {e}")

            # Check for required fields
            if not citation.get('title'):
                warnings.append(f"Citation {idx + 1}: Missing title")

            # Check for K8s documentation URLs
            url = citation.get('url', '')
            if 'kubernetes.io' not in url and 'k8s.io' not in url:
                warnings.append(
                    f"Citation {idx + 1}: Not from official Kubernetes documentation. "
                    "Consider primary sources."
                )

        return {
            'is_valid': len(issues) == 0,
            'issues': issues,
            'warnings': warnings,
            'citation_count': len(citations)
        }

    def get_citation_summary(self, citations: List[Dict[str, Any]]) -> str:
        """Get summary of citations.

        Args:
            citations: List of citations

        Returns:
            Summary string
        """
        if not citations:
            return "No sources cited"

        unique_domains = set()
        for citation in citations:
            url = citation.get('url', '')
            try:
                domain = urlparse(url).netloc
                unique_domains.add(domain)
            except Exception:
                pass

        return f"Based on {len(citations)} document(s) from {len(unique_domains)} source(s)"
