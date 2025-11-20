# Deployment and Operations Guide

## Pre-Deployment Checklist

- [ ] Python 3.9+ installed
- [ ] Qdrant accessible (local or remote)
- [ ] All dependencies installed
- [ ] Configuration reviewed and customized
- [ ] Test data ingestion successful
- [ ] All unit tests passing
- [ ] Adversarial tests at acceptable pass rate
- [ ] Performance benchmarks within targets

## Local Development Setup

### 1. Environment Preparation

```bash
# Clone repository
cd k8s-rag-chatbot

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Qdrant Setup (Docker)

```bash
# Start Qdrant container
docker run -p 6333:6333 -p 6334:6334 \
    -v qdrant_storage:/qdrant/storage \
    qdrant/qdrant:latest

# Verify connection
curl http://localhost:6333/health
```

### 3. Data Ingestion

```bash
# Run full ingestion pipeline
python scripts/ingest_data.py

# Monitor progress in logs/ingest_data.log
tail -f logs/ingest_data.log
```

### 4. Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test suite
pytest tests/test_kubernetes_validator.py -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html
```

### 5. Launch Interactive CLI

```bash
# Start chatbot
python scripts/main.py

# Run with specific queries
python scripts/main.py "What is a Pod?" "How do I create a deployment?"
```

## Production Deployment

### Docker Deployment

#### 1. Build Docker Image

Create `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:6333/health || exit 1

# Expose API port (when added)
EXPOSE 8000

# Run application
CMD ["python", "scripts/main.py"]
```

#### 2. Docker Compose Setup

Create `docker-compose.yml`:

```yaml
version: '3.8'

services:
  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - qdrant_storage:/qdrant/storage
    environment:
      QDRANT_API_KEY: ${QDRANT_API_KEY:-}
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:6333/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  k8s-rag-chatbot:
    build: .
    ports:
      - "8000:8000"
    depends_on:
      qdrant:
        condition: service_healthy
    environment:
      QDRANT_HOST: qdrant
      QDRANT_PORT: 6333
      EMBEDDING_DEVICE: cpu
      LOG_LEVEL: INFO
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    restart: unless-stopped

volumes:
  qdrant_storage:
```

#### 3. Deploy

```bash
# Build and start
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f k8s-rag-chatbot

# Stop
docker-compose down
```

### Kubernetes Deployment

#### Helm Chart Structure

```
k8s-rag-chatbot-helm/
├── Chart.yaml
├── values.yaml
├── templates/
│   ├── deployment.yaml
│   ├── service.yaml
│   ├── configmap.yaml
│   └── ingress.yaml
```

#### values.yaml

```yaml
replicaCount: 3

image:
  repository: k8s-rag-chatbot
  tag: "1.0.0"
  pullPolicy: IfNotPresent

service:
  type: LoadBalancer
  port: 8000
  targetPort: 8000

ingress:
  enabled: true
  className: "nginx"
  hosts:
    - host: "k8s-rag.example.com"
      paths:
        - path: /
          pathType: Prefix

resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: 2000m
    memory: 2Gi

autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 80
```

#### Deploy to Kubernetes

```bash
# Create namespace
kubectl create namespace k8s-rag

# Install chart
helm install k8s-rag-chatbot ./k8s-rag-chatbot-helm \
  -n k8s-rag

# Check status
kubectl get pods -n k8s-rag

# View logs
kubectl logs -n k8s-rag -l app=k8s-rag-chatbot
```

## Monitoring and Logging

### Log Locations

```
logs/
├── ingest_data.log         # Data ingestion
├── content_processing.log  # Content processor
├── chunk_storage.log       # Storage operations
├── url_extraction.log      # URL downloads
├── chatbot.log            # Application logs
└── test_system.log        # Test execution
```

### Monitoring Metrics

Key metrics to monitor:

1. **System Health**:
   - Qdrant availability
   - Memory usage
   - CPU usage

2. **Performance**:
   - Query processing time
   - Retrieval latency
   - Embedding generation time

3. **Quality**:
   - Hallucination rate
   - Citation coverage
   - Out-of-scope rejection rate
   - Average confidence score

### Prometheus Metrics

Export format for metrics:

```python
from prometheus_client import Counter, Histogram

query_counter = Counter('queries_total', 'Total queries processed')
processing_time = Histogram('query_processing_seconds', 'Query processing time')
hallucination_rate = Gauge('hallucination_rate', 'Current hallucination rate')
```

## Maintenance Operations

### Regular Tasks

#### Daily
- Check application logs for errors
- Monitor system resources
- Verify Qdrant health

#### Weekly
- Review performance metrics
- Check for failed queries
- Backup configuration

#### Monthly
- Update documentation
- Review and optimize settings
- Performance benchmarking
- Update dependencies (with testing)

