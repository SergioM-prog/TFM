// Upload of a CSV for batch inference. When config.apiBaseUrl is set the file
// goes straight to GCS via a signed resumable URL (real progress, background,
// large files); otherwise (local/mock) the upload is simulated so the UI can be
// developed without a backend.

import { config } from '../config';
import { apiFetch } from '../lib/api';

export interface SignedUpload {
  batch_id: string;
  upload_url: string;
  method: string;
  headers: Record<string, string>;
  bucket: string;
  object: string;
  gcs_uri: string;
  expires_at: string;
}

export interface UploadResult {
  batchId: string;
  gcsUri: string;
  object: string;
  bucket: string;
}

export interface RowEstimate {
  rows: number;
  /** true when the whole file fit in the sample (so the count is exact). */
  exact: boolean;
}

interface UploadOptions {
  onProgress?: (percent: number) => void;
  signal?: AbortSignal;
}

const SAMPLE_BYTES = 256 * 1024;

/** Estimate the number of data rows (excluding the header) without freezing the
 *  UI on large files: count newlines in a sample and extrapolate by size. */
export async function estimateRows(file: File): Promise<RowEstimate> {
  const sampleBlob = file.slice(0, Math.min(SAMPLE_BYTES, file.size));
  const text = await sampleBlob.text();
  const newlines = (text.match(/\n/g) ?? []).length;

  if (file.size <= SAMPLE_BYTES) {
    // Whole file read: exact count (drop the header; ignore a trailing newline).
    const trailing = text.endsWith('\n') ? 0 : 1;
    return { rows: Math.max(0, newlines + trailing - 1), exact: true };
  }

  const bytesPerLine = sampleBlob.size / Math.max(1, newlines);
  const estimated = Math.max(0, Math.round(file.size / bytesPerLine) - 1);
  return { rows: estimated, exact: false };
}

function contentTypeOf(file: File): string {
  return file.type && file.type.includes('csv') ? file.type : 'text/csv';
}

async function requestSignedUrl(modelId: string, file: File): Promise<SignedUpload> {
  const res = await apiFetch(`/uploads/sign`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model_id: modelId,
      filename: file.name,
      content_type: contentTypeOf(file),
      size_bytes: file.size,
    }),
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    throw new Error(`No se pudo firmar la subida (${res.status}). ${detail}`);
  }
  return res.json();
}

/** Initiate the resumable session and return its session URI (Location). */
async function initiateResumable(signed: SignedUpload, contentType: string): Promise<string> {
  const res = await fetch(signed.upload_url, {
    method: signed.method,
    headers: { ...signed.headers, 'Content-Type': contentType },
  });
  if (!res.ok) {
    throw new Error(`No se pudo iniciar la subida resumable (${res.status}).`);
  }
  const location = res.headers.get('location');
  if (!location) {
    throw new Error('GCS no devolvió la URI de sesión (cabecera Location).');
  }
  return location;
}

/** PUT the file bytes to the resumable session, reporting upload progress. */
function putToSession(
  sessionUri: string,
  file: File,
  contentType: string,
  options: UploadOptions,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('PUT', sessionUri, true);
    xhr.setRequestHeader('Content-Type', contentType);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        options.onProgress?.(Math.round((e.loaded / e.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new Error(`Fallo al subir el fichero a GCS (${xhr.status}).`));
    };
    xhr.onerror = () => reject(new Error('Error de red durante la subida a GCS.'));
    xhr.onabort = () => reject(new DOMException('Subida cancelada', 'AbortError'));

    if (options.signal) {
      if (options.signal.aborted) {
        xhr.abort();
        return;
      }
      options.signal.addEventListener('abort', () => xhr.abort(), { once: true });
    }

    xhr.send(file);
  });
}

async function simulateUpload(file: File, options: UploadOptions): Promise<UploadResult> {
  const batchId = `sim-${Date.now().toString(36)}`;
  // Roughly scale the simulated duration with file size (1–4s).
  const totalMs = Math.min(4000, Math.max(1000, file.size / 50_000));
  const steps = 25;
  for (let i = 1; i <= steps; i++) {
    if (options.signal?.aborted) throw new DOMException('Subida cancelada', 'AbortError');
    await new Promise((r) => setTimeout(r, totalMs / steps));
    options.onProgress?.(Math.round((i / steps) * 100));
  }
  const object = `inbound/sim/${batchId}-${file.name}`;
  return { batchId, object, bucket: 'mock-bucket', gcsUri: `gs://mock-bucket/${object}` };
}

/** Upload a CSV for the given model. Real (signed resumable) when the API is
 *  configured; simulated otherwise. */
export async function uploadCsv(
  modelId: string,
  file: File,
  options: UploadOptions = {},
): Promise<UploadResult> {
  if (!config.apiBaseUrl) {
    return simulateUpload(file, options);
  }

  const contentType = contentTypeOf(file);
  const signed = await requestSignedUrl(modelId, file);
  const sessionUri = await initiateResumable(signed, contentType);
  await putToSession(sessionUri, file, contentType, options);

  return {
    batchId: signed.batch_id,
    object: signed.object,
    bucket: signed.bucket,
    gcsUri: signed.gcs_uri,
  };
}
