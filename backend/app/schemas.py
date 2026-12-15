import base64
import binascii
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ImageInfo(BaseModel):
    format: str = Field(max_length=8)
    width: int = Field(ge=1, le=25_000_000)
    height: int = Field(ge=1, le=25_000_000)

    @model_validator(mode="after")
    def limit_total_pixels(self) -> "ImageInfo":
        if self.width * self.height > 25_000_000:
            raise ValueError("Image dimensions exceed the supported pixel limit.")
        return self


class C2PAInfo(BaseModel):
    available: bool
    has_manifest: bool
    status: str = Field(max_length=500)
    details: str = Field(max_length=1000)


class HashInfo(BaseModel):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    md5: str = Field(pattern=r"^[0-9a-f]{32}$")


class AnalysisReport(BaseModel):
    model_config = ConfigDict(extra="ignore")

    analysis_id: UUID
    filename: str = Field(max_length=255)
    analyzed_at: str = Field(max_length=64)
    model_id: str = Field(max_length=255)
    image: ImageInfo
    ai_score: float = Field(ge=0, le=1)
    real_score: float = Field(ge=0, le=1)
    classification: str = Field(max_length=40)
    metadata: dict[str, str] = Field(default_factory=dict)
    software_flags: list[str] = Field(default_factory=list, max_length=20)
    c2pa: C2PAInfo
    hashes: HashInfo
    heatmap_method: str | None = Field(default=None, max_length=40)
    heatmap_report_preview: str | None = Field(default=None, max_length=3_000_000)
    limitations: list[str] = Field(max_length=20)

    @field_validator("metadata")
    @classmethod
    def limit_metadata(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 100 or any(len(key) > 100 or len(item) > 2000 for key, item in value.items()):
            raise ValueError("Report metadata exceeds the supported size.")
        return value

    @field_validator("software_flags")
    @classmethod
    def limit_software_flags(cls, value: list[str]) -> list[str]:
        if any(len(flag) > 500 for flag in value):
            raise ValueError("Software flag exceeds the supported size.")
        return value

    @field_validator("heatmap_report_preview")
    @classmethod
    def validate_heatmap_preview(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            decoded = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError("Heatmap preview must be valid base64.") from error
        if not decoded.startswith(b"\xff\xd8\xff"):
            raise ValueError("Heatmap report preview must be a JPEG image.")
        return value


class ReportRequest(AnalysisReport):
    pass
