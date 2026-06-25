# Reporte de validacion cruzada y optimizacion de umbral - Telco Customer Churn

Dataset: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T16:19:34.327679+00:00`

## Objetivo

Mejorar la evaluacion del pipeline Telco sin redisenar el flujo existente:

1. Validar la estabilidad de los modelos con validacion cruzada estratificada.
2. Optimizar el umbral de decision del modelo seleccionado usando probabilidades out-of-fold de train.
3. Evaluar el umbral elegido en test sin usar test para seleccionarlo.

## Configuracion

- Variable objetivo: `Churn`
- Codificacion de target: `No -> 0`, `Yes -> 1`
- Train: 5,634 filas
- Test: 1,409 filas
- Validacion cruzada: `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)`
- Modelo para optimizacion de umbral: `Logistic Regression`
- Ruta del modelo evaluado en test: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/best_churn_model.joblib`

## Validacion cruzada en train

| Modelo | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic Regression | 0.801918 ± 0.011767 | 0.652094 ± 0.025612 | 0.543813 ± 0.040885 | 0.592412 ± 0.029782 | 0.846149 ± 0.012562 |
| Gradient Boosting | 0.803340 ± 0.013546 | 0.662221 ± 0.033821 | 0.529097 ± 0.030462 | 0.587972 ± 0.029636 | 0.848238 ± 0.012585 |
| Random Forest | 0.783460 ± 0.010703 | 0.621001 ± 0.029323 | 0.474247 ± 0.030241 | 0.537243 ± 0.025041 | 0.818603 ± 0.012588 |

## Optimizacion de umbral

El umbral se selecciono maximizando F1 sobre predicciones out-of-fold del conjunto train. Esto evita elegir el umbral mirando el conjunto test.

Mejor umbral encontrado en train out-of-fold: `0.32`

### Top 10 umbrales en train out-of-fold

| Umbral | Accuracy | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: |
| 0.32 | 0.773695 | 0.554402 | 0.749833 | 0.637475 |
| 0.33 | 0.776535 | 0.559777 | 0.739130 | 0.637071 |
| 0.28 | 0.760206 | 0.532462 | 0.789967 | 0.636143 |
| 0.31 | 0.769081 | 0.546770 | 0.758528 | 0.635472 |
| 0.35 | 0.781683 | 0.570516 | 0.717057 | 0.635448 |
| 0.30 | 0.765531 | 0.541076 | 0.766555 | 0.634376 |
| 0.29 | 0.762336 | 0.536011 | 0.776589 | 0.634253 |
| 0.34 | 0.777955 | 0.563542 | 0.723746 | 0.633675 |
| 0.27 | 0.753994 | 0.523977 | 0.796656 | 0.632166 |
| 0.36 | 0.782570 | 0.573610 | 0.703679 | 0.632022 |

## Evaluacion final en test

| Escenario | Umbral | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 0.50 | 0.805536 | 0.657233 | 0.558824 | 0.604046 | 0.842034 |
| Umbral optimizado | 0.32 | 0.758694 | 0.533203 | 0.729947 | 0.616253 | 0.842034 |

### Matriz de confusion con umbral 0.50

`[[926, 109], [165, 209]]`

### Matriz de confusion con umbral optimizado

`[[796, 239], [101, 273]]`

## Classification report con umbral optimizado

```text
              precision    recall  f1-score   support

          No   0.887402  0.769082  0.824017      1035
         Yes   0.533203  0.729947  0.616253       374

    accuracy                       0.758694      1409
   macro avg   0.710303  0.749514  0.720135      1409
weighted avg   0.793385  0.758694  0.768868      1409

```

## Interpretacion

- La validacion cruzada confirma la comparacion de modelos con una estimacion menos dependiente de un unico split.
- El umbral optimizado prioriza el equilibrio entre precision y recall medido por F1.
- ROC-AUC no cambia al modificar el umbral, porque evalua el ranking de probabilidades, no una frontera binaria concreta.
- Para negocio, este umbral debe revisarse con costes reales de retencion y perdida de cliente antes de produccion.

## Riesgos y control de leakage

- El umbral no se selecciona con test.
- Las transformaciones siguen dentro del `Pipeline`.
- `customerID` y `Churn` permanecen excluidas de `X`.
- La validacion cruzada se ejecuta solo sobre train, preservando test como evaluacion final.

## Artefacto operativo

La configuracion recomendada de umbral queda guardada en:

`/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_threshold_config.json`
