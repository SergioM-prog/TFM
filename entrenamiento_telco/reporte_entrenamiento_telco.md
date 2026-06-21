# Reporte de entrenamiento inicial - Telco Customer Churn

Dataset: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T16:14:18.722621+00:00`

## Variables

- Target: `Churn`
- Codificacion de target: `No -> 0`, `Yes -> 1`
- Features: `gender, SeniorCitizen, Partner, Dependents, tenure, PhoneService, MultipleLines, InternetService, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies, Contract, PaperlessBilling, PaymentMethod, MonthlyCharges, TotalCharges`
- Numericas: `tenure, MonthlyCharges, TotalCharges`
- Categoricas: `SeniorCitizen, gender, Partner, Dependents, PhoneService, MultipleLines, InternetService, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies, Contract, PaperlessBilling, PaymentMethod`
- Excluidas: `customerID`, `Churn`

## Split

- `test_size`: 0.2
- `random_state`: 42
- `stratify`: `y`
- Train: 5,634 filas
- Test: 1,409 filas

## Modelos evaluados

- Logistic Regression
- Random Forest
- Gradient Boosting

Nota de reconstruccion: la Regresion Logistica se cargo desde el `.joblib` ya existente. Random Forest y Gradient Boosting se reejecutaron con el mismo split, variables y `random_state` porque sus metricas no estaban persistidas en artefactos previos.

## Tabla comparativa

| Modelo | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 0.805536 | 0.657233 | 0.558824 | 0.604046 | 0.842034 |
| Gradient Boosting | 0.802697 | 0.665517 | 0.516043 | 0.581325 | 0.843309 |
| Random Forest | 0.781405 | 0.612245 | 0.481283 | 0.538922 | 0.819918 |

## Resultados detallados

### Logistic Regression

- Accuracy: 0.805536
- Precision: 0.657233
- Recall: 0.558824
- F1: 0.604046
- ROC-AUC: 0.842034
- Matriz de confusion (`[[TN, FP], [FN, TP]]`): `[[926, 109], [165, 209]]`

Classification report:

```text
              precision    recall  f1-score   support

          No   0.848763  0.894686  0.871119      1035
         Yes   0.657233  0.558824  0.604046       374

    accuracy                       0.805536      1409
   macro avg   0.752998  0.726755  0.737583      1409
weighted avg   0.797924  0.805536  0.800228      1409

```
### Gradient Boosting

- Accuracy: 0.802697
- Precision: 0.665517
- Recall: 0.516043
- F1: 0.581325
- ROC-AUC: 0.843309
- Matriz de confusion (`[[TN, FP], [FN, TP]]`): `[[938, 97], [181, 193]]`

Classification report:

```text
              precision    recall  f1-score   support

          No   0.838248  0.906280  0.870938      1035
         Yes   0.665517  0.516043  0.581325       374

    accuracy                       0.802697      1409
   macro avg   0.751883  0.711161  0.726132      1409
weighted avg   0.792399  0.802697  0.794064      1409

```
### Random Forest

- Accuracy: 0.781405
- Precision: 0.612245
- Recall: 0.481283
- F1: 0.538922
- ROC-AUC: 0.819918
- Matriz de confusion (`[[TN, FP], [FN, TP]]`): `[[921, 114], [194, 180]]`

Classification report:

```text
              precision    recall  f1-score   support

          No   0.826009  0.889855  0.856744      1035
         Yes   0.612245  0.481283  0.538922       374

    accuracy                       0.781405      1409
   macro avg   0.719127  0.685569  0.697833      1409
weighted avg   0.769268  0.781405  0.772383      1409

```

## Mejor modelo

- Modelo seleccionado: `Logistic Regression`
- Criterio: mayor F1, usando ROC-AUC y Recall como desempate.
- Justificacion: en churn interesa identificar clientes con probabilidad de baja sin degradar excesivamente la precision; F1 equilibra precision y recall para la clase positiva.
- Archivo del modelo guardado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/best_churn_model.joblib`

## Resumen MLOps

### Riesgos de leakage

- `customerID` se excluye del entrenamiento por ser identificador.
- `Churn` solo se usa como variable objetivo.
- El preprocesador se ajusta dentro del `Pipeline`, evitando ajustar `StandardScaler` u `OneHotEncoder` con el conjunto de test.

### Limitaciones del dataset

- Dataset historico y acotado a una muestra de clientes Telco.
- No incluye costes de retencion, valor de vida del cliente ni temporalidad transaccional detallada.
- Las categorias reflejan el catalogo del dataset original y pueden cambiar en produccion.

### Limitaciones del modelo

- El umbral operativo base es 0.5; se ha generado una fase complementaria de optimizacion de umbral en `reporte_validacion_umbral_telco.md`.
- No hay calibracion explicita de probabilidades.
- La validacion temporal no puede reconstruirse porque el dataset no contiene una fecha de evento o snapshot. Como mejora de robustez, se ha generado validacion cruzada estratificada en train.

### Decisiones de diseno tomadas

- Mantener todas las variables de negocio excepto `customerID`.
- Convertir `TotalCharges` a numerica y tratar vacios con `0.0` cuando `tenure = 0`.
- Usar `StandardScaler` para numericas y `OneHotEncoder` para categoricas.
- Seleccionar el modelo por F1, con ROC-AUC y Recall como soporte.

### Compatibilidad con Vertex AI

- El modelo final es un `Pipeline` serializado con `joblib`, por lo que encapsula preprocesamiento y clasificador.
- La entrada esperada conserva el esquema tabular de Telco sin `customerID` ni `Churn` para prediccion.
- Para despliegue, debe versionarse junto con dependencias de scikit-learn y el contrato de entrada.

### Artefactos generados

- `informe_exploracion_telco.md`
- `informe_exploracion_telco.json`
- `limpieza_telco.py`
- `reporte_limpieza_telco.md`
- `reporte_limpieza_telco.json`
- `preprocesamiento_telco.py`
- `reporte_preprocesamiento_telco.md`
- `reporte_preprocesamiento_telco.json`
- `entrenamiento_modelos_telco.py`
- `reporte_entrenamiento_telco.md`
- `reporte_entrenamiento_telco.json`
- `optimizacion_umbral_validacion_telco.py`
- `reporte_validacion_umbral_telco.md`
- `reporte_validacion_umbral_telco.json`
- `telco_threshold_config.json`
- `best_churn_model.joblib`

### Pasos futuros recomendados

1. Revisar el umbral recomendado con una matriz real de costes de retencion.
2. Evaluar calibracion de probabilidades.
3. Incorporar particion temporal si en el futuro se dispone de fechas.
4. Monitorizar drift de categorias y distribuciones de cargos en produccion.
5. Preparar un contrato de inferencia para Vertex AI con validacion de esquema.

## Fase complementaria: validacion cruzada y umbral

Se genero una fase adicional para robustecer la evaluacion sin redisenar el pipeline:

- Reporte: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/reporte_validacion_umbral_telco.md`
- JSON: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/reporte_validacion_umbral_telco.json`
- Configuracion de umbral: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_threshold_config.json`

Resultado principal:

- Umbral recomendado: `0.32`
- F1 en test con umbral 0.50: `0.604046`
- F1 en test con umbral 0.32: `0.616253`
- Recall en test con umbral 0.50: `0.558824`
- Recall en test con umbral 0.32: `0.729947`

El umbral se selecciono usando predicciones out-of-fold de train y se evaluo despues en test, evitando seleccionar el umbral con informacion del conjunto de prueba.
