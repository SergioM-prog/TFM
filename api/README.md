# API (FastAPI)

Backend del panel MLOps, desplegado como **Cloud Run Service**. Hoy cubre la
subida de CSV para inferencia batch; está estructurado por routers para añadir
el resto de endpoints (models, predictions, …) más adelante.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `GET`  | `/healthz` | Healthcheck. |
| `POST` | `/uploads/sign` | Devuelve una **Signed URL V4** para iniciar una subida *resumable* a `gs://<raw-bucket>/inbound/<model_id>/…`. El navegador sube el fichero directamente a GCS. |
| `POST` | `/events` | Receptor de **Eventarc** (object finalized). Deduce el modelo del path y ejecuta el Cloud Run Job `etl-inbound-<env>` con overrides (`INBOUND_MODEL_ID`, `INBOUND_SOURCE_URI`, `INBOUND_BATCH_ID`). |
| `GET`  | `/inferences?model=<id>` | Lista las subidas (lotes) de un modelo desde `inbound_data.inbound`, una por `batch_id` (fecha, fichero, nº de filas). Consulta agregada barata. |
| `GET`  | `/inferences/{batch_id}` | Resumen de **calidad de datos** de un lote (filas, columnas, % completitud, nulos/distintos/min/max/media por columna, distribución de una columna). Incluye secciones `inference` y `drift` **stub a cero** para Vertex AI. |

### Flujo de subida (resumable)
1. El front hace `POST /uploads/sign` → recibe `upload_url`, `method` y `headers`.
2. Hace `POST upload_url` con esos headers → GCS responde con la *session URI*
   en la cabecera `Location`.
3. Hace `PUT` de los bytes a la *session URI* (progreso real vía XHR).

## Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `GCP_PROJECT_ID` | — | Proyecto GCP. |
| `GCP_REGION` | — | Región del Cloud Run Job. |
| `RAW_BUCKET` | — | Bucket de subida (`<project>-raw-data-bucket-<env>`). |
| `INBOUND_PREFIX` | `inbound` | Carpeta de las subidas dentro del bucket. |
| `INBOUND_JOB_NAME` | — | Job a ejecutar (`etl-inbound-<env>`). |
| `BQ_INBOUND_DATASET` | `inbound_data` | Dataset BigQuery leído por `/inferences`. |
| `BQ_INBOUND_TABLE` | `inbound` | Tabla BigQuery leída por `/inferences`. |
| `ALLOWED_MODELS` | `credit,telco,paysim` | Modelos admitidos. |
| `ALLOWED_ORIGINS` | `*` | Orígenes CORS permitidos. |
| `SIGNED_URL_TTL_MINUTES` | `30` | Validez de la Signed URL. |
| `MAX_UPLOAD_MB` | `2048` | Tamaño máximo admitido. |
| `SIGNER_SERVICE_ACCOUNT` | (auto) | SA para firmar (signBlob); solo si la autodetección falla. |

Estos valores los inyecta Terraform al servicio (Bloque 4).

## Desarrollo local

```bash
cd api
pip install -r requirements.txt
export GCP_PROJECT_ID=... GCP_REGION=... RAW_BUCKET=... INBOUND_JOB_NAME=etl-inbound-dev
uvicorn app.main:app --reload --port 8080
# docs: http://localhost:8080/docs
```

> La firma keyless usa la API IAM `signBlob`: la SA necesita
> `roles/iam.serviceAccountTokenCreator` sobre sí misma (se concede en el
> Bloque 4).

> Para `/inferences` la SA necesita además leer BigQuery: `roles/bigquery.jobUser`
> (proyecto) y `roles/bigquery.dataViewer` sobre el dataset `inbound_data` (se
> conceden en el Bloque 4).
