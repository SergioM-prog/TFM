# TFM-IA-DATA

Proyecto de TFM sobre IA/datos. El repositorio cubre la **capa de datos y la
ingeniería de características** de cuatro temáticas, con un enfoque **cloud-first**
sobre GCP: un ETL transforma los datasets originales a datos *model-ready* y los
carga en **BigQuery**, ejecutándose como **Cloud Run Jobs**. Las transformaciones
del ETL son **las mismas que se usaron para entrenar los modelos**, de modo que
lo que hay en BigQuery coincide con lo que consumió cada modelo.

> El escalado/encoding (StandardScaler, OneHot/Ordinal Encoder) **no** se aplica
> en el ETL: vive dentro del pipeline de cada modelo y se ajusta solo con train.
> El ETL deja en BigQuery el dataset limpio + feature engineering (el *input* al
> modelo).

---

## 🧭 Arquitectura

```
datasets/ (CSV originales)
        │  deploy.sh sube los CSV a GCS
        ▼
GCS  gs://<project>-raw-data-bucket-<env>/<tema>/...
        │  Cloud Run Job (imagen única, --dataset)
        ▼
ETL  extract → transform (model-ready) → load
        ▼
BigQuery  <tema>_data.<tabla>   ←  consumido por el entrenamiento de modelos
```

- **Extract** (`data/ingestion/extractors/`): lee los CSV desde GCS.
- **Transform** (`data/ingestion/transformers/`): replica la limpieza + feature
  engineering del entrenamiento de cada modelo.
- **Load** (`data/ingestion/loaders/`): carga a BigQuery conforme al esquema que
  define Terraform.

Una **única imagen** contiene los tres ETL; el dispatcher `run_etl.py` elige cuál
ejecutar según `--dataset {credit,telco,paysim,inbound}`. Terraform crea **un
Cloud Run Job por dataset**, todos con esa misma imagen.

---

## 📥 Inferencia batch desde el frontend (inbound)

El panel permite **adjuntar un CSV con nuevos registros a inferir**. El flujo es
serverless de principio a fin y **reutiliza las mismas transformaciones del ETL**
(el CSV es el *hold-out* de test del dataset, idéntico al original pero **sin la
columna target**):

```
Frontend ──(1) POST /uploads/sign──► API (Cloud Run service)
   │                                  └─ Signed URL V4 (resumable)
   └──(2) PUT directo a GCS (XHR, progreso, segundo plano)──►
         gs://<raw-bucket>/inbound/<modelo>/<ts>-<fichero>.csv
                                          │ Eventarc (object finalized)
                                          ▼
                              API  POST /events  ──► run.jobs (overrides)
                                          ▼
              ETL Job  etl-inbound-<env>  (MISMA imagen, --dataset inbound)
                 extract(GCS) → transform_<modelo> (sin target) → load
                                          ▼
                       BigQuery  inbound_data.inbound  (metadatos + features JSON)
```

- **API** (`api/`, FastAPI): firma la subida (`/uploads/sign`) y recibe el evento
  de Eventarc (`/events`), que ejecuta el Job de inbound con el modelo y la URI
  del objeto como overrides de entorno.
- **Subida resumable**: el navegador sube el fichero directo a GCS (progreso real,
  en segundo plano, sin pasar por la API), gracias a una Signed URL keyless
  (firma vía IAM `signBlob`) y al CORS del bucket.
- **Tabla `inbound`** genérica: una sola tabla para los 3 modelos, con metadatos
  (`batch_id`, `model_id`, `source_file`, `uploaded_at`, `row_number`) y la fila
  *model-ready* como `JSON`.

---

## 📊 Datasets y modelos

| Tema | Dataset BQ | Tabla | Modelo entrenado | Cloud Run |
|---|---|---|---|---|
| Crédito / impago | `credit_data` | `loans` | LightGBM + LogReg (`ml/credit`, `impagos/`) | ✅ `etl-credit-<env>` |
| Telco churn | `telco_data` | `telco_customers` | LogReg/RF/GB (`ml/telco`) | ✅ `etl-telco-<env>` |
| Fraude PaySim | `paysim_data` | `paysim_transactions` | `ml/paysim` | ✅ `etl-paysim-<env>` |
| Fútbol (Premier) | `football_data` | `matches` | — (sin modelo) | ❌ no migrado |

> **Fútbol** no se migra al pipeline cloud (no se entrena ningún modelo con él).
> Su código de ETL permanece en el repo pero queda fuera de la imagen y de los jobs.

