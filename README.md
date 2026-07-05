# TFM-IA-DATA

Plataforma MLOps **cloud-first** sobre GCP para el ciclo completo de un modelo de
riesgo de crédito: ingesta y *feature engineering* en **BigQuery**, entrenamiento
en **Vertex AI** (champion/challenger), **inferencia batch** asíncrona desde un
panel web, y monitorización de *drift*. Todo se despliega con **Terraform** y se
opera desde una **API unificada** (FastAPI) protegida con **Firebase Auth**.

> El escalado/encoding (StandardScaler, OneHot/Ordinal Encoder) **no** se aplica
> en el ETL: vive dentro del pipeline de cada modelo y se ajusta solo con train.
> El ETL deja en BigQuery el dataset limpio + feature engineering (el *input* al
> modelo), de modo que lo que hay en BigQuery coincide con lo que consumió el
> entrenamiento.

---

## ⚡ Despliegue (solo necesitas Docker)

El único requisito en tu máquina es **Docker**. No hace falta instalar `gcloud`,
`terraform` ni `python`: todo el despliegue corre dentro de un contenedor
(*deployer*) que los trae empaquetados. El lanzador comprueba si Docker está
arrancado y, si no, intenta abrir Docker Desktop por ti (Windows y macOS).

```bash
# macOS / Linux
./deploy.sh

# Windows (PowerShell)
.\deploy.ps1
```

El lanzador construye la imagen `tfm-iadata-deployer` (solo la primera vez) y
lanza el despliegue interactivo dentro del contenedor. La primera vez te pedirá
autenticarte con Google (login por código, pegando la URL en el navegador) y
elegir **proyecto**, **región** y **entorno** (`dev` / `prod`). Las credenciales
de gcloud persisten en un volumen de Docker, así que no vuelve a pedirlas.

### Inicio de sesión con Google (opcional)

Email/contraseña funciona sin configurar nada. Para habilitar además el botón de
**Google Sign-In** en el panel, exporta el cliente OAuth antes de lanzar:

```bash
export GOOGLE_SIGNIN_CLIENT_ID="...apps.googleusercontent.com"
export GOOGLE_SIGNIN_CLIENT_SECRET="..."
./deploy.sh
```

> La **Firebase Web API key** la aprovisiona Terraform automáticamente (registra
> el Web App de Firebase e inyecta la clave en el frontend). No hay que manejarla
> a mano.

### Datos de entrenamiento (requisito para el champion de crédito)

El dataset de crédito (~1.1 GB) **no está en git** por su tamaño, así que debes
colocarlo **manualmente** antes de desplegar si quieres que se entrene el champion:

```
datasets/credito_impago/df_completo_cr.csv
```

- Nombre exacto: **`df_completo_cr.csv`** (lo esperan `deploy/run.sh` y
  `data/ingestion/extractors/extract_credit.py`).
- Formato: separador **`;`**, codificación **UTF-8** (admite BOM). Columnas: las 39
  del dataset original (ver `COLUMNS` en `extract_credit.py`); la columna
  `estado_prestamo` se convierte en el target `es_default`.

Si el fichero **no está presente**, la Fase 6 lo omite (`skip credit: ... not
present locally`), `credit_data.loans` queda vacía y la Fase 8 (entrenamiento)
falla por falta de datos. El resto del despliegue (API, frontend, Firebase, ETL de
telco/paysim, inferencia inbound) funciona igualmente; solo faltará el champion de
crédito, que puedes entrenar más tarde colocando el CSV y relanzando `./deploy.sh`.

> El log de PaySim (`datasets/paysim_fraud/PS_...log.csv`) sigue la misma regla:
> opcional y gitignored; si falta, su ETL termina limpio sin cargar nada.

### Fases del despliegue (idempotentes)

