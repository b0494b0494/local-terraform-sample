# Kubernetes Secret for sensitive data
# Values are generated or passed in as variables; nothing is hardcoded here.
# Note: Terraform state holds these values in plain text - never commit or share it.
# In production, use external secret management (e.g., Vault, AWS Secrets Manager)

resource "random_password" "jwt_secret" {
  length  = 48
  special = false
}

resource "random_password" "api_key" {
  length  = 32
  special = false
}

resource "random_password" "database" {
  length  = 24
  special = false
}

resource "random_password" "grafana_admin" {
  length  = 24
  special = false
}

locals {
  database_password = coalesce(var.database_password, random_password.database.result)
}

resource "kubernetes_secret" "app_secret" {
  metadata {
    name      = "app-secret"
    namespace = kubernetes_namespace.sample_app.metadata[0].name
    labels = {
      app = var.app_name
    }
  }

  # The provider base64-encodes "data" itself; do not call base64encode here.
  data = {
    jwt_secret          = random_password.jwt_secret.result
    api_key             = random_password.api_key.result
    demo_admin_password = var.demo_admin_password
    demo_user_password  = var.demo_user_password
  }

  type = "Opaque"
}
