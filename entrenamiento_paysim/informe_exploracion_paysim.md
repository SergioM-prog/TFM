# Informe de exploracion inicial - PaySim Fraud Detection

Dataset analizado: `entrenamiento_paysim/PS_20174392719_1491204439457_log.csv`

No se ha realizado limpieza, transformacion persistida ni entrenamiento. El analisis se ha ejecutado en lectura sobre el CSV bruto.

## 1. Dimension del dataset

- Filas: 6.362.620
- Columnas: 11
- Rango temporal (`step`): 1 a 743
- Pasos temporales unicos: 743

## 2. Variables

| Variable | Tipo inferido | Descripcion |
| --- | --- | --- |
| `step` | Entero | Unidad temporal de la simulacion. En PaySim suele representar una hora. |
| `type` | Categorica | Tipo de transaccion: `CASH_OUT`, `PAYMENT`, `CASH_IN`, `TRANSFER`, `DEBIT`. |
| `amount` | Numerica continua | Importe de la transaccion. |
| `nameOrig` | Categorica de alta cardinalidad | Identificador del cliente/cuenta origen. Todos los valores empiezan por `C`. |
| `oldbalanceOrg` | Numerica continua | Saldo inicial de la cuenta origen antes de la transaccion. |
| `newbalanceOrig` | Numerica continua | Saldo final de la cuenta origen despues de la transaccion. |
| `nameDest` | Categorica de alta cardinalidad | Identificador del destino. Puede empezar por `C` para clientes o `M` para merchants. |
| `oldbalanceDest` | Numerica continua | Saldo inicial de la cuenta destino antes de la transaccion. En pagos a merchants aparece como 0 porque el saldo merchant no esta modelado. |
| `newbalanceDest` | Numerica continua | Saldo final de la cuenta destino despues de la transaccion. En pagos a merchants aparece como 0 porque el saldo merchant no esta modelado. |
| `isFraud` | Binaria | Variable objetivo. Indica si la transaccion es fraudulenta. |
| `isFlaggedFraud` | Binaria | Flag de regla/sistema para transacciones marcadas como fraude potencial. No es la variable objetivo. |

## 3. Variable objetivo

Variable objetivo recomendada: `isFraud`.

Distribucion:

| Clase | Registros | Porcentaje |
| --- | ---: | ---: |
| 0 - No fraude | 6.354.407 | 99,8709% |
| 1 - Fraude | 8.213 | 0,1291% |

Conclusiones:

- El dataset esta extremadamente desbalanceado.
- Todas las transacciones fraudulentas aparecen solo en `TRANSFER` y `CASH_OUT`.
- `CASH_IN`, `PAYMENT` y `DEBIT` no contienen fraudes en este dataset.

Fraude por tipo de transaccion:

| Tipo | No fraude | Fraude | Tasa de fraude |
| --- | ---: | ---: | ---: |
| `TRANSFER` | 528.812 | 4.097 | 0,7688% |
| `CASH_OUT` | 2.233.384 | 4.116 | 0,1840% |
| `CASH_IN` | 1.399.284 | 0 | 0,0000% |
| `PAYMENT` | 2.151.495 | 0 | 0,0000% |
| `DEBIT` | 41.432 | 0 | 0,0000% |

## 4. Tipos de datos

Tipos esperados para carga:

- Enteros: `step`, `isFraud`, `isFlaggedFraud`
- Numericas continuas: `amount`, `oldbalanceOrg`, `newbalanceOrig`, `oldbalanceDest`, `newbalanceDest`
- Categoricas/string: `type`, `nameOrig`, `nameDest`

Variables categoricas:

- `type`: 5 categorias
- `nameOrig`: 6.353.307 valores unicos
- `nameDest`: 2.722.362 valores unicos

Variables numericas:

- `step`
- `amount`
- `oldbalanceOrg`
- `newbalanceOrig`
- `oldbalanceDest`
- `newbalanceDest`
- `isFraud`
- `isFlaggedFraud`

## 5. Valores nulos y duplicados

- Valores nulos: 0 en todas las columnas.
- Filas duplicadas exactas: 0.
- Valores negativos en variables numericas principales: 0.

## 6. Distribuciones principales

Distribucion de `type`:

