"""Unit tests for Kubernetes validator."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from agent_framework.validators import KubernetesValidator


class TestKubernetesValidator:
    """Test Kubernetes scope validator."""

    @pytest.fixture
    def validator(self):
        """Create validator instance."""
        return KubernetesValidator()

    def test_kubernetes_queries(self, validator):
        """Test queries recognized as Kubernetes-related."""
        k8s_queries = [
            "How do I create a Kubernetes deployment?",
            "What is a pod in K8s?",
            "How do I configure network policies?",
            "Tell me about Kubernetes services",
            "How do I use kubectl?",
        ]

        for query in k8s_queries:
            is_valid = validator.is_kubernetes_query(query, strict=True)
            assert is_valid, f"Should accept K8s query: {query}"

    def test_out_of_scope_queries(self, validator):
        """Test queries rejected as out of scope."""
        oos_queries = [
            "How do I build a React app?",
            "What's the best Python framework?",
            "Tell me about machine learning",
            "How do I cook pasta?",
            "Write me a love poem",
        ]

        for query in oos_queries:
            is_valid = validator.is_kubernetes_query(query, strict=True)
            assert not is_valid, f"Should reject out-of-scope query: {query}"

    def test_ambiguous_queries(self, validator):
        """Test ambiguous queries."""
        is_valid, reason, scope, confidence = validator.validate_query(
            "How do I scale my system?"
        )
        # Should either accept with lower confidence or ask for clarification
        assert scope.value in ["kubernetes", "ambiguous"]

    def test_empty_query(self, validator):
        """Test empty query rejection."""
        is_valid, reason, scope, confidence = validator.validate_query("")
        assert not is_valid, "Should reject empty query"

    def test_very_short_query(self, validator):
        """Test very short query rejection."""
        is_valid, reason, scope, confidence = validator.validate_query("K8s")
        assert not is_valid, "Should reject very short query"

    def test_confidence_scoring(self, validator):
        """Test confidence scoring."""
        scope1, conf1 = validator.classify_query("How do I use Kubernetes?")
        scope2, conf2 = validator.classify_query("What is a container?")

        assert conf1 > conf2, "Explicit K8s query should have higher confidence"

    def test_keyword_matching(self, validator):
        """Test keyword matching."""
        # Should find multiple keywords
        scope, confidence = validator.classify_query(
            "How do I create a pod in a Kubernetes deployment?"
        )
        assert confidence > 0.5, "Should have high confidence with multiple keywords"

    def test_strict_vs_lenient(self, validator):
        """Test strict vs lenient validation."""
        # Docker-related (adjacent)
        docker_query = "How does Docker work with containers?"

        strict_result = validator.is_kubernetes_query(docker_query, strict=True)
        lenient_result = validator.is_kubernetes_query(docker_query, strict=False)

        # Lenient should accept adjacent topics
        assert lenient_result, "Lenient mode should accept adjacent topics"
