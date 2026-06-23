import pandas as pd
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import joblib

# Cargar dataset crudo o limpio
path = Path('/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/WA_Fn-UseC_-Telco-Customer-Churn.csv')
df = pd.read_csv(path)

# 1) Normalizar cadenas: eliminar espacios blancos alrededor de valores de texto
string_cols = df.select_dtypes(include=['object', 'string']).columns
df[string_cols] = df[string_cols].apply(lambda col: col.astype('string').str.strip())

# 2) Corregir TotalCharges que está guardado como texto y tratar valores vacíos
missing_totalcharges = df['TotalCharges'].str.strip() == ''
print('TotalCharges blank count before conversion:', missing_totalcharges.sum())

df['TotalCharges'] = pd.to_numeric(df['TotalCharges'], errors='coerce')

invalid_totalcharges = df['TotalCharges'].isna()
print('TotalCharges NaN after coercion:', invalid_totalcharges.sum())

# Justificación: los registros con tenure=0 no tienen cargos acumulados aún
zero_charge_mask = invalid_totalcharges & (df['tenure'] == 0)
df.loc[zero_charge_mask, 'TotalCharges'] = 0.0

remaining_nans = df['TotalCharges'].isna().sum()
print('TotalCharges NaN remaining after fill:', remaining_nans)

# 3) Eliminar duplicados si existen
duplicated_rows = df.duplicated().sum()
print('Duplicated rows before drop:', duplicated_rows)
if duplicated_rows > 0:
    df = df.drop_duplicates().reset_index(drop=True)

# 4) Guardar dataset limpio
clean_path = Path('/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_clean_initial.csv')
df.to_csv(clean_path, index=False)
print('Cleaned dataset saved to:', clean_path)

# 5) Definición de variable objetivo y predictoras
X = df.drop(columns=['customerID', 'Churn'])
y = df['Churn'].map({'No': 0, 'Yes': 1})

# 6) Identificación de variables numéricas y categóricas
numeric_features = ['tenure', 'MonthlyCharges', 'TotalCharges']
categorical_features = [
    'SeniorCitizen',
    'gender',
    'Partner',
    'Dependents',
    'PhoneService',
    'MultipleLines',
    'InternetService',
    'OnlineSecurity',
    'OnlineBackup',
    'DeviceProtection',
    'TechSupport',
    'StreamingTV',
    'StreamingMovies',
    'Contract',
    'PaperlessBilling',
    'PaymentMethod',
]

print('\nVariable objetivo (y): Churn')
print('Variables predictoras (X):', X.columns.tolist())
print('Variables numéricas:', numeric_features)
print('Variables categóricas:', categorical_features)

# 7) Construcción del pipeline de preprocesamiento
numeric_transformer = Pipeline(
    steps=[('scaler', StandardScaler())]
)

categorical_transformer = Pipeline(
    steps=[('onehot', OneHotEncoder(handle_unknown='ignore', sparse_output=False))]
)

preprocessor = ColumnTransformer(
    transformers=[
        ('num', numeric_transformer, numeric_features),
        ('cat', categorical_transformer, categorical_features),
    ],
    remainder='drop',
    verbose_feature_names_out=False,
)

# 8) División train/test estratificada
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

print('\nDimensiones de los conjuntos:')
print('X_train:', X_train.shape)
print('X_test :', X_test.shape)
print('y_train:', y_train.shape)
print('y_test :', y_test.shape)

# 9) Modelos candidatos
models = {
    'Logistic Regression': LogisticRegression(max_iter=1000, random_state=42),
    'Random Forest': RandomForestClassifier(random_state=42),
}
try:
    from xgboost import XGBClassifier
    models['XGBoost'] = XGBClassifier(use_label_encoder=False, eval_metric='logloss', random_state=42)
except ImportError:
    models['Gradient Boosting'] = GradientBoostingClassifier(random_state=42)

results = []
trained_pipelines = {}

for model_name, model in models.items():
    model_pipeline = Pipeline(
        steps=[
            ('preprocessor', preprocessor),
            ('classifier', model),
        ]
    )

    model_pipeline.fit(X_train, y_train)
    y_pred = model_pipeline.predict(X_test)
    y_proba = model_pipeline.predict_proba(X_test)[:, 1]

    accuracy = accuracy_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred)
    recall = recall_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred)
    roc_auc = roc_auc_score(y_test, y_proba)
    cm = confusion_matrix(y_test, y_pred)

    print(f'\n=== Resultados para {model_name} ===')
    print(f'Accuracy : {accuracy:.4f}')
    print(f'Precision: {precision:.4f}')
    print(f'Recall   : {recall:.4f}')
    print(f'F1-score : {f1:.4f}')
    print(f'ROC-AUC  : {roc_auc:.4f}')
    print('Matriz de confusión:')
    print(cm)
    print('Classification report:')
    print(classification_report(y_test, y_pred, target_names=['No', 'Yes']))

    results.append({
        'model': model_name,
        'accuracy': accuracy,
        'precision': precision,
        'recall': recall,
        'f1': f1,
        'roc_auc': roc_auc,
    })
    trained_pipelines[model_name] = model_pipeline

# 10) Comparación de resultados
results_df = pd.DataFrame(results)
results_df = results_df.sort_values(by=['f1', 'roc_auc', 'recall'], ascending=False)
print("\n" + "="*80)
print("COMPARATIVA FINAL DE MODELOS")
print("="*80)

results_display = results_df.copy()

results_display.columns = [
    'Modelo',
    'Accuracy',
    'Precision',
    'Recall',
    'F1',
    'ROC-AUC'
]

print(results_display.to_string(index=False))
print("="*80)
print('\n=== Comparativa de modelos ===')
print(results_df.reset_index(drop=True).to_string(index=False))



# 11) Selección del mejor modelo priorizando F1, Recall y ROC-AUC
best_model_name = results_df.iloc[0]['model']
best_model_pipeline = trained_pipelines[best_model_name]
print(f'\nMejor modelo seleccionado: {best_model_name}')
print('Justificación: se prioriza F1-score y ROC-AUC para maximizar la detección de churn positivo manteniendo buena calidad global.')

# 12) Guardar el mejor modelo con joblib
model_path = Path('/Users/paolareguera/Desktop/TFM-IA-DATA/best_churn_model.joblib')
joblib.dump(best_model_pipeline, model_path)
print('Mejor modelo guardado en:', model_path)
