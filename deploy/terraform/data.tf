resource "random_password" "pg_admin" {
  length  = 32
  special = false
}

resource "random_password" "reader" {
  length  = 32
  special = false
}

resource "random_password" "gateway_master" {
  length  = 40
  special = false
}

# Postgres: platform data (documents, chunks with RLS, tickets, audit) and the gateway's own database.
# Private access only (VNet-injected), no public endpoint.
resource "azurerm_postgresql_flexible_server" "main" {
  name                          = "pg-${var.name}"
  resource_group_name           = azurerm_resource_group.main.name
  location                      = azurerm_resource_group.main.location
  version                       = "17"
  sku_name                      = "GP_Standard_D2ds_v5"
  storage_mb                    = 65536
  backup_retention_days         = 14
  geo_redundant_backup_enabled  = false
  delegated_subnet_id           = azurerm_subnet.db.id
  private_dns_zone_id           = azurerm_private_dns_zone.pg.id
  public_network_access_enabled = false
  administrator_login           = "platform"
  administrator_password        = random_password.pg_admin.result
  zone                          = "1"
  high_availability { mode = "ZoneRedundant" }
  depends_on = [azurerm_private_dns_zone_virtual_network_link.pg]
}

resource "azurerm_postgresql_flexible_server_configuration" "extensions" {
  name      = "azure.extensions"
  server_id = azurerm_postgresql_flexible_server.main.id
  value     = "VECTOR,PGCRYPTO"
}

resource "azurerm_postgresql_flexible_server_database" "platform" {
  name      = "platform"
  server_id = azurerm_postgresql_flexible_server.main.id
}

resource "azurerm_postgresql_flexible_server_database" "litellm" {
  name      = "litellm"
  server_id = azurerm_postgresql_flexible_server.main.id
}
