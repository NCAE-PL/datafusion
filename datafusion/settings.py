from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class DBSettings(BaseSettings):
    POSTGRES_HOST_ADDRESS: str = "0.0.0.0"
    POSTGRES_DB: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_PORT: int = 5432

    DB_STAGING_SCHEMA: str = "tmp"

    class Config:
        _case_sensitive = True

    @property
    def connection_string(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@"
            f"{self.POSTGRES_HOST_ADDRESS}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


db_settings = DBSettings()
