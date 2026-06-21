import pandas as pd
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score

# Cargar dataset limpio en variable DataFrame df
df = pd.read_csv('data.csv')

# Codificar categóricas --> quiere decir convertir las columnas de texto a numéricas
categorical_cols = df.select_dtypes(include=['object']).columns
for col in categorical_cols:
    if col != 'Churn':
        le = LabelEncoder()
        df[col] = le.fit_transform(df[col])

# Preparar las columnas categorizables
df_encoded = pd.get_dummies(df, columns=categorical_cols, drop_first=True)

# Separar X = Predictorias e Y = Objetivo
x = df.drop('Churn', axis=1)
y = df['Churn']

# División 80% entrenamiento, 20% prueba
x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.20, random_state=42, stratify=y)

# Escalado de variables,
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(x_train)
X_test_scaled = scaler.transform(x_test)

# Modelos de regresión . Uso 2
models = {
    'Linear Regression': LinearRegression(),
    'Random Forest': RandomForestRegressor(n_estimators=100, random_state=42)
}

# Para cada modelo
for name, model in models.items():
    # Entrenar los datos en X train y y train
    model.fit(X_train_scaled, y_train)
    
    # Hacer las predicciones
    y_pred = model.predict(X_test_scaled)

    # Métrica de "accuracy" se llama r2, cuando más cerca de 1 mejor
    r2 = r2_score(y_test, y_pred)
    
    print("\n "+ name + ":")
    print("\n "+ str(r2) + ":")