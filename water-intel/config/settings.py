from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    water_intel_env: str = "production"
    database_url: str = (
        "postgresql+psycopg://waterintel:waterintel@localhost:5432/waterintel"
    )

    # SEO / OpenSERP
    seo_provider_class: str | None = None
    seo_max_results: int = 10
    openserp_base_url: str = "http://127.0.0.1:7000"

    # Google Places API (New)
    google_places_api_key: str | None = None
    google_places_max_requests: int = 5000

    # Master Statewide Discovery Config
    water_intel_max_discovery_requests: int = 3000
    water_intel_batch_size: int = 25
    water_intel_request_delay: float = 1.0
    water_intel_discovery_dry_run: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
