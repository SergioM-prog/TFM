# GCP BigQuery Migration — Capa de datos (raw) — Design

- **Fecha:** 2026-06-21
- **Estado:** Aprobado (pendiente de plan de implementación)
- **Autor:** Sergio + Claude
- **Alcance de esta fase:** capa *raw* en BigQuery (datasets + tablas + carga de datos) para los 4 temas. dbt, modelos y API quedan fuera de esta fase.

---

## 1. Contexto y objetivo

El repositorio `TFM-IA-DATA` es la base de una **plataforma de monitorización de modelos de
predicción**: convive más de un dataset porque se entrenarán y monitorizarán varios modelos
(fútbol 1X2, impago de crédito, churn telco, fraude PaySim).

Hoy la "base de datos" del proyecto es un **PostgreSQL** levantado con `docker-compose`
(`01_DataBase/init.sql` + pipeline de ingesta en `02_Scripts/` + transformación dbt en `03_dbt/`),
que cubre los temas **fútbol** y **crédito**. Los datasets **telco** y **paysim** se han añadido
después (PRs recientes) y viven dispersos y fuera de ese pipeline (`INGES_TELCO/telco.db`, CSVs en
`entrenamiento_*`).

**Objetivo de esta fase:** llevar a GCP el **repositorio de datos multi-dataset** (capa raw) usando
**BigQuery**, con un despliegue Terraform por **módulos** y **3 capas**, orquestado desde un
**`deploy.sh`** que lee la configuración del perfil `gcloud` activo. Todo **idempotente**, **sin
nada hardcodeado** (variables referenciadas) y **escalable**.

### Principio rector

- **Una única fuente de verdad para los datos** en el repo (carpeta `datasets/`).
- **Doble modo de ejecución**, compartiendo esa carpeta y las mismas definiciones de esquema:
  - **Local:** `docker-compose` → PostgreSQL (flujo actual, ampliado a los 4 temas).
  - **Nube:** `deploy.sh` → BigQuery (esta fase).

### Decisiones tomadas (brainstorming)

| Decisión | Elección |
|---|---|
| Alcance de datos | **Todos** los temas: fútbol, crédito, telco, paysim |
| Capa dbt | **Solo raw** en esta fase (dbt → dbt-bigquery en fase posterior) |
| Entornos | **dev + prod** scaffold (solo se despliega dev ahora) |
| Estado Terraform | **Remoto en GCS** (un prefijo por capa/entorno) |
| Carga de datos | **Vía bucket GCS** (subir CSV a GCS y `bq load` desde ahí) |

---

## 2. Inventario de datos y tablas raw

| Tema | Carpeta destino unificada | Tabla(s) raw BigQuery | Fuente raw | ¿En git? |
|---|---|---|---|---|
| Fútbol (Premier League) | `datasets/premier_league/` | `raw_matches`, `raw_standings` | `20*.csv`, `EPLStandings.csv` | ✅ Sí |
| Crédito (impago) | `datasets/impago_credito/` | `raw_loans`, `diccionario_impago_credito` | `df_completo_cr.csv` (~1,1 GB), `ExplicacionVariables.csv` | ⚠️ CSV grande gitignored; diccionario sí |
| Telco (churn) | `datasets/telco_churn/` | `raw_telco_customers` | `WA_Fn-UseC_-Telco-Customer-Churn.csv` | ✅ Sí |
| PaySim (fraude) | `datasets/paysim_fraud/` | `raw_paysim_transactions` | `paysim_clean_initial.csv` (grande) | ⚠️ Gitignored / ausente |

**Datasets de BigQuery (≈ esquemas):** un dataset BQ por tema. Nombres propuestos (parametrizables):
`raw_football_data`, `raw_credit_data`, `raw_telco_data`, `raw_paysim_data`. El diccionario de
crédito puede ir en su propio dataset `metadatos` o dentro de `raw_credit_data` (a decidir en el
plan; por defecto: dentro de `raw_credit_data` para simplificar).

> Los CSV ausentes (crédito grande, paysim) se tratan igual que hoy: **se saltan sin fallar**. El
> resto se carga igualmente.

---

## 3. Unificación de datos en el repo

Nueva carpeta única, organizada por tema, **fuente de verdad para local y nube**:

```
datasets/
├── premier_league/        # football
│   ├── 2000-01.csv ... 2021-2022.csv
│   └── EPLStandings.csv
├── impago_credito/        # credit  (df_completo_cr.csv gitignored)
│   ├── df_completo_cr.csv          # ⚠️ gitignored
│   └── ExplicacionVariables.csv
├── telco_churn/           # telco
│   └── WA_Fn-UseC_-Telco-Customer-Churn.csv
└── paysim_fraud/          # paysim  (CSV grande gitignored / ausente)
    └── paysim_clean_initial.csv    # ⚠️ gitignored
```

