# Network Policies
# Task 1.3: Network Policies for pod-to-pod communication control
# 
# Network Policies enforce network isolation and allow fine-grained control
# over which pods can communicate with each other.

# Default deny-all policy for sample-app namespace
# This ensures that pods in this namespace can only communicate
# with explicitly allowed pods/services
resource "kubernetes_network_policy" "default_deny_all" {
  count = var.enable_network_policies ? 1 : 0

  metadata {
    name      = "${var.app_name}-default-deny"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
    labels = {
      app = var.app_name
      env = var.environment
    }
  }

  spec {
    pod_selector {
      match_labels = {}
    }

    policy_types = ["Ingress", "Egress"]

    # No ingress or egress rules means deny all
    # Specific rules will be added by other policies
  }
}

# Allow app pods to communicate with Redis
resource "kubernetes_network_policy" "allow_app_to_redis" {
  count = var.enable_network_policies && var.enable_redis ? 1 : 0

  metadata {
    name      = "${var.app_name}-allow-to-redis"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
    labels = {
      app = var.app_name
      env = var.environment
    }
  }

  spec {
    pod_selector {
      match_labels = {
        app = var.app_name
      }
    }

    policy_types = ["Egress"]

    egress {
      # Allow egress to Redis service
      to {
        pod_selector {
          match_labels = {
            app = "${var.app_name}-redis"
          }
        }
      }
      ports {
        port     = "6379"
        protocol = "TCP"
      }
    }
  }
}

# Allow app pods to receive traffic from Service (ClusterIP)
# This allows the Kubernetes Service to route traffic to pods
resource "kubernetes_network_policy" "allow_service_to_app" {
  count = var.enable_network_policies ? 1 : 0

  metadata {
    name      = "${var.app_name}-allow-from-service"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
    labels = {
      app = var.app_name
      env = var.environment
    }
  }

  spec {
    pod_selector {
      match_labels = {
        app = var.app_name
      }
    }

    policy_types = ["Ingress"]

    ingress {
      # Allow ingress from any pod in the same namespace
      # (typically via Service)
      from {
        namespace_selector {
          match_labels = {
            "kubernetes.io/metadata.name" = kubernetes_namespace.sample_app.metadata[0].name
          }
        }
      }
      ports {
        port     = "8080"
        protocol = "TCP"
      }
    }

    # Allow the ingress controller when Ingress is enabled
    dynamic "ingress" {
      for_each = var.enable_ingress ? [1] : []
      content {
        from {
          namespace_selector {
            match_labels = {
              "kubernetes.io/metadata.name" = "ingress-nginx"
            }
          }
        }
        ports {
          port     = "8080"
          protocol = "TCP"
        }
      }
    }

    # Also allow ingress from monitoring namespace (if Prometheus is enabled)
    dynamic "ingress" {
      for_each = var.enable_prometheus ? [1] : []
      content {
        from {
          namespace_selector {
            match_labels = {
              "kubernetes.io/metadata.name" = "monitoring"
            }
          }
        }
        ports {
          port     = "8080"
          protocol = "TCP"
        }
      }
    }
  }
}

# Allow app pods to make DNS queries (required for Service discovery)
resource "kubernetes_network_policy" "allow_dns" {
  count = var.enable_network_policies ? 1 : 0

  metadata {
    name      = "${var.app_name}-allow-dns"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
    labels = {
      app = var.app_name
      env = var.environment
    }
  }

  spec {
    pod_selector {
      match_labels = {
        app = var.app_name
      }
    }

    policy_types = ["Egress"]

    egress {
      # Allow DNS queries to kube-dns
      to {
        namespace_selector {
          match_labels = {
            "kubernetes.io/metadata.name" = "kube-system"
          }
        }
        pod_selector {
          match_labels = {
            k8s-app = "kube-dns"
          }
        }
      }
      ports {
        port     = "53"
        protocol = "UDP"
      }
      ports {
        port     = "53"
        protocol = "TCP"
      }
    }

    # Also allow DNS for Redis pods
    dynamic "egress" {
      for_each = var.enable_redis ? [1] : []
      content {
        to {
          namespace_selector {
            match_labels = {
              "kubernetes.io/metadata.name" = "kube-system"
            }
          }
          pod_selector {
            match_labels = {
              k8s-app = "kube-dns"
            }
          }
        }
        ports {
          port     = "53"
          protocol = "UDP"
        }
        ports {
          port     = "53"
          protocol = "TCP"
        }
      }
    }
  }
}

# Allow monitoring namespace to scrape metrics from app pods
resource "kubernetes_network_policy" "allow_monitoring_scrape" {
  count = var.enable_network_policies && var.enable_prometheus ? 1 : 0

  metadata {
    name      = "${var.app_name}-allow-monitoring-scrape"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
    labels = {
      app = var.app_name
      env = var.environment
    }
  }

  spec {
    pod_selector {
      match_labels = {
        app = var.app_name
      }
    }

    policy_types = ["Ingress"]

    ingress {
      # Allow Prometheus from monitoring namespace
      from {
        namespace_selector {
          match_labels = {
            "kubernetes.io/metadata.name" = "monitoring"
          }
        }
        pod_selector {
          match_labels = {
            app = "prometheus"
          }
        }
      }
      ports {
        port     = "8080"
        protocol = "TCP"
      }
    }
  }
}

# Data stores: accept traffic only from the application pods
resource "kubernetes_network_policy" "data_store_ingress" {
  for_each = var.enable_network_policies ? merge(
    var.enable_redis ? { redis = 6379 } : {},
    var.enable_database ? { postgresql = 5432 } : {},
  ) : {}

  metadata {
    name      = "${var.app_name}-allow-app-to-${each.key}-ingress"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
  }

  spec {
    pod_selector {
      match_labels = {
        app = "${var.app_name}-${each.key}"
      }
    }

    policy_types = ["Ingress"]

    ingress {
      from {
        pod_selector {
          match_labels = {
            app = var.app_name
          }
        }
      }
      ports {
        port     = tostring(each.value)
        protocol = "TCP"
      }
    }
  }
}

resource "kubernetes_network_policy" "allow_app_to_database" {
  count = var.enable_network_policies && var.enable_database ? 1 : 0

  metadata {
    name      = "${var.app_name}-allow-to-database"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
  }

  spec {
    pod_selector {
      match_labels = {
        app = var.app_name
      }
    }

    policy_types = ["Egress"]

    egress {
      to {
        pod_selector {
          match_labels = {
            app = "${var.app_name}-postgresql"
          }
        }
      }
      ports {
        port     = "5432"
        protocol = "TCP"
      }
    }
  }
}
