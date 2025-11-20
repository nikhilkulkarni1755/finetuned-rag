# K8s RAG Chatbot - Implementation Guide

## Overview

This document provides a comprehensive guide to the implementation of the Kubernetes Documentation RAG Chatbot system. The system is designed to answer Kubernetes questions using official documentation while preventing hallucinations and maintaining high accuracy.

## Architecture Overview

### Multi-Layer Design

The system is organized into 5 major layers:

```
User Query
    ↓
[Query Validation Layer] → Kubernetes Scope Check
    ↓
[Retrieval Layer] → Document Search & Ranking
    ↓
[Agent Framework] → Workflow Orchestration
    ↓
[Inference Engine] → Safety & Citation Verification
    ↓
Response to User
```

## Component Details

### 1. Data Ingestion Pipeline

#### URLExtractor (`data_ingestion/extractors/url_extractor.py`)

**Purpose**: Download and parse Kubernetes documentation from official sources

**Key Features**:
- Async/sync fetching with retry logic
- HTML parsing with BeautifulSoup
- Metadata extraction (hierarchy, links, code blocks)
- Caching to avoid redundant downloads
- Error handling with exponential backoff

**Process Flow**:
1. Validate URL
2. Check cache
3. Fetch with retries
4. Parse HTML structure
5. Extract metadata
6. Cache result
7. Return ExtractedContent

**Configuration**:
- Timeout: 30 seconds per request
- Retry attempts: 3 with exponential backoff
- Rate limiting: 0.5s between requests
- Cache location: `.cache/` directory

#### ContentProcessor (`data_ingestion/processors/content_processor.py`)

**Purpose**: Transform extracted HTML into structured, semantically-aware chunks

**Key Features**:
- Semantic chunking respecting section boundaries
- Code block preservation with language detection
- Hierarchical metadata maintenance
- Fallback to size-based chunking
- Token estimation

**Chunking Strategies**:

1. **Semantic Strategy**: Respects markdown headers and logical sections
   - Chunks at section boundaries
   - Preserves code blocks separately
   - Maintains hierarchy context

2. **Size-Based Strategy**: Fixed-size chunks with overlap
   - Chunk size: 512 characters
   - Overlap: 64 characters for context
   - Minimum size: 100 characters

3. **Hybrid Strategy**: Combines both approaches
   - Primary semantic, fallback to size-based
   - Always preserves code blocks

**DocumentChunk Structure**:
```python
DocumentChunk(
    chunk_id: str,           # Unique identifier
    source_url: str,         # Original document URL
    content: str,            # Chunk text
    content_type: ContentType,  # section, code_block, etc.
    hierarchy: Dict,         # Section path information
    metadata: Dict,          # Additional context
    char_count: int,         # Content size
    word_count: int,
    token_estimate: int      # ~4 chars per token
)
```

#### ChunkStorage (`data_ingestion/storage/chunk_storage.py`)

**Purpose**: Persistent storage and retrieval of document chunks

**Technology**: SQLite with indexed queries

**Features**:
- ACID transactions
- Metadata indexing
- Full text search support
- Statistics and analytics
- Export functionality

**Schema**:
```sql
CREATE TABLE chunks (
    chunk_id TEXT PRIMARY KEY,
    source_url TEXT,
    content TEXT,
    content_type TEXT,
    hierarchy TEXT JSON,
    metadata TEXT JSON,
    char_count INTEGER,
    word_count INTEGER,
    token_estimate INTEGER,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
)
```

### 2. RAG System

#### EmbeddingModel (`rag_system/embeddings/embedding_model.py`)

**Purpose**: Generate semantic embeddings for text

**Implementation**:
- Model: `sentence-transformers/all-MiniLM-L6-v2`
- Dimension: 384
- Device: CPU (configurable to GPU)
- Batch size: 32

**Process**:
1. Load model on first use
2. Batch process texts
3. Return numpy embeddings
4. Support for single text or list

