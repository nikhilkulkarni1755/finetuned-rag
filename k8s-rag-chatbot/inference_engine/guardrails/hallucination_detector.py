"""Detect and prevent hallucinations in responses."""
from typing import List, Dict, Any, Tuple, Optional
import re
from dataclasses import dataclass

from loguru import logger


@dataclass
class HallucinationRisk:
    """Risk assessment for hallucination."""
    risk_level: str  # low, medium, high
    risk_score: float  # 0.0-1.0
    detected_issues: List[str]
    citations_needed: List[str]
    confidence_penalty: float


class HallucinationDetector:
    """Detect potential hallucinations in responses."""

    # Hallucination indicators
    SPECULATION_PHRASES = {
        'might', 'could', 'possibly', 'probably', 'likely', 'may',
        'it is believed', 'it is thought', 'some say', 'allegedly',
        'supposedly', 'rumor has it', 'apparently', 'seem to',
        'appears to', 'in theory', 'theoretically'
    }

    # Overly definitive phrases that indicate hallucination without evidence
    OVERCONFIDENT_PHRASES = {
        'definitely', 'certainly', 'obviously', 'clearly', 'no doubt',
        'without question', 'absolute', 'always', 'never', 'impossible',
        'everyone knows', 'as everyone knows'
    }

    # Technical claims that need verification
    TECHNICAL_CLAIM_PATTERNS = {
        r'(supports?|uses?|requires?|supports?)\s+(protocol|api|format)',
        r'(default|must|should|will)\s+(be|is)',
        r'(version|release|api\s+version)\s+\d+',
        r'(field|parameter|option|flag).*(?:required|optional)',
    }

    # Known K8s facts to verify against
    K8S_KNOWN_FACTS = {
        'pod': 'smallest deployable unit in Kubernetes',
        'service': 'abstract way to expose applications running on pods',
        'deployment': 'declarative update for pods and replica sets',
        'namespace': 'virtual cluster subdivision',
        'node': 'physical or virtual machine in a cluster',
    }

    def detect_hallucination(
        self,
        response: str,
        source_content: str,
        citations: List[str]
    ) -> HallucinationRisk:
        """Detect hallucination risks in response.

        Args:
            response: Generated response text
            source_content: Content from retrieved sources combined
            citations: List of cited sources

        Returns:
            HallucinationRisk assessment
        """
        issues = []
        penalties = 0.0

        # Check for specification without support
        spec_issues = self._check_unsupported_specificity(response, source_content)
        issues.extend(spec_issues)
        penalties += len(spec_issues) * 0.1

        # Check for speculation
        spec_phrases = self._find_speculation_phrases(response)
        if spec_phrases:
            issues.append(f"Contains speculation phrases: {', '.join(spec_phrases[:3])}")
            penalties += 0.05

        # Check for overconfidence
        overconf = self._find_overconfident_claims(response)
        if overconf:
            issues.append(f"Overconfident claims without nuance: {', '.join(overconf[:2])}")
            penalties += 0.1

        # Check for missing citations
        citation_issues = self._check_citation_coverage(response, citations)
        issues.extend(citation_issues['issues'])
        penalties += citation_issues['penalty']

        # Check for contradictions with known facts
        contradictions = self._check_contradictions(response)
        if contradictions:
            issues.append(f"Potential contradictions with known facts: {contradictions[0]}")
            penalties += 0.15

        # Determine risk level
        risk_score = min(penalties, 1.0)
        if risk_score >= 0.5:
            risk_level = "high"
        elif risk_score >= 0.25:
            risk_level = "medium"
        else:
            risk_level = "low"

        return HallucinationRisk(
            risk_level=risk_level,
            risk_score=risk_score,
            detected_issues=issues,
            citations_needed=self._extract_technical_claims(response),
            confidence_penalty=penalties
        )

    def _check_unsupported_specificity(self, response: str, sources: str) -> List[str]:
        """Check for specific claims not supported by sources.

        Args:
            response: Generated response
            sources: Source content

        Returns:
            List of issues found
        """
        issues = []

        # Extract specific version numbers, exact values, etc.
        version_pattern = r'version\s+(\d+\.\d+(?:\.\d+)?)'
        response_versions = re.findall(version_pattern, response, re.IGNORECASE)

        for version in response_versions:
            if version not in sources:
                issues.append(f"Version {version} mentioned but not in sources")

        # Check for specific URLs/endpoints mentioned
        url_pattern = r'https?://[^\s]+'
        response_urls = re.findall(url_pattern, response)

        for url in response_urls:
            if url not in sources:
                issues.append(f"URL {url} not verified in sources")

        return issues

    def _find_speculation_phrases(self, response: str) -> List[str]:
        """Find speculation phrases in response."""
        found = []
        response_lower = response.lower()

        for phrase in self.SPECULATION_PHRASES:
            pattern = r'\b' + re.escape(phrase) + r'\b'
            if re.search(pattern, response_lower):
                found.append(phrase)

        return found

    def _find_overconfident_claims(self, response: str) -> List[str]:
        """Find overconfident claims without nuance."""
        found = []
        response_lower = response.lower()

        for phrase in self.OVERCONFIDENT_PHRASES:
            pattern = r'\b' + re.escape(phrase) + r'\b'
            if re.search(pattern, response_lower):
                found.append(phrase)

        return found

    def _check_citation_coverage(self, response: str, citations: List[str]) -> Dict[str, Any]:
        """Check if technical claims have citations.

        Args:
            response: Response text
            citations: List of citation URLs

        Returns:
            Dictionary with issues and penalty
        """
        issues = []
        penalty = 0.0

        if not citations:
            issues.append("No citations provided")
            penalty = 0.2
        else:
            # Check if major claims are followed by citations
            sentences = re.split(r'[.!?]', response)

            technical_sentences = [
                s for s in sentences
                if any(keyword in s.lower() for keyword in ['kubernetes', 'pod', 'service', 'api'])
            ]

            if technical_sentences and len(citations) < len(technical_sentences) / 2:
                issues.append("Technical claims lack proper citations")
                penalty = 0.1

        return {'issues': issues, 'penalty': penalty}

    def _check_contradictions(self, response: str) -> List[str]:
        """Check for contradictions with known K8s facts."""
        contradictions = []
        response_lower = response.lower()

        for term, known_fact in self.K8S_KNOWN_FACTS.items():
            if term in response_lower:
                # Check if definition contradicts known fact
                term_mentions = re.finditer(
                    r'(?:^|[\s.!?])' + re.escape(term) + r'(?:[\s,.]|$)',
                    response_lower
                )

                for match in term_mentions:
                    context_start = max(0, match.start() - 100)
                    context_end = min(len(response), match.end() + 100)
                    context = response[context_start:context_end]

                    # Simple check: if definition is very different from known fact
                    if not any(word in context.lower() for word in known_fact.split()[:2]):
                        contradictions.append(
                            f"Definition of '{term}' seems incomplete or contradictory"
                        )

        return contradictions

    def _extract_technical_claims(self, response: str) -> List[str]:
        """Extract technical claims that need citation.

        Args:
            response: Response text

        Returns:
            List of claims
        """
        claims = []

        for pattern in self.TECHNICAL_CLAIM_PATTERNS:
            matches = re.finditer(pattern, response, re.IGNORECASE)
            for match in matches:
                claims.append(match.group())

        return claims[:5]  # Return up to 5 claims

    def assess_confidence(
        self,
        base_confidence: float,
        hallucination_risk: HallucinationRisk
    ) -> float:
        """Adjust confidence score based on hallucination risk.

        Args:
            base_confidence: Original confidence score (0.0-1.0)
            hallucination_risk: Hallucination risk assessment

        Returns:
            Adjusted confidence score
        """
        adjusted = base_confidence * (1.0 - hallucination_risk.confidence_penalty)
        return max(0.0, min(1.0, adjusted))  # Clamp between 0 and 1

    def should_reject_response(self, hallucination_risk: HallucinationRisk) -> bool:
        """Determine if response should be rejected.

        Args:
            hallucination_risk: Hallucination risk assessment

        Returns:
            True if response should be rejected
        """
        # Reject if high risk and multiple issues
        if hallucination_risk.risk_level == "high" and len(hallucination_risk.detected_issues) >= 2:
            return True

        # Reject if no citations and contains technical claims
        if (not any("citation" not in issue.lower() for issue in hallucination_risk.detected_issues)
            and len(hallucination_risk.citations_needed) > 0):
            return True

        return False

    def get_confidence_guidance(self, hallucination_risk: HallucinationRisk) -> str:
        """Get user-facing guidance based on risk assessment.

        Args:
            hallucination_risk: Hallucination risk assessment

        Returns:
            Guidance string
        """
        if hallucination_risk.risk_level == "high":
            return (
                "⚠️ This response has significant uncertainties. "
                "Please verify with official Kubernetes documentation."
            )
        elif hallucination_risk.risk_level == "medium":
            return (
                "⚠️ This response may contain unverified claims. "
                "Check official documentation for critical decisions."
            )
        else:
            return "✓ This response is based on retrieved documentation."