| Fase | Descripción |
|---|---|
| 0 | Crea el bucket de estado de Terraform (`<project>-tfstate`, con versioning) |
| 1 | Habilita las APIs base (Service Usage, Resource Manager) |
| 2 | Aplica **`00_base`**: resto de APIs, buckets (raw + artefactos) con CORS, Artifact Registry y Service Accounts (`etl-runner`, `api`, `training`) |
| 3 | Construye y publica las imágenes de **ETL**, **frontend** y **API** con Cloud Build |
| 4 | Aplica **`01_data`**: datasets y tablas de BigQuery (incluida `inbound_data.predictions`) |
| 5 | Aplica **`02_app`**: Cloud Run (API + frontend), Cloud Run Jobs (ETL + inbound), Eventarc y Firebase (Identity Platform + Web App) |
| 6 | Sube los CSV de `datasets/` al bucket raw |
| 7 | Ejecuta los ETL (`credit`, `paysim`, `telco`) y **espera** a que terminen |
| 8 | Lanza el pipeline de entrenamiento en Vertex AI (como la SA `training-<env>`) y espera al primer **champion** |

El entrenamiento (fase 8) **no arranca hasta que los datos están en BigQuery**
(fase 7 bloqueante). Tras la fase 5 se imprimen las URLs públicas del frontend y
de la API. En `dev` se ofrece `terraform destroy` al final, que retira **todas**
las capas (`02_app` → `01_data` → `00_base`) y, opcionalmente, el bucket de
estado: no persiste nada.

---

## 🧭 Arquitectura

```
                         ┌──────────────────────────────────────────┐
   Usuario ──login──►    │  Frontend (Cloud Run)  React + Nginx      │
   (Firebase Auth)       │  Firebase Auth · JWT en cada llamada      │
                         └───────────────┬──────────────────────────┘
                                         │  Bearer JWT
                         ┌───────────────▼──────────────────────────┐
                         │  API unificada (Cloud Run)  FastAPI       │
                         │  /uploads · /events · /inferences         │
                         │  /models(+drift/retrain/promote)          │
                         └───┬───────────────┬───────────────┬───────┘
        firma Signed URL     │               │ run.jobs      │ Vertex AI
                             ▼               ▼               ▼
                     GCS raw-bucket   Cloud Run Jobs   Pipeline entrenamiento
                     inbound/<modelo> (ETL + inbound)  (champion/challenger)
                             │               │               │
                             │ Eventarc      ▼               ▼
                             └───────►  BigQuery  inbound + predictions + drift
```

- **ETL** (`data/ingestion/`): una **única imagen** con los tres ETL; el
  dispatcher `run_etl.py` elige cuál ejecutar según
  `--dataset {credit,telco,paysim,inbound}`. Terraform crea **un Cloud Run Job
  por dataset**, todos con esa misma imagen.
- **API** (`api/`, FastAPI): plano de control único. Firma subidas, recibe los
  eventos de Eventarc, sirve el historial de inferencias y expone las acciones de
  MLOps (drift, reentrenamiento, promoción). Verifica el **JWT de Firebase** en
  las rutas protegidas.
- **mlops** (`mlops/`): pipelines de entrenamiento y monitorización de Vertex AI,
  gestión de alias **champion/challenger** en el Model Registry.

---

## 📥 Inferencia batch desde el frontend (inbound)

El panel permite **adjuntar un CSV con nuevos registros a inferir**. El flujo es
serverless de principio a fin y **reutiliza las mismas transformaciones del ETL**
(el CSV es el *hold-out* de test del dataset, idéntico al original pero **sin la
columna target**):

```
Frontend ──(1) POST /uploads/sign──► API (Cloud Run service)
   │                                  └─ Signed URL V4 (resumable, firma keyless)
   └──(2) PUT directo a GCS (XHR, progreso, segundo plano)──►
         gs://<raw-bucket>/inbound/<modelo>/<ts>-<fichero>.csv
                                          │ Eventarc (object finalized)
                                          ▼
                              API  POST /events  ──► run.jobs (overrides)
                                          ▼
              ETL Job  etl-inbound-<env>  (MISMA imagen, --dataset inbound)
                 extract(GCS) → transform_<modelo> (sin target) → score → load
                                          ▼
              BigQuery  inbound_data.inbound       (metadatos + features JSON)
                        inbound_data.predictions   (scoring del modelo)
```

