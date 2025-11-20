# Kubernetes Documentation RAG Chatbot

A production-ready RAG (Retrieval-Augmented Generation) system for answering Kubernetes questions using official documentation. Built with a focus on accuracy, preventing hallucinations, and explicit uncertainty handling.

## Features

- **Intelligent URL Content Extraction**: Downloads and processes K8s documentation while preserving structure and context
- **Semantic Document Chunking**: Respects section boundaries and code blocks for better context
- **Local Vector Database**: Qdrant-based retrieval without external API calls
- **Kubernetes Scope Validation**: Explicitly rejects out-of-scope queries
- **Hallucination Prevention**: Multiple guardrails to detect and prevent false information
- **Citation Verification**: Mandatory source attribution for all claims
- **Confidence Scoring**: Transparent confidence metrics for all responses
- **Comprehensive Testing**: Adversarial testing, performance benchmarking, and evaluation metrics

## Project Structure

```
k8s-rag-chatbot/
├── data_ingestion/          # Content extraction and processing
│   ├── extractors/          # URL content extraction
│   ├── processors/          # Document chunking and processing
│   └── storage/             # Chunk storage layer
├── rag_system/              # Retrieval-Augmented Generation
│   ├── embeddings/          # Embedding model integration
│   ├── vector_store/        # Qdrant vector database
│   └── retrieval/           # Retrieval orchestration
├── agent_framework/         # Agent workflow orchestration
│   ├── validators/          # Query validation and scope checking
│   ├── workflows/           # Agent state machine and processing
│   └── synthesis/           # Response synthesis (expandable)
├── inference_engine/        # Response generation and safety
│   ├── guardrails/          # Hallucination detection
│   ├── citations/           # Citation management
│   └── models/              # LLM interfaces
├── testing/                 # Testing and evaluation
│   ├── adversarial/         # Adversarial test suite
│   ├── benchmarks/          # Performance benchmarking
│   └── evaluation/          # Metrics and evaluation
├── config/                  # Configuration management
├── scripts/                 # Utility scripts
├── logs/                    # Application logs
└── data/                    # Data storage (chunks, embeddings)
```

## Installation

### Prerequisites

- Python 3.9+
- Qdrant (local or Docker)
- 4GB+ RAM recommended

### Setup

1. **Clone and navigate to project**:
   ```bash
   cd k8s-rag-chatbot
   ```

2. **Create virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Start Qdrant** (using Docker):
   ```bash
   docker run -p 6333:6333 qdrant/qdrant:latest
   ```

## Quick Start

### 1. Ingest Kubernetes Documentation

```bash
python scripts/ingest_data.py
```

This will:
- Download K8s documentation from curated URLs
- Extract and chunk content using semantic boundaries
- Generate embeddings for all chunks
- Index everything in Qdrant

### 2. Query the System

```python
from agent_framework.workflows import K8sRAGAgent
from rag_system.retrieval import Retriever

# Initialize agent
agent = K8sRAGAgent()

# Process query
query = "How do I create a Kubernetes Pod?"
state = agent.process_query(query)

# Get formatted response
response = agent.format_response(state)
print(response)
```

### 3. Run Tests

```bash
# Unit tests
pytest tests/

# Adversarial testing
python -m testing.adversarial.adversarial_tests

# Performance benchmarking
python -m testing.benchmarks.performance_benchmark
```

## Architecture

### Data Ingestion Pipeline

1. **URL Extraction** (`URLExtractor`)
   - Fetches HTML from documentation URLs
   - Extracts text, code blocks, tables with metadata
   - Caches content to avoid re-downloading

2. **Content Processing** (`ContentProcessor`)
   - Chunks content using semantic boundaries (sections)
   - Falls back to size-based chunking if no clear structure
   - Preserves code blocks and hierarchical information

3. **Storage** (`ChunkStorage`)
   - SQLite-based persistent storage
   - Metadata indexing for efficient retrieval
   - Export capabilities for analysis

### Retrieval System

1. **Embeddings** (`EmbeddingModel`)
   - Uses `sentence-transformers/all-MiniLM-L6-v2` by default
   - Local inference, no API calls
   - Batch processing for efficiency

2. **Vector Store** (`QdrantVectorStore`)
   - Semantic search using cosine similarity
   - Metadata filtering support
   - Hybrid search combining multiple strategies

3. **Retriever** (`Retriever`)
   - Semantic search
   - Hybrid search with content type weighting
   - Multi-query retrieval for complex questions

### Agent Framework

1. **Query Validation** (`KubernetesValidator`)
   - Scope classification (Kubernetes, Adjacent, Out-of-scope)
   - Confidence scoring
   - Keyword-based analysis

2. **Workflow** (`K8sRAGAgent`)
   - Multi-step processing pipeline
   - State machine for consistent execution
   - Error handling and graceful degradation

### Inference Engine

1. **Hallucination Detection** (`HallucinationDetector`)
   - Identifies unsupported claims
   - Detects speculation and overconfidence
   - Validates against known facts
   - Checks citation coverage

2. **Citation Management** (`CitationManager`)
   - Generates citations from sources
   - Verifies citation coverage
   - Validates citation quality

## Configuration

Edit `config/settings.py` to customize:

- **Qdrant**: Host, port, collection name
- **Embeddings**: Model name, device, batch size
- **Chunking**: Chunk size, overlap, minimum size
- **Retrieval**: Top-k results, similarity threshold
- **Confidence**: Thresholds for different operations

### Environment Variables

Create `.env` file:
```
QDRANT_HOST=localhost
QDRANT_PORT=6333
EMBEDDING_DEVICE=cpu
```

## Usage Examples

### Basic Query

