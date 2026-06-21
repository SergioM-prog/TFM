# Reporte de preprocesamiento inicial - Telco Customer Churn

Dataset limpio utilizado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T16:14:18.722626+00:00`

## Definicion del problema

- Variable objetivo: `Churn`
- Codificacion de target: `No -> 0`, `Yes -> 1`
- Variables predictoras: `gender, SeniorCitizen, Partner, Dependents, tenure, PhoneService, MultipleLines, InternetService, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies, Contract, PaperlessBilling, PaymentMethod, MonthlyCharges, TotalCharges`
- Variables excluidas de `X`: `customerID`, `Churn`

## Variables por tipo

- Numericas: `tenure, MonthlyCharges, TotalCharges`
- Categoricas: `SeniorCitizen, gender, Partner, Dependents, PhoneService, MultipleLines, InternetService, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies, Contract, PaperlessBilling, PaymentMethod`

## Split train/test

- Estrategia: `train_test_split` estratificado por `Churn`
- `test_size`: 0.2
- `random_state`: 42
- `stratify`: `y`

| Conjunto | Filas | Columnas X | % churn positivo |
| --- | ---: | ---: | ---: |
| Train | 5,634 | 19 | 26,535321% |
| Test | 1,409 | 19 | 26,543648% |

La estratificacion mantiene la distribucion de churn positivo: True.

## Pipeline

Componentes:

1. `ColumnTransformer`
2. `StandardScaler` para variables numericas
3. `OneHotEncoder(handle_unknown="ignore")` para variables categoricas
4. `Pipeline` de scikit-learn con el preprocesador

El preprocesador se ajusta solo con `X_train` para evitar leakage desde test.

## Features finales tras One-Hot Encoding

- Numero de features originales en X: 19
- Numero de features transformadas: 46

1. `tenure`
2. `MonthlyCharges`
3. `TotalCharges`
4. `SeniorCitizen_0`
5. `SeniorCitizen_1`
6. `gender_Female`
7. `gender_Male`
8. `Partner_No`
9. `Partner_Yes`
10. `Dependents_No`
11. `Dependents_Yes`
12. `PhoneService_No`
13. `PhoneService_Yes`
14. `MultipleLines_No`
15. `MultipleLines_No phone service`
16. `MultipleLines_Yes`
17. `InternetService_DSL`
18. `InternetService_Fiber optic`
19. `InternetService_No`
20. `OnlineSecurity_No`
21. `OnlineSecurity_No internet service`
22. `OnlineSecurity_Yes`
23. `OnlineBackup_No`
24. `OnlineBackup_No internet service`
25. `OnlineBackup_Yes`
26. `DeviceProtection_No`
27. `DeviceProtection_No internet service`
28. `DeviceProtection_Yes`
29. `TechSupport_No`
30. `TechSupport_No internet service`
31. `TechSupport_Yes`
32. `StreamingTV_No`
33. `StreamingTV_No internet service`
34. `StreamingTV_Yes`
35. `StreamingMovies_No`
36. `StreamingMovies_No internet service`
37. `StreamingMovies_Yes`
38. `Contract_Month-to-month`
39. `Contract_One year`
40. `Contract_Two year`
41. `PaperlessBilling_No`
42. `PaperlessBilling_Yes`
43. `PaymentMethod_Bank transfer (automatic)`
44. `PaymentMethod_Credit card (automatic)`
45. `PaymentMethod_Electronic check`
46. `PaymentMethod_Mailed check`

## Prevencion de data leakage

- `Churn` queda fuera de `X` y se usa solo como `y`.
- `customerID` queda excluida por ser identificador unico del cliente.
- `StandardScaler` y `OneHotEncoder` deben ajustarse solo con train. Este script ya lo hace.
- No se aplica oversampling, undersampling ni seleccion de variables usando el conjunto de test.

## Estado final

El preprocesador queda definido para usarse como primer paso de los modelos de clasificacion: Logistic Regression, Random Forest y Gradient Boosting.
