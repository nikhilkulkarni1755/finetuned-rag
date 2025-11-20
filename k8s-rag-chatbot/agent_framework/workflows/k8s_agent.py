"""K8s RAG Agent workflow using LangGraph."""
from typing import Dict, Any, List, Optional, Annotated
from dataclasses import dataclass, field
from enum import Enum

from loguru import logger

from agent_framework.validators import KubernetesValidator
from rag_system.retrieval import Retriever
from config.settings import settings


class AgentStep(str, Enum):
    """Agent workflow steps."""
    VALIDATE_QUERY = "validate_query"
    RETRIEVE_CONTEXT = "retrieve_context"
    GENERATE_RESPONSE = "generate_response"
    VALIDATE_RESPONSE = "validate_response"
    COMPLETED = "completed"
    REJECTED = "rejected"


@dataclass
class AgentState:
    """State maintained during agent execution."""
    query: str
    step: AgentStep = AgentStep.VALIDATE_QUERY
    is_valid_query: bool = False
    validation_reason: str = ""
    query_scope: str = ""
    scope_confidence: float = 0.0

    retrieval_results: List[Dict[str, Any]] = field(default_factory=list)
    retrieval_strategy: str = ""
    retrieval_confidence: float = 0.0

    generated_response: str = ""
    response_citations: List[str] = field(default_factory=list)
    confidence_score: float = 0.0

    error_message: str = ""
    messages: List[Dict[str, str]] = field(default_factory=list)


