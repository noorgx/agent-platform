data "azurerm_client_config" "current" {}

resource "azurerm_user_assigned_identity" "apps" {
  name                = "id-${var.name}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
}

resource "azurerm_key_vault" "main" {
  name                       = substr(replace("kv-${var.name}", "-", ""), 0, 24)
  location                   = azurerm_resource_group.main.location
  resource_group_name        = azurerm_resource_group.main.name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  purge_protection_enabled   = true
  soft_delete_retention_days = 30
}

resource "azurerm_role_assignment" "apps_read_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.apps.principal_id
}

locals {
  pg_host = azurerm_postgresql_flexible_server.main.fqdn
  # Model provider keys (Anthropic) and Langfuse keys are added to the vault by an operator, never in state.
  secrets = {
    "database-url"        = "postgresql://platform:${random_password.pg_admin.result}@${local.pg_host}:5432/platform?sslmode=require"
    "reader-database-url" = "postgresql://app_reader:${random_password.reader.result}@${local.pg_host}:5432/platform?sslmode=require"
    "gateway-db-url"      = "postgresql://platform:${random_password.pg_admin.result}@${local.pg_host}:5432/litellm?sslmode=require"
    "gateway-master-key"  = "sk-${random_password.gateway_master.result}"
  }
}

resource "azurerm_key_vault_secret" "app" {
  for_each     = local.secrets
  name         = each.key
  value        = each.value
  key_vault_id = azurerm_key_vault.main.id
}