| Tipo | Registros | Porcentaje |
| --- | ---: | ---: |
| `CASH_OUT` | 2.237.500 | 35,1663% |
| `PAYMENT` | 2.151.495 | 33,8146% |
| `CASH_IN` | 1.399.284 | 21,9923% |
| `TRANSFER` | 532.909 | 8,3756% |
| `DEBIT` | 41.432 | 0,6512% |

Resumen de variables numericas:

| Variable | Media | Min | P25 | Mediana | P75 | P95 | P99 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `step` | 243,40 | 1 | 156 | 239 | 335 | 490 | 681 | 743 |
| `amount` | 179.861,90 | 0,00 | 13.389,57 | 74.871,94 | 208.721,48 | 518.634,20 | 1.615.979,47 | 92.445.516,64 |
| `oldbalanceOrg` | 833.883,10 | 0,00 | 0,00 | 14.208,00 | 107.315,18 | 5.823.702,28 | 16.027.256,13 | 59.585.040,37 |
| `newbalanceOrig` | 855.113,67 | 0,00 | 0,00 | 0,00 | 144.258,41 | 5.980.262,34 | 16.176.160,56 | 49.585.040,37 |
| `oldbalanceDest` | 1.100.701,67 | 0,00 | 0,00 | 132.705,66 | 943.036,71 | 5.147.229,71 | 12.371.819,15 | 356.015.889,35 |
| `newbalanceDest` | 1.224.996,40 | 0,00 | 0,00 | 214.661,44 | 1.111.909,25 | 5.515.715,90 | 13.137.866,94 | 356.179.278,92 |

Importes:

- Fraude: media 1.467.967,30; mediana 441.423,44; maximo 10.000.000,00.
- No fraude: media 178.197,04; mediana 74.684,72; maximo 92.445.516,64.
- Hay 16 transacciones con `amount = 0`; las 16 son fraude y todas son `CASH_OUT`.

## 7. Posibles problemas de calidad de datos

1. Desbalance extremo de la clase objetivo.
   - Solo el 0,1291% de las transacciones son fraude.
   - Accuracy no sera una metrica fiable para evaluar modelos.

2. Fraude restringido a dos tipos de transaccion.
   - `isFraud = 1` solo aparece en `TRANSFER` y `CASH_OUT`.
   - Si se entrena sin cuidado, el modelo puede aprender reglas demasiado dependientes de `type`.

3. Alta cardinalidad en identificadores.
   - `nameOrig` tiene 6.353.307 valores unicos para 6.362.620 filas.
   - `nameDest` tiene 2.722.362 valores unicos.
   - No conviene aplicar one-hot encoding directo a estas columnas.

4. Saldos de merchants no modelados.
   - Todos los `PAYMENT` tienen `nameDest` empezando por `M`.
   - En esos casos `oldbalanceDest` y `newbalanceDest` son 0, por diseno del dataset, no necesariamente valores faltantes.

5. Inconsistencias contables aparentes en balances.
   - Al aplicar reglas simples de balance por tipo, aparecen diferencias relevantes entre saldo inicial, importe y saldo final.
   - Porcentaje de inconsistencias en origen por tipo:
     - `TRANSFER`: 95,47%
     - `CASH_OUT`: 89,00%
     - `PAYMENT`: 54,19%
     - `DEBIT`: 30,08%
     - `CASH_IN`: 7,22%
   - Porcentaje de inconsistencias en destino por tipo:
     - `CASH_IN`: 37,57%
     - `DEBIT`: 23,25%
     - `CASH_OUT`: 22,68%
     - `TRANSFER`: 22,67%
   - Estas diferencias pueden ser informacion predictiva, pero deben tratarse como variables derivadas con cuidado y no como errores a corregir automaticamente.

6. Valores cero muy frecuentes en balances.
   - `oldbalanceOrg = 0`: 2.102.449 registros.
   - `newbalanceOrig = 0`: 3.609.566 registros.
   - `oldbalanceDest = 0`: 2.704.388 registros.
   - `newbalanceDest = 0`: 2.439.433 registros.
   - Los ceros son estructurales en parte del dataset y no deben imputarse como si fueran nulos.

