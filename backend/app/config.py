import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs use the psycopg v3 SQLAlchemy driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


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
    frontend_dist_dir: Path = Path("/app/frontend_dist")
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    def effective_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    def effective_internal_mcp_url(self) -> str:
        if (
            os.getenv("VERCEL") == "1"
            and self.internal_mcp_url == "http://127.0.0.1:8000/mcp"
            and os.getenv("VERCEL_URL")
        ):
            return f"https://{os.environ['VERCEL_URL']}/mcp"
        return self.internal_mcp_url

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

    def validate_production_config(self) -> None:
        """Fail fast if required production security settings are missing or unsafe.

        Never prints or includes secret values in error messages.
        """
        if self.app_env.lower() != "production":
            return

        errors: list[str] = []
        if not self.database_url.strip():
            errors.append("DATABASE_URL must be set")
        if not self.effective_cookie_secure():
            errors.append("COOKIE_SECURE must be true in production")
        if self.token_ttl_hours <= 0:
            errors.append("TOKEN_TTL_HOURS must be positive")

        browser_origins = self.parsed_browser_allowed_origins()
        if not browser_origins:
            errors.append("BROWSER_ALLOWED_ORIGINS must contain at least one explicit HTTPS origin")
        if any("*" in o for o in browser_origins):
            errors.append("BROWSER_ALLOWED_ORIGINS must not contain wildcard '*' when credentials are enabled")
        if any(not o.startswith("https://") for o in browser_origins):
            errors.append("BROWSER_ALLOWED_ORIGINS entries must use https:// in production")

        if not self.webauthn_rp_id.strip():
            errors.append("WEBAUTHN_RP_ID must be set")

        webauthn_origins = self.parsed_webauthn_allowed_origins()
        if not webauthn_origins:
            errors.append("WEBAUTHN_ALLOWED_ORIGINS must contain at least one explicit HTTPS origin")
        if any("*" in o for o in webauthn_origins):
            errors.append("WEBAUTHN_ALLOWED_ORIGINS must not contain wildcard '*'")
        if any(not o.startswith("https://") for o in webauthn_origins):
            errors.append("WEBAUTHN_ALLOWED_ORIGINS entries must use https:// in production")

        if not self.internal_mcp_url.startswith(("http://", "https://")):
            errors.append("INTERNAL_MCP_URL must start with http:// or https://")

        if not self.parsed_mcp_allowed_hosts():
            errors.append("MCP_ALLOWED_HOSTS must contain at least one allowed host")

        if errors:
            raise ValueError("Invalid production configuration: " + "; ".join(errors))


settings = Settings()
