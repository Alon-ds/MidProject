from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/just4park"
    ENV: str = "dev"
    JWT_SECRET: str = DEV_JWT_SECRET
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8001/auth/google/callback"
    ANTHROPIC_API_KEY: str = ""
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    INTERNAL_API_KEY: str = ""
    USER_SERVICE_URL: str = "http://localhost:8001"
    PUBLIC_LOTS_SERVICE_URL: str = "http://localhost:8002"
    MARKETPLACE_SERVICE_URL: str = "http://localhost:8003"
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"
    VOYAGE_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-5-5"
    GIS_LAYER_970_URL: str = (
        "https://gisn.tel-aviv.gov.il/arcgis/rest/services/IView2/MapServer/970/query"
    )


settings = Settings()