class K8sRAGAgent:
    """K8s RAG Agent orchestrating the workflow."""

    def __init__(self, retriever: Optional[Retriever] = None):
        """Initialize the agent.

        Args:
            retriever: Retriever instance. Creates new if None
        """
        self.validator = KubernetesValidator()
        self.retriever = retriever or Retriever()
        logger.info("K8s RAG Agent initialized")

    def process_query(self, query: str) -> AgentState:
        """Process a user query through the agent workflow.

        Args:
            query: User query

        Returns:
            AgentState with processing results
        """
        logger.info(f"Processing query: {query[:100]}")

        state = AgentState(query=query)

        # Step 1: Validate Query
        state = self._validate_query(state)
        if state.step == AgentStep.REJECTED:
            logger.warning(f"Query rejected: {state.validation_reason}")
            return state

        # Step 2: Retrieve Context
        state = self._retrieve_context(state)
        if not state.retrieval_results:
            logger.warning("No relevant documents found")
            state.step = AgentStep.REJECTED
            if state.error_message:
                pass  # Use existing error message
            else:
                state.error_message = "No K8s documentation indexed yet. Please run: python scripts/ingest_data.py"
            return state

        # Step 3: Generate Response (placeholder - would use LLM)
        state = self._generate_response(state)

        # Step 4: Validate Response
        state = self._validate_response(state)

        state.step = AgentStep.COMPLETED
        logger.info(f"Query processing completed with confidence: {state.confidence_score:.1%}")

        return state

    def _validate_query(self, state: AgentState) -> AgentState:
        """Validate if query is about Kubernetes.

        Args:
            state: Current agent state

        Returns:
            Updated agent state
        """
        logger.debug("Validating query scope...")

        is_valid, reason, scope, confidence = self.validator.validate_query(state.query)

        state.is_valid_query = is_valid
        state.validation_reason = reason
        state.query_scope = scope.value
        state.scope_confidence = confidence

        if not is_valid:
            state.step = AgentStep.REJECTED
            state.messages.append({
                "role": "system",
                "content": f"Query rejected: {reason}"
            })
        else:
            state.step = AgentStep.RETRIEVE_CONTEXT
            state.messages.append({
                "role": "system",
                "content": f"Query validated as {scope.value} (confidence: {confidence:.1%})"
            })

        return state

    def _retrieve_context(self, state: AgentState) -> AgentState:
        """Retrieve relevant documentation.

        Args:
            state: Current agent state

        Returns:
            Updated agent state
        """
        logger.debug("Retrieving relevant documents...")

        try:
            # Use hybrid retrieval for better results
            retrieval_result = self.retriever.retrieve_hybrid(
                query=state.query,
                top_k=settings.retrieval.top_k
            )

            state.retrieval_results = retrieval_result.results
            state.retrieval_strategy = retrieval_result.retrieval_strategy
            state.retrieval_confidence = retrieval_result.average_similarity

            logger.info(f"Retrieved {retrieval_result.total_results} documents "
                       f"with avg similarity {retrieval_result.average_similarity:.3f}")

            state.step = AgentStep.GENERATE_RESPONSE
            state.messages.append({
                "role": "system",
                "content": f"Retrieved {retrieval_result.total_results} relevant documents"
            })

        except Exception as e:
            logger.error(f"Retrieval failed: {e}")
            state.step = AgentStep.REJECTED
            state.error_message = f"Failed to retrieve documents: {str(e)}"

        return state

    def _generate_response(self, state: AgentState) -> AgentState:
        """Generate response based on retrieved context.

        Args:
            state: Current agent state

        Returns:
            Updated agent state
        """
        logger.debug("Generating response...")

        # This is a placeholder - in full implementation, would use LLM
        # For now, compile context and prepare for synthesis
        if not state.retrieval_results:
            state.step = AgentStep.VALIDATE_RESPONSE
            state.generated_response = "No relevant documentation found."
            state.confidence_score = 0.0
            return state

        # Extract sources for citation
        sources = {}
        for result in state.retrieval_results:
            url = result['source_url']
            if url not in sources:
                sources[url] = result

        state.response_citations = list(sources.keys())

        # Build context from top results
        context_parts = []
        for i, result in enumerate(state.retrieval_results[:3], 1):
            content = result['content'][:500]  # Limit to 500 chars
            hierarchy = result.get('hierarchy', {})
            title = hierarchy.get('heading', 'Section')
            context_parts.append(f"[{i}] {title}\n{content}")

        state.generated_response = (
            f"Based on Kubernetes documentation:\n\n" +
            "\n\n".join(context_parts) +
            f"\n\nSources:\n" +
            "\n".join([f"- {url}" for url in state.response_citations])
        )

        # Set confidence based on retrieval
        state.confidence_score = state.retrieval_confidence

        state.step = AgentStep.VALIDATE_RESPONSE
        return state

    def _validate_response(self, state: AgentState) -> AgentStep:
        """Validate generated response quality.

        Args:
            state: Current agent state

        Returns:
            Updated agent state
        """
        logger.debug("Validating response...")

        # Check confidence thresholds
        if state.confidence_score < settings.confidence.relevance_threshold:
            state.error_message = (
                "Low confidence in retrieved documents. Answer may not be accurate. "
                "Please verify with official Kubernetes documentation."
            )
            logger.warning(f"Low confidence response: {state.confidence_score:.1%}")

        # Ensure citations are present
        if not state.response_citations:
            state.error_message = "No sources available for citation"
            logger.warning("Response lacks citations")

        state.step = AgentStep.COMPLETED
        return state

    def format_response(self, state: AgentState) -> str:
        """Format final response for user.

        Args:
            state: Completed agent state

        Returns:
            Formatted response string
        """
        if state.step == AgentStep.REJECTED:
            return f"Unable to answer: {state.validation_reason or state.error_message}"

        response = state.generated_response

        if state.error_message:
            response += f"\n\n⚠️ Note: {state.error_message}"

        # Add confidence indicator
        if state.confidence_score < settings.confidence.relevance_threshold:
            response += (
                f"\n\n⚠️ Low confidence ({state.confidence_score:.0%}). "
                "Please verify with official documentation."
            )

        response += f"\n\n📚 Confidence: {state.confidence_score:.0%}"
        response += f"\nRetrieval Strategy: {state.retrieval_strategy}"

        return response

    def get_state_summary(self, state: AgentState) -> Dict[str, Any]:
        """Get summary of agent state.

        Args:
            state: Agent state

        Returns:
            Dictionary with state summary
        """
        return {
            'query': state.query,
            'step': state.step.value,
            'is_valid_query': state.is_valid_query,
            'query_scope': state.query_scope,
            'scope_confidence': state.scope_confidence,
            'retrieval_count': len(state.retrieval_results),
            'retrieval_confidence': state.retrieval_confidence,
            'response_confidence': state.confidence_score,
            'citations_count': len(state.response_citations),
            'has_error': bool(state.error_message)
        }