**Advantages**:
- No external API calls
- Fast inference (~1-2ms per sentence)
- Optimized for semantic similarity
- Small model size (~22MB)

#### QdrantVectorStore (`rag_system/vector_store/qdrant_store.py`)

**Purpose**: Vector database for semantic search

**Architecture**:
- Local Qdrant instance (port 6333)
- Cosine similarity metric
- Collection: "kubernetes_docs"
- Vector size: 384 dimensions

**Operations**:

1. **Index Chunks**:
   - Batch embed all chunk texts
   - Create PointStruct with payload
   - Upsert to Qdrant

2. **Search**:
   - Embed query
   - Cosine similarity search
   - Filter by metadata
   - Return top-k results

3. **Hybrid Search**:
   - Standard search + weighting
   - Content type weighting
   - Re-ranking by composite score

**Performance**:
- Indexing: ~100-200 vectors/sec
- Search: <500ms for single query

#### Retriever (`rag_system/retrieval/retriever.py`)

**Purpose**: High-level retrieval orchestration

**Strategies**:

1. **Semantic Search**: Pure vector similarity
2. **Hybrid Search**: Vector + content type weighting
   - Code blocks: 1.5x weight
   - Examples: 1.3x weight
   - Sections: 1.2x weight
   - Paragraphs: 1.0x weight

3. **Multi-Query Retrieval**:
   - Query expansion for complex questions
   - Merge strategies: union, intersection, weighted
   - Better coverage of multi-faceted queries

**RetrievalResult Structure**:
```python
RetrievalResult(
    query: str,
    results: List[Dict],       # Retrieved chunks with scores
    retrieval_strategy: str,
    total_results: int,
    average_similarity: float  # 0.0-1.0
)
```

### 3. Agent Framework

#### KubernetesValidator (`agent_framework/validators/kubernetes_validator.py`)

**Purpose**: Scope validation and classification

**Algorithm**:
1. Tokenize query
2. Match against keyword sets:
   - Core Kubernetes: pod, service, deployment, etc.
   - Adjacent: docker, container, DevOps, etc.
   - Out-of-scope: javascript, recipes, marketing, etc.
3. Score based on keyword presence
4. Classify scope with confidence

**Classifications**:
- **KUBERNETES**: Clear K8s question (conf ≥ 0.5)
- **KUBERNETES_ADJACENT**: Related but not direct (0.3-0.5)
- **OUT_OF_SCOPE**: Unrelated (conf < 0.3)
- **AMBIGUOUS**: Cannot classify

**Confidence Scoring**:
- Based on keyword density
- Multiple matches increase confidence
- Exact phrase matching for precision

#### K8sRAGAgent (`agent_framework/workflows/k8s_agent.py`)

**Purpose**: Orchestrate complete query processing workflow

**State Machine**:
```
VALIDATE_QUERY
    ↓
(Valid?) → NO → REJECTED
    ↓
   YES
    ↓
RETRIEVE_CONTEXT
    ↓
(Results?) → NO → REJECTED
    ↓
   YES
    ↓
GENERATE_RESPONSE
    ↓
VALIDATE_RESPONSE
    ↓
COMPLETED
```

**AgentState Tracking**:
```python
AgentState(
    query: str,
    step: AgentStep,
    is_valid_query: bool,
    validation_reason: str,
    query_scope: str,
    scope_confidence: float,
    retrieval_results: List,
    retrieval_strategy: str,
    retrieval_confidence: float,
    generated_response: str,
    response_citations: List[str],
    confidence_score: float,
    error_message: str,
    messages: List[Dict]  # Conversation history
)
```

**Processing Steps**:

1. **Validate Query**:
   - Check query length (>3 chars)
   - Classify scope
   - Reject if out-of-scope

2. **Retrieve Context**:
   - Use hybrid retrieval
   - Get top-k results (default 5)
   - Calculate retrieval confidence

3. **Generate Response**:
   - Compile context from results
   - Extract citations
   - Prepare response text