> Los CSV grandes (`df_completo_cr.csv` de crédito y el log de PaySim) están en
> `.gitignore`. Hay que colocarlos en su carpeta de `datasets/` (o subirlos al
> bucket) para que el ETL los procese. Si faltan, el job correspondiente termina
> limpio sin cargar nada.

---

## 🗂️ Estructura del repositorio

```
TFM-IA-DATA/
├── deploy.sh                 # Despliegue en GCP: APIs, imágenes, infra, jobs
├── docker-compose.yaml       # Local: frontend + API + runner ETL on-demand
├── .env.example              # Plantilla de variables (copiar a .env)
│
├── datasets/                 # CSV originales (fuente única); grandes gitignored
│   ├── credito_impago/  telco_churn/  paysim_fraud/  premier_league/
│
├── data/
│   ├── ingestion/            # ETL (imagen Cloud Run)
│   │   ├── run_etl.py        # Dispatcher: --dataset {credit,telco,paysim,inbound}
│   │   ├── etl_*.py          # Un entrypoint por tema (+ etl_inbound)
│   │   ├── extractors/  transformers/  loaders/
│   │   ├── Dockerfile  requirements.txt
│   │   └── .dockerignore
│   ├── exploration/          # EDA por tema (notebooks) — fuente del FE de crédito
│   └── transformation/       # Proyecto dbt LEGACY — no se usa (ver nota)
│
├── api/                      # Backend FastAPI (Cloud Run): firma de subidas + Eventarc
│   ├── app/                  # main · config · schemas · routers/ · services/
│   └── Dockerfile  requirements.txt
│
├── ml/                       # Entrenamiento por tema (credit, telco, paysim, football)
├── impagos/                  # Notebook de modelado de crédito + artefactos MLOps
├── mlops/                    # Configs/pipelines de entrenamiento y monitorización
├── frontend/                 # Panel MLOps (React + Nginx); env-config.js en runtime
│
└── infra/terraform/          # Infraestructura como código
    ├── modules/              # gcs · bigquery_dataset · bigquery_table
    │                         # artifact_registry · cloud_run_job · cloud_run_service
    └── envs/
        ├── dev/  00_base/  01_data/   (+ 01_data/schemas/*.json)
        └── prod/ 00_base/  01_data/   (estructura; sin recursos cloud aún)
```

> **dbt no se usa.** Todas las transformaciones se hacen desde el script de
> ingesta. El directorio `data/transformation/` queda como legacy y es candidato
> a eliminarse.

---

## ☁️ Infraestructura (Terraform)

Diseño de **módulos reutilizables + capas por entorno**. El estado se guarda en
un bucket GCS (`<project>-tfstate`, con versioning); cada capa usa su prefijo.

- **`00_base`** — bucket de datos raw (con **CORS** para subidas del navegador),
  bucket de artefactos de modelo, repositorio de **Artifact Registry** para las
  imágenes, y dos **Service Accounts** de runtime: `etl-runner-<env>` (BigQuery
  dataEditor + jobUser y lectura del bucket raw) y `api-<env>` (firma keyless con
  `signBlob` sobre sí misma y escritura en el bucket raw).
- **`01_data`** — datasets y tablas de BigQuery (esquemas explícitos en
  `schemas/*.json`, que reflejan la salida transformada), los **4 Cloud Run
  Jobs** (misma imagen, distinto `--dataset`), el **Cloud Run Service** del
  frontend, el **Service** de la API y el **trigger de Eventarc**:

| Recurso | tipo | dataset/puerto | CPU / RAM | timeout |
|---|---|---|---|---|
| `etl-credit-<env>` | Job | credit | 4 / 16Gi | 600s |
| `etl-paysim-<env>` | Job | paysim | 2 / 4Gi | 300s |
| `etl-telco-<env>` | Job | telco | 1 / 1Gi | 180s |
| `etl-inbound-<env>` | Job | inbound | 2 / 8Gi | 600s |
| `frontend-<env>` | Service | :80 (público) | 1 / 512Mi | — |
| `api-<env>` | Service | :8080 (público) | 1 / 512Mi | — |

