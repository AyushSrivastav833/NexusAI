from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://nexus:nexuspassword@localhost:5432/nexus"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "nexus_chunks_hybrid"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_fallback_models: str = "gemini-3.6-flash,gemini-3.5-flash-lite" 
    secret_key: str = "development-only-change-me"
    access_token_minutes: int = 1440
    upload_dir: str = "./uploads"
    frontend_origin: str = "http://localhost:5173"
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

settings = Settings()
