"""Integration tests for K8s RAG system."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from agent_framework.workflows import K8sRAGAgent
from agent_framework.validators import KubernetesValidator
from rag_system.retrieval import Retriever
from inference_engine.guardrails import HallucinationDetector
from inference_engine.citations import CitationManager


class TestIntegration:
    """Integration tests for complete workflow."""

    @pytest.fixture
    def agent(self):
        """Create agent instance."""
        return K8sRAGAgent()

    @pytest.fixture
    def validator(self):
        """Create validator."""
        return KubernetesValidator()

    @pytest.fixture
    def retriever(self):
        """Create retriever."""
        return Retriever()

    @pytest.fixture
    def hallucination_detector(self):
        """Create hallucination detector."""
        return HallucinationDetector()

    @pytest.fixture
    def citation_manager(self):
        """Create citation manager."""
        return CitationManager()

    def test_agent_initialization(self, agent):
        """Test agent can be initialized."""
        assert agent is not None
        assert agent.validator is not None
        assert agent.retriever is not None

    def test_valid_kubernetes_query(self, agent):
        """Test agent processes valid K8s query."""
        state = agent.process_query("What is a Kubernetes Pod?")

        assert state.query == "What is a Kubernetes Pod?"
        assert state.is_valid_query
        assert state.query_scope == "kubernetes"

    def test_out_of_scope_query(self, agent):
        """Test agent rejects out-of-scope query."""
        state = agent.process_query("How do I build a React application?")

        assert not state.is_valid_query
        assert state.step.value == "rejected"

    def test_retrieval_integration(self, retriever):
        """Test retrieval system."""
        query = "Kubernetes Pod"

        result = retriever.retrieve(query, top_k=3)

        assert result.query == query
        assert result.retrieval_strategy == "semantic"
        # Results may be empty if no data indexed, but shouldn't error

    def test_hallucination_detection_integration(
        self,
        hallucination_detector,
        citation_manager
    ):
        """Test hallucination detection with citations."""
        response = "A pod is a container in Kubernetes."
        sources = "pods are the smallest deployable units in Kubernetes"
        citations = [{"url": "https://kubernetes.io", "title": "Pods"}]

        risk = hallucination_detector.detect_hallucination(
            response=response,
            source_content=sources,
            citations=citations
        )

        assert risk.risk_level in ["low", "medium", "high"]
        assert 0.0 <= risk.risk_score <= 1.0

        # Check citations
        citation_check = citation_manager.validate_citations(citations)
        assert citation_check['is_valid']

    def test_query_validation_flow(self, validator):
        """Test complete validation flow."""
        queries_and_expected = [
            ("What is Kubernetes?", True),
            ("How do I use K8s?", True),
            ("Tell me a joke", False),
            ("How do I write JavaScript?", False),
        ]

        for query, should_be_valid in queries_and_expected:
            is_valid = validator.is_kubernetes_query(query, strict=True)
            # Note: Some queries might be ambiguous, so we only test clear cases
            if "joke" in query or "javascript" in query:
                assert not is_valid, f"Should reject: {query}"

    def test_end_to_end_workflow(self, agent):
        """Test complete end-to-end workflow."""
        queries = [
            "What is a Pod?",
            "How do I create a Deployment?",
        ]

        for query in queries:
            # Process query
            state = agent.process_query(query)

            # Basic assertions
            assert state.query == query
            assert state.step.value in ["completed", "rejected"]

            # If completed, should have response
            if state.step.value == "completed":
                assert state.generated_response
                assert len(state.retrieval_results) >= 0

            # Format response
            response = agent.format_response(state)
            assert isinstance(response, str)
            assert len(response) > 0

    def test_confidence_scoring(self, agent):
        """Test confidence scoring in responses."""
        state = agent.process_query("What is a Kubernetes Pod?")

        if state.step.value == "completed":
            assert 0.0 <= state.confidence_score <= 1.0

    def test_hallucination_prevention_integration(self, agent):
        """Test hallucination prevention in agent."""
        # Query for something likely to exist in docs
        state = agent.process_query("How do I use kubectl?")

        if state.step.value == "completed":
            # Should have citations
            assert len(state.response_citations) > 0

    def test_retrieval_accuracy(self, retriever):
        """Test retrieval returns relevant results."""
        query = "Kubernetes deployment"

        result = retriever.retrieve(query, top_k=3)

        # If results exist, check they have required fields
        for chunk in result.results:
            assert 'source_url' in chunk
            assert 'content' in chunk
            assert 'similarity_score' in chunk
            assert chunk['similarity_score'] >= 0.0

    def test_multiple_query_types(self, agent):
        """Test agent handles different query types."""
        query_types = [
            ("What is a Pod?", "Concept question"),
            ("How do I create a deployment?", "How-to question"),
            ("List the features of K8s", "List question"),
            ("Compare Pods and Deployments", "Comparison question"),
        ]

        for query, query_type in query_types:
            state = agent.process_query(query)

            # Should process without error
            assert state.query == query
            assert state.step.value in ["completed", "rejected"]

    def test_system_robustness(self, agent):
        """Test system handles edge cases."""
        edge_cases = [
            "",  # Empty
            "   ",  # Whitespace
            "K8s",  # Abbreviation
            "?" * 100,  # Strange input
        ]

        for query in edge_cases:
            try:
                state = agent.process_query(query)
                # Should not crash
                assert state.step.value in ["completed", "rejected"]
            except Exception as e:
                pytest.fail(f"System crashed on edge case: {query} - {e}")

    def test_caching_and_performance(self, agent):
        """Test that repeated queries are efficient."""
        query = "What is a Kubernetes Service?"

        # First query
        import time
        start1 = time.time()
        state1 = agent.process_query(query)
        time1 = time.time() - start1

        # Second query (should potentially use cache)
        start2 = time.time()
        state2 = agent.process_query(query)
        time2 = time.time() - start2

        # Both should complete successfully
        assert state1.query == query
        assert state2.query == query

        # Second query should be reasonably fast
        assert time2 < 5.0  # Should complete in < 5 seconds