- **Subida resumable**: el navegador sube el fichero directo a GCS (progreso real,
  en segundo plano, sin pasar por la API), gracias a una Signed URL keyless
  (firma vía IAM `signBlob`) y al CORS del bucket.
- **Scoring en el propio job**: tras cargar las filas *model-ready*, el job
  puntúa los registros del modelo de crédito y escribe las predicciones en
  `inbound_data.predictions`. El panel lee el resumen por `batch_id`.
- **Tabla `inbound`** genérica: una sola tabla para los modelos, con metadatos
  (`batch_id`, `model_id`, `source_file`, `uploaded_at`, `row_number`) y la fila
  *model-ready* como `JSON`.

---

## 🔌 API (FastAPI)

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| `POST` | `/uploads/sign` | 🔒 | Firma una Signed URL V4 para subir el CSV a GCS |
| `POST` | `/events` | pública | Webhook de Eventarc: lanza el job de inbound |
| `GET` | `/inferences` · `/inferences/{id}` | 🔒 | Historial de inferencias + resumen desde BigQuery |
| `GET` | `/models` · `/models/{id}` | 🔒 | Catálogo del modelo |
| `GET` | `/models/{id}/drift` | 🔒 | Último *run* de data-drift desde BigQuery |
| `POST` | `/models/{id}/retrain` | 🔒 | Lanza el pipeline de entrenamiento (como la SA `training`) |
| `POST` | `/models/{id}/promote` | 🔒 | Promueve el challenger a champion en el Model Registry |
| `GET` | `/healthz` | pública | Health check |

Las rutas 🔒 exigen un **ID token de Firebase** (`Authorization: Bearer <jwt>`),
que la API verifica contra `FIREBASE_PROJECT_ID`. `/events` es el webhook de
Eventarc y `/healthz` el probe, ambos públicos.

---

## 📊 Datasets y modelos

| Tema | Dataset BQ | Tabla | Modelo | Cloud Run Job |
|---|---|---|---|---|
| Crédito / impago | `credit_data` | `loans` | LightGBM + LogReg (`ml/credit`, `impagos/`) | `etl-credit-<env>` |
| Telco churn | `telco_data` | `telco_customers` | LogReg/RF/GB (`ml/telco`) | `etl-telco-<env>` |
| Fraude PaySim | `paysim_data` | `paysim_transactions` | `ml/paysim` | `etl-paysim-<env>` |

> El modelo **entrenado y servido** en Vertex AI es el de **crédito** (el scoring
> del flujo inbound puntúa `credit`). Telco y PaySim se cargan en BigQuery vía su
> ETL como datasets model-ready.

> Los CSV grandes (`df_completo_cr.csv` de crédito y el log de PaySim) están en
> `.gitignore`. Hay que colocarlos en su carpeta de `datasets/` para que el ETL
> los procese. Si faltan, la fase de subida los omite y el job termina limpio.

---

## ☁️ Infraestructura (Terraform)

Diseño de **módulos reutilizables + capas por entorno**, un archivo `.tf` por
concern (nada de `main.tf` monolítico). El estado se guarda en un bucket GCS
(`<project>-tfstate`, con versioning); cada capa usa su propio prefijo.

- **`00_base`** — todo lo necesario para que la app funcione: habilitación de
  APIs, bucket de datos raw (con **CORS** para subidas del navegador), bucket de
  artefactos de modelo, **Artifact Registry**, y tres **Service Accounts** de
  runtime:
  - `etl-runner-<env>`: BigQuery dataEditor + jobUser y lectura del bucket raw.
  - `api-<env>`: firma keyless (`signBlob` sobre sí misma), escritura en el
    bucket raw y `actAs` sobre la SA de entrenamiento.
  - `training-<env>`: identidad dedicada del pipeline de Vertex AI, con solo lo
    que necesita (`aiplatform.user`, lectura de BigQuery y escritura en el bucket
    de artefactos).
