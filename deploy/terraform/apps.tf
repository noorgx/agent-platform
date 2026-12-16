resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-${var.name}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
}

resource "azurerm_container_registry" "main" {
  name                = substr(replace("acr${var.name}", "-", ""), 0, 50)
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "Standard"
  admin_enabled       = false
}

resource "azurerm_role_assignment" "apps_pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.apps.principal_id
}

resource "azurerm_container_app_environment" "main" {
  name                           = "cae-${var.name}"
  location                       = azurerm_resource_group.main.location
  resource_group_name            = azurerm_resource_group.main.name
  log_analytics_workspace_id     = azurerm_log_analytics_workspace.main.id
  infrastructure_subnet_id       = azurerm_subnet.apps.id
  internal_load_balancer_enabled = false
  zone_redundancy_enabled        = true
  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

locals {
  image = "${azurerm_container_registry.main.login_server}/agent-platform:${var.image_tag}"
  kv    = azurerm_key_vault.main.vault_uri
  # Internal apps are reachable only inside the environment, by app name.
  common_env = {
    GATEWAY_URL       = "http://litellm"
    ISSUER            = "https://login.microsoftonline.com/${data.azurerm_client_config.current.tenant_id}/v2.0"
    MCP_DOCS_URL      = "http://mcp-docs/mcp"
    MCP_DIRECTORY_URL = "http://mcp-directory/mcp"
    MCP_TICKETS_URL   = "http://mcp-tickets/mcp"
    LANGFUSE_HOST     = var.langfuse_host
    ENABLE_DEV_LOGIN  = "false"
  }
  tool_servers = {
    "mcp-docs"      = "agentplatform.mcp_servers.docs"
    "mcp-directory" = "agentplatform.mcp_servers.directory"
    "mcp-tickets"   = "agentplatform.mcp_servers.tickets"
  }
}

resource "azurerm_container_app" "api" {
  name                         = "api"
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = azurerm_resource_group.main.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }
  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }
  secret {
    name                = "database-url"
    key_vault_secret_id = "${local.kv}secrets/database-url"
    identity            = azurerm_user_assigned_identity.apps.id
  }
  secret {
    name                = "gateway-master-key"
    key_vault_secret_id = "${local.kv}secrets/gateway-master-key"
    identity            = azurerm_user_assigned_identity.apps.id
  }

  ingress {
    external_enabled = true
    target_port      = 8100
    transport        = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
    dynamic "ip_security_restriction" {
      for_each = var.allowed_ingress_cidrs
      content {
        name             = "allow-${replace(ip_security_restriction.value, "/", "-")}"
        action           = "Allow"
        ip_address_range = ip_security_restriction.value
      }
    }
  }

  template {
    min_replicas = 2
    max_replicas = 20
    http_scale_rule {
      name                = "concurrent-requests"
      concurrent_requests = "20"
    }
    container {
      name   = "api"
      image  = local.image
      cpu    = 1
      memory = "2Gi"
      dynamic "env" {
        for_each = local.common_env
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name        = "DATABASE_URL"
        secret_name = "database-url"
      }
      env {
        name        = "GATEWAY_MASTER_KEY"
        secret_name = "gateway-master-key"
      }
      liveness_probe {
        transport = "HTTP"
        port      = 8100
        path      = "/health"
      }
    }
  }
  depends_on = [azurerm_role_assignment.apps_pull, azurerm_role_assignment.apps_read_secrets]
}

resource "azurerm_container_app" "tool" {
  for_each                     = local.tool_servers
  name                         = each.key
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = azurerm_resource_group.main.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }
  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.apps.id
  }
  secret {
    name                = "reader-database-url"
    key_vault_secret_id = "${local.kv}secrets/reader-database-url"
    identity            = azurerm_user_assigned_identity.apps.id
  }

  ingress {
    external_enabled = false # inside the environment only
    target_port      = 8000
    transport        = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 1
    max_replicas = 10
    container {
      name    = each.key
      image   = local.image
      cpu     = 0.5
      memory  = "1Gi"
      command = ["python", "-m", each.value]
      dynamic "env" {
        for_each = merge(local.common_env, { PORT = "8000", ALLOWED_HOSTS = "${each.key}:*,${each.key}.internal.*" })
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name        = "READER_DATABASE_URL"
        secret_name = "reader-database-url"
      }
    }
  }
  depends_on = [azurerm_role_assignment.apps_pull, azurerm_role_assignment.apps_read_secrets]
}

resource "azurerm_container_app" "gateway" {
  name                         = "litellm"
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = azurerm_resource_group.main.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.apps.id]
  }
  secret {
    name                = "gateway-db-url"
    key_vault_secret_id = "${local.kv}secrets/gateway-db-url"
    identity            = azurerm_user_assigned_identity.apps.id
  }
  secret {
    name                = "gateway-master-key"
    key_vault_secret_id = "${local.kv}secrets/gateway-master-key"
    identity            = azurerm_user_assigned_identity.apps.id
  }
  secret {
    name                = "anthropic-api-key"
    key_vault_secret_id = "${local.kv}secrets/anthropic-api-key" # added by an operator
    identity            = azurerm_user_assigned_identity.apps.id
  }

  ingress {
    external_enabled = false
    target_port      = 4000
    transport        = "http"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 2
    max_replicas = 10
    container {
      name   = "litellm"
      image  = "ghcr.io/berriai/litellm:main-stable"
      cpu    = 1
      memory = "2Gi"
      args   = ["--config", "/app/config.yaml", "--port", "4000"]
      env {
        name        = "DATABASE_URL"
        secret_name = "gateway-db-url"
      }
      env {
        name        = "LITELLM_MASTER_KEY"
        secret_name = "gateway-master-key"
      }
      env {
        name        = "ANTHROPIC_API_KEY"
        secret_name = "anthropic-api-key"
      }
    }
  }
  depends_on = [azurerm_role_assignment.apps_read_secrets]
}

output "api_url" {
  value = "https://${azurerm_container_app.api.ingress[0].fqdn}"
}
