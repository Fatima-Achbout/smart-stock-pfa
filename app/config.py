"""Configuration centralisée — validée au démarrage, jamais de secret en dur.

Pourquoi pydantic-settings : un seul schéma pour l'API, la configuration et les
sorties d'agents ; toute variable manquante ou invalide fait échouer le
démarrage immédiatement (fail-fast) plutôt qu'en production.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres de l'application, lus depuis l'environnement / .env."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="SSA_", extra="ignore")

    # --- Divers (déclaré en premier : les validateurs suivants en dépendent) --
    environment: str = Field(default="development")
    log_level: str = "INFO"

    # --- Base de données -------------------------------------------------
    database_url: str = Field(
        default="sqlite:///./smart_stock.db",
        description="URL SQLAlchemy. PostgreSQL en production.",
    )

    # --- Sécurité API -----------------------------------------------------
    api_key: SecretStr = Field(
        default=SecretStr("dev-only-insecure-key"),
        description="Clé API obligatoire. À surcharger en production.",
    )
    allowed_origins: list[str] = Field(default=["http://localhost:8501"])
    rate_limit_per_minute: int = Field(default=120, ge=1, le=100_000)

    # --- Modèles ----------------------------------------------------------
    forecaster_name: str = "seasonal_naive"
    risk_model_name: str = "discrete_bn"
    overstock_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    low_stock_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    high_demand_threshold: float = Field(default=0.7, ge=0.0, le=1.0)

    # --- Décision économique (matrice de coûts) ---------------------------
    cost_overstock_unit_ratio: float = Field(default=0.30, gt=0)
    cost_promo_unit_ratio: float = Field(default=0.10, gt=0)

    @field_validator("environment")
    @classmethod
    def _env_known(cls, v: str) -> str:
        allowed = {"development", "test", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"environment doit être dans {allowed}")
        return v

    @field_validator("api_key")
    @classmethod
    def _no_dev_key_in_prod(cls, v: SecretStr, info) -> SecretStr:  # type: ignore[no-untyped-def]
        env = info.data.get("environment", "development")
        if env == "production" and v.get_secret_value() == "dev-only-insecure-key":
            raise ValueError("SSA_API_KEY doit être définie en production")
        return v


@lru_cache
def get_settings() -> Settings:
    """Instance unique, mise en cache (pattern utilisé par l'injection FastAPI)."""
    return Settings()
