import pandas as pd
from sqlalchemy import create_engine

# Cargar dataset en variable DataFrame df
df = pd.read_csv('WA_Fn-UseC_-Telco-Customer-Churn.csv')

# Limpieza de datos

# Eliminar columna innecesaria
df = df.drop('customerID', axis=1)

# Convertir a numero el TotalCharges
df['TotalCharges'] = pd.to_numeric(df['TotalCharges'], errors='coerce')

# Eliminar filas que esten con el valor de TotalCharges a 0
df = df.dropna(subset=['TotalCharges'])

# Convertir columnas categorizables a 0 / 1
df = df.replace({'Yes': 1, 'No': 0})

# Guardar dataset "limpio"
df.to_csv('data.csv', index=False)

engine = create_engine('sqlite:///telco.db')
df.to_sql('data', con=engine, if_exists='replace', index=False)