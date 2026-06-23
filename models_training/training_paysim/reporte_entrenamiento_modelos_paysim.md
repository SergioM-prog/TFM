# Reporte de entrenamiento inicial - PaySim

Dataset: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_paysim/paysim_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T16:00:38.575489+00:00`

## Variables

- Target: `isFraud`
- Features: `step, type, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest`
- Numericas: `step, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest`
- Categoricas: `type`

## Split

- `test_size`: 0.2
- `random_state`: 42
- `stratify`: `y`
- Train completo: 5.090.096 filas
- Test completo: 1.272.524 filas

## Muestra de entrenamiento

Se uso una muestra controlada de entrenamiento por tiempo de ejecucion:

- Fraudes de train conservados: 6.570
- No fraude de train usado: 200.000
- Total usado para entrenar: 206.570

El test se evaluo completo. No se uso `isFlaggedFraud`, `nameOrig` ni `nameDest`.

## Tabla comparativa

| Modelo | Precision | Recall | F1 | ROC-AUC | PR-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 0.023399 | 0.951309 | 0.045674 | 0.990033 | 0.587653 |
| Random Forest | 0.097339 | 0.995131 | 0.177332 | 0.999541 | 0.926441 |
| Gradient Boosting | 0.049121 | 0.995131 | 0.093621 | 0.997569 | 0.734259 |

## Mejor modelo

- Modelo seleccionado: `Random Forest`
- Criterio: mayor PR-AUC, usando F1 y Recall como desempate.
- Justificacion: PR-AUC es mas informativa que Accuracy en un problema con fraude extremadamente desbalanceado.
- Archivo guardado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_paysim/best_paysim_fraud_model.joblib`

## Riesgos y notas MLOps

- La muestra de entrenamiento acelera la comparacion inicial; antes de produccion conviene reentrenar el ganador con mas datos o con una estrategia de validacion temporal.
- El preprocesador se ajusta dentro del `Pipeline`, evitando leakage del test.
- `isFlaggedFraud` sigue excluida por posible leakage operacional.
- No se aplico oversampling ni undersampling para balanceo de clase.