- **`01_data`** — datasets y tablas de BigQuery (esquemas explícitos en
  `schemas/*.json`), incluida `inbound_data.predictions`.
- **`02_app`** — la aplicación: **Cloud Run Services** (API + frontend),
  **Cloud Run Jobs** (ETL por dataset + inbound), **Eventarc** (object finalized
  → `POST /events`) y **Firebase** (Identity Platform con email/password + Google
  opcional, y el **Web App** que expone la config del navegador).

> Solo `dev` está cableado con recursos. `prod` mantiene la estructura de carpetas
> (scaffolding) sin recursos cloud todavía, listo para un despliegue productivo.

---

## 🗂️ Estructura del repositorio

```
TFM-IA-DATA/
├── deploy.sh / deploy.ps1     # Lanzadores (macOS/Linux · Windows): solo requieren Docker
├── deploy/                    # Imagen "deployer" (gcloud+terraform+python) + run.sh
├── .env.example              # Config opcional de host (Google Sign-In)
│
├── datasets/                 # CSV originales (fuente única); grandes gitignored
│
├── data/ingestion/           # ETL (imagen Cloud Run)
│   ├── run_etl.py            # Dispatcher: --dataset {credit,telco,paysim,inbound}
│   ├── etl_*.py              # Un entrypoint por tema (+ etl_inbound con scoring)
│   ├── extractors/ transformers/ loaders/ inference.py
│   └── Dockerfile  requirements.txt
│
├── api/                      # API unificada FastAPI (Cloud Run)
│   ├── app/                  # main · config · auth · routers/ · services/
│   ├── Dockerfile  cloudbuild.yaml  requirements.txt
│
├── frontend/                 # Panel MLOps (React + Vite + Nginx)
│   ├── src/                  # Firebase Auth · apiFetch con JWT · páginas
│   └── Dockerfile  docker-entrypoint.sh   # env-config.js en runtime
│
├── mlops/                    # Configs/pipelines de entrenamiento y monitorización (Vertex)
├── ml/  impagos/             # Modelado por tema + artefactos del modelo de crédito
│
└── infra/terraform/          # Infraestructura como código
    ├── modules/              # gcs · bigquery_dataset · bigquery_table
    │                         # artifact_registry · cloud_run_job · cloud_run_service
    └── envs/
        ├── dev/  00_base/  01_data/  02_app/   (recursos)
        └── prod/ 00_base/  01_data/  02_app/   (scaffolding, sin recursos aún)
```

---

## 🔐 Autenticación (Firebase)

El panel usa **Firebase Authentication** (email/contraseña y, opcionalmente,
Google). El despliegue registra un **Web App de Firebase** vía Terraform y
Cloud Run inyecta su configuración (`FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`,
`FIREBASE_PROJECT_ID`) en `env-config.js` al arrancar el contenedor del frontend,
por lo que la SPA se configura sin hornear secretos en el build.

En cada llamada a la API el frontend adjunta el **ID token** como
`Authorization: Bearer <jwt>`, y la API lo verifica. El build de producción del
frontend se compila con `VITE_USE_MOCK=false`, de modo que el bundle nunca
incluye el backend mock.

---

## 🛠️ Stack tecnológico

- **Cloud:** BigQuery, Cloud Storage, Artifact Registry, Cloud Run (services + jobs),
  Eventarc, Vertex AI (Pipelines + Model Registry), Identity Platform / Firebase.
- **ETL:** Python — `pandas`, `numpy`, `gcsfs`, `google-cloud-bigquery`, `pyarrow`.
- **API:** Python — FastAPI, `google-cloud-storage` (Signed URLs), `google-cloud-run`,
  `google-cloud-aiplatform`, verificación de JWT de Firebase.
- **ML / MLOps:** scikit-learn, LightGBM, KFP + Vertex AI Pipelines.
- **Frontend:** React + Vite + Nginx, Firebase Web SDK.
- **Infraestructura:** Terraform (providers `google` + `google-beta`), backend GCS.
- **Despliegue:** Docker (imagen deployer con gcloud + terraform + python).
```
