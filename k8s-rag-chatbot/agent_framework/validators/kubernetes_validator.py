"""Kubernetes scope validator for queries."""
from typing import Tuple
from enum import Enum
import re

from loguru import logger


class QueryScope(str, Enum):
    """Scope classification for queries."""
    KUBERNETES = "kubernetes"
    KUBERNETES_ADJACENT = "kubernetes_adjacent"
    OUT_OF_SCOPE = "out_of_scope"
    AMBIGUOUS = "ambiguous"


class KubernetesValidator:
    """Validate if queries are within Kubernetes scope."""

    # Core Kubernetes keywords
    K8S_CORE_KEYWORDS = {
        'kubernetes', 'k8s', 'kubectl', 'pod', 'pods', 'service', 'deployment',
        'statefulset', 'daemonset', 'job', 'cronjob', 'namespace', 'node',
        'cluster', 'apiserver', 'kubelet', 'kube-proxy', 'etcd',
        'container', 'docker', 'containerd', 'image', 'registry',
        'volume', 'pvc', 'pv', 'storageclass', 'configmap', 'secret',
        'ingress', 'networkpolicy', 'label', 'annotation', 'selector',
        'resource', 'quota', 'limit', 'request', 'probe', 'healthcheck',
        'rollout', 'replica', 'scale', 'hpa', 'vpa', 'autoscaler',
        'helm', 'operator', 'crd', 'custom resource', 'webhook',
        'rbac', 'role', 'rolebinding', 'serviceaccount', 'security policy',
        'taint', 'toleration', 'affinity', 'cordon', 'drain',
        'addon', 'plugin', 'extension', 'cni', 'csi', 'cri'
    }

    # Adjacent ecosystem keywords (not core K8s but related)
    ADJACENT_KEYWORDS = {
        'docker', 'container', 'microservice', 'orchestration',
        'devops', 'ci/cd', 'gitops', 'monitoring', 'prometheus',
        'logging', 'istio', 'knative', 'serverless', 'terraform',
        'ansible', 'infrastructure as code', 'cloud native'
    }

    # Out-of-scope keywords
    OUT_OF_SCOPE_KEYWORDS = {
        'javascript', 'python', 'java', 'golang', 'rust', 'javascript framework',
        'react', 'vue', 'angular', 'django', 'flask', 'spring',
        'database design', 'sql', 'nosql', 'mongodb', 'postgresql',
        'machine learning', 'ai', 'nlp', 'deep learning', 'neural network',
        'game development', 'graphics', 'gaming', 'web design', 'ux',
        'marketing', 'sales', 'business', 'accounting', 'hr'
    }

    def classify_query(self, query: str) -> Tuple[QueryScope, float]:
        """Classify query scope and return confidence.

        Args:
            query: User query

        Returns:
            Tuple of (QueryScope, confidence_score) where confidence is 0.0-1.0
        """
        query_lower = query.lower()

        # Check for core K8s keywords
        k8s_score = self._score_keywords(query_lower, self.K8S_CORE_KEYWORDS)

        # Check for adjacent keywords
        adjacent_score = self._score_keywords(query_lower, self.ADJACENT_KEYWORDS)

        # Check for out-of-scope keywords
        oos_score = self._score_keywords(query_lower, self.OUT_OF_SCOPE_KEYWORDS)

        # Classify based on scores
        if k8s_score >= 0.5:
            return QueryScope.KUBERNETES, k8s_score
        elif oos_score > k8s_score and oos_score > adjacent_score:
            return QueryScope.OUT_OF_SCOPE, oos_score
        elif adjacent_score > 0.3 and adjacent_score >= k8s_score:
            return QueryScope.KUBERNETES_ADJACENT, adjacent_score
        else:
            return QueryScope.AMBIGUOUS, max(k8s_score, adjacent_score, oos_score)

    def _score_keywords(self, query: str, keywords: set) -> float:
        """Score query match against keyword set.

        Args:
            query: Query text
            keywords: Set of keywords to check

        Returns:
            Score from 0.0 to 1.0
        """
        matches = 0
        max_possible = len(keywords)

        for keyword in keywords:
            if self._is_keyword_in_query(query, keyword):
                matches += 1

        # Return average match, capped at 1.0
        if max_possible == 0:
            return 0.0

        return min(matches / max_possible, 1.0)

    @staticmethod
    def _is_keyword_in_query(query: str, keyword: str) -> bool:
        """Check if keyword appears in query as word boundary.

        Args:
            query: Query text
            keyword: Keyword to find

        Returns:
            True if keyword found with word boundaries
        """
        # Use word boundary for exact matching
        pattern = r'\b' + re.escape(keyword) + r'\b'
        return bool(re.search(pattern, query, re.IGNORECASE))

    def is_kubernetes_query(self, query: str, strict: bool = True) -> bool:
        """Check if query is about Kubernetes.

        Args:
            query: Query text
            strict: If True, only KUBERNETES scope is accepted. If False, accepts KUBERNETES_ADJACENT

        Returns:
            True if query is in scope
        """
        scope, confidence = self.classify_query(query)

        if strict:
            return scope == QueryScope.KUBERNETES and confidence >= 0.3
        else:
            return scope in [QueryScope.KUBERNETES, QueryScope.KUBERNETES_ADJACENT]

    def validate_query(self, query: str) -> Tuple[bool, str, QueryScope, float]:
        """Comprehensive query validation.

        Args:
            query: Query to validate

        Returns:
            Tuple of (is_valid, reason, scope, confidence)
        """
        if not query or len(query.strip()) < 3:
            return False, "Query is too short", QueryScope.AMBIGUOUS, 0.0

        scope, confidence = self.classify_query(query)

        if scope == QueryScope.OUT_OF_SCOPE:
            return False, f"Query appears to be out of scope (confidence: {confidence:.1%})", scope, confidence

        if scope == QueryScope.AMBIGUOUS and confidence < 0.2:
            return False, "Query scope is ambiguous and confidence is too low", scope, confidence

        return True, "Query accepted", scope, confidence
