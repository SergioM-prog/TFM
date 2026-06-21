# Reporte de limpieza inicial - PaySim

Dataset bruto: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_paysim/PS_20174392719_1491204439457_log.csv`

Dataset limpio generado: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_paysim/paysim_clean_initial.csv`

Fecha de ejecucion UTC: `2026-06-16T15:47:29.547035+00:00`

## Resultado

- Filas antes de la limpieza: 6.362.620
- Filas despues de la limpieza: 6.362.620
- Columnas antes de la limpieza: 11
- Columnas despues de la limpieza: 8
- Filas eliminadas: 0
- Distribucion de clases modificada: No

## Columnas eliminadas temporalmente

- `nameOrig`: identificador de origen de alta cardinalidad; se reserva para una estrategia futura de agregacion/encoding temporal.
- `nameDest`: identificador de destino de alta cardinalidad; se reserva para una estrategia futura de agregacion/encoding temporal.
- `isFlaggedFraud`: posible leakage operacional; se excluye del baseline inicial hasta confirmar disponibilidad en produccion.

## Columnas conservadas

- `step`
- `type`
- `amount`
- `oldbalanceOrg`
- `newbalanceOrig`
- `oldbalanceDest`
- `newbalanceDest`
- `isFraud`

## Verificaciones de calidad

### Valores nulos antes de limpiar

| Columna | Nulos |
| --- | ---: |
| `step` | 0 |
| `type` | 0 |
| `amount` | 0 |
| `nameOrig` | 0 |
| `oldbalanceOrg` | 0 |
| `newbalanceOrig` | 0 |
| `nameDest` | 0 |
| `oldbalanceDest` | 0 |
| `newbalanceDest` | 0 |
| `isFraud` | 0 |
| `isFlaggedFraud` | 0 |

### Duplicados

- Duplicados exactos detectados: 0
- Accion tomada: no se eliminaron filas porque no se detectaron duplicados exactos.

### Tipos de datos

- Enteros validados: `step`, `isFraud`, `isFlaggedFraud`
- Numericas continuas validadas: `amount`, `oldbalanceOrg`, `newbalanceOrig`, `oldbalanceDest`, `newbalanceDest`
- Categoricas conservadas en bruto: `type`
- Errores de parseo numerico: 0

### Inconsistencias evidentes

- Tipos de transaccion no esperados: 0
- Valores negativos en numericas: 0
- Valores objetivo invalidos en `isFraud`: 0
- Valores invalidos en `isFlaggedFraud`: 0

### Valores cero en balances

Los ceros en balances se conservan. No se imputan porque en PaySim son valores estructurales y no valores nulos.

| Variable | Ceros | Porcentaje |
| --- | ---: | ---: |
| `oldbalanceOrg` | 2.102.449 | 33,043762% |
| `newbalanceOrig` | 3.609.566 | 56,730812% |
| `oldbalanceDest` | 2.704.388 | 42,504314% |
| `newbalanceDest` | 2.439.433 | 38,340071% |

## Distribucion de clases del dataset limpio

| Clase `isFraud` | Registros | Porcentaje |
| --- | ---: | ---: |
| 0 | 6.354.407 | 99,870918% |
| 1 | 8.213 | 0,129082% |

## Distribucion de `type` del dataset limpio

| Tipo | Registros | Porcentaje |
| --- | ---: | ---: |
| `CASH_IN` | 1.399.284 | 21,992261% |
| `CASH_OUT` | 2.237.500 | 35,166331% |
| `DEBIT` | 41.432 | 0,651178% |
| `PAYMENT` | 2.151.495 | 33,814608% |
| `TRANSFER` | 532.909 | 8,375622% |

## Justificacion de decisiones

1. No se eliminaron filas: no hay nulos ni duplicados exactos en el CSV bruto.
2. Se eliminaron temporalmente `nameOrig` y `nameDest`: son identificadores de alta cardinalidad y requieren una estrategia especifica de encoding o agregacion temporal en la fase de preprocesamiento.
3. Se elimino temporalmente `isFlaggedFraud`: puede introducir leakage operacional porque representa una regla o senal previa disponible solo si existe ese sistema en produccion.
4. Se mantuvo `isFraud`: es la variable objetivo y debe permanecer hasta la construccion de matrices `X` e `y`.
5. Se mantuvo `type` sin codificar: el one-hot encoding pertenece a la fase de preprocesamiento, no a limpieza.
6. Se mantuvieron importes y balances sin escalado ni transformacion logaritmica: esas transformaciones deben vivir dentro del pipeline de ML.
7. No se creo ninguna variable derivada: las diferencias de balance y ratios se evaluaran en feature engineering.
8. No se aplico oversampling ni undersampling: la distribucion de clases queda intacta.

## Riesgos de data leakage documentados

- `isFlaggedFraud` puede ser leakage si no esta garantizado que esa senal exista antes de la prediccion en Vertex AI.
- `nameOrig` y `nameDest` no deben codificarse usando informacion global del dataset completo. Si se generan agregados por cuenta, deben calcularse respetando el orden temporal de `step`.
- Cualquier imputacion, encoding o escalado futuro debe ajustarse solo con datos de entrenamiento y ejecutarse dentro de un pipeline reproducible.

## Resumen final

El dataset limpio conserva 6.362.620 filas y 8 columnas:

`step, type, amount, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, isFraud`

El archivo esta listo para la fase de preprocesamiento y entrenamiento, especialmente para construir un pipeline reproducible compatible con un futuro despliegue en Vertex AI.
