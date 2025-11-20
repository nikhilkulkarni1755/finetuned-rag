"""Curated Kubernetes documentation URLs for content extraction."""

KUBERNETES_DOCUMENTATION_URLS = {
    # Core Concepts
    "cluster_architecture": "https://kubernetes.io/docs/concepts/cluster-resources/",
    "architecture_overview": "https://kubernetes.io/docs/concepts/overview/",
    "workloads": "https://kubernetes.io/docs/concepts/workloads/",
    "services": "https://kubernetes.io/docs/concepts/services-networking/service/",
    "storage": "https://kubernetes.io/docs/concepts/storage/",
    "configuration": "https://kubernetes.io/docs/concepts/configuration/",
    "security": "https://kubernetes.io/docs/concepts/security/",
    "policies": "https://kubernetes.io/docs/concepts/policy/",
    "scheduling": "https://kubernetes.io/docs/concepts/scheduling-eviction/",

    # Workload Types
    "pods": "https://kubernetes.io/docs/concepts/workloads/pods/",
    "deployments": "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/",
    "statefulsets": "https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/",
    "daemonsets": "https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/",
    "jobs": "https://kubernetes.io/docs/concepts/workloads/controllers/job/",
    "cronjobs": "https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/",

    # Networking
    "network_policies": "https://kubernetes.io/docs/concepts/services-networking/network-policies/",
    "ingress": "https://kubernetes.io/docs/concepts/services-networking/ingress/",
    "dns": "https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/",

    # Storage
    "volumes": "https://kubernetes.io/docs/concepts/storage/volumes/",
    "persistent_volumes": "https://kubernetes.io/docs/concepts/storage/persistent-volumes/",
    "storage_classes": "https://kubernetes.io/docs/concepts/storage/storage-classes/",

    # Configuration
    "configmaps": "https://kubernetes.io/docs/concepts/configuration/configmap/",
    "secrets": "https://kubernetes.io/docs/concepts/configuration/secret/",
    "resource_limits": "https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/",

    # API & Admin
    "api_conventions": "https://kubernetes.io/docs/reference/using-api/api-concepts/",
    "api_documentation": "https://kubernetes.io/docs/reference/generated/kubernetes-api/v1.28/",
    "kubectl_overview": "https://kubernetes.io/docs/reference/kubectl/",

    # Installation & Setup
    "install_tools": "https://kubernetes.io/docs/tasks/tools/",
    "getting_started": "https://kubernetes.io/docs/setup/",
}

# Content extraction metadata
CONTENT_EXTRACTION_CONFIG = {
    "timeout_seconds": 30,
    "retry_attempts": 3,
    "user_agent": "K8sRAGChatbot/1.0",
    "rate_limit_delay": 0.5,  # seconds between requests
}

# URL structure patterns for hierarchy detection
URL_HIERARCHY_PATTERNS = {
    "section": r"/docs/([^/]+)/",
    "subsection": r"/docs/[^/]+/([^/]+)/",
    "specific_topic": r"/([a-z-]+)/?$",
}
