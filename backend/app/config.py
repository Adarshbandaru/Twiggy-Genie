from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://twiggy:twiggy_dev_password@localhost:5432/twiggy_genie"
    data_source_dir: Path = Path("/app/data/source/twiggy_genie_v1")
    token_ttl_hours: int = 24
    eval_token_secret: str = ""
    app_env: str = "development"
    cookie_secure: bool | None = None
    browser_allowed_origins: str = "http://localhost:5180,http://127.0.0.1:5180"
    webauthn_rp_id: str = "localhost"
    webauthn_allowed_origins: str = "http://localhost:5180,http://127.0.0.1:5180"
    mcp_allowed_hosts: str = "127.0.0.1:*,localhost:*,backend:*"
    mcp_allowed_origins: str = "http://127.0.0.1:*,http://localhost:*"
    internal_mcp_url: str = "http://127.0.0.1:8000/mcp"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env.lower() == "production"

    def parsed_browser_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.browser_allowed_origins.split(",") if o.strip()]

    def parsed_webauthn_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.webauthn_allowed_origins.split(",") if o.strip()]

    def parsed_mcp_allowed_hosts(self) -> list[str]:
        return [h.strip() for h in self.mcp_allowed_hosts.split(",") if h.strip()]

    def parsed_mcp_allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.mcp_allowed_origins.split(",") if o.strip()]


settings = Settings()
