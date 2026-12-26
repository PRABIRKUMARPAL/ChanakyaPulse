
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEVELOPMENT_SECRET = "development-only-change-this-secret"


class Settings(BaseSettings):
    PROJECT_NAME: str = "Chanakya Pulse"
    VERSION: str = "2.0.0"
    ENVIRONMENT: str = "development"

    SECRET_KEY: str = DEVELOPMENT_SECRET
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    DATABASE_URL: str = "sqlite:///./chanakya_pulse.db"

    # Comma-separated list of web origins allowed to call the API.
    CORS_ORIGINS: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:3001,http://127.0.0.1:3001"
    )
    ML_SERVICE_URL: str = "http://127.0.0.1:8001"

    @field_validator("DATABASE_URL")
    @classmethod
    def normalise_database_url(cls, value: str) -> str:
        # Some hosts hand out postgres:// URLs, which SQLAlchemy rejects.
        if value.startswith("postgres://"):
            return "postgresql://" + value[len("postgres://"):]
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False
    )

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.ENVIRONMENT.lower() == "production":
            if (
                self.SECRET_KEY == DEVELOPMENT_SECRET
                or len(self.SECRET_KEY) < 32
            ):
                raise ValueError(
                    "Production requires a strong SECRET_KEY of at least 32 characters."
                )
        return self


settings = Settings()
