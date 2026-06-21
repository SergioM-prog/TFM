import os
import pandas as pd
from sqlalchemy import create_engine

CSV = "/app/datasets/paysim_fraud/paysim_clean_initial.csv"


def main() -> None:
    if not os.path.exists(CSV):
        print(f"paysim: {CSV} not found, skipping.")
        return
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "")
    db_name = os.getenv("POSTGRES_DB", "tfmsolutionsdb")
    host = "db"
    port = os.getenv("POSTGRES_PORT", "5432")
    engine = create_engine(f"postgresql://{user}:{password}@{host}:{port}/{db_name}")

    df = pd.read_csv(CSV, dtype=str, keep_default_na=False)
    df.to_sql("raw_paysim_transactions", con=engine, schema="raw_paysim_data",
              if_exists="replace", index=False, chunksize=50000, method="multi")
    print(f"paysim: ingested {len(df)} rows into raw_paysim_data.raw_paysim_transactions")


if __name__ == "__main__":
    main()
