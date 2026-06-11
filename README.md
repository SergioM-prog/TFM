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

- [ ] Capa de **transformación/limpieza**: fútbol (tipado, normalización de equipos/fechas) y
      crédito (parsear `%`, unidades como `"36 meses"`, fechas `dd/mm/aaaa`, vacíos → tipos reales).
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