### Data Management

#### Backup

```bash
# Backup Qdrant data
docker exec qdrant_container cp -r /qdrant/storage /backup/qdrant_$(date +%Y%m%d)

# Backup chunks database
cp data/chunks.db data/chunks_backup_$(date +%Y%m%d).db

# Backup logs
tar czf logs_$(date +%Y%m%d).tar.gz logs/
```

#### Restore

```bash
# Restore Qdrant
docker cp backup/qdrant_YYYYMMDD/ qdrant_container:/qdrant/storage

# Restore chunks database
cp data/chunks_backup_YYYYMMDD.db data/chunks.db
```

#### Update Documentation

```bash
# Clear existing data
python -c "from data_ingestion.storage import ChunkStorage; ChunkStorage().clear_all()"

# Re-ingest
python scripts/ingest_data.py
```

## Troubleshooting

### Qdrant Connection Issues

```bash
# Check if Qdrant is running
curl -v http://localhost:6333/health

# Check logs
docker logs qdrant_container

# Restart Qdrant
docker restart qdrant_container
```

### Memory Issues

```bash
# Monitor memory
watch -n 1 'free -h'

# Check process memory
ps aux | grep python

# Reduce batch size in settings.py
# Or increase container memory limits
```

### Performance Degradation

1. Check retrieval latency
2. Verify Qdrant is responsive
3. Review chunk count and sizes
4. Check for slow queries
5. Monitor memory usage

```bash
# Get collection stats
python -c "from rag_system.vector_store import QdrantVectorStore; print(QdrantVectorStore().get_collection_stats())"
```

## Scaling Considerations

### Horizontal Scaling

- Run multiple chatbot instances behind load balancer
- All instances share same Qdrant cluster
- Stateless application design allows easy scaling

### Vertical Scaling

- Increase container resource limits
- Use GPU for embeddings if available
- Increase Qdrant memory allocation

### Distributed Qdrant

For large-scale deployment:

```yaml
# Qdrant cluster setup
# See: https://qdrant.tech/documentation/guides/clustering/
```

## Security Considerations

### Network Security

```yaml
# Network policies (Kubernetes)
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: k8s-rag-policy
spec:
  podSelector:
    matchLabels:
      app: k8s-rag-chatbot
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: ingress
    ports:
    - protocol: TCP
      port: 8000
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: qdrant
    ports:
    - protocol: TCP
      port: 6333
```

### Authentication

For future API version:

```python
# Use API keys or OAuth
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer

security = HTTPBearer()

async def verify_token(credentials: HTTPAuthCredentials = Depends(security)):
    token = credentials.credentials
    # Verify token
    return token
```

### Data Protection

- Sensitive queries should be logged with care
- Implement query rate limiting
- Add input validation for all user inputs
- Encrypt data in transit (TLS/SSL)

## Cost Optimization

### Resource Optimization

1. **Embedding Model**:
   - Current: 384-dim model (~22MB)
   - Option: Larger models for better quality
   - Trade-off: Speed vs. quality

2. **Qdrant Configuration**:
   - Adjust snapshot frequency
   - Tune memory allocation
   - Optimize vector compression

3. **Retrieval**:
   - Cache common queries
   - Batch retrievals when possible
   - Use appropriate top-k values

### Cloud Deployment

Estimated monthly costs:

| Component | Instance | Monthly Cost |
|-----------|----------|--------------|
| Compute | t3.medium (2 replicas) | $30 |
| Storage (Qdrant) | 10GB | $1 |
| Storage (Logs) | 5GB | $0.50 |
| Bandwidth | 100GB | $10 |
| **Total** | | **~$40/month** |

## Runbook

### Incident: System Unresponsive

1. Check application logs
2. Verify Qdrant health
3. Monitor CPU/memory
4. If needed, restart application
5. Document incident

### Incident: High Latency

1. Check query complexity
2. Monitor Qdrant performance
3. Review top-k settings
4. Check network connectivity
5. Consider optimization

### Incident: High Hallucination Rate

1. Review recent updates
2. Check retrieval quality
3. Verify thresholds
4. Run adversarial tests
5. Investigate failing cases

## Support and Maintenance

### Getting Help

- Check logs in `logs/` directory
- Review `README.md` for common issues
- Check `IMPLEMENTATION.md` for architecture details
- Run test suite: `pytest tests/ -v`

### Reporting Issues

Include:
- Error message and stack trace
- Query that triggered issue
- System environment (OS, Python version)
- Relevant logs
- Steps to reproduce

## Version Management

### Release Process

1. Update version in setup files
2. Run full test suite
3. Create release notes
4. Tag git commit
5. Build and push Docker image
6. Update documentation

### Backward Compatibility

- Database schema migrations supported
- Configuration version checking
- Gradual deprecation of features
