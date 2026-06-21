# TFM-IA-DATA

Proyecto de TFM sobre IA/datos. Este repositorio cubre la **capa de datos**:
ingesta y almacenamiento de cuatro datasets temáticos, con dos modos de despliegue:
**local** (PostgreSQL vía Docker Compose) y **cloud** (BigQuery en GCP vía `deploy.sh`).
Ambos modos leen los CSV desde la misma carpeta `datasets/`.

---

## 📊 Estado actual del proyecto

| Componente | Estado | Detalle |
|---|---|---|
| Esquema BD fútbol (`raw_football_data`) | ✅ Definido | Tablas `raw_matches` y `raw_standings` (`01_DataBase/init.sql` + BQ schemas) |
| Esquema BD crédito (`raw_credit_data`) | ✅ Definido | `raw_loans` y `diccionario_impago_credito` |
| Esquema BD telco (`raw_telco_data`) | ✅ Definido | Tabla `raw_telco_customers` |
| Esquema BD fraude (`raw_paysim_data`) | ✅ Definido | Tabla `raw_paysim_transactions` |
| Ingesta local (todos los temas) | ✅ Implementada | `02_Scripts/ingest_*.py` vía Docker Compose |
| Ingesta cloud (BigQuery) | ✅ Implementada | `deploy.sh` + `02_Scripts/prepare_bq_data.py` |
| Infraestructura cloud (Terraform) | ✅ Implementada | `infra/` — módulos reutilizables + capas por entorno |
| Transformación crédito (dbt) | ✅ Implementada | Capas staging_credit + marts_credit (`03_dbt/`) — solo local/Postgres |
| Descarga Kaggle (solo fútbol) | ✅ Implementada (opcional) | `02_Scripts/download_data.py` |
| Orquestación Docker (local) | ✅ Implementada | `docker-compose.yaml` (servicios `db` + `data_pipeline`) |
| Datasets unificados en `datasets/` | ✅ Presentes | Los cuatro temas; CSV grande de crédito **gitignored** |
| **Base de datos local desplegada/cargada** | ⏳ **Bajo demanda** | Se levanta al ejecutar `docker compose up`; no hay contenedor activo de forma permanente |
| Modelo de predicción / API | ❌ Pendiente | No iniciado |

