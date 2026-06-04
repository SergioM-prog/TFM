from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, Integer, Float, Text

# Cargar dataset
df = pd.read_csv(Path(__file__).parent / 'WA_Fn-UseC_-Telco-Customer-Churn.csv')

# Eliminar columna innecesaria
df = df.drop('customerID', axis=1)

# Convertir a número TotalCharges
df['TotalCharges'] = pd.to_numeric(df['TotalCharges'], errors='coerce')

# Eliminar filas con TotalCharges nulo
df = df.dropna(subset=['TotalCharges'])

# Convertir columnas Yes/No a 0/1
df = df.replace({'Yes': 1, 'No': 0})

# Guardar CSV limpio
df.to_csv(Path(__file__).parent / 'data.csv', index=False)

# Exportar a SQLite
dtype_map = {
    'gender': Text(), 'SeniorCitizen': Integer(), 'Partner': Integer(),
    'Dependents': Integer(), 'tenure': Integer(), 'PhoneService': Integer(),
    'MultipleLines': Text(), 'InternetService': Text(), 'OnlineSecurity': Text(),
    'OnlineBackup': Text(), 'DeviceProtection': Text(), 'TechSupport': Text(),
    'StreamingTV': Text(), 'StreamingMovies': Text(), 'Contract': Text(),
    'PaperlessBilling': Integer(), 'PaymentMethod': Text(),
    'MonthlyCharges': Float(), 'TotalCharges': Float(), 'Churn': Integer(),
}

DB_PATH = Path(__file__).parent / 'telco.db'
engine = create_engine(f'sqlite:///{DB_PATH}')

with engine.begin() as conn:
    df.to_sql('telco_customers', con=conn, if_exists='replace',
            index=False, dtype=dtype_map, chunksize=500)