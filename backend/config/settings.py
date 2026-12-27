from pydantic import model_validator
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
    ML_SERVICE_URL: str = "http://127.0.0.1:8001"
    EODHD_API_KEY: str = ""
    EODHD_BASE_URL: str = "https://eodhd.com/api"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.ENVIRONMENT.lower() == "production":
            if self.SECRET_KEY == DEVELOPMENT_SECRET or len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "Production requires a strong SECRET_KEY of at least 32 characters."
                )
        return self


settings = Settings()
