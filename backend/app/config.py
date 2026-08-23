from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # SQLite by default; point this at Postgres to move, nothing else changes.
    database_url: str = "sqlite:///./reconciliation.db"
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
