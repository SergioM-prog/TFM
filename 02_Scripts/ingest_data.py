import os
import glob
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert


def _insert_ignore_duplicates(table, conn, keys, data_iter):
    """`method` para pandas.to_sql: INSERT ... ON CONFLICT DO NOTHING.

    El volumen db_data persiste entre `docker compose up`, así que en cada
    re-ejecución las filas ya existen y un INSERT normal viola la PRIMARY KEY.
    Eso hace que PostgreSQL registre en el log la sentencia entera que falla
    (el volcado gigante de VALUES). Con ON CONFLICT DO NOTHING la inserción es
    idempotente: no se lanza error ni se ensucia el log.
    """
    rows = [dict(zip(keys, row)) for row in data_iter]
    if not rows:
        return 0
    stmt = insert(table.table).values(rows).on_conflict_do_nothing()
    result = conn.execute(stmt)
    return result.rowcount


def ingest_pipeline():
    # Database connection parameters
    user = os.getenv("POSTGRES_USER", "admin")
    password = os.getenv("POSTGRES_PASSWORD", "")
    db_name = os.getenv("POSTGRES_DB", "tfmsolutionsdb")
    host = "db"     # This should match the service name in docker-compose.yml
    port = os.getenv("POSTGRES_PORT", "5432")

    engine = create_engine(f"postgresql://{user}:{password}@{host}:{port}/{db_name}")
    raw_data_path = "/app/data/raw/Datasets/premier_league"
    
    # 1. PROCESS SEASON DATA
    # Find all CSV files for seasons data under the theme directory (recursive,
    # so it works whether the CSVs sit directly in the folder or in a subfolder).
    season_files = glob.glob(os.path.join(raw_data_path, "**", "20*.csv"), recursive=True)

    # Ingest each CSV file into the database
    for file in season_files:
        filename = os.path.basename(file)
        season_name = os.path.splitext(filename)[0]     # Extract season name from filename
        print(f"Ingesting raw {season_name} season data from: {filename}")
        
        df = pd.read_csv(file, encoding='unicode_escape')
        df.columns = [col.lower() for col in df.columns]

        # Rename some columns to unmatch SQL reserved keywords and to match the database schema
        if 'date' in df.columns:
            df.rename(columns={'date': 'match_date'}, inplace=True)
        if 'time' in df.columns:
            df.rename(columns={'time': 'match_time'}, inplace=True)
        if 'hs' in df.columns:
            df.rename(columns={'hs': 'h_shot'}, inplace=True)
        if 'as' in df.columns:
            df.rename(columns={'as': 'a_shot'}, inplace=True)
        
        df['season'] = season_name  # Add a season column to identify the season for each match
        
        columns_to_keep = [
            'season', 'div', 'match_date', 'match_time', 'hometeam', 'awayteam',
            'fthg', 'ftag', 'ftr', 'hthg', 'htag', 'htr', 'referee',
            'h_shot', 'a_shot', 'hst', 'ast', 'hf', 'af', 'hc', 'ac', 'hy', 'ay', 'hr', 'ar'
        ]
        
        # Filter the DataFrame to keep only the columns that are in the database schema
        df_filtered = df[[col for col in columns_to_keep if col in df.columns]].copy()

        try:
            df_filtered.to_sql(
                name="raw_matches",
                con=engine,
                schema="raw_football_data",
                if_exists="append",
                index=False,
                method=_insert_ignore_duplicates,
            )
            print(f"{season_name} season data ingested successfully: {filename}")
        except Exception as e:
            print(f"Warning in {filename}: could not ingest ({e}).")

    # 2. PROCESS HISTORICAL STANDINGS DATA
    standings_matches = glob.glob(os.path.join(raw_data_path, "**", "EPLStandings.csv"), recursive=True)
    standings_path = standings_matches[0] if standings_matches else os.path.join(raw_data_path, "EPLStandings.csv")
    standings_filename = os.path.basename(standings_path)
    if os.path.exists(standings_path):
        print(f"Ingesting historical standings data: {standings_filename}")
        df_standings = pd.read_csv(standings_path)
        df_standings.columns = [col.lower() for col in df_standings.columns]
        try:
            df_standings.to_sql(
                name="raw_standings",
                con=engine,
                schema="raw_football_data",
                if_exists="append",
                index=False
            )
            print("Historical standings data ingested successfully.")
        except Exception as e:
            print(f"Unable to ingest {standings_filename}: {e}")

if __name__ == "__main__":
    ingest_pipeline()