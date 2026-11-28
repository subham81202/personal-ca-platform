from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    """Validated runtime configuration loaded from environment variables."""

    app_name: str = "personal-ca-platform"
    app_env: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])
    live_filing_enabled: bool = False
    database_url: str = "postgresql+psycopg://pca_dev:pca_dev_password@localhost:5432/personal_ca_dev"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "ap-south-1"
    s3_bucket_documents: str = "personal-ca-documents-dev"
    s3_presigned_ttl_seconds: int = 300
    pii_encryption_key_version: str = "v1"
    pii_encryption_key: str = "dev-only-pii-encryption-key-replace-in-prod"
    pii_blind_index_secret: str = "dev-only-blind-index-secret-replace-in-prod"
    oidc_issuer: str = "https://oidc.example.com/"
    oidc_audience: str = "personal-ca-api"
    oidc_jwks_url: str = "https://oidc.example.com/.well-known/jwks.json"
    oidc_require_mfa: bool = True
    dev_auth_bypass_secret: str = ""

    def __post_init__(self) -> None:
        if self.app_env not in {"development", "staging", "production"}:
            raise ValueError(f"Invalid APP_ENV: {self.app_env}")
        if self.live_filing_enabled:
            raise ValueError(
                "LIVE_FILING_ENABLED cannot be enabled until ERI registration and API authorization are complete."
            )
        if self.app_env != "development" and self.dev_auth_bypass_secret:
            raise ValueError("DEV_AUTH_BYPASS_SECRET is strictly forbidden outside development.")
        if self.app_env != "development" and (
            "dev-only" in self.pii_encryption_key or "dev-only" in self.pii_blind_index_secret
        ):
            raise ValueError("Default development encryption keys are forbidden outside development.")
        if not (30 <= self.s3_presigned_ttl_seconds <= 900):
            raise ValueError("S3_PRESIGNED_TTL_SECONDS must be between 30 and 900 seconds.")

    @classmethod
    def from_env(cls) -> Settings:
        raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173")
        origins = [item.strip() for item in raw_origins.split(",") if item.strip()]
        return cls(
            app_name=os.getenv("APP_NAME", "personal-ca-platform"),
            app_env=os.getenv("APP_ENV", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            api_v1_prefix=os.getenv("API_V1_PREFIX", "/api/v1"),
            cors_origins=origins,
            live_filing_enabled=os.getenv("LIVE_FILING_ENABLED", "false").lower() == "true",
            database_url=os.getenv(
                "DATABASE_URL",
                "postgresql+psycopg://pca_dev:pca_dev_password@localhost:5432/personal_ca_dev",
            ),
            s3_endpoint_url=os.getenv("S3_ENDPOINT_URL", "http://localhost:9000"),
            s3_region=os.getenv("S3_REGION", "ap-south-1"),
            s3_bucket_documents=os.getenv("S3_BUCKET_DOCUMENTS", "personal-ca-documents-dev"),
            s3_presigned_ttl_seconds=int(os.getenv("S3_PRESIGNED_TTL_SECONDS", "300")),
            pii_encryption_key_version=os.getenv("PII_ENCRYPTION_KEY_VERSION", "v1"),
            pii_encryption_key=os.getenv(
                "PII_ENCRYPTION_KEY", "dev-only-pii-encryption-key-replace-in-prod"
            ),
            pii_blind_index_secret=os.getenv(
                "PII_BLIND_INDEX_SECRET", "dev-only-blind-index-secret-replace-in-prod"
            ),
            oidc_issuer=os.getenv("OIDC_ISSUER", "https://oidc.example.com/"),
            oidc_audience=os.getenv("OIDC_AUDIENCE", "personal-ca-api"),
            oidc_jwks_url=os.getenv("OIDC_JWKS_URL", "https://oidc.example.com/.well-known/jwks.json"),
            oidc_require_mfa=os.getenv("OIDC_REQUIRE_MFA", "true").lower() == "true",
            dev_auth_bypass_secret=os.getenv("DEV_AUTH_BYPASS_SECRET", ""),
        )


def get_settings() -> Settings:
    return Settings.from_env()