El `timeout` por tarea es la **medida de seguridad** de los jobs: si uno se
atasca, Cloud Run lo detiene al alcanzar el límite. El de crédito es mayor porque
carga el CSV de ~1,1 GB completo en memoria (replica fielmente las medianas
globales y el flag `es_sintetico` del entrenamiento). El frontend y la API son
públicos y **scale-to-zero** (no cuestan nada cuando nadie los visita); el
frontend sirve datos mock y la API ya cubre la subida de CSV.

> Además se crea el dataset **`inbound_data`** con la tabla `inbound`, y un
> **trigger de Eventarc** (`inbound-upload-<env>`) sobre *object finalized* del
> bucket raw que invoca `POST /events` de la API. El prefijo `inbound/<modelo>/`
> se filtra en el propio handler.

> **Seguridad (dev):** la API es pública, por lo que `/events` queda abierto. Para
> un TFM en dev es aceptable; en producción conviene separar el endpoint o validar
> el token OIDC de Eventarc.

> Solo `dev` está cableado con recursos. `prod` mantiene la estructura de carpetas
> pero aún sin recursos cloud.

---

## 🚀 Despliegue en GCP

### Requisitos
- `gcloud` y `gsutil` (Google Cloud SDK) y `terraform` (≥ 1.5).
- Autenticación:
  ```bash
  gcloud auth login
  gcloud auth application-default login
  gcloud config set project <PROJECT_ID>
  gcloud config set compute/region <REGION>
  ```
- Los CSV grandes en `datasets/credito_impago/` y `datasets/paysim_fraud/` si se
  quieren cargar esos temas.

### Ejecutar
```bash
./deploy.sh      # pide entorno (dev/prod) y confirmación
```

Fases (idempotentes):

| Fase | Descripción |
|---|---|
| 0 | Crea el bucket de estado de Terraform (con versioning) |
| 1 | Habilita APIs: bigquery, storage, artifactregistry, cloudbuild, run, eventarc, pubsub, iamcredentials, cloudresourcemanager |
| 2 | Aplica `00_base` (buckets + CORS + Artifact Registry + Service Accounts) |
| 3 | Construye y publica las imágenes del ETL, el frontend y la API con Cloud Build |
| 4 | Sube los CSV de `datasets/` al bucket raw (mapeo carpeta→prefijo) |
| 5 | Aplica `01_data` (tablas BigQuery + Cloud Run Jobs + frontend + API + Eventarc) |
| 6 | (Opcional) ejecuta los Cloud Run Jobs |

En `dev` se ofrece `terraform destroy` al final. Tras la fase 5, `deploy.sh`
imprime las URLs públicas del frontend (`Frontend deployed at: https://…run.app`)
y de la API (`API deployed at: https://…run.app`).

Ejecutar un job manualmente más tarde:
```bash
gcloud run jobs execute etl-telco-dev --region <REGION> --project <PROJECT_ID>
```

---

## 🖥️ Desarrollo local

```bash
cp .env.example .env     # rellena GCP_PROJECT_ID y GCS_BUCKET

# Frontend (panel MLOps) en http://localhost:8080
docker compose up frontend

# API (FastAPI) en http://localhost:8000 (docs en /docs)
docker compose up api

# Ejecutar un ETL localmente (lee de GCS, carga BigQuery; usa tus credenciales
# ADC montadas). Requiere los CSV ya subidos al bucket.
docker compose run --rm etl --dataset telco
```

> Los servicios `etl` y `api` no arrancan con `docker compose up` (van en sus
> profiles `etl` / `api`). Nota: la firma keyless de Signed URLs requiere una
> identidad de Service Account; con ADC de usuario el endpoint `/uploads/sign`
> no puede firmar (en la nube sí, con la SA `api-<env>`).

---

## 🛠️ Stack tecnológico

- **Datos / cloud:** Google BigQuery, Cloud Storage, Artifact Registry, Cloud Run, Eventarc.
- **ETL:** Python 3.11 — `pandas`, `numpy`, `gcsfs`, `google-cloud-bigquery`, `pyarrow`.
- **API:** Python 3.11 — FastAPI, `google-cloud-storage` (Signed URLs), `google-cloud-run`.
- **Infraestructura:** Terraform (módulos GCS + BigQuery + Artifact Registry + Cloud Run).
- **ML:** scikit-learn, LightGBM (notebooks y scripts en `ml/` e `impagos/`).
- **Frontend:** React + Nginx (panel MLOps; datos mock + subida de CSV real a la API).
- **Fuentes:** fútbol (Kaggle / football-data.co.uk), impago de crédito, churn telco
  (Kaggle / IBM) y fraude PaySim.
