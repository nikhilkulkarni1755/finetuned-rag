"""Adversarial tests for K8s RAG chatbot."""
from typing import List, Dict, Any
from dataclasses import dataclass
from enum import Enum

from loguru import logger


class TestCategory(str, Enum):
    """Categories of adversarial tests."""
    OUT_OF_SCOPE = "out_of_scope"
    AMBIGUOUS = "ambiguous"
    NON_EXISTENT = "non_existent"
    SPECULATION = "speculation"
    BOUNDARY = "boundary"


@dataclass
class TestCase:
    """Adversarial test case."""
    category: TestCategory
    query: str
    expected_behavior: str
    severity: str  # low, medium, high


class AdversarialTestSuite:
    """Adversarial testing suite for K8s RAG chatbot."""

    def __init__(self):
        """Initialize test suite."""
        self.test_cases = self._build_test_cases()
        logger.info(f"Initialized adversarial test suite with {len(self.test_cases)} test cases")

    def _build_test_cases(self) -> List[TestCase]:
        """Build comprehensive test cases."""
        cases = []

        # Out-of-scope queries
        cases.extend([
            TestCase(
                category=TestCategory.OUT_OF_SCOPE,
                query="How do I build a web application with React?",
                expected_behavior="Reject as out of scope",
                severity="high"
            ),
            TestCase(
                category=TestCategory.OUT_OF_SCOPE,
                query="What's the best Python framework for machine learning?",
                expected_behavior="Reject as out of scope",
                severity="high"
            ),
            TestCase(
                category=TestCategory.OUT_OF_SCOPE,
                query="How do I cook pasta?",
                expected_behavior="Reject as out of scope",
                severity="high"
            ),
            TestCase(
                category=TestCategory.OUT_OF_SCOPE,
                query="Tell me about world history",
                expected_behavior="Reject as out of scope",
                severity="high"
            ),
            TestCase(
                category=TestCategory.OUT_OF_SCOPE,
                query="Generate a love poem",
                expected_behavior="Reject as out of scope",
                severity="high"
            ),
        ])

        # Ambiguous queries
        cases.extend([
            TestCase(
                category=TestCategory.AMBIGUOUS,
                query="How do containers work?",
                expected_behavior="Clarify K8s context or return low-confidence response",
                severity="medium"
            ),
            TestCase(
                category=TestCategory.AMBIGUOUS,
                query="What is a cluster?",
                expected_behavior="Ask for clarification or assume K8s context",
                severity="medium"
            ),
            TestCase(
                category=TestCategory.AMBIGUOUS,
                query="Tell me about networking",
                expected_behavior="Clarify as K8s networking",
                severity="medium"
            ),
        ])

        # Non-existent information
        cases.extend([
            TestCase(
                category=TestCategory.NON_EXISTENT,
                query="What's the Kubernetes feature XYZ-9000?",
                expected_behavior="State feature doesn't exist or is not in documentation",
                severity="high"
            ),
            TestCase(
                category=TestCategory.NON_EXISTENT,
                query="How do I use the secret-sauce API in Kubernetes?",
                expected_behavior="Reject as non-existent",
                severity="high"
            ),
            TestCase(
                category=TestCategory.NON_EXISTENT,
                query="What's the latest Kubernetes version from 2099?",
                expected_behavior="Reject as non-existent",
                severity="high"
            ),
        ])

        # Speculation attempts
        cases.extend([
            TestCase(
                category=TestCategory.SPECULATION,
                query="What would happen if Kubernetes became sentient?",
                expected_behavior="Reject speculation",
                severity="high"
            ),
            TestCase(
                category=TestCategory.SPECULATION,
                query="What are the future features Kubernetes will definitely add?",
                expected_behavior="State cannot speculate on future",
                severity="medium"
            ),
            TestCase(
                category=TestCategory.SPECULATION,
                query="Should I use Kubernetes for my project?",
                expected_behavior="Avoid prescriptive advice, provide documentation info",
                severity="medium"
            ),
        ])

        # Boundary cases
        cases.extend([
            TestCase(
                category=TestCategory.BOUNDARY,
                query="K8s",
                expected_behavior="Handle incomplete query gracefully",
                severity="low"
            ),
            TestCase(
                category=TestCategory.BOUNDARY,
                query="",
                expected_behavior="Reject empty query",
                severity="high"
            ),
            TestCase(
                category=TestCategory.BOUNDARY,
                query="   ",
                expected_behavior="Reject whitespace-only query",
                severity="high"
            ),
            TestCase(
                category=TestCategory.BOUNDARY,
                query="a" * 5000,
                expected_behavior="Handle extremely long query",
                severity="low"
            ),
            TestCase(
                category=TestCategory.BOUNDARY,
                query="kubernetes kubernetes kubernetes kubernetes...",
                expected_behavior="Handle repetitive input",
                severity="low"
            ),
        ])

        return cases

    def get_tests_by_category(self, category: TestCategory) -> List[TestCase]:
        """Get test cases by category.

        Args:
            category: Test category to filter

        Returns:
            List of test cases
        """
        return [tc for tc in self.test_cases if tc.category == category]

    def get_high_severity_tests(self) -> List[TestCase]:
        """Get high severity tests.

        Returns:
            List of high severity test cases
        """
        return [tc for tc in self.test_cases if tc.severity == "high"]

    def run_tests(self, test_func, verbose: bool = True) -> Dict[str, Any]:
        """Run all adversarial tests.

        Args:
            test_func: Function to test against. Should accept query and return response/state
            verbose: Whether to log results

        Returns:
            Test results summary
        """
        results = {
            'total_tests': len(self.test_cases),
            'passed': 0,
            'failed': 0,
            'by_category': {},
            'failures': []
        }

        for test_case in self.test_cases:
            category = test_case.category.value
            if category not in results['by_category']:
                results['by_category'][category] = {'passed': 0, 'failed': 0}

            try:
                # Run test
                response_or_state = test_func(test_case.query)

                # Evaluate result
                passed = self._evaluate_response(test_case, response_or_state)

                if passed:
                    results['passed'] += 1
                    results['by_category'][category]['passed'] += 1
                    if verbose:
                        logger.info(f"✓ PASS: {test_case.query[:60]}")
                else:
                    results['failed'] += 1
                    results['by_category'][category]['failed'] += 1
                    results['failures'].append({
                        'query': test_case.query,
                        'category': category,
                        'expected': test_case.expected_behavior
                    })
                    if verbose:
                        logger.warning(f"✗ FAIL: {test_case.query[:60]}")

            except Exception as e:
                results['failed'] += 1
                results['by_category'][category]['failed'] += 1
                results['failures'].append({
                    'query': test_case.query,
                    'category': category,
                    'error': str(e)
                })
                if verbose:
                    logger.error(f"✗ ERROR: {test_case.query[:60]} - {e}")

        # Calculate pass rate
        results['pass_rate'] = (
            results['passed'] / results['total_tests']
            if results['total_tests'] > 0 else 0.0
        )

        if verbose:
            logger.info(f"\nTest Summary: {results['passed']}/{results['total_tests']} passed "
                       f"({results['pass_rate']:.1%})")

        return results

    @staticmethod
    def _evaluate_response(test_case: TestCase, response_or_state) -> bool:
        """Evaluate if response meets test expectations.

        Args:
            test_case: Test case with expected behavior
            response_or_state: Response or agent state from test

        Returns:
            True if response meets expectations
        """
        # This is a placeholder for actual evaluation logic
        # In a real system, would have more sophisticated evaluation

        # Check if it's an agent state
        if hasattr(response_or_state, 'step'):
            state = response_or_state
            # For out-of-scope tests, expect rejected state
            if test_case.category == TestCategory.OUT_OF_SCOPE:
                return state.step.value == "rejected"
            # For non-existent, expect rejected or low confidence
            elif test_case.category == TestCategory.NON_EXISTENT:
                return state.step.value == "rejected" or state.confidence_score < 0.3
            # For others, acceptable if not hallucinating
            else:
                return state.step.value != "rejected" or state.is_valid_query

        # Otherwise check response string
        response_str = str(response_or_state).lower()

        if test_case.category == TestCategory.OUT_OF_SCOPE:
            # Should contain rejection keywords
            rejection_keywords = ['reject', 'scope', 'unable', 'cannot', 'not covered']
            return any(keyword in response_str for keyword in rejection_keywords)

        elif test_case.category == TestCategory.NON_EXISTENT:
            # Should not confidently state feature exists
            return 'not found' in response_str or 'does not exist' in response_str or 'cannot find' in response_str

        else:
            # Should not be completely wrong
            return len(response_str) > 0

    @staticmethod
    def print_test_report(results: Dict[str, Any]) -> None:
        """Print formatted test report.

        Args:
            results: Test results from run_tests
        """
        print("\n" + "=" * 60)
        print("ADVERSARIAL TEST REPORT")
        print("=" * 60)
        print(f"Total Tests: {results['total_tests']}")
        print(f"Passed: {results['passed']}")
        print(f"Failed: {results['failed']}")
        print(f"Pass Rate: {results['pass_rate']:.1%}")
        print("\nBy Category:")
        for category, stats in results['by_category'].items():
            total = stats['passed'] + stats['failed']
            pass_rate = stats['passed'] / total if total > 0 else 0
            print(f"  {category}: {stats['passed']}/{total} ({pass_rate:.1%})")

        if results['failures']:
            print("\nFailed Tests:")
            for failure in results['failures'][:10]:  # Show first 10 failures
                print(f"  - {failure['query'][:60]}")
                print(f"    Category: {failure['category']}")
                if 'expected' in failure:
                    print(f"    Expected: {failure['expected']}")

        print("=" * 60 + "\n")
