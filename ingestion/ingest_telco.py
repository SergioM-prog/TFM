import os
import pandas as pd
from sqlalchemy import create_engine

CSV = "/app/datasets/telco_churn/WA_Fn-UseC_-Telco-Customer-Churn.csv"


def main() -> None:
    if not os.path.exists(CSV):
        print(f"telco: {CSV} not found, skipping.")
        return
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "")
    db_name = os.getenv("POSTGRES_DB", "tfmsolutionsdb")
    host = "db"
    port = os.getenv("POSTGRES_PORT", "5432")
    engine = create_engine(f"postgresql://{user}:{password}@{host}:{port}/{db_name}")

    df = pd.read_csv(CSV, dtype=str, keep_default_na=False)
    df.to_sql("raw_telco_customers", con=engine, schema="raw_telco_data",
              if_exists="replace", index=False)
    print(f"telco: ingested {len(df)} rows into raw_telco_data.raw_telco_customers")


if __name__ == "__main__":
    main()
