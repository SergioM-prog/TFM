# Reporte de limpieza inicial - Telco Customer Churn

Dataset bruto: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/WA_Fn-UseC_-Telco-Customer-Churn.csv`

Dataset limpio generado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T16:14:13.543755+00:00`

## Resultado

- Filas antes de la limpieza: 7,043
- Filas despues de la limpieza: 7,043
- Columnas antes de la limpieza: 21
- Columnas despues de la limpieza: 21
- Filas eliminadas: 0
- Distribucion de clases modificada: No

## Tratamiento de `TotalCharges`

- `TotalCharges` estaba almacenada como texto en el CSV bruto.
- Valores vacios detectados antes de la conversion: 11
- Valores convertidos a `NaN` tras `pd.to_numeric(errors="coerce")`: 11
- Registros imputados a `0.0` por tener `tenure = 0`: 11
- `NaN` restantes en `TotalCharges`: 0

Justificacion: los registros con `tenure = 0` corresponden a clientes sin antiguedad acumulada; en ese contexto, los cargos totales vacios se interpretan como cargo acumulado cero y no como perdida aleatoria de informacion.

## Conversiones de tipos y valores vacios

- Se normalizaron espacios al inicio y final en columnas de texto.
- `TotalCharges` se convirtio de texto a numerica continua (`float64`).
- No se detectaron nulos persistentes tras la limpieza.

## Duplicados

- Duplicados exactos detectados antes de limpiar: 0
- Duplicados exactos tras limpiar: 0
- Accion tomada: no se eliminaron filas porque no se detectaron duplicados exactos.

## Columnas conservadas

Todas las columnas originales se conservan en el dataset limpio:

`customerID, gender, SeniorCitizen, Partner, Dependents, tenure, PhoneService, MultipleLines, InternetService, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies, Contract, PaperlessBilling, PaymentMethod, MonthlyCharges, TotalCharges, Churn`

## Columnas eliminadas

No se eliminaron columnas durante la fase de limpieza.

Justificacion: `customerID` se conserva en el dataset limpio para trazabilidad, pero se excluye posteriormente de `X` por ser identificador. La variable objetivo `Churn` se conserva hasta la separacion entre predictores y target.

## Validaciones realizadas

- Conteo de nulos antes y despues de limpiar.
- Conteo de duplicados exactos.
- Validacion de conversion numerica de `TotalCharges`.
- Confirmacion de que la distribucion de `Churn` no cambia.
- Confirmacion de columnas conservadas para la fase de preprocesamiento.

## Distribucion de clases del dataset limpio

| Clase `Churn` | Registros | Porcentaje |
| --- | ---: | ---: |
| No | 5,174 | 73,463013% |
| Yes | 1,869 | 26,536987% |

## Riesgos de data leakage documentados

- `customerID` no debe entrar al entrenamiento porque identifica clientes concretos y no generaliza.
- `Churn` debe separarse como `y` antes de ajustar transformaciones.
- Escalado, one-hot encoding e imputaciones futuras deben ajustarse solo con train.

## Resumen final

El dataset limpio conserva 7,043 filas y 21 columnas. El archivo queda listo para preprocesamiento reproducible y entrenamiento compatible con un pipeline de scikit-learn y despliegue posterior en Vertex AI.
