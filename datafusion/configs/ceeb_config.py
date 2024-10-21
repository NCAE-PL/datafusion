from typing import Any

from pydantic import BaseModel, field_validator


class CEEBConfig(BaseModel):
    file_path: str
    tmp_table_schema: str

    @classmethod
    @field_validator("file_path")
    def file_should_exists_and_be_csv(cls, path: Any):
        if not path.exists():
            raise ValueError(f"File {path} does not exist")
        elif path.suffix != ".csv":
            raise ValueError(f"Path {path} is not a CSV file.")
        return path
