"""Main interactive CLI for K8s RAG chatbot."""
import sys
from pathlib import Path
import json

sys.path.insert(0, str(Path(__file__).parent.parent))

from loguru import logger
from agent_framework.workflows import K8sRAGAgent
from config.settings import settings


def setup_logging():
    """Setup logging."""
    logger.add(
        settings.logs_dir / "chatbot.log",
        rotation="500 MB",
        level=settings.log_level
    )


def print_header():
    """Print application header."""
    print("\n" + "=" * 70)
    print("Kubernetes Documentation RAG Chatbot")
    print("=" * 70)
    print("Ask questions about Kubernetes and get answers from official docs.")
    print("Type 'quit' to exit, 'help' for commands.\n")


def print_help():
    """Print help information."""
    print("""
Available commands:
  help          - Show this help message
  stats         - Show system statistics
  debug         - Show detailed response info
  clear         - Clear screen
  quit/exit     - Exit the application

Examples:
  > What is a Kubernetes Pod?
  > How do I create a deployment?
  > Tell me about network policies
  > How do I use kubectl?
""")


def print_response(state: 'AgentState', agent: K8sRAGAgent, verbose: bool = False):
    """Print formatted response."""
    if state.step.value == "rejected":
        print(f"\n❌ {state.validation_reason or state.error_message}\n")
        return

    response = agent.format_response(state)
    print(f"\n{response}\n")

    if verbose:
        print("\n" + "-" * 70)
        print("DEBUG INFORMATION")
        print("-" * 70)
        summary = agent.get_state_summary(state)
        print(json.dumps(summary, indent=2))
        print("-" * 70 + "\n")


def get_stats(agent: K8sRAGAgent) -> None:
    """Print system statistics."""
    stats = agent.retriever.get_collection_stats()
    print("\nSystem Statistics:")
    print(f"  Vectors indexed: {stats.get('vector_count', 'N/A')}")
    print(f"  Vector dimension: {stats.get('vector_size', 'N/A')}")
    print(f"  Distance metric: {stats.get('distance_metric', 'N/A')}")
    print()


def interactive_mode(agent: K8sRAGAgent, debug: bool = False):
    """Run interactive chatbot mode."""
    while True:
        try:
            # Get user input
            user_input = input("You: ").strip()

            if not user_input:
                continue

            # Handle special commands
            if user_input.lower() in ['quit', 'exit']:
                print("\nGoodbye! 👋\n")
                break
            elif user_input.lower() == 'help':
                print_help()
                continue
            elif user_input.lower() == 'stats':
                get_stats(agent)
                continue
            elif user_input.lower() == 'debug':
                debug = not debug
                print(f"Debug mode: {'ON' if debug else 'OFF'}\n")
                continue
            elif user_input.lower() == 'clear':
                print("\n" * 100)
                continue

            # Process query
            logger.info(f"User query: {user_input}")
            state = agent.process_query(user_input)

            # Print response
            print_response(state, agent, verbose=debug)

        except KeyboardInterrupt:
            print("\n\nGoodbye! 👋\n")
            break
        except Exception as e:
            logger.error(f"Error processing query: {e}", exc_info=True)
            print(f"\n❌ Error: {e}\n")


def batch_mode(agent: K8sRAGAgent, queries: list):
    """Run in batch mode with predefined queries."""
    print("\nRunning in batch mode with predefined queries...\n")

    for i, query in enumerate(queries, 1):
        print(f"\n[{i}/{len(queries)}] Query: {query}")
        print("-" * 70)

        try:
            state = agent.process_query(query)
            print_response(state, agent, verbose=False)
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            print(f"❌ Error: {e}\n")


def main():
    """Main entry point."""
    setup_logging()
    logger.info("K8s RAG Chatbot started")

    print_header()

    try:
        # Initialize agent
        print("Initializing K8s RAG Agent...")
        agent = K8sRAGAgent()
        print("✓ Agent initialized successfully\n")

        # Get system stats
        get_stats(agent)

        # Check if running in batch mode (from command line args)
        if len(sys.argv) > 1:
            # Batch mode
            queries = sys.argv[1:]
            batch_mode(agent, queries)
        else:
            # Interactive mode
            interactive_mode(agent)

        logger.info("K8s RAG Chatbot ended normally")
        return 0

    except Exception as e:
        error_msg = str(e).replace("{", "{{").replace("}", "}}")
        logger.error(f"Application error: {error_msg}", exc_info=True)
        print(f"\n❌ Application error: {error_msg}\n")
        print("\n⚠️ Make sure Qdrant is running:")
        print("   docker run -p 6333:6333 qdrant/qdrant:latest\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