7. `isFlaggedFraud` es una variable delicada.
   - Solo 16 registros tienen `isFlaggedFraud = 1`.
   - Los 16 son fraude real, pero hay 8.197 fraudes no marcados.
   - Puede representar una regla operacional previa y producir leakage conceptual si el objetivo es construir un detector independiente.

8. Outliers monetarios.
   - `amount` tiene maximo 92.445.516,64 mientras que el percentil 99 es 1.615.979,47.
   - Los fraudes estan capados en 10.000.000,00.
   - Conviene evaluar transformaciones logaritmicas o winsorizacion solo dentro del pipeline de entrenamiento.

## 8. Transformaciones necesarias antes del entrenamiento

Recomendadas, sin aplicarlas todavia:

1. Definir la estrategia de particionado.
   - Preferible particion temporal usando `step` para simular despliegue real.
   - Evitar mezclar futuro y pasado si se busca una evaluacion realista.

2. Tratar el desbalance de clases.
   - Usar metricas como PR-AUC, recall, precision, F1, F-beta, ROC-AUC y matriz de confusion por umbral.
   - Considerar `class_weight`, undersampling controlado, oversampling solo en train, o modelos robustos a desbalance.

3. Codificar `type`.
   - One-hot encoding es razonable porque solo tiene 5 categorias.
   - Tambien se puede usar target/frequency encoding, pero solo dentro de validacion cruzada o pipeline para evitar leakage.

4. Manejar `nameOrig` y `nameDest`.
   - Evitar one-hot encoding directo.
   - Evaluar features agregadas historicas por cuenta/destino, por ejemplo frecuencia previa, numero de transacciones recibidas, importe acumulado, ratio de fraude historico solo calculado con datos pasados.
   - Para modelos iniciales, considerar excluir identificadores crudos.

5. Crear variables derivadas de balances.
   - `origBalanceDiff = oldbalanceOrg - newbalanceOrig`
   - `destBalanceDiff = newbalanceDest - oldbalanceDest`
   - Errores relativos entre importe y cambio de balance.
   - Indicadores binarios de saldo cero antes/despues.
   - Indicadores de `amount > oldbalanceOrg`, `oldbalanceOrg = amount`, `newbalanceOrig = 0`.

6. Transformar variables monetarias.
   - Aplicar `log1p` a `amount` y saldos para reducir asimetria.
   - Mantener version original si se usan modelos de arboles, pero comparar ambas variantes.

7. Evaluar tratamiento de `isFlaggedFraud`.
   - Entrenar una version sin `isFlaggedFraud` como baseline principal.
   - Comparar con una version que la incluya solo si el caso de uso permite usar ese flag en produccion.

8. Controlar leakage temporal y operacional.
   - Cualquier agregacion por cuenta debe calcularse respetando el orden de `step`.
   - No usar informacion del futuro para codificar categorias o calcular estadisticas.

9. Definir umbral de decision orientado al negocio.
   - Por el desbalance, el umbral 0,5 probablemente no sera optimo.
   - Elegir umbral segun coste de falso positivo frente a falso negativo.

## 9. Lista priorizada de acciones recomendadas

1. Confirmar el caso de uso y la metrica principal de negocio: maximizar recall, precision, F-beta, PR-AUC o minimizar coste esperado.
2. Crear split temporal train/validation/test usando `step`.
3. Construir baseline sin `nameOrig`, `nameDest` ni `isFlaggedFraud`, usando `type`, importes y balances.
4. Implementar pipeline reproducible con transformaciones dentro del flujo de entrenamiento, no sobre el CSV bruto.
5. Incorporar `class_weight` o estrategia de muestreo exclusivamente en training.
6. Crear features de diferencias de balance, ratios e indicadores de saldo cero.
7. Aplicar `log1p` a variables monetarias y comparar contra variables originales.
8. Evaluar features historicas por cuenta/destino respetando temporalidad.
9. Analizar separadamente rendimiento en `TRANSFER` y `CASH_OUT`, ya que son los unicos tipos con fraude.
10. Comparar resultados con y sin `isFlaggedFraud` para medir posible leakage o dependencia de una regla previa.
11. Calibrar probabilidades y seleccionar umbral operativo segun coste de negocio.
12. Documentar supuestos de produccion: disponibilidad de saldos, disponibilidad de flag previo, latencia, y si se permiten agregados historicos.
