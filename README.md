# TFM-IA-DATA

Proyecto de TFM sobre IA/datos. Este repositorio cubre, por ahora, la **capa de datos**:
base de datos PostgreSQL + pipeline de ingesta, todo orquestado con Docker. Convive más de un
dataset/tema, organizados de forma aislada (p. ej. *Premier League* e *impago de crédito*).

---

## 📊 Estado actual del proyecto

| Componente | Estado | Detalle |
|---|---|---|
| Esquema BD fútbol (`raw_football_data`) | ✅ Definido | Tablas `raw_matches` y `raw_standings` (`01_DataBase/init.sql`) |
| Esquema BD crédito (`raw_credit_data` + `metadatos`) | ✅ Definido | `raw_loans` (datos) y `diccionario_impago_credito` (diccionario) |
| Ingesta fútbol a PostgreSQL | ✅ Implementada | `02_Scripts/ingest_data.py` |
| Ingesta crédito a PostgreSQL | ✅ Implementada | `02_Scripts/ingest_credit_data.py` (vía `COPY`) |
| Transformación crédito (dbt) | ✅ Implementada | Capas staging_credit + marts_credit (03_dbt) |
| Descarga Kaggle (solo fútbol) | ✅ Implementada (opcional) | `02_Scripts/download_data.py` |
| Orquestación Docker | ✅ Implementada | `docker-compose.yaml` (servicios `db` + `data_pipeline`) |
| Datasets en local | ✅ Presentes | EPL (en git) + impago de crédito (1,1 GB, **gitignored**) |
| **Base de datos desplegada/cargada** | ⏳ **Bajo demanda** | Se levanta al ejecutar `docker compose up`; no hay contenedor activo de forma permanente |
| Modelo de predicción / API | ❌ Pendiente | No iniciado |

