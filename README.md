# TFM-IA-DATA

Proyecto de TFM para la predicción de resultados de partidos de fútbol (English Premier League)
a partir de datos históricos. Este repositorio cubre, por ahora, la **capa de datos**:
base de datos PostgreSQL + pipeline de descarga e ingesta de datasets, todo orquestado con Docker.

---

## 📊 Estado actual del proyecto

| Componente | Estado | Detalle |
|---|---|---|
| Esquema de base de datos (`raw_football_data`) | ✅ Definido | Tablas `raw_matches` y `raw_standings` (`01_DataBase/init.sql`) |
| Script de descarga (Kaggle) | ✅ Implementado | `02_Scripts/download_data.py` |
| Script de ingesta a PostgreSQL | ✅ Implementado | `02_Scripts/ingest_data.py` |
| Orquestación Docker | ✅ Implementada | `docker-compose.yaml` (servicios `db` + `data_pipeline`) |
| Datasets descargados en local | ✅ Presentes | 22 temporadas EPL + standings (ver más abajo) |
| **Base de datos desplegada/cargada** | ⏳ **Bajo demanda** | Se levanta al ejecutar `docker compose up`; no hay contenedor activo de forma permanente |
| Notebook de modelado/EDA | 🔎 Referencia | `02_Scripts/how_to_ingest_data/football-match-prediction.ipynb` (material de apoyo, aún no integrado) |
| Modelo de predicción / API | ❌ Pendiente | No iniciado |

> **Nota:** la carga de datos en la BD ocurre cuando se ejecuta el servicio `data_pipeline`
> (ver [Cómo ejecutar](#-cómo-ejecutar)). El volumen `db_data` persiste los datos entre arranques.

---

## 🗂️ Estructura del repositorio

```
TFM-IA-DATA/
├── docker-compose.yaml          # Orquesta la BD y el pipeline de datos
├── .env.example                 # Plantilla de variables de entorno (copiar a .env)
├── .gitignore                   # Ignora .env
│
├── 01_DataBase/                 # Definición de la base de datos
│   ├── Dockerfile               # Imagen postgres:17-alpine + init.sql
│   ├── init.sql                 # ✅ Esquema ACTIVO (schema + tablas raw_*)
│   └── ignore.sql               # ⚠️ Diseño alternativo NO usado (borrador/scratch)
│
├── 02_Scripts/                  # Pipeline de datos (Python)
│   ├── Dockerfile               # Imagen python:3.11-alpine
│   ├── requirements.txt         # kaggle, pandas, sqlalchemy, psycopg2-binary
│   ├── download_data.py         # Descarga el dataset desde Kaggle
│   ├── ingest_data.py           # Lee los CSV e inserta en PostgreSQL
│   └── how_to_ingest_data/
│       └── football-match-prediction.ipynb   # Notebook de referencia (modelado)
│
└── data/                        # Datos (montado como volumen en el pipeline)
    └── raw/                      # Datos crudos descargados de Kaggle
        ├── Dataset-Explanation.txt   # Diccionario de columnas (football-data.co.uk)
        ├── File_description.txt
        └── Datasets/                 # Cada subcarpeta = un tema/fuente distinto
            └── premier_league/       # Datos de la English Premier League
                ├── 2000-01.csv ... 2021-2022.csv   # 22 temporadas EPL
                ├── EPLStandings.csv                # Clasificaciones históricas (2000–2016)
                ├── final_dataset.csv               # Dataset preprocesado (NO ingerido)
                └── test_set.csv                    # Conjunto de test (NO ingerido)
```

> Los datasets se organizan por tema en subcarpetas de `Datasets/` (p. ej. `premier_league/`).
> Para añadir datos de otra temática, crea una subcarpeta nueva al mismo nivel y así no se mezclan.

---

## 🧱 Modelo de datos

Esquema PostgreSQL: **`raw_football_data`** (definido en `01_DataBase/init.sql`).

### Tabla `raw_matches`
Un registro por partido. Todas las columnas se almacenan como `VARCHAR` (capa *raw*, sin
tipado ni limpieza todavía).

- **Clave primaria:** `(season, match_date, hometeam, awayteam)`
- **Identificación:** `season`, `div`, `match_date`, `match_time`, `hometeam`, `awayteam`
- **Resultados:** `fthg`, `ftag`, `ftr` (final) y `hthg`, `htag`, `htr` (descanso)
- **Estadísticas:** `referee`, `h_shot`/`a_shot` (tiros), `hst`/`ast` (a puerta),
  `hf`/`af` (faltas), `hc`/`ac` (córners), `hy`/`ay` (amarillas), `hr`/`ar` (rojas)
- **Metadato:** `extracted_at` (timestamp de ingesta)

### Tabla `raw_standings`
Clasificación histórica por equipo, con una columna por año (`"2000"` … `"2016"`).
Cargada desde `EPLStandings.csv`.

> ⚠️ El fichero `01_DataBase/ignore.sql` contiene un **diseño alternativo** de `raw_matches`
> (con tipos `INT`/`DATE`/`NUMERIC` y columnas de cuotas Bet365) que **no se está usando**.
> El esquema vigente es el de `init.sql`. Conviene decidir si se promueve ese diseño o se elimina.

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
   `python ingest_data.py`: lee los CSV de temporada → `raw_matches` y `EPLStandings.csv` →
   `raw_standings`. Las inserciones usan `if_exists="append"`; los duplicados (por la PK) se
   ignoran con un warning.

Además existe un servicio **opcional**:

3. **`data_download`** — Descarga los datos desde Kaggle (`python download_data.py`). Está bajo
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
   Variables necesarias:
   ```
   POSTGRES_DB=...
   POSTGRES_USER=...
   POSTGRES_PASSWORD=...
   POSTGRES_HOST=db
   POSTGRES_PORT=5432
   KAGGLE_USERNAME=tu_usuario_de_kaggle
   KAGGLE_KEY=tu_token_secreto_de_kaggle
   ```
   > `.env` está en `.gitignore` y **no se sube** al repositorio.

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
   docker exec -it postgresdb_container psql -U <POSTGRES_USER> -d <POSTGRES_DB> \
     -c "SELECT season, COUNT(*) FROM raw_football_data.raw_matches GROUP BY season ORDER BY season;"
   ```

4. **Apagar:**
   ```bash
   docker compose down          # conserva los datos (volumen db_data)
   docker compose down -v       # elimina también los datos
   ```

---

## 🛣️ Próximos pasos (pendientes)

- [ ] Capa de **transformación/limpieza** (tipado de columnas, normalización de equipos/fechas).
- [ ] Decidir el destino de `final_dataset.csv` / `test_set.csv` (¿tabla *processed*?).
- [ ] Resolver el esquema duplicado: promover o eliminar `01_DataBase/ignore.sql`.
- [ ] Integrar el notebook `football-match-prediction.ipynb` como flujo de modelado reproducible.
- [ ] Entrenamiento del **modelo de predicción** de resultados (1X2).
- [ ] Exposición del modelo (API / servicio de inferencia).

---

## 🛠️ Stack tecnológico

- **Base de datos:** PostgreSQL 17 (Alpine)
- **Pipeline:** Python 3.11 — `pandas`, `SQLAlchemy`, `psycopg2`, `kaggle`
- **Orquestación:** Docker Compose
- **Fuente de datos:** Kaggle / football-data.co.uk
