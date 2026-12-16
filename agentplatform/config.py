from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://platform:platform-lab-only@localhost:5440/platform"
    reader_database_url: str = "postgresql://app_reader:reader-lab-only@localhost:5440/platform"
    gateway_url: str = "http://localhost:4000"
    gateway_master_key: str = "sk-master-lab-only"
    chat_model: str = "chat"
    judge_model: str = "judge"
    embed_model: str = "embed"
    issuer: str = "http://localhost:8100"
    signing_key_file: str = "secrets/signing.pem"
    jwks_url: str = "http://localhost:8100/.well-known/jwks.json"
    mcp_docs_url: str = "http://localhost:8201/mcp"
    mcp_directory_url: str = "http://localhost:8202/mcp"
    mcp_tickets_url: str = "http://localhost:8203/mcp"
    tickets_write_enabled: bool = True
    langfuse_host: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    max_chunks: int = 6
    team_keys_file: str = "secrets/team-keys.json"


settings = Settings()
