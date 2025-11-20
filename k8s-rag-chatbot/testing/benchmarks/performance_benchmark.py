"""Performance benchmarking for RAG system."""
import time
from typing import Dict, List, Any, Callable
from dataclasses import dataclass
from statistics import mean, median, stdev

from loguru import logger


@dataclass
class BenchmarkResult:
    """Result from a benchmark run."""
    operation: str
    iterations: int
    total_time: float
    avg_time: float
    median_time: float
    min_time: float
    max_time: float
    std_dev: float


class PerformanceBenchmark:
    """Benchmark performance of RAG system components."""

    def __init__(self):
        """Initialize benchmark."""
        self.results: Dict[str, BenchmarkResult] = {}
        logger.info("Performance benchmark initialized")

    def benchmark_retrieval(
        self,
        retriever,
        queries: List[str],
        warmup: int = 2
    ) -> BenchmarkResult:
        """Benchmark retrieval performance.

        Args:
            retriever: Retriever instance to benchmark
            queries: List of queries to test
            warmup: Number of warmup iterations

        Returns:
            BenchmarkResult for retrieval
        """
        logger.info(f"Benchmarking retrieval with {len(queries)} queries")

        # Warmup
        for i in range(min(warmup, len(queries))):
            retriever.retrieve(queries[i])

        # Benchmark
        times = []
        for query in queries:
            start = time.perf_counter()
            retriever.retrieve(query)
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        result = self._compute_stats("retrieval", times)
        self.results['retrieval'] = result
        logger.info(f"Retrieval: {result.avg_time*1000:.2f}ms avg (n={len(queries)})")

        return result

    def benchmark_embedding(
        self,
        embedding_model,
        texts: List[str],
        warmup: int = 1
    ) -> BenchmarkResult:
        """Benchmark embedding generation.

        Args:
            embedding_model: EmbeddingModel instance
            texts: Texts to embed
            warmup: Number of warmup iterations

        Returns:
            BenchmarkResult for embedding
        """
        logger.info(f"Benchmarking embedding with {len(texts)} texts")

        # Warmup
        if warmup > 0:
            embedding_model.embed(texts[:min(warmup, len(texts))])

        # Benchmark
        times = []
        for text in texts:
            start = time.perf_counter()
            embedding_model.embed(text)
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        result = self._compute_stats("embedding", times)
        self.results['embedding'] = result
        logger.info(f"Embedding: {result.avg_time*1000:.2f}ms avg (n={len(texts)})")

        return result

    def benchmark_agent(
        self,
        agent,
        queries: List[str],
        warmup: int = 1
    ) -> BenchmarkResult:
        """Benchmark end-to-end agent processing.

        Args:
            agent: K8sRAGAgent instance
            queries: Queries to process
            warmup: Number of warmup iterations

        Returns:
            BenchmarkResult for agent
        """
        logger.info(f"Benchmarking agent with {len(queries)} queries")

        # Warmup
        for i in range(min(warmup, len(queries))):
            agent.process_query(queries[i])

        # Benchmark
        times = []
        for query in queries:
            start = time.perf_counter()
            agent.process_query(query)
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        result = self._compute_stats("agent_processing", times)
        self.results['agent'] = result
        logger.info(f"Agent: {result.avg_time*1000:.2f}ms avg (n={len(queries)})")

        return result

    def benchmark_function(
        self,
        operation_name: str,
        func: Callable,
        *args,
        iterations: int = 100,
        **kwargs
    ) -> BenchmarkResult:
        """Benchmark arbitrary function.

        Args:
            operation_name: Name of operation
            func: Function to benchmark
            iterations: Number of iterations
            args: Positional arguments to function
            kwargs: Keyword arguments to function

        Returns:
            BenchmarkResult
        """
        logger.info(f"Benchmarking {operation_name} ({iterations} iterations)")

        times = []
        for _ in range(iterations):
            start = time.perf_counter()
            func(*args, **kwargs)
            elapsed = time.perf_counter() - start
            times.append(elapsed)

        result = self._compute_stats(operation_name, times)
        self.results[operation_name] = result
        logger.info(f"{operation_name}: {result.avg_time*1000:.2f}ms avg")

        return result

    @staticmethod
    def _compute_stats(operation: str, times: List[float]) -> BenchmarkResult:
        """Compute statistics from timing data.

        Args:
            operation: Operation name
            times: List of execution times

        Returns:
            BenchmarkResult with statistics
        """
        return BenchmarkResult(
            operation=operation,
            iterations=len(times),
            total_time=sum(times),
            avg_time=mean(times),
            median_time=median(times),
            min_time=min(times),
            max_time=max(times),
            std_dev=stdev(times) if len(times) > 1 else 0.0
        )

    def check_performance_thresholds(self) -> Dict[str, bool]:
        """Check if performance meets thresholds.

        Returns:
            Dictionary of operation -> is_within_threshold
        """
        thresholds = {
            'retrieval': 2.0,      # 2 seconds
            'embedding': 0.5,      # 500ms
            'agent_processing': 3.0  # 3 seconds
        }

        checks = {}
        for op_name, threshold in thresholds.items():
            if op_name in self.results:
                result = self.results[op_name]
                passed = result.avg_time <= threshold
                checks[op_name] = passed
                status = "✓" if passed else "✗"
                logger.info(
                    f"{status} {op_name}: {result.avg_time*1000:.2f}ms "
                    f"(threshold: {threshold*1000:.0f}ms)"
                )

        return checks

    def print_benchmark_report(self) -> None:
        """Print formatted benchmark report."""
        print("\n" + "=" * 70)
        print("PERFORMANCE BENCHMARK REPORT")
        print("=" * 70)

        for op_name, result in self.results.items():
            print(f"\n{op_name.upper()}")
            print(f"  Iterations: {result.iterations}")
            print(f"  Total time: {result.total_time:.3f}s")
            print(f"  Average: {result.avg_time*1000:.2f}ms")
            print(f"  Median: {result.median_time*1000:.2f}ms")
            print(f"  Min: {result.min_time*1000:.2f}ms")
            print(f"  Max: {result.max_time*1000:.2f}ms")
            print(f"  Std Dev: {result.std_dev*1000:.2f}ms")

        print("\nThreshold Check:")
        thresholds = self.check_performance_thresholds()
        for op_name, passed in thresholds.items():
            status = "PASS" if passed else "FAIL"
            print(f"  [{status}] {op_name}")

        print("=" * 70 + "\n")

    def get_summary(self) -> Dict[str, Any]:
        """Get benchmark summary."""
        return {
            'operations': list(self.results.keys()),
            'total_operations': len(self.results),
            'results': {
                op_name: {
                    'avg_time_ms': result.avg_time * 1000,
                    'median_time_ms': result.median_time * 1000,
                    'iterations': result.iterations,
                    'min_time_ms': result.min_time * 1000,
                    'max_time_ms': result.max_time * 1000,
                }
                for op_name, result in self.results.items()
            }
        }
