"""Database configuration loaded from environment variables."""

from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings

load_dotenv()


class DBSettings(BaseSettings):
    """Database connection settings loaded from the environment.

    Attributes:
        POSTGRES_HOST: PostgreSQL server host.
        POSTGRES_DB: PostgreSQL database name.
        POSTGRES_USER: PostgreSQL user name.
        POSTGRES_PASSWORD: PostgreSQL password.
        POSTGRES_PORT: PostgreSQL server port.
        DB_SRID: Spatial reference system identifier for local datasets.
    """

    POSTGRES_HOST: str = ""
    POSTGRES_DB: str = ""
    POSTGRES_USER: str = ""
    POSTGRES_PASSWORD: str = ""
    POSTGRES_PORT: str = ""

    DB_SRID: int = 2180  # Poland CS92
    """Load PostgreSQL connection settings from environment variables.

    The host, database name, user, password, and port must contain non-whitespace values. The spatial reference
    system identifier defaults to EPSG:2180.

    Attributes:
        POSTGRES_HOST: PostgreSQL server host.
        POSTGRES_DB: PostgreSQL database name.
        POSTGRES_USER: PostgreSQL user name.
        POSTGRES_PASSWORD: PostgreSQL password.
        POSTGRES_PORT: PostgreSQL server port.
        DB_SRID: Spatial reference system identifier used for spatial data.

    Note:
        SRID - Spatial Reference System Identifier identifier specifying coordinate system, projection and datum for
        spacial data
    """

    class Config:
        """Configuration for Pydantic settings behavior."""

        _case_sensitive = True

    @field_validator(
        "POSTGRES_HOST",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_PORT",
        mode="before",
    )
    @classmethod
    def _validate_not_empty(cls, value: str, info) -> str:
        """Validate that a connection setting is a non-empty string.

        Args:
            value: Raw setting value from the environment.
            info: Pydantic validation info carrying the field name.

        Returns:
            The validated setting value as a string.

        Raises:
            ValueError: If the value is empty or whitespace-only.
        """
        if value is None or not str(value).strip():
            raise ValueError(f"{info.field_name} cannot be empty.")
        return str(value)

    @property
    def connection_string(self) -> str:
        """Return the SQLAlchemy connection string for PostgreSQL."""
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


db_settings = DBSettings()
