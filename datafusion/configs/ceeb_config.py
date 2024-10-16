from pathlib import Path

from pydantic_settings import BaseSettings

from datafusion.configs.exceptions import ConfigManagerValidationException


class CEEBConfig(BaseSettings):
    file_path: str
    tmp_table_schema: str

    def model_post_init(self, __context):
        self._validate_file_path(Path(self.file_path))

    @staticmethod
    def _validate_file_path(file_path: Path) -> None:
        if not file_path.exists() or file_path.suffix != ".csv":
            raise ConfigManagerValidationException(
                "Path is not exist or it is not a CSV file."
            )