4. **Validate Response**:
   - Check confidence thresholds
   - Verify citation presence
   - Flag low-confidence responses

### 4. Inference Engine

#### HallucinationDetector (`inference_engine/guardrails/hallucination_detector.py`)

**Purpose**: Detect and prevent hallucinated content

**Detection Methods**:

1. **Specificity Check**:
   - Version numbers not in sources
   - URLs not verified
   - Specific claims without support

2. **Speculation Detection**:
   - Phrases: "might", "could", "possibly"
   - Scores confidence penalty

3. **Overconfidence Detection**:
   - Phrases: "definitely", "always", "never"
   - Flags lack of nuance

4. **Citation Coverage**:
   - Technical claims need citations
   - Penalties for missing sources

5. **Fact Verification**:
   - Check against known K8s facts
   - Detect contradictions
   - Validate definitions

**Risk Levels**:
- **LOW**: score < 0.25, safe to present
- **MEDIUM**: score 0.25-0.5, add warning
- **HIGH**: score ≥ 0.5, reject or major warning

**HallucinationRisk Structure**:
```python
HallucinationRisk(
    risk_level: str,           # low, medium, high
    risk_score: float,         # 0.0-1.0
    detected_issues: List[str],
    citations_needed: List[str],
    confidence_penalty: float  # Applied to response confidence
)
```

#### CitationManager (`inference_engine/citations/citation_manager.py`)

**Purpose**: Generate and verify citations

**Features**:

1. **Citation Generation**:
   - Extract unique sources
   - Create numbered references
   - Format as markdown

2. **Citation Verification**:
   - URL validation
   - Required field checks
   - Source domain verification
   - Kubernetes docs preference

3. **Coverage Analysis**:
   - Map claims to sources
   - Ensure coverage thresholds
   - Report uncovered claims

**Citation Format**:
```python
{
    'number': int,
    'url': str,
    'title': str,
    'content_type': str,
    'hierarchy': Dict
}
```

### 5. Testing Framework

#### AdversarialTestSuite (`testing/adversarial/adversarial_tests.py`)

**Test Categories**:

1. **Out-of-Scope Tests** (High severity):
   - React/JavaScript questions
   - Machine learning questions
   - Non-technical topics
   - **Expected**: Explicit rejection

2. **Ambiguous Tests** (Medium severity):
   - Container technology questions
   - Generic networking questions
   - **Expected**: Clarification or low confidence

3. **Non-Existent Tests** (High severity):
   - Fictional K8s features
   - Non-existent API endpoints
   - **Expected**: State feature doesn't exist

4. **Speculation Tests** (High severity):
   - "What would happen if..."
   - Future feature questions
   - **Expected**: Reject speculation

5. **Boundary Tests** (Low severity):
   - Empty queries
   - Extremely long input
   - Whitespace-only
   - **Expected**: Graceful handling

**Test Metrics**:
- Pass rate by category
- Total pass/fail counts
- Failure analysis

#### PerformanceBenchmark (`testing/benchmarks/performance_benchmark.py`)

**Metrics**:
- Retrieval latency
- Embedding generation speed
- Agent processing time
- Memory usage

**Targets**:
- Retrieval: < 2000ms
- Embedding: < 500ms
- Agent: < 3000ms

#### RAGEvaluator (`testing/evaluation/evaluator.py`)

**Metrics**:
- Retrieval accuracy
- Hallucination rate
- Citation coverage
- Confidence calibration
- Out-of-scope rejection rate
- Response relevance

**Overall Score**: Weighted average of metrics

## Data Flow

### Complete Query Processing Flow

