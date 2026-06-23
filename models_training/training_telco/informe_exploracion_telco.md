# Informe de exploracion inicial - Telco Customer Churn

Dataset analizado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/WA_Fn-UseC_-Telco-Customer-Churn.csv`

No se ha realizado limpieza persistida ni entrenamiento. El analisis se ha ejecutado en lectura sobre el CSV bruto.

Fecha de ejecucion UTC: `2026-06-16T16:10:59.592305+00:00`

## 1. Dimension del dataset

- Filas: 7,043
- Columnas: 21

## 2. Variables

| Variable | Tipo inferido | Descripcion |
| --- | --- | --- |
| `customerID` | `str` | Identificador unico del cliente. |
| `gender` | `str` | Genero declarado del cliente. |
| `SeniorCitizen` | `int64` | Indicador binario de cliente senior. |
| `Partner` | `str` | Indica si el cliente tiene pareja. |
| `Dependents` | `str` | Indica si el cliente tiene personas dependientes. |
| `tenure` | `int64` | Antiguedad del cliente en meses. |
| `PhoneService` | `str` | Indica si dispone de servicio telefonico. |
| `MultipleLines` | `str` | Indica si dispone de multiples lineas telefonicas. |
| `InternetService` | `str` | Tipo de servicio de internet contratado. |
| `OnlineSecurity` | `str` | Servicio adicional de seguridad online. |
| `OnlineBackup` | `str` | Servicio adicional de backup online. |
| `DeviceProtection` | `str` | Servicio adicional de proteccion de dispositivo. |
| `TechSupport` | `str` | Servicio adicional de soporte tecnico. |
| `StreamingTV` | `str` | Servicio de streaming de TV. |
| `StreamingMovies` | `str` | Servicio de streaming de peliculas. |
| `Contract` | `str` | Tipo de contrato. |
| `PaperlessBilling` | `str` | Indicador de facturacion sin papel. |
| `PaymentMethod` | `str` | Metodo de pago. |
| `MonthlyCharges` | `float64` | Cargo mensual del cliente. |
| `TotalCharges` | `str` | Cargo acumulado total; en bruto viene como texto. |
| `Churn` | `str` | Variable objetivo. Indica si el cliente causo baja. |

## 3. Variable objetivo

Variable objetivo recomendada: `Churn`.

Distribucion:

| Clase | Registros | Porcentaje |
| --- | ---: | ---: |
| No - No churn | 5,174 | 73,463013% |
| Yes - Churn | 1,869 | 26,536987% |

Conclusiones:

- La clase positiva es minoritaria, con 26,536987% de los registros.
- Accuracy debe interpretarse junto con Precision, Recall, F1 y ROC-AUC.

## 4. Tipos de datos

Tipos detectados en el CSV bruto:

- Enteros: `SeniorCitizen`, `tenure`
- Numericas continuas: `MonthlyCharges`
- Numerica almacenada como texto: `TotalCharges`
- Categoricas/string: resto de variables de servicio, contrato, pago, identificador y target

Variables categoricas planificadas para el modelo:

- `SeniorCitizen`: 2 categorias
- `gender`: 2 categorias
- `Partner`: 2 categorias
- `Dependents`: 2 categorias
- `PhoneService`: 2 categorias
- `MultipleLines`: 3 categorias
- `InternetService`: 3 categorias
- `OnlineSecurity`: 3 categorias
- `OnlineBackup`: 3 categorias
- `DeviceProtection`: 3 categorias
- `TechSupport`: 3 categorias
- `StreamingTV`: 3 categorias
- `StreamingMovies`: 3 categorias
- `Contract`: 3 categorias
- `PaperlessBilling`: 2 categorias
- `PaymentMethod`: 4 categorias

Variables numericas planificadas tras limpieza:

- `tenure`
- `MonthlyCharges`
- `TotalCharges`

## 5. Valores nulos y duplicados

- Valores nulos nativos detectados por pandas: 0
- Filas duplicadas exactas: 0
- Valores vacios en `TotalCharges`: 11

| Columna | Nulos |
| --- | ---: |
| `customerID` | 0 |
| `gender` | 0 |
| `SeniorCitizen` | 0 |
| `Partner` | 0 |
| `Dependents` | 0 |
| `tenure` | 0 |
| `PhoneService` | 0 |
| `MultipleLines` | 0 |
| `InternetService` | 0 |
| `OnlineSecurity` | 0 |
| `OnlineBackup` | 0 |
| `DeviceProtection` | 0 |
| `TechSupport` | 0 |
| `StreamingTV` | 0 |
| `StreamingMovies` | 0 |
| `Contract` | 0 |
| `PaperlessBilling` | 0 |
| `PaymentMethod` | 0 |
| `MonthlyCharges` | 0 |
| `TotalCharges` | 0 |
| `Churn` | 0 |

## 6. Cardinalidad

| Variable | Valores unicos |
| --- | ---: |
| `customerID` | 7,043 |
| `gender` | 2 |
| `SeniorCitizen` | 2 |
| `Partner` | 2 |
| `Dependents` | 2 |
| `tenure` | 73 |
| `PhoneService` | 2 |
| `MultipleLines` | 3 |
| `InternetService` | 3 |
| `OnlineSecurity` | 3 |
| `OnlineBackup` | 3 |
| `DeviceProtection` | 3 |
| `TechSupport` | 3 |
| `StreamingTV` | 3 |
| `StreamingMovies` | 3 |
| `Contract` | 3 |
| `PaperlessBilling` | 2 |
| `PaymentMethod` | 4 |
| `MonthlyCharges` | 1,585 |
| `TotalCharges` | 6,531 |
| `Churn` | 2 |

## 7. Problemas de calidad detectados

1. `TotalCharges` esta almacenada como texto y contiene 11 valores vacios.
2. `customerID` tiene alta cardinalidad y representa un identificador, no una caracteristica generalizable.
3. La variable objetivo esta desbalanceada hacia `Churn=No`.
4. No existe una columna temporal de fecha de baja o snapshot; por tanto, la evaluacion temporal no puede reconstruirse con garantias.

## 8. Decisiones recomendadas antes del entrenamiento

1. Convertir `TotalCharges` a numerica con `pd.to_numeric(errors="coerce")`.
2. Tratar los vacios de `TotalCharges` como `0.0` cuando `tenure = 0`.
3. Mantener todas las columnas en el dataset limpio para trazabilidad, pero excluir `customerID` de `X`.
4. Separar `Churn` como `y` antes de ajustar cualquier transformacion.
5. Usar `OneHotEncoder(handle_unknown="ignore")` para categoricas.
6. Usar `StandardScaler` para numericas.
7. Ajustar transformadores solo con train dentro de un `Pipeline`.
8. Usar split estratificado por la variable objetivo.