> **Nota:** la carga de datos en la BD ocurre cuando se ejecuta el servicio `data_pipeline`
> (ver [Cómo ejecutar](#-cómo-ejecutar)). El volumen `db_data` persiste los datos entre arranques.

---

## 🗂️ Estructura del repositorio

```
TFM-IA-DATA/
├── docker-compose.yaml          # Orquesta la BD local y el pipeline de datos (modo local)
├── deploy.sh                    # Despliegue cloud en GCP: Terraform + carga BigQuery
├── .env.example                 # Plantilla de variables de entorno (copiar a .env)
├── .gitignore                   # Ignora .env, __pycache__, el CSV grande y build/
│
├── datasets/                    # ✅ Fuente única de verdad para todos los CSV
│   ├── premier_league/          # Tema 1: English Premier League
│   │   ├── 2000-01.csv ... 2021-2022.csv   # 22 temporadas EPL
│   │   ├── EPLStandings.csv                # Clasificaciones históricas (2000–2016)
│   │   ├── final_dataset.csv               # Dataset preprocesado (NO ingerido)
│   │   └── test_set.csv                    # Conjunto de test (NO ingerido)
│   ├── impago_credito/          # Tema 2: riesgo de impago de crédito
│   │   ├── df_completo_cr.csv          # ⚠️ 1,1 GB · GITIGNORED (no está en el repo)
│   │   └── ExplicacionVariables.csv    # Diccionario de variables (sí en el repo)
│   ├── telco_churn/             # Tema 3: churn de clientes de telecomunicaciones
│   │   └── WA_Fn-UseC_-Telco-Customer-Churn.csv
│   └── paysim_fraud/            # Tema 4: detección de fraude en pagos (PaySim)
│       └── (CSV grande · GITIGNORED)
│
├── infra/                       # Infraestructura cloud (Terraform)
│   ├── modules/                 # Módulos Terraform reutilizables
│   │   ├── gcs_bucket/          # Módulo: bucket de Cloud Storage
│   │   ├── bigquery_dataset/    # Módulo: dataset de BigQuery
│   │   └── bigquery_table/      # Módulo: tabla de BigQuery (con JSON schema)
│   └── envs/                    # Entornos de despliegue
│       ├── dev/
│       │   ├── 00_base/         # Capa 1: infraestructura base (bucket de datos GCS)
│       │   └── 01_data/         # Capa 2: datasets + tablas BigQuery
│       │       └── schemas/     # Esquemas JSON de las 6 tablas BigQuery
│       │           ├── raw_matches.json
│       │           ├── raw_standings.json
│       │           ├── raw_loans.json
│       │           ├── diccionario_impago_credito.json
│       │           ├── raw_telco_customers.json
│       │           └── raw_paysim_transactions.json
│       └── prod/
│           ├── 00_base/
│           └── 01_data/
│
├── 01_DataBase/                 # Definición de la BD local (PostgreSQL)
│   ├── Dockerfile               # Imagen postgres:17-alpine + init.sql
│   ├── init.sql                 # ✅ Esquema ACTIVO (schemas + tablas raw_* — local)
│   └── ignore.sql               # ⚠️ Diseño alternativo NO usado (borrador/scratch)
│
├── 02_Scripts/                  # Pipeline de datos (Python)
│   ├── Dockerfile               # Imagen python:3.11-alpine
│   ├── requirements.txt         # kaggle, pandas, sqlalchemy, psycopg2-binary
│   ├── download_data.py         # Descarga el dataset de fútbol desde Kaggle (opcional)
│   ├── ingest_data.py           # Ingesta local: tema fútbol → PostgreSQL
│   ├── ingest_credit_data.py    # Ingesta local: tema crédito → PostgreSQL (vía COPY)
│   ├── ingest_telco.py          # Ingesta local: tema telco → PostgreSQL
│   ├── ingest_paysim.py         # Ingesta local: tema fraude/paysim → PostgreSQL
│   ├── prepare_bq_data.py       # Prepara CSVs de carga para BigQuery → build/bq/
│   └── how_to_ingest_data/
│       └── football-match-prediction.ipynb   # Notebook de referencia (modelado)
│
├── 03_dbt/                      # Proyecto dbt (transformación — dbt-postgres, solo local)
│   ├── Dockerfile               # Imagen dbt-postgres
│   ├── dbt_project.yml          # Nombre de proyecto, rutas de modelos y configuración de capas
│   ├── profiles.yml             # Conexión a PostgreSQL (lee variables de entorno)
│   ├── packages.yml             # Dependencias dbt (dbt-utils)
│   ├── macros/                  # Macros reutilizables
│   └── models/
│       ├── staging/             # Esquema destino: staging_credit (vistas)
│       │   └── stg_credit__loans.sql        # Tipado 1:1 de raw_loans
│       ├── intermediate/        # Esquema destino: staging_credit (vistas)
│       │   └── int_credit__loans_enriched.sql  # Añade es_impago, anio/mes_emision
│       └── marts/               # Esquema destino: marts_credit (tablas)
│           ├── fct_loans.sql                   # Detalle por préstamo (~3,37 M filas)
│           ├── agg_perfil_numericas.sql         # Perfilado estadístico (una fila por variable)
│           ├── agg_distribucion_numericas.sql   # Histogramas en formato largo
│           └── agg_distribucion_categoricas.sql # Distribución categórica + tasa de impago
│
└── build/                       # Artefactos de construcción (GITIGNORED)
    └── bq/                      # CSVs preparados para carga BigQuery (generados por prepare_bq_data.py)
```

> `datasets/` es la **fuente única de datos** para ambos modos de despliegue. Tanto
> `docker compose up` como `./deploy.sh` leen los CSV desde esta carpeta.
> Para añadir una nueva temática, crea una subcarpeta nueva dentro de `datasets/`.

> ⚠️ **`df_completo_cr.csv` (1,1 GB) y el CSV de PaySim están en `.gitignore`** porque superan
> el límite de 100 MB de GitHub. No viajan con el repo: hay que obtenerlos por otra vía y
> colocarlos en su subcarpeta de `datasets/`. Si no están presentes, la ingesta los salta sin
> fallar (el resto se carga igual).

---

## 🧱 Modelo de datos

Los esquemas y tablas se definen en `01_DataBase/init.sql` (modo local) y en los JSON schemas
de `infra/envs/{dev,prod}/01_data/schemas/` (modo cloud BigQuery). Las cuatro temáticas
producen cuatro datasets independientes tanto en PostgreSQL como en BigQuery.

### Tema fútbol — esquema **`raw_football_data`**

#### Tabla `raw_matches`
Un registro por partido. Todas las columnas se almacenan como `VARCHAR` (capa *raw*, sin
tipado ni limpieza todavía).

- **Clave primaria:** `(season, match_date, hometeam, awayteam)`
- **Identificación:** `season`, `div`, `match_date`, `match_time`, `hometeam`, `awayteam`
- **Resultados:** `fthg`, `ftag`, `ftr` (final) y `hthg`, `htag`, `htr` (descanso)
- **Estadísticas:** `referee`, `h_shot`/`a_shot` (tiros), `hst`/`ast` (a puerta),
  `hf`/`af` (faltas), `hc`/`ac` (córners), `hy`/`ay` (amarillas), `hr`/`ar` (rojas)
- **Metadato:** `extracted_at` (timestamp de ingesta)

#### Tabla `raw_standings`
Clasificación histórica por equipo, con una columna por año (`"2000"` … `"2016"`).
Cargada desde `EPLStandings.csv`.

### Tema crédito — esquema **`raw_credit_data`**

#### Tabla `raw_credit_data.raw_loans`
Un registro por préstamo. **38 columnas, todas `TEXT`** (capa *raw*): el CSV trae porcentajes con
`%`, unidades de texto (`"36 meses"`, `"10+ años"`), fechas `dd/mm/aaaa` y campos vacíos; el
tipado/limpieza se deja para una capa posterior. Cargada desde
`datasets/impago_credito/df_completo_cr.csv` (~3,37 M filas)
mediante `COPY` (rápido y sin cargar el fichero en memoria).

#### Tabla `raw_credit_data.diccionario_impago_credito`
Diccionario de datos: una fila por variable (`nombre`, `explicacion`). Cargada desde
`datasets/impago_credito/ExplicacionVariables.csv`. Sirve para consultar el significado de cada
columna desde SQL.

### Tema telco — esquema **`raw_telco_data`**

#### Tabla `raw_telco_data.raw_telco_customers`
Un registro por cliente de telecomunicaciones. Cargada desde
`datasets/telco_churn/WA_Fn-UseC_-Telco-Customer-Churn.csv`.

### Tema fraude — esquema **`raw_paysim_data`**

#### Tabla `raw_paysim_data.raw_paysim_transactions`
Un registro por transacción financiera simulada (PaySim). Cargada desde
`datasets/paysim_fraud/` (CSV grande, gitignored). Si no está presente, la ingesta lo salta.

> ⚠️ El fichero `01_DataBase/ignore.sql` contiene un **diseño alternativo** de `raw_matches`
> (con tipos `INT`/`DATE`/`NUMERIC` y columnas de cuotas Bet365) que **no se está usando**.
> El esquema vigente es el de `init.sql`. Conviene decidir si se promueve ese diseño o se elimina.

---

## 🧮 Capa de transformación (dbt)

El proyecto dbt vive en `03_dbt/` y transforma los datos crudos del tema crédito en capas limpias
listas para análisis y modelado. Usa el perfil `dbt-postgres` y se conecta a la misma BD que el
pipeline de ingesta.

> **Nota:** dbt opera exclusivamente sobre el modo **local/PostgreSQL**. La capa de
> transformación equivalente para BigQuery es una fase futura.

### Esquemas destino

| Esquema | Tipo de objeto | Descripción |
|---|---|---|
| `staging_credit` | Vistas | Tipado 1:1 del raw y derivaciones intermedias |
| `marts_credit` | Tablas | Agregados y tabla de hechos para análisis y dashboard |

### Modelos

| Modelo | Capa | Para qué sirve |
|---|---|---|
| `stg_credit__loans` | staging | Tipado limpio de `raw_loans`: quita `%`, parsea `"36 meses"` / `"10+ años"`, convierte fechas `dd/mm/aaaa`, `n`/`y` → boolean, vacíos → NULL. |
| `int_credit__loans_enriched` | intermediate | Añade la variable objetivo `es_impago` (derivada de `estado_prestamo`) y las columnas `anio_emision` / `mes_emision`. |
| `fct_loans` | marts | Tabla de hechos: una fila por préstamo (~3,37 M). Feature table del modelo ML y base del dashboard. |
| `agg_perfil_numericas` | marts | Perfilado estadístico: una fila por variable numérica (media, std, percentiles…). |
| `agg_distribucion_numericas` | marts | Histogramas en formato largo: una fila por variable + bucket de frecuencia. |
| `agg_distribucion_categoricas` | marts | Distribución de variables categóricas: conteo, porcentaje y tasa de impago por categoría. |

### Variable objetivo `es_impago`

`es_impago` se deriva del campo `estado_prestamo` de la capa raw. El mapeo actual es
**provisional** y debe confirmarse contra los valores reales de `estado_prestamo` una vez cargada
la BD, para asegurar que todos los estados de impago quedan correctamente etiquetados.

### Desarrollo iterativo con muestra

Para iterar en local sin esperar a procesar los ~3,37 M de filas completos:

```bash
docker compose run --rm --no-deps dbt dbt build --vars '{dev_limit: 50000}'
```

---

## 📥 Datasets descargados (en `datasets/premier_league/`)

**Fuente:** Kaggle — [`saife245/english-premier-league`](https://www.kaggle.com/datasets/saife245/english-premier-league)
(datos originales de football-data.co.uk).

| Fichero | Contenido | Filas (partidos) | ¿Se ingiere en la BD? |
|---|---|---|---|
| `2000-01.csv` … `2017-18.csv` | Temporadas completas (18) | 380 c/u | ✅ → `raw_matches` |
| `2018-19.csv` | Temporada parcial | 160 | ✅ → `raw_matches` |
| `2019-20.csv` | Temporada parcial | 260 | ✅ → `raw_matches` |
| `2020-2021.csv` | Temporada completa | 380 | ✅ → `raw_matches` |
| `2021-2022.csv` | Temporada completa | 380 | ✅ → `raw_matches` |
| `EPLStandings.csv` | Clasificaciones 2000–2016 | — | ✅ → `raw_standings` |
| `final_dataset.csv` | Dataset preprocesado para modelar | — | ❌ No (el pipeline solo lee `20*.csv`) |
| `test_set.csv` | Conjunto de test | — | ❌ No |

**Total de partidos ingeribles: ~8.020** repartidos en 22 temporadas (2000/01 → 2021/22).

> El patrón de ingesta es `glob("20*.csv")`, por eso `final_dataset.csv` y `test_set.csv`
> quedan fuera de la carga automática. Si se necesitan en la BD, hay que ampliar `ingest_data.py`.

---

## ⚙️ Cómo funciona el pipeline

### Modo local — `docker compose up`

`docker-compose.yaml` define los siguientes servicios:

1. **`db`** — PostgreSQL 17 (alpine). Ejecuta `init.sql` al inicializarse y expone el puerto
   `${POSTGRES_PORT:-5432}`. Persiste datos en el volumen `db_data`. Tiene *healthcheck*.
2. **`data_pipeline`** — Contenedor Python que espera a que la BD esté *healthy* y ejecuta
   los cuatro scripts de ingesta sobre la carpeta `datasets/`:
   - **`ingest_data.py`** (fútbol): CSV de temporada → `raw_matches`, `EPLStandings.csv` →
     `raw_standings`. Usa `append`; los duplicados (por la PK) se ignoran con un warning.
   - **`ingest_credit_data.py`** (crédito): `df_completo_cr.csv` → `raw_loans` y
     `ExplicacionVariables.csv` → `diccionario_impago_credito`, vía `COPY` (hace `TRUNCATE` y
     recarga, así que es idempotente). Si el CSV grande no está, **lo salta** sin fallar.
   - **`ingest_telco.py`** (telco): CSV de clientes → `raw_telco_customers`.
   - **`ingest_paysim.py`** (fraude): CSV de transacciones → `raw_paysim_transactions`.
     Si el CSV no está presente, lo salta sin fallar.

3. **`dbt`** — Contenedor dbt-postgres que espera a que `data_pipeline` termine correctamente
   (`depends_on: data_pipeline: condition: service_completed_successfully`) y ejecuta
   `dbt deps && dbt build` (compila modelos + tests):
   - Construye las **vistas** de `staging_credit` (`stg_credit__loans`,
     `int_credit__loans_enriched`) y las **tablas** de `marts_credit` (`fct_loans`,
     `agg_perfil_numericas`, `agg_distribucion_numericas`, `agg_distribucion_categoricas`).
   - Ejecuta los tests dbt definidos (unique/not_null en `loan_id`, valores aceptados en
     `es_impago`, rangos válidos en `tipo_interes` y `plazo_prestamo_meses`, etc.).
   - Flujo completo con `docker compose up`: **db → data_pipeline → dbt → marts listos**.

4. **`frontend`** — Panel MLOps (React/Nginx) disponible en el puerto `${FRONTEND_PORT:-8080}`.
   No depende de la BD; hoy usa datos mock.

Además existe un servicio **opcional**:

5. **`data_download`** — Descarga los datos desde Kaggle (`python download_data.py`). Está bajo
   el *profile* `download`, por lo que **NO se ejecuta** con `docker compose up`. Los CSV ya están
   versionados en el repo, así que solo hace falta ejecutarlo manualmente para **refrescar** los
   datos desde la fuente (ver más abajo).

### Modo cloud — `./deploy.sh`

`deploy.sh` provisiona la capa raw en GCP BigQuery de forma idempotente. Ver la sección
[☁️ Despliegue en GCP (BigQuery)](#️-despliegue-en-gcp-bigquery) para los detalles.

---

## 🚀 Cómo ejecutar

### Requisitos
- Docker y Docker Compose
- *(Solo para refrescar datos)* Una cuenta de Kaggle con token de API (`KAGGLE_USERNAME` y `KAGGLE_KEY`)

### Pasos
1. **Configura las variables de entorno.** Copia la plantilla y rellénala:
   ```bash
   cp .env.example .env
   ```
   Valores estándar (sirven tal cual para desarrollo local):
   ```
   POSTGRES_DB=tfmsolutionsdb
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=postgres
   POSTGRES_HOST=db
   POSTGRES_PORT=5432
   KAGGLE_USERNAME=tu_usuario_de_kaggle
   KAGGLE_KEY=tu_token_secreto_de_kaggle
   ```
   > `.env` está en `.gitignore` y **no se sube** al repositorio. La contraseña de ejemplo es
   > solo para local; usa una fuerte si expones la BD fuera de tu máquina.

   > Los CSV ya están versionados en el repo, así que para el uso normal **no necesitas
   > credenciales de Kaggle** (solo si vas a re-descargar los datos — ver paso opcional).

2. **Levanta la BD e ingiere los datos:**
   ```bash
   docker compose up --build
   ```
   El servicio `db` queda corriendo; `data_pipeline` ingiere los CSV existentes y termina.
   **La descarga no se ejecuta aquí.**

   *(Opcional)* **Refrescar los datos desde Kaggle** — solo si quieres volver a bajarlos de la
   fuente. Requiere `KAGGLE_USERNAME` y `KAGGLE_KEY` en el `.env`:
   ```bash
   docker compose --profile download run --rm data_download
   ```

3. **Verifica los datos cargados** (con la BD en marcha):
   ```bash
   # Fútbol: partidos por temporada
   docker exec -it postgresdb_container psql -U <POSTGRES_USER> -d <POSTGRES_DB> \
     -c "SELECT season, COUNT(*) FROM raw_football_data.raw_matches GROUP BY season ORDER BY season;"

   # Crédito: nº de préstamos y de variables del diccionario
   docker exec -it postgresdb_container psql -U <POSTGRES_USER> -d <POSTGRES_DB> \
     -c "SELECT (SELECT COUNT(*) FROM raw_credit_data.raw_loans) AS prestamos,
                (SELECT COUNT(*) FROM raw_credit_data.diccionario_impago_credito) AS variables;"
   ```

4. **Apagar:**
   ```bash
   docker compose down          # conserva los datos (volumen db_data)
   docker compose down -v       # elimina también los datos
   ```

---

## ☁️ Despliegue en GCP (BigQuery)

Además del modo local, el repositorio incluye infraestructura Terraform y un script de despliegue
para provisionar la capa raw directamente en **Google BigQuery**.

### Prerrequisitos

- CLI de GCP: `gcloud`, `bq`, `gsutil`
- `terraform` (≥ 1.5)
- Un proyecto GCP activo con la cuenta autenticada:
  ```bash
  gcloud auth application-default login
  gcloud config set project <PROJECT_ID>
  gcloud config set compute/region <REGION>
  ```

### Diseño de la infraestructura Terraform

La infraestructura sigue un diseño de **módulos reutilizables + capas por entorno**:

- **Módulos** (`infra/modules/`): tres bloques reutilizables — `gcs_bucket`, `bigquery_dataset`
  y `bigquery_table`. Cada módulo encapsula un recurso GCP y acepta variables de entrada.
- **Capas por entorno** (`infra/envs/{dev,prod}/`): cada entorno tiene dos capas aplicadas en
  orden:
  - **`00_base`** — Provisiona el bucket de Cloud Storage que sirve de zona de aterrizaje
    para los CSV antes de cargarlos en BigQuery.
  - **`01_data`** — Crea los cuatro datasets de BigQuery y las seis tablas definidas en los
    JSON schemas de `infra/envs/{dev,prod}/01_data/schemas/`.

**Estado remoto en GCS:** el estado de Terraform se guarda en un bucket GCS
(`<PROJECT_ID>-tfstate`), con *versioning* habilitado. Cada capa usa un prefijo propio
(`tfstate/<env>/<layer>`). El backend es `backend "gcs" {}` sin valores fijos; `deploy.sh`
los inyecta en cada `terraform init`.

**Regla clave:** Terraform crea los datasets y las tablas (DDL). El paso de carga
(`bq load`) solo opera sobre datos en tablas ya existentes: nunca crea ni altera el esquema.
Cada carga usa `--replace` (trunca y recarga la tabla), de modo que es idempotente y una
reejecución no duplica filas ni toca la estructura, que sigue siendo propiedad de Terraform.

### Datasets de BigQuery

| Dataset BigQuery | Tablas |
|---|---|
| `raw_football_data` | `raw_matches`, `raw_standings` |
| `raw_credit_data` | `raw_loans`, `diccionario_impago_credito` |
| `raw_telco_data` | `raw_telco_customers` |
| `raw_paysim_data` | `raw_paysim_transactions` |

### Comando de despliegue

```bash
./deploy.sh
# El script pide el entorno (dev/prod) y confirmación antes de actuar.
```

El script ejecuta las siguientes fases de forma idempotente:

| Fase | Descripción |
|---|---|
| 0 | Crea el bucket de estado Terraform si no existe (con versioning) |
| 1 | Activa las APIs `bigquery.googleapis.com` y `storage.googleapis.com` |
| 2 | Genera `terraform.tfvars` para cada capa (project, region, environment, app_name) |
| 3 | Aplica la capa `00_base` (bucket de datos GCS) |
| 4 | Prepara los CSVs de carga con `02_Scripts/prepare_bq_data.py` y los sube al bucket |
| 5 | Aplica la capa `01_data` (datasets + tablas BigQuery) |
| 6 | Carga cada tabla con `bq load --replace` desde el bucket GCS |

En entornos `dev`, al final se ofrece la opción de hacer `terraform destroy`.

### Modo dual — misma fuente de datos

Tanto `docker compose up` como `./deploy.sh` leen los CSV originales desde `datasets/`.
La diferencia es el destino: PostgreSQL local vs. BigQuery en GCP.

> **Nota:** dbt (capa de transformación) opera solo sobre el modo local/PostgreSQL. La
> transformación equivalente para BigQuery es una fase futura.

---

## 🛣️ Próximos pasos (pendientes)

- [x] Capa de **transformación/limpieza — crédito**: tipado, parseo de `%`, unidades como
      `"36 meses"`, fechas `dd/mm/aaaa`, vacíos → NULL (implementado en `03_dbt/`).
- [x] Ingesta de los cuatro temas en local (telco + paysim añadidos).
- [x] Despliegue cloud BigQuery con Terraform + `deploy.sh`.
- [ ] Capa de **transformación/limpieza — fútbol**: tipado, normalización de equipos/fechas.
- [ ] Capa de transformación equivalente en BigQuery (dbt-bigquery — fase futura).
- [ ] Decidir el destino de `final_dataset.csv` / `test_set.csv` (¿tabla *processed*?).
- [ ] Resolver el esquema duplicado: promover o eliminar `01_DataBase/ignore.sql`.
- [ ] Integrar el notebook `football-match-prediction.ipynb` como flujo de modelado reproducible.
- [ ] Entrenamiento de modelos: predicción de resultados de fútbol (1X2), impago de crédito,
      churn de telco y fraude PaySim.
- [ ] Exposición de los modelos (API / servicio de inferencia).

---

## 🛠️ Stack tecnológico

- **Base de datos local:** PostgreSQL 17 (Alpine)
- **Base de datos cloud:** Google BigQuery (GCP)
- **Infraestructura cloud:** Terraform (módulos GCS + BigQuery)
- **Pipeline local:** Python 3.11 — `pandas`, `SQLAlchemy`, `psycopg2`, `kaggle`
- **Pipeline cloud:** `deploy.sh` (bash) + `02_Scripts/prepare_bq_data.py` + `bq load`
- **Orquestación local:** Docker Compose
- **Transformación:** dbt-postgres (solo local, tema crédito)
- **Frontend:** React + Nginx (panel MLOps, datos mock por ahora)
- **Fuentes de datos:** fútbol (Kaggle / football-data.co.uk), impago de crédito, churn telco
  (Kaggle / IBM) y fraude PaySim (ficheros externos)
