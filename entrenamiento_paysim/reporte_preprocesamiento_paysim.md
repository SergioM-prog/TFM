# Reporte de preprocesamiento inicial - PaySim

Dataset limpio utilizado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_paysim/paysim_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T15:55:02.989932+00:00`

## Definicion del problema

- Variable objetivo: `isFraud`
- Variables predictoras: `step, type, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest`

## Variables por tipo

- Numericas: `step, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest`
- Categoricas: `type`

## Split train/test

- Estrategia: `train_test_split` estratificado por `isFraud`
- `test_size`: 0.2
- `random_state`: 42
- `stratify`: `y`

| Conjunto | Filas | Columnas X | % fraude |
| --- | ---: | ---: | ---: |
| Train | 5.090.096 | 7 | 0,129074% |
| Test | 1.272.524 | 7 | 0,129113% |

La estratificacion mantiene la distribucion de fraude: True.

## Pipeline

Componentes:

1. `ColumnTransformer`
2. `StandardScaler` para variables numericas
3. `OneHotEncoder(handle_unknown="ignore")` para `type`
4. `Pipeline` de scikit-learn con el preprocesador

El preprocesador se ajusta solo con `X_train` para evitar leakage desde test.

## Features finales tras One-Hot Encoding

- Numero de features originales en X: 7
- Numero de features transformadas: 11

1. `numeric__step`
2. `numeric__amount`
3. `numeric__oldbalanceOrg`
4. `numeric__newbalanceOrig`
5. `numeric__oldbalanceDest`
6. `numeric__newbalanceDest`
7. `categorical__type_CASH_IN`
8. `categorical__type_CASH_OUT`
9. `categorical__type_DEBIT`
10. `categorical__type_PAYMENT`
11. `categorical__type_TRANSFER`

## Exclusiones confirmadas

- `isFraud` queda fuera de `X` y se usa solo como `y`.
- `nameOrig` no esta en el dataset limpio ni en `X`.
- `nameDest` no esta en el dataset limpio ni en `X`.
- `isFlaggedFraud` no esta en el dataset limpio ni en `X`.

## Riesgos de leakage documentados

- `StandardScaler` y `OneHotEncoder` deben ajustarse solo con train. Este script ya lo hace.
- `isFlaggedFraud` permanece excluida por posible leakage operacional.
- Los identificadores eliminados no deben reintroducirse con encodings calculados sobre todo el dataset.
- Aunque este paso usa split estratificado por requisito, para una evaluacion de despliegue podria compararse despues con un split temporal por `step`.

## Estado final

El pipeline esta listo para usarse como primer paso de entrenamiento de Logistic Regression, Random Forest o XGBoost, agregando el estimador al final del `Pipeline`.
