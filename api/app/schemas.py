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