- Tanto `docker-compose` (local) como `deploy.sh` (nube) leen **de esta carpeta**.
- Los scripts de `entrenamiento_*` se mantienen, solo cambia la ruta de lectura del raw para apuntar
  a `datasets/` (evita duplicar CSVs).
- `.gitignore` se actualiza para los CSV grandes (crédito, paysim) en su nueva ubicación.

---

## 4. Estructura Terraform (módulos + 3 capas)

```
infra/
├── modules/                         # módulos genéricos, parametrizados, sin hardcode
│   ├── bigquery_dataset/            # crea 1 dataset BQ
│   │   ├── main.tf  variables.tf  outputs.tf
│   ├── bigquery_table/              # crea 1 tabla BQ con schema desde fichero JSON externo
│   │   ├── main.tf  variables.tf  outputs.tf
│   └── gcs_bucket/                  # crea 1 bucket GCS reutilizable
│       ├── main.tf  variables.tf  outputs.tf
└── envs/
    ├── dev/
    │   ├── 00_base/                 # bucket de ingesta GCS (+ sitio para IAM/SA futuros)
    │   │   ├── main.tf  variables.tf  providers.tf  outputs.tf  terraform.tfvars(gen)
    │   └── 01_data/                 # datasets + tablas BQ (llama a los módulos)
    │       ├── main.tf  variables.tf  providers.tf  outputs.tf  terraform.tfvars(gen)
    │       └── schemas/             # JSON de esquema por tabla (consumidos por bigquery_table)
    │           ├── raw_matches.json  raw_standings.json
    │           ├── raw_loans.json    diccionario_impago_credito.json
    │           ├── raw_telco_customers.json
    │           └── raw_paysim_transactions.json
    └── prod/                        # mismo scaffold, listo para replicar
        ├── 00_base/   01_data/
```

- Hueco reservado para un futuro **`02_app`** (monitorización / modelos / API).
- **Sin hardcode:** todo vía `variables.tf` + `terraform.tfvars` generado. Provider parametrizado por
  `project_id`/`region`.
- **Backend GCS** en cada capa (`providers.tf`), con `prefix` distinto por capa/entorno (p. ej.
  `tfstate/<env>/00_base`, `tfstate/<env>/01_data`).

### Módulos (interfaces)

- **`gcs_bucket`** — entradas: `name`, `location`, `force_destroy`/`enable_deletion_protection`,
  `uniform_bucket_level_access`; salida: `bucket_name`, `bucket_url`.
- **`bigquery_dataset`** — entradas: `dataset_id`, `project_id`, `location`, `description`, `labels`,
  `delete_contents_on_destroy`; salida: `dataset_id`.
- **`bigquery_table`** — entradas: `dataset_id`, `table_id`, `project_id`, `schema_file` (ruta a JSON),
  `deletion_protection`, opcionalmente `labels`/`description`; salida: `table_id`. El módulo lee el
  JSON con `file(var.schema_file)`. Añadir un dataset/tabla nuevo = añadir un JSON + una llamada al
  módulo (DRY, escalable).

---

## 5. Responsabilidad de creación de tablas (DDL) vs carga de datos

**Separación estricta**, simétrica entre local y nube:

| | Crea datasets / esquemas | Crea tablas | Carga datos |
|---|---|---|---|
| **Local (Postgres)** | `init.sql` (`CREATE SCHEMA`) | `init.sql` (`CREATE TABLE`) | scripts de ingesta (`02_Scripts/`) |
| **Nube (BigQuery)** | **Terraform** `google_bigquery_dataset` | **Terraform** `google_bigquery_table` (schema JSON) | paso de carga del `deploy.sh` (`bq load`) |

- **Las tablas las crea Terraform**, durante el `apply` de la capa **`01_data`**, con **esquema
  explícito versionado** en JSON. Existen **antes** de cargar datos.
- El **paso de carga solo inserta filas** (`bq load`), **nunca hace DDL** ni autodetección de esquema.
- Resultado: tablas **reproducibles e idempotentes**; nadie crea tablas "al vuelo".

---

## 6. Orquestación: `deploy.sh` (idempotente)

Lee `project_id` / `region` del **perfil `gcloud` activo**, muestra resumen, pide confirmación, y
ejecuta por fases. Equivalente en filosofía al `deploy.sh` del proyecto risk (selección de entorno,
generación de `tfvars`, `terraform init/validate/apply` por capa, destroy opcional en dev).

