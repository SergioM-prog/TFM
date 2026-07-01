"""Request/response contracts shared with the frontend."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SignUploadRequest(BaseModel):
    # pydantic v2 reserves the "model_" namespace; allow model_id explicitly.
    model_config = ConfigDict(protected_namespaces=())

    model_id: str = Field(..., description="Target model: credit, telco or paysim")
    filename: str = Field(..., description="Original CSV file name")
    content_type: str = Field("text/csv", description="MIME type of the upload")
    size_bytes: int | None = Field(None, description="File size in bytes, if known")


class SignUploadResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    batch_id: str = Field(..., description="Identifier of this upload")
    upload_url: str = Field(..., description="Signed URL to initiate the resumable upload")
    method: str = Field(..., description="HTTP method to use against upload_url")
    headers: dict[str, str] = Field(..., description="Headers the client must send")
    bucket: str = Field(..., description="Destination GCS bucket")
    object: str = Field(..., description="Destination object name (path within the bucket)")
    gcs_uri: str = Field(..., description="gs:// URI of the destination object")
    expires_at: str = Field(..., description="ISO-8601 expiry of the signed URL")


# ---- Inference history (read from BigQuery inbound_data.inbound) ----


class InferenceSummary(BaseModel):
    """One uploaded batch, as shown on a history card."""

    model_config = ConfigDict(protected_namespaces=())

    batch_id: str = Field(..., description="Identifier of the upload/processing run")
    model_id: str = Field(..., description="Model the data was inferred for")
    source_file: str = Field(..., description="gs:// URI of the uploaded CSV")
    file_name: str = Field(..., description="Original file name (prefix stripped)")
    rows: int = Field(..., description="Number of rows in the batch")
    uploaded_at: str = Field(..., description="ISO-8601 ingestion timestamp")


class InferenceListResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    model_id: str = Field(..., description="Model these inferences belong to")
    items: list[InferenceSummary] = Field(default_factory=list)


class ColumnQuality(BaseModel):
    """Data-quality summary for a single feature column."""

    name: str
    type: str = Field(..., description="'numeric' or 'categorical'")
    nulls: int
    null_pct: float
    distinct: int
    min: float | None = None
    max: float | None = None
    mean: float | None = None
    top: list[dict] | None = Field(None, description="Top categories [{value, count}]")


class DistributionBar(BaseModel):
    label: str
    count: int


class Distribution(BaseModel):
    column: str | None = Field(None, description="Column charted, if any")
    bars: list[DistributionBar] = Field(default_factory=list)


class InferenceResultStub(BaseModel):
    """Placeholder for Vertex AI inference output (zeros until wired)."""

    available: bool = False
    predictions_done: int = 0
    positive_rate: float = 0.0
    classes: list = Field(default_factory=list)


class DriftStub(BaseModel):
    """Placeholder for data-drift metrics (zeros until wired)."""

    available: bool = False
    overall_psi: float = 0.0
    features: list = Field(default_factory=list)


class InferenceDetailResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    batch_id: str
    model_id: str
    source_file: str
    file_name: str
    uploaded_at: str
    rows: int
    columns: int
    completeness_pct: float
    column_quality: list[ColumnQuality] = Field(default_factory=list)
    distribution: Distribution
    inference: InferenceResultStub
    drift: DriftStub