> **Nota:** la carga de datos en la BD ocurre cuando se ejecuta el servicio `data_pipeline`
> (ver [Cómo ejecutar](#-cómo-ejecutar)). El volumen `db_data` persiste los datos entre arranques.

---

## 🗂️ Estructura del repositorio

```
TFM-IA-DATA/
├── docker-compose.yaml          # Orquesta la BD y el pipeline de datos
├── .env.example                 # Plantilla de variables de entorno (copiar a .env)
├── .gitignore                   # Ignora .env, __pycache__ y el CSV de crédito (1,1 GB)
│
├── 01_DataBase/                 # Definición de la base de datos
│   ├── Dockerfile               # Imagen postgres:17-alpine + init.sql
│   ├── init.sql                 # ✅ Esquema ACTIVO (schema + tablas raw_*)
│   └── ignore.sql               # ⚠️ Diseño alternativo NO usado (borrador/scratch)
│
├── 02_Scripts/                  # Pipeline de datos (Python)
│   ├── Dockerfile               # Imagen python:3.11-alpine
│   ├── requirements.txt         # kaggle, pandas, sqlalchemy, psycopg2-binary
│   ├── download_data.py         # Descarga el dataset de fútbol desde Kaggle (opcional)
│   ├── ingest_data.py           # Ingesta del tema fútbol (premier_league)
│   ├── ingest_credit_data.py    # Ingesta del tema crédito (impago_credito) vía COPY
│   └── how_to_ingest_data/
│       └── football-match-prediction.ipynb   # Notebook de referencia (modelado)
│
├── 03_dbt/                      # Proyecto dbt (transformación — dbt-postgres)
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
└── data/                        # Datos (montado como volumen en el pipeline)
    └── raw/
        ├── Dataset-Explanation.txt   # Diccionario de columnas (football-data.co.uk)
        ├── File_description.txt
        └── Datasets/                 # Cada subcarpeta = un tema/fuente distinto
            ├── premier_league/       # Tema 1: English Premier League
            │   ├── 2000-01.csv ... 2021-2022.csv   # 22 temporadas EPL
            │   ├── EPLStandings.csv                # Clasificaciones históricas (2000–2016)
            │   ├── final_dataset.csv               # Dataset preprocesado (NO ingerido)
            │   └── test_set.csv                    # Conjunto de test (NO ingerido)
            └── impago_credito/       # Tema 2: riesgo de impago de crédito
                ├── df_completo_cr.csv          # ⚠️ 1,1 GB · GITIGNORED (no está en el repo)
                └── ExplicacionVariables.csv    # Diccionario de variables (sí en el repo)
```

> Los datasets se organizan por tema en subcarpetas de `Datasets/` (p. ej. `premier_league/`,
> `impago_credito/`). Para añadir datos de otra temática, crea una subcarpeta nueva al mismo nivel.

> ⚠️ **`df_completo_cr.csv` (1,1 GB) está en `.gitignore`** porque supera el límite de 100 MB de
> GitHub. No viaja con el repo: hay que obtenerlo por otra vía y colocarlo en `impago_credito/`.
> Si no está presente, la ingesta lo salta sin fallar (el resto se carga igual).

---

## 🧱 Modelo de datos

Todos los esquemas y tablas se definen en `01_DataBase/init.sql`.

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

### Tema crédito — esquema **`raw_credit_data`** + **`metadatos`**

#### Tabla `raw_credit_data.raw_loans`
Un registro por préstamo. **38 columnas, todas `TEXT`** (capa *raw*): el CSV trae porcentajes con
`%`, unidades de texto (`"36 meses"`, `"10+ años"`), fechas `dd/mm/aaaa` y campos vacíos; el
tipado/limpieza se deja para una capa posterior. Cargada desde `df_completo_cr.csv` (~3,37 M filas)
mediante `COPY` (rápido y sin cargar el fichero en memoria).

#### Tabla `metadatos.diccionario_impago_credito`
Diccionario de datos: una fila por variable (`nombre`, `explicacion`). Cargada desde
`ExplicacionVariables.csv`. Sirve para consultar el significado de cada columna desde SQL.

> ⚠️ El fichero `01_DataBase/ignore.sql` contiene un **diseño alternativo** de `raw_matches`
> (con tipos `INT`/`DATE`/`NUMERIC` y columnas de cuotas Bet365) que **no se está usando**.
> El esquema vigente es el de `init.sql`. Conviene decidir si se promueve ese diseño o se elimina.

---

## 🧮 Capa de transformación (dbt)

El proyecto dbt vive en `03_dbt/` y transforma los datos crudos del tema crédito en capas limpias
listas para análisis y modelado. Usa el perfil `dbt-postgres` y se conecta a la misma BD que el
pipeline de ingesta.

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

## 📥 Datasets descargados (en `data/raw/Datasets/premier_league/`)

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

`docker-compose.yaml` define dos servicios:

1. **`db`** — PostgreSQL 17 (alpine). Ejecuta `init.sql` al inicializarse y expone el puerto
   `${POSTGRES_PORT:-5432}`. Persiste datos en el volumen `db_data`. Tiene *healthcheck*.
2. **`data_pipeline`** — Contenedor Python que espera a que la BD esté *healthy* y ejecuta
   `python ingest_data.py && python ingest_credit_data.py`:
   - **`ingest_data.py`** (fútbol): CSV de temporada → `raw_matches`, `EPLStandings.csv` →
     `raw_standings`. Usa `append`; los duplicados (por la PK) se ignoran con un warning.
   - **`ingest_credit_data.py`** (crédito): `df_completo_cr.csv` → `raw_loans` y
     `ExplicacionVariables.csv` → `diccionario_impago_credito`, vía `COPY` (hace `TRUNCATE` y
     recarga, así que es idempotente). Si el CSV grande no está, **lo salta** sin fallar.

3. **`dbt`** — Contenedor dbt-postgres que espera a que `data_pipeline` termine correctamente
   (`depends_on: data_pipeline: condition: service_completed_successfully`) y ejecuta
   `dbt deps && dbt build` (compila modelos + tests):
   - Construye las **vistas** de `staging_credit` (`stg_credit__loans`,
     `int_credit__loans_enriched`) y las **tablas** de `marts_credit` (`fct_loans`,
     `agg_perfil_numericas`, `agg_distribucion_numericas`, `agg_distribucion_categoricas`).
   - Ejecuta los tests dbt definidos (unique/not_null en `loan_id`, valores aceptados en
     `es_impago`, rangos válidos en `tipo_interes` y `plazo_prestamo_meses`, etc.).
   - Flujo completo con `docker compose up`: **db → data_pipeline → dbt → marts listos**.

Además existe un servicio **opcional**:

4. **`data_download`** — Descarga los datos desde Kaggle (`python download_data.py`). Está bajo
   el *profile* `download`, por lo que **NO se ejecuta** con `docker compose up`. Los CSV ya están
   versionados en el repo, así que solo hace falta ejecutarlo manualmente para **refrescar** los
   datos desde la fuente (ver más abajo).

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
                (SELECT COUNT(*) FROM metadatos.diccionario_impago_credito) AS variables;"
   ```

4. **Apagar:**
   ```bash
   docker compose down          # conserva los datos (volumen db_data)
   docker compose down -v       # elimina también los datos
   ```

---

## 🛣️ Próximos pasos (pendientes)

- [x] Capa de **transformación/limpieza — crédito**: tipado, parseo de `%`, unidades como
      `"36 meses"`, fechas `dd/mm/aaaa`, vacíos → NULL (implementado en `03_dbt/`).
- [ ] Capa de **transformación/limpieza — fútbol**: tipado, normalización de equipos/fechas.
- [ ] Decidir el destino de `final_dataset.csv` / `test_set.csv` (¿tabla *processed*?).
- [ ] Resolver el esquema duplicado: promover o eliminar `01_DataBase/ignore.sql`.
- [ ] Integrar el notebook `football-match-prediction.ipynb` como flujo de modelado reproducible.
- [ ] Entrenamiento de modelos: predicción de resultados de fútbol (1X2) y de impago de crédito.
- [ ] Exposición de los modelos (API / servicio de inferencia).

---

## 🛠️ Stack tecnológico

- **Base de datos:** PostgreSQL 17 (Alpine)
- **Pipeline:** Python 3.11 — `pandas`, `SQLAlchemy`, `psycopg2`, `kaggle`
- **Orquestación:** Docker Compose
- **Fuentes de datos:** fútbol (Kaggle / football-data.co.uk) e impago de crédito (fichero externo)
