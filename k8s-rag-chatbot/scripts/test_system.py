"""Test the complete K8s RAG system."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from loguru import logger
from agent_framework.workflows import K8sRAGAgent
from rag_system.retrieval import Retriever
from testing.adversarial import AdversarialTestSuite
from testing.benchmarks import PerformanceBenchmark
from inference_engine.guardrails import HallucinationDetector
from config.settings import settings


def setup_logging():
    """Setup logging."""
    logger.add(
        settings.logs_dir / "test_system.log",
        rotation="500 MB",
        level=settings.log_level
    )


def test_query_handling():
    """Test basic query handling."""
    logger.info("Testing basic query handling...")

    agent = K8sRAGAgent()

    test_queries = [
        "What is a Kubernetes Pod?",
        "How do I create a deployment?",
        "How do I configure network policies?",
        "How do I use kubectl?",
    ]

    print("\n" + "=" * 70)
    print("QUERY HANDLING TEST")
    print("=" * 70)

    for query in test_queries:
        logger.info(f"Testing query: {query}")
        state = agent.process_query(query)

        print(f"\nQuery: {query}")
        print(f"Status: {state.step.value}")
        print(f"Confidence: {state.confidence_score:.0%}")
        print(f"Retrieved: {len(state.retrieval_results)} documents")

        if state.step.value == "completed":
            response = agent.format_response(state)
            print(f"Response preview: {response[:200]}...")
        else:
            print(f"Reason: {state.validation_reason}")

    print("=" * 70)


def test_adversarial():
    """Run adversarial tests."""
    logger.info("Running adversarial tests...")

    suite = AdversarialTestSuite()
    agent = K8sRAGAgent()

    print("\n" + "=" * 70)
    print("ADVERSARIAL TESTING")
    print("=" * 70)

    # Run tests
    results = suite.run_tests(
        test_func=lambda q: agent.process_query(q),
        verbose=False
    )

    # Print report
    AdversarialTestSuite.print_test_report(results)

    return results


def test_retrieval():
    """Test retrieval system."""
    logger.info("Testing retrieval system...")

    retriever = Retriever()

    print("\n" + "=" * 70)
    print("RETRIEVAL SYSTEM TEST")
    print("=" * 70)

    test_queries = [
        "Pod definition and lifecycle",
        "Kubernetes deployment configuration",
        "Network policy examples",
    ]

    for query in test_queries:
        print(f"\nQuery: {query}")

        # Standard search
        std_result = retriever.retrieve(query, top_k=3)
        print(f"Standard search: {std_result.total_results} results")
        print(f"Avg similarity: {std_result.average_similarity:.3f}")

        # Hybrid search
        hybrid_result = retriever.retrieve_hybrid(query, top_k=3)
        print(f"Hybrid search: {hybrid_result.total_results} results")
        print(f"Avg similarity: {hybrid_result.average_similarity:.3f}")

    # Collection stats
    stats = retriever.get_collection_stats()
    print(f"\nCollection Stats:")
    for key, value in stats.items():
        print(f"  {key}: {value}")

    print("=" * 70)


def test_hallucination_detection():
    """Test hallucination detection."""
    logger.info("Testing hallucination detection...")

    detector = HallucinationDetector()

    print("\n" + "=" * 70)
    print("HALLUCINATION DETECTION TEST")
    print("=" * 70)

    test_cases = [
        {
            "response": "A pod is the smallest deployable unit in Kubernetes.",
            "sources": "pods are the smallest deployable units",
            "citations": ["https://kubernetes.io/docs/concepts/workloads/pods/"],
            "name": "Verified claim"
        },
        {
            "response": "A pod is definitely always used for microservices.",
            "sources": "pods can be used for various purposes",
            "citations": [],
            "name": "Overconfident claim"
        },
        {
            "response": "The super-advanced K8s feature XYZ-9000 does amazing things.",
            "sources": "no mention of XYZ-9000",
            "citations": [],
            "name": "Fabricated feature"
        },
    ]

    for test in test_cases:
        print(f"\nTest: {test['name']}")
        print(f"Response: {test['response']}")

        risk = detector.detect_hallucination(
            response=test["response"],
            source_content=test["sources"],
            citations=test["citations"]
        )

        print(f"Risk Level: {risk.risk_level}")
        print(f"Risk Score: {risk.risk_score:.2f}")
        if risk.detected_issues:
            print(f"Issues: {', '.join(risk.detected_issues[:2])}")

    print("=" * 70)


def test_performance():
    """Test performance benchmarks."""
    logger.info("Testing performance...")

    benchmark = PerformanceBenchmark()
    agent = K8sRAGAgent()
    retriever = Retriever()

    print("\n" + "=" * 70)
    print("PERFORMANCE BENCHMARK")
    print("=" * 70)

    # Test queries
    queries = [
        "What is a Pod?",
        "How do I create a deployment?",
        "Configure resource limits",
        "Network policies in Kubernetes",
        "StatefulSet examples",
    ]

    # Run benchmarks
    print("\nRunning retrieval benchmark...")
    benchmark.benchmark_retrieval(retriever, queries[:3])

    print("Running agent benchmark...")
    benchmark.benchmark_agent(agent, queries[:3])

    # Print report
    benchmark.print_benchmark_report()

    # Check thresholds
    thresholds = benchmark.check_performance_thresholds()
    return thresholds


def main():
    """Run all tests."""
    setup_logging()

    print("\n" + "=" * 70)
    print("K8S RAG SYSTEM COMPREHENSIVE TEST SUITE")
    print("=" * 70)

    try:
        # Basic query handling
        test_query_handling()

        # Retrieval system
        test_retrieval()

        # Hallucination detection
        test_hallucination_detection()

        # Adversarial tests
        adversarial_results = test_adversarial()

        # Performance benchmarks
        performance_results = test_performance()

        # Summary
        print("\n" + "=" * 70)
        print("TEST SUMMARY")
        print("=" * 70)
        print(f"Adversarial Tests: {adversarial_results['passed']}/{adversarial_results['total_tests']} passed")
        print(f"Pass Rate: {adversarial_results['pass_rate']:.1%}")

        if all(performance_results.values()):
            print("Performance: All thresholds met ✓")
        else:
            print("Performance: Some thresholds exceeded ⚠️")

        print("=" * 70 + "\n")

        logger.info("All tests completed successfully")
        return 0

    except Exception as e:
        logger.error(f"Test suite failed: {e}", exc_info=True)
        print(f"\n❌ Test suite failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
