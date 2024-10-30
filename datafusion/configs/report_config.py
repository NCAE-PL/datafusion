from pathlib import Path

from pydantic import BaseModel, ValidationError, model_validator


class ReportConfig(BaseModel):
    terc: str
    output_path: Path | None = None

    @model_validator(mode="after")
    def validate_path(cls, v):
        if v.output_path and not v.output_path.exists():
            raise ValidationError(f"Output path {v.output_path} does not exist")
