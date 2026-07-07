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


# ---- User management & per-model permissions (admin panel) ----


class ModelPermission(BaseModel):
    """A user's access to one model: view its inferences and/or run new ones."""

    model_config = ConfigDict(protected_namespaces=())

    model_id: str = Field(..., description="Model id: credit, telco or paysim")
    can_view: bool = Field(False, description="May see the model and its inferences")
    can_infer: bool = Field(False, description="May upload new data to infer")


class CreateUserRequest(BaseModel):
    full_name: str = Field(..., min_length=1, description="User's full name")
    email: str = Field(..., description="User's email (identity + permission key)")
    is_admin: bool = Field(False, description="Grant administrator role")
    permissions: list[ModelPermission] = Field(default_factory=list)


class UpdatePermissionsRequest(BaseModel):
    permissions: list[ModelPermission] = Field(default_factory=list)


class UpdateUserRequest(BaseModel):
    is_admin: bool = Field(..., description="New administrator flag")


class AppUser(BaseModel):
    """A managed user with their per-model permissions, for the admin list."""

    email: str
    full_name: str
    is_admin: bool
    status: str = Field(..., description="'invited' or 'active'")
    created_at: str = Field("", description="ISO-8601 creation timestamp")
    permissions: list[ModelPermission] = Field(default_factory=list)


class AppUserListResponse(BaseModel):
    items: list[AppUser] = Field(default_factory=list)


class MyPermissions(BaseModel):
    """The caller's own access, used by the frontend to gate the UI."""

    email: str
    is_admin: bool
    models: list[ModelPermission] = Field(default_factory=list)