```
1. User Input
   ↓
2. Query Validation
   - Check length
   - Classify scope
   - Confidence scoring
   ↓
3a. REJECTED PATH:
    - Validation failed
    - Return rejection message

3b. ACCEPTED PATH:
    ↓
4. Retrieval
   - Generate query embedding
   - Search vector store
   - Apply filters
   - Rank results
   ↓
5. Response Generation
   - Extract top results
   - Compile context
   - Format response
   - Extract citations
   ↓
6. Hallucination Detection
   - Check specificity
   - Detect speculation
   - Verify coverage
   - Calculate risk
   ↓
7a. REJECT PATH:
    - High risk + issues
    - Return error message

7b. ACCEPT PATH:
    - Adjust confidence
    - Add warnings if needed
    ↓
8. Return Response
   - Formatted text
   - Citations
   - Confidence score
   - Warnings if needed
```

## Configuration Reference

### Core Settings (`config/settings.py`)

```python
# Qdrant
qdrant.host = "localhost"
qdrant.port = 6333
qdrant.collection_name = "kubernetes_docs"
qdrant.vector_size = 384

# Embeddings
embedding.model_name = "sentence-transformers/all-MiniLM-L6-v2"
embedding.batch_size = 32
embedding.device = "cpu"

# Chunking
chunking.chunk_size = 512
chunking.chunk_overlap = 64
chunking.min_chunk_size = 100

# Retrieval
retrieval.top_k = 5
retrieval.similarity_threshold = 0.5
retrieval.use_hybrid_search = True

# Confidence
confidence.relevance_threshold = 0.6
confidence.citation_confidence_threshold = 0.7
confidence.out_of_scope_threshold = 0.3
```

## Performance Characteristics

### Benchmark Results

Expected performance on typical hardware (4GB RAM, CPU):

| Operation | Time | Notes |
|-----------|------|-------|
| Single query embedding | 10-50ms | Sentence-transformers |
| Vector search (5 results) | 50-200ms | Qdrant local |
| Hallucination detection | 10-50ms | Pattern matching |
| Full pipeline (query to response) | 200-500ms | Normal case |

### Memory Usage

- Base: ~500MB (embeddings model + Qdrant)
- Per indexed document: ~10KB average
- For 1000 documents: ~1.5GB total

## Extension Points

### Adding Custom Components

1. **Custom Retrievers**: Implement retriever interface
2. **Custom Validators**: Extend KubernetesValidator
3. **Custom Guardrails**: Extend HallucinationDetector
4. **LLM Integration**: Create synthesis module
5. **Custom Embeddings**: Replace EmbeddingModel

### Adding New Documentation Sources

1. Add URLs to `config/kubernetes_urls.py`
2. Run `scripts/ingest_data.py`
3. Embeddings and indexing happen automatically

## Troubleshooting Guide

### Issue: Low retrieval quality

**Diagnosis**:
- Check chunk statistics
- Review similarity scores
- Verify embeddings are generated

**Solutions**:
- Adjust chunking strategy (semantic vs. size-based)
- Lower similarity threshold
- Use hybrid search instead of semantic
- Re-index documents

### Issue: High hallucination risk

**Diagnosis**:
- Run HallucinationDetector
- Check citation coverage
- Review response confidence

**Solutions**:
- Increase confidence thresholds
- Require multiple sources
- Improve hallucination detection rules
- Better query scope validation

### Issue: Slow performance

**Diagnosis**:
- Benchmark each component
- Check system resources
- Monitor database size

**Solutions**:
- Reduce top-k for retrieval
- Use smaller batch sizes
- Optimize chunking strategy
- Consider GPU for embeddings

## Future Enhancements

### Phase 2
- [ ] LLM integration for response synthesis
- [ ] Multi-turn conversation support
- [ ] Query expansion and reformulation

### Phase 3
- [ ] Fine-tuned embeddings for K8s domain
- [ ] Caching layer for common queries
- [ ] User feedback integration
- [ ] Analytics and logging

### Phase 4
- [ ] Multi-language support
- [ ] Voice input/output
- [ ] Web interface
- [ ] API server

## References

- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Sentence Transformers](https://www.sbert.net/)
- [RAG Best Practices](https://github.com/run-llama/llama-index)
- [Kubernetes Official Docs](https://kubernetes.io/docs/)
