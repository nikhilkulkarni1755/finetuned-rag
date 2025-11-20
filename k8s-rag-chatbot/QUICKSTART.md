# Quick Start Guide

## 60-Second Setup

### 1. Install & Configure (30 seconds)

```bash
cd k8s-rag-chatbot
pip install -r requirements.txt
```

### 2. Start Qdrant (10 seconds)

```bash
docker run -p 6333:6333 qdrant/qdrant:latest &
```

### 3. Ingest Data (15 seconds)

```bash
python scripts/ingest_data.py
```

### 4. Run Chatbot

```bash
python scripts/main.py
```

## Example Usage

### Interactive Mode

```
$ python scripts/main.py

Kubernetes Documentation RAG Chatbot
====================================

Initializing K8s RAG Agent...
✓ Agent initialized successfully

System Statistics:
  Vectors indexed: 500
  Vector dimension: 384
  Distance metric: cosine

You: What is a Kubernetes Pod?

📚 Based on Kubernetes documentation:

[1] Pod Overview
A Pod is the smallest deployable unit of computing that you can create and manage in Kubernetes...

[2] Pod Lifecycle
Pods have a well-defined lifecycle...

📚 Confidence: 92%
Retrieval Strategy: hybrid

Sources:
- https://kubernetes.io/docs/concepts/workloads/pods/
- https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/

You: quit
Goodbye! 👋
```

### Batch Mode

```bash
python scripts/main.py "What is a Pod?" "How do I create a deployment?"
```

## Common Commands

### Data Management

```bash
# Full data ingestion
python scripts/ingest_data.py

# Test with sample data
python scripts/test_system.py

# Clear cache
python -c "from data_ingestion.extractors import URLExtractor; URLExtractor().clear_cache()"
```

### Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test
pytest tests/test_kubernetes_validator.py::TestKubernetesValidator::test_kubernetes_queries -v

# Run with coverage
pytest tests/ --cov=.

# Run system test
python scripts/test_system.py

# Run performance benchmark
python -c "from testing.benchmarks import PerformanceBenchmark; ..."
```

### Development

```bash
# View logs
tail -f logs/chatbot.log

# Check component status
python -c "from rag_system.vector_store import QdrantVectorStore; print(QdrantVectorStore().get_collection_stats())"

# Test single query
python -c "
from agent_framework.workflows import K8sRAGAgent
agent = K8sRAGAgent()
state = agent.process_query('What is a Pod?')
print(agent.format_response(state))
"
```

## Docker Deployment

```bash
# Build image
docker build -t k8s-rag-chatbot .

# Run container
docker run -p 6333:6333 \
  -e QDRANT_HOST=localhost \
  k8s-rag-chatbot

# Docker Compose
docker-compose up -d
```

## Configuration

Edit `config/settings.py`:

```python
# Retrieval settings
settings.retrieval.top_k = 5  # Number of results
settings.retrieval.similarity_threshold = 0.5  # Min score

# Confidence thresholds
settings.confidence.relevance_threshold = 0.6
settings.confidence.citation_confidence_threshold = 0.7

# Chunking
settings.chunking.chunk_size = 512
settings.chunking.chunk_overlap = 64

# Embeddings
settings.embedding.device = "cpu"  # or "cuda"
```

## Troubleshooting

### Qdrant Not Connecting

```bash
# Check if Qdrant is running
curl http://localhost:6333/health

# Restart Qdrant
docker stop <container_id>
docker run -p 6333:6333 qdrant/qdrant:latest
```

### No Retrieval Results

```bash
# Check if data was ingested
python -c "
from data_ingestion.storage import ChunkStorage
storage = ChunkStorage()
stats = storage.get_statistics()
print(f'Total chunks: {stats[\"total_chunks\"]}')
"

# Re-ingest if needed
python scripts/ingest_data.py
```

### High Latency

1. Check Qdrant response time:
   ```bash
   curl -w "@curl-format.txt" http://localhost:6333/health
   ```

2. Reduce top_k in settings:
   ```python
   settings.retrieval.top_k = 3
   ```

3. Check system resources:
   ```bash
   free -h
   top -p <pid>
   ```

## Key Components

### URLExtractor
```python
from data_ingestion.extractors import URLExtractor
extractor = URLExtractor()
content = extractor.extract("https://...")
```

### ContentProcessor
```python
from data_ingestion.processors import ContentProcessor
processor = ContentProcessor()
chunks = processor.process_extracted_content(content)
```

### K8sRAGAgent
```python
from agent_framework.workflows import K8sRAGAgent
agent = K8sRAGAgent()
state = agent.process_query("Your query")
response = agent.format_response(state)
```

### Retriever
```python
from rag_system.retrieval import Retriever
retriever = Retriever()
result = retriever.retrieve("Your query", top_k=5)
```

### HallucinationDetector
```python
from inference_engine.guardrails import HallucinationDetector
detector = HallucinationDetector()
risk = detector.detect_hallucination(response, sources, citations)
```

## Performance Targets

| Operation | Target | Notes |
|-----------|--------|-------|
| Query embedding | <100ms | Single text |
| Vector search | <200ms | 5 results |
| Full pipeline | <500ms | Query to response |
| Ingestion | ~100 URLs | ~5-10 minutes |

## What's Included

- ✅ Complete data ingestion pipeline
- ✅ Vector database (Qdrant)
- ✅ Semantic retrieval
- ✅ Query validation
- ✅ Hallucination detection
- ✅ Citation management
- ✅ Adversarial testing
- ✅ Performance benchmarking
- ✅ Interactive CLI
- ✅ Comprehensive documentation

## Next Steps

1. **Run the chatbot**: `python scripts/main.py`
2. **Test functionality**: `pytest tests/ -v`
3. **Read documentation**: See `README.md` for full details
4. **Review architecture**: See `IMPLEMENTATION.md`
5. **Deploy**: See `DEPLOYMENT.md` for production setup

## Support

- **Questions**: Check `README.md` FAQ section
- **Issues**: Review `IMPLEMENTATION.md` troubleshooting
- **Architecture**: See `IMPLEMENTATION.md` for details
- **Deployment**: See `DEPLOYMENT.md` for operations
- **Code**: Well-commented source files with docstrings

## Example Queries to Try

```
"What is a Kubernetes Pod?"
"How do I create a Deployment?"
"How do I configure Network Policies?"
"What are Kubernetes Services?"
"How do I use resource limits?"
"What is a StatefulSet?"
"How do I configure RBAC?"
"What are Kubernetes Operators?"
"How do I set up persistent storage?"
"What is a CRD (Custom Resource Definition)?"
```

## Project Structure at a Glance

```
k8s-rag-chatbot/
├── data_ingestion/      # Download & process documentation
├── rag_system/          # Vector DB & retrieval
├── agent_framework/     # Query handling workflow
├── inference_engine/    # Safety & citations
├── testing/             # Tests & benchmarks
├── scripts/             # CLI & utilities
├── config/              # Settings
└── logs/                # Application logs
```

Enjoy using the Kubernetes RAG Chatbot! 🚀
