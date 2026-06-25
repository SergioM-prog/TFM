# Modelo de Predicción de Riesgo de Crédito (Credit Scoring)

Esta carpeta contiene el código, el análisis exploratorio y los conjuntos de datos preparados para el entrenamiento de un modelo de **Machine Learning** destinado a la clasificación y predicción de riesgo de crédito (Credit Scoring).

El objetivo principal es clasificar las solicitudes de préstamo para predecir la probabilidad de que un cliente caiga en impago (**Default**), permitiendo optimizar la toma de decisiones crediticias de la entidad financiera.

---

## 🎯 Objetivo del Modelo

El modelo tiene como finalidad predecir la variable binaria **`es_default`** utilizando características disponibles exclusivamente en el momento de la solicitud del crédito (**pre-originación**). 

Al excluir variables posteriores a la emisión del préstamo, se previene la **fuga de datos (data leakage)**, garantizando que el modelo sea 100% aplicable para predecir el riesgo en tiempo real cuando ingresa un nuevo cliente.

---

## 🔑 Variable Objetivo (Target)

La variable objetivo se define de forma binaria a partir del estado original del préstamo (`estado_prestamo`):

* **`es_default = 1` (Mal Cliente)**: Préstamos catalogados como `Incobrable`, `Default` o con un `Retraso de 31 a 120 días`.
* **`es_default = 0` (Buen Cliente)**: Préstamos en estado `Al corriente`, `Pagado completamente`, `Periodo de gracia`, `Retraso de 16 a 30 días` o `Recién emitido`.

*La tasa global de default en la cartera histórica es del **11.45%**.*

---

## 📊 Descripción de las Variables (Features)

Las características seguras para el modelado incluidas en el dataset definitivo [df_modelado_cr.csv](file:///C:/Users/jlruiz/Desktop/MLOPS/df_modelado_cr.csv) se detallan a continuación:

### 💳 Información Crediticia (FICO y Buró)
* **`puntuacion_crediticia_min`**: Límite inferior de la puntuación crediticia (FICO) del prestatario.
* **`puntuacion_crediticia_max`**: Límite superior de la puntuación crediticia (FICO) del prestatario.
* **`puntuacion_crediticia_media`**: Promedio aritmético del score FICO del solicitante.
* **`impago_ultimos_2_anios`**: Frecuencia de retrasos mayores a 30 días en el historial del cliente durante los últimos 2 años.
* **`consultas_credito_ultimos_6_meses`**: Cantidad de consultas de crédito realizadas a buró en los últimos 6 meses (indicador de búsqueda activa de financiamiento).
* **`registros_publicos_negativos`**: Número de incidentes negativos en registros públicos.
* **`bancarrotas_publicas`**: Número de declaraciones previas de quiebra/bancarrota del solicitante.

### 💰 Características del Préstamo Solicitado
* **`importe_solicitado`**: Monto total de financiamiento que el cliente solicita.
* **`importe_financiado`**: Monto final aprobado y comprometido para el préstamo.
* **`importe_no_financiado`**: Diferencia entre lo solicitado y lo financiado (`importe_solicitado - importe_financiado`).
* **`ratio_financiacion`**: Proporción financiada frente al total solicitado (`importe_financiado / importe_solicitado`).
* **`tipo_interes`**: Tasa de interés anual aplicable al préstamo (representada como float).
* **`plazo_prestamo`**: Plazo de amortización expresado en meses (valores de `36` o `60` meses).
* **`cuota_mensual`**: Pago mensual fijo amortizado que debe abonar el prestatario.
* **`grado_riesgo`**: Clasificación cualitativa de riesgo crediticio asignada por la plataforma (`A` a `G`).

### 👤 Perfil Financiero y Sociodemográfico del Cliente
* **`ingresos_anuales`**: Ingresos anuales declarados del solicitante (imputados y corregidos de valores atípicos menores a $100).
* **`antiguedad_laboral_num`**: Años continuos de empleo del solicitante (escala numérica continua de `0` a `10`).
* **`finalidad_prestamo`**: Categoría de uso para el dinero (p. ej. Consolidación de deuda, mejora del hogar, tarjeta de crédito, etc.).
* **`estado_verificacion_ingresos`**: Indica el estado de comprobación de los ingresos (`Verificada`, `Fuente Verificada`, `Sin Verificar`).
* **`tipo_solicitud`**: Modalidad de aplicación (`Individual` o conjunta `Joint App`).
* **`tipo_vivienda`**: Situación habitacional del solicitante (`Hipoteca`, `Alquiler`, `Propiedad`, etc.).
* **`cuentas_hipotecarias`**: Cantidad de préstamos hipotecarios vigentes que posee el cliente.

### 📂 Historial de Cuentas Revolving y Líneas
* **`saldo_credito_revolving`**: Balance deudor acumulado en tarjetas de crédito y líneas rotativas.
* **`porcentaje_uso_credito_revolving`**: Proporción utilizada del límite total de crédito disponible.
* **`lineas_credito_abiertas`**: Número de líneas de crédito activas reportadas en el expediente del buró.
* **`total_lineas_credito`**: Cantidad total de líneas de crédito (activas y cerradas) históricas.

### 🛠️ Características Creadas (Feature Engineering)
* **`anios_historial_credito`**: Duración total en años del historial financiero del cliente, calculada desde la apertura de su primera línea de crédito hasta la emisión de este préstamo.
* **`cuota_ingreso_ratio`**: Proporción anualizada de ingresos del cliente consumida exclusivamente por la cuota de este crédito.
* **`saldo_revolving_ingresos_ratio`**: Relación entre la deuda revolving activa del cliente y sus ingresos anuales.
* **`utilizacion_lineas_ratio`**: Porcentaje de líneas de crédito abiertas activas frente al total histórico de líneas abiertas y cerradas.
* **`lineas_inactivas`**: Número de líneas de crédito históricas cerradas o inactivas (`total_lineas_credito - lineas_credito_abiertas`).

### ⚙️ Metadatos del Dataset
* **`es_sintetico`**: Flag binario (`1` o `0`) que identifica si la fila pertenece a la porción de sobremuestreo sintético (SMOTE) para balanceo de clases (índices `>= 2,029,952`), previniendo distorsiones lógicas en la validación.

---

## 📂 Archivos del Proyecto
* **Código de Análisis y Limpieza**: [exploracion.ipynb](file:///C:/Users/jlruiz/Desktop/MLOPS/exploracion.ipynb)
* **Resultados Ejecutados y Gráficos**: [exploracion_con_resultados.ipynb](file:///C:/Users/jlruiz/Desktop/MLOPS/exploracion_con_resultados.ipynb)
* **Dataset Limpio Completo**: [df_limpio_completo_cr.csv](file:///C:/Users/jlruiz/Desktop/MLOPS/df_limpio_completo_cr.csv)
* **Dataset para Modelado (Sin Data Leakage)**: [df_modelado_cr.csv](file:///C:/Users/jlruiz/Desktop/MLOPS/df_modelado_cr.csv)