```
Fase 0  State bucket : gsutil ls gs://$PROJECT_ID-tfstate || gsutil mb   (idempotente)
Fase 1  APIs         : gcloud services enable bigquery.googleapis.com storage.googleapis.com
Fase 2  tfvars       : genera terraform.tfvars por capa desde el perfil gcloud
Fase 3  Capa 00_base : terraform init + validate + apply  → crea bucket de ingesta GCS
Fase 4  Upload datos : gsutil -m rsync -r datasets/  gs://<bucket-ingesta>/   (salta ausentes)
Fase 5  Capa 01_data : terraform init + validate + apply  → crea datasets + tablas BQ
Fase 6  Carga BQ     : bq load --replace (WRITE_TRUNCATE) cada tabla desde gs://...
                       → salta sin fallar los CSV ausentes (crédito grande / paysim)
Fase 7  Destroy opc. : solo en env=dev, bajo confirmación (01_data → 00_base)
```

### Garantías de idempotencia

- **Estado remoto GCS:** evita corrupción/divergencia de estado entre ejecuciones.
- **`gsutil mb`** solo si el bucket no existe; **`services enable`** es repetible.
- **`gsutil rsync`** solo sube diferencias.
- **Terraform** es declarativo: re-`apply` no duplica datasets/tablas.
- **`bq load --replace`** (WRITE_TRUNCATE) recarga limpio cada tabla → re-ejecutar no duplica filas
  (mismo patrón que hoy: crédito `TRUNCATE`+recarga, telco `if_exists='replace'`).
- **CSV ausentes** se detectan y se saltan con aviso, sin abortar el despliegue.

---

## 7. Modo local (sin regresión)

`docker-compose` sigue funcionando, ampliado:

- `01_DataBase/init.sql` añade los esquemas/tablas de **telco** y **paysim** (hoy solo fútbol/crédito).
- `02_Scripts/` añade ingesta de telco y paysim, leyendo de `datasets/` (ruta unificada).
- La carga local mantiene su idempotencia actual (`ON CONFLICT DO NOTHING` / `TRUNCATE`+recarga /
  `if_exists='replace'`).
- Objetivo: **mismas tablas raw** en local (Postgres) y nube (BigQuery), a partir de la **misma
  carpeta `datasets/`** y las **mismas columnas documentadas**.

> Nota: en esta fase, esquema Postgres (DDL en `init.sql`) y esquema BigQuery (JSON para Terraform)
> se mantienen **derivados de la misma lista de columnas documentada**, pero como dos artefactos.
> Un generador de una sola fuente de verdad (JSON → DDL + BQ schema) es una mejora **futura** (YAGNI).

---

## 8. Mejoras respecto al proyecto `data-project-2-risk`

1. **Estado Terraform remoto en GCS** (la referencia usa estado local, frágil y no compartible).
2. **Separación estricta DDL (Terraform) vs datos (paso de carga)**, más nítida que en risk.
3. **Esquemas en JSON externos** reutilizados por el módulo `bigquery_table` (DRY; añadir dataset =
   añadir JSON + llamada al módulo).
4. **Una sola fuente de datos** (`datasets/`) sirviendo a local y nube, evitando divergencia.
5. Se conserva lo bueno de risk: selección de entorno, `tfvars` generados desde el perfil gcloud,
   `init/validate/apply` por capa con *fail-fast*, destroy opcional en dev.

---

## 9. Fuera de alcance (fases futuras)

- Migración de la capa **dbt** a `dbt-bigquery` (staging/marts).
- Capa **`02_app`**: servicio de monitorización de modelos, API de inferencia, dashboards.
- Entrenamiento/registro de modelos en GCP (Vertex AI u otros).
- Generador único de esquemas (JSON → DDL Postgres + schema BigQuery).
- IAM / cuentas de servicio dedicadas más allá de lo mínimo necesario para el despliegue.

---

## 10. Criterios de aceptación

1. Existe `datasets/` con los 4 temas; local y nube leen de ahí.
2. `infra/` contiene los 3 módulos y las capas `00_base` / `01_data` para `dev` y `prod`, sin valores
   hardcodeados.
3. `terraform validate` pasa en cada capa.
4. `./deploy.sh` (env=dev) sobre un proyecto GCP limpio: crea bucket de estado, habilita APIs, crea
   bucket de ingesta, sube los CSV presentes, crea datasets + tablas BQ y carga los datos; **salta sin
   fallar** los CSV ausentes.
5. **Re-ejecutar `./deploy.sh`** no produce errores ni datos duplicados (idempotencia verificada).
6. `docker-compose up` sigue levantando la BD local con los 4 temas, sin regresión.