```python
from agent_framework.workflows import K8sRAGAgent

agent = K8sRAGAgent()
state = agent.process_query("What is a Kubernetes Service?")

if state.step.value == "completed":
    print(f"Answer: {state.generated_response}")
    print(f"Confidence: {state.confidence_score:.0%}")
    print(f"Sources: {state.response_citations}")
else:
    print(f"Could not answer: {state.validation_reason}")
```

### Advanced Query with Hybrid Retrieval

```python
from rag_system.retrieval import Retriever

retriever = Retriever()

# Use hybrid search with content type weighting
result = retriever.retrieve_hybrid(
    query="How do I configure pod resource limits?",
    top_k=5,
    content_type_weights={
        'code_block': 1.5,
        'section': 1.2,
        'example': 1.3,
        'paragraph': 1.0
    }
)

for chunk in result.results:
    print(f"Source: {chunk['source_url']}")
    print(f"Type: {chunk['content_type']}")
    print(f"Score: {chunk['similarity_score']:.3f}")
    print(f"Content: {chunk['content'][:200]}...\n")
```

### Adversarial Testing

```python
from testing.adversarial import AdversarialTestSuite
from agent_framework.workflows import K8sRAGAgent

suite = AdversarialTestSuite()
agent = K8sRAGAgent()

# Run all adversarial tests
results = suite.run_tests(lambda q: agent.process_query(q))

# Print report
AdversarialTestSuite.print_test_report(results)
```

### Performance Benchmarking

```python
from testing.benchmarks import PerformanceBenchmark
from agent_framework.workflows import K8sRAGAgent

benchmark = PerformanceBenchmark()
agent = K8sRAGAgent()

queries = [
    "How do I create a deployment?",
    "What is a pod?",
    "How do I use kubectl?",
] * 10

# Run benchmarks
benchmark.benchmark_agent(agent, queries)

# Check thresholds and print report
benchmark.check_performance_thresholds()
benchmark.print_benchmark_report()
```

## API Reference

### URLExtractor

```python
from data_ingestion.extractors import URLExtractor

extractor = URLExtractor()

# Extract single URL
content = extractor.extract("https://kubernetes.io/docs/concepts/workloads/pods/")

# Extract multiple URLs
contents = extractor.extract_batch(urls_list)
```

### ContentProcessor

```python
from data_ingestion.processors import ContentProcessor

processor = ContentProcessor()

# Process extracted content
chunks = processor.process_extracted_content(
    extracted_content,
    strategy='semantic'  # or 'size_based', 'hybrid'
)

# Validate chunks
stats = processor.validate_chunks(chunks)
```

### K8sRAGAgent

```python
from agent_framework.workflows import K8sRAGAgent

agent = K8sRAGAgent()

# Process query
state = agent.process_query("Your query here")

# Get summary
summary = agent.get_state_summary(state)

# Format response
response = agent.format_response(state)
```

## Hallucination Prevention

The system implements multiple layers of hallucination prevention:

1. **Scope Validation**: Only answers Kubernetes-related questions
2. **Citation Requirements**: Every response must have sources
3. **Confidence Thresholding**: Low-confidence responses are flagged
4. **Speculation Detection**: Identifies uncertain language and warns users
5. **Fact Checking**: Validates claims against known K8s facts
6. **Coverage Verification**: Ensures claims are supported by retrieved documents

## Performance Targets

- **Retrieval Latency**: < 2 seconds for typical queries
- **Embedding Generation**: < 500ms per text
- **Agent Processing**: < 3 seconds end-to-end
- **Hallucination Rate**: 0% in stress testing
- **Out-of-Scope Rejection**: 95%+ accuracy

## Testing

### Unit Tests

```bash
pytest tests/ -v
```

### Adversarial Tests

Tests the system against:
- Out-of-scope queries
- Ambiguous requests
- Non-existent information
- Speculation attempts
- Boundary conditions

### Benchmarks

Measures:
- Retrieval speed
- Embedding latency
- End-to-end response time
- Memory usage

## Logging

Logs are stored in `logs/` directory with rotation:
- `url_extraction.log`: Extraction operations
- `content_processing.log`: Chunking and processing
- `ingest_data.log`: Ingestion pipeline
- `chunk_storage.log`: Storage operations

## Troubleshooting

### Qdrant Connection Issues

```bash
# Check if Qdrant is running
curl http://localhost:6333/health

# Restart Qdrant
docker stop <container_id>
docker run -p 6333:6333 qdrant/qdrant:latest
```

### Low Retrieval Quality

1. Check chunk quality: `chunk_storage.get_statistics()`
2. Verify embeddings: `embedding_model.embed("test")`
3. Review retrieval results with lower threshold
4. Adjust chunking strategy

### Memory Issues

- Reduce batch size in settings
- Process URLs in smaller batches
- Clear cache: `extractor.clear_cache()`

## Contributing

To extend the system:

1. **Add custom validators**: Extend `KubernetesValidator`
2. **Implement LLM synthesis**: Create custom synthesis module
3. **Add guardrails**: Extend `HallucinationDetector`
4. **Custom embeddings**: Replace with different models in `EmbeddingModel`

## Future Enhancements

- [ ] Integration with actual LLM for response synthesis
- [ ] Multi-language support
- [ ] Fine-tuned embeddings for K8s documentation
- [ ] Caching layer for frequently asked questions
- [ ] User feedback loop for continuous improvement
- [ ] Support for custom documentation sources
- [ ] Real-time documentation updates

## License

MIT License - See LICENSE file for details

## References

- [Kubernetes Official Documentation](https://kubernetes.io/docs/)
- [Qdrant Vector Database](https://qdrant.tech/)
- [Sentence Transformers](https://www.sbert.net/)
- [RAG Best Practices](https://example.com/rag-best-practices)
