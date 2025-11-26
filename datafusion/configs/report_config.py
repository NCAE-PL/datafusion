from pathlib import Path
from typing import Self

from pydantic import BaseModel, model_validator


class ReportConfig(BaseModel):
    terc: str
    output_path: Path | None = None
    use_safe_mode: bool = False
    fallback_on_validation_failure: bool = True

    @model_validator(mode="after")
    def validate_path(self) -> Self:
        if self.output_path and not self.output_path.exists():
            self.output_path.mkdir(parents=True, exist_ok=True)
        return self
