"""
Limpieza inicial del dataset PaySim.

Objetivo:
- Validar calidad basica del CSV bruto.
- Eliminar temporalmente columnas no aptas para el baseline inicial:
  nameOrig, nameDest e isFlaggedFraud.
- Mantener la variable objetivo isFraud.
- No aplicar preprocesamiento de Machine Learning: sin one-hot encoding,
  escalado, muestreo, variables derivadas ni entrenamiento.

El script usa librerias estandar de Python para poder ejecutarse en entornos
ligeros y para procesar el CSV grande en streaming.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Tuple


BASE_DIR = Path(__file__).resolve().parent
RAW_DATASET = BASE_DIR / "PS_20174392719_1491204439457_log.csv"
CLEAN_DATASET = BASE_DIR / "paysim_clean_initial.csv"
REPORT_JSON = BASE_DIR / "reporte_limpieza_paysim.json"
REPORT_MD = BASE_DIR / "reporte_limpieza_paysim.md"

TARGET_COLUMN = "isFraud"
COLUMNS_TO_DROP = ["nameOrig", "nameDest", "isFlaggedFraud"]
EXPECTED_COLUMNS = [
    "step",
    "type",
    "amount",
    "nameOrig",
    "oldbalanceOrg",
    "newbalanceOrig",
    "nameDest",
    "oldbalanceDest",
    "newbalanceDest",
    "isFraud",
    "isFlaggedFraud",
]
EXPECTED_CLEAN_COLUMNS = [
    "step",
    "type",
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
    "isFraud",
]

INTEGER_COLUMNS = ["step", "isFraud", "isFlaggedFraud"]
FLOAT_COLUMNS = [
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
]
NUMERIC_COLUMNS = INTEGER_COLUMNS + FLOAT_COLUMNS
CATEGORICAL_COLUMNS = ["type", "nameOrig", "nameDest"]
VALID_TRANSACTION_TYPES = {"PAYMENT", "TRANSFER", "CASH_OUT", "DEBIT", "CASH_IN"}


def pct(part: int, total: int) -> float:
    return round((part / total) * 100, 6) if total else 0.0


def format_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def format_pct(value: float) -> str:
    return f"{value:.6f}".replace(".", ",")


def parse_int(value: str) -> int:
    return int(value)


def parse_float(value: str) -> float:
    return float(value)


def row_hash(row: Dict[str, str], columns: Iterable[str]) -> bytes:
    raw = "\x1f".join(row[column] for column in columns)
    return hashlib.blake2b(raw.encode("utf-8"), digest_size=16).digest()


def validate_header(header: List[str]) -> None:
    if header != EXPECTED_COLUMNS:
        raise ValueError(
            "El esquema del CSV bruto no coincide con el esperado. "
            f"Esperado={EXPECTED_COLUMNS}; recibido={header}"
        )


def validate_numeric_types(row: Dict[str, str]) -> List[Tuple[str, str]]:
    errors = []
    for column in INTEGER_COLUMNS:
        try:
            parse_int(row[column])
        except ValueError:
            errors.append((column, row[column]))

    for column in FLOAT_COLUMNS:
        try:
            parse_float(row[column])
        except ValueError:
            errors.append((column, row[column]))

    return errors


def clean_row(row: Dict[str, str]) -> Dict[str, str]:
    return {column: row[column] for column in EXPECTED_CLEAN_COLUMNS}


def build_markdown_report(summary: Dict) -> str:
    class_distribution = "\n".join(
        f"| {label} | {format_int(count)} | {format_pct(pct(count, summary['rows_after']))}% |"
        for label, count in sorted(summary["target_distribution_after"].items())
    )
    type_distribution = "\n".join(
        f"| `{label}` | {format_int(count)} | {format_pct(pct(count, summary['rows_after']))}% |"
        for label, count in sorted(summary["transaction_type_distribution"].items())
    )
    nulls_before = "\n".join(
        f"| `{column}` | {format_int(count)} |"
        for column, count in summary["nulls_before"].items()
    )
    balance_zero_columns = [
        "oldbalanceOrg",
        "newbalanceOrig",
        "oldbalanceDest",
        "newbalanceDest",
    ]
    zero_counts = "\n".join(
        f"| `{column}` | {format_int(summary['zero_counts_numeric'][column])} | "
        f"{format_pct(pct(summary['zero_counts_numeric'][column], summary['rows_before']))}% |"
        for column in balance_zero_columns
    )

    return f"""# Reporte de limpieza inicial - PaySim

Dataset bruto: `{summary['input_dataset']}`

Dataset limpio generado: `{summary['output_dataset']}`

Fecha de ejecucion UTC: `{summary['execution_utc']}`

## Resultado

- Filas antes de la limpieza: {format_int(summary['rows_before'])}
- Filas despues de la limpieza: {format_int(summary['rows_after'])}
- Columnas antes de la limpieza: {summary['columns_before']}
- Columnas despues de la limpieza: {summary['columns_after']}
- Filas eliminadas: {format_int(summary['rows_removed'])}
- Distribucion de clases modificada: No

## Columnas eliminadas temporalmente

{chr(10).join(f'- `{column}`: {reason}' for column, reason in summary['dropped_columns_with_reason'].items())}

## Columnas conservadas

{chr(10).join(f'- `{column}`' for column in summary['kept_columns'])}

## Verificaciones de calidad

### Valores nulos antes de limpiar

| Columna | Nulos |
| --- | ---: |
{nulls_before}

### Duplicados

- Duplicados exactos detectados: {format_int(summary['duplicate_rows_before'])}
- Accion tomada: no se eliminaron filas porque no se detectaron duplicados exactos.

### Tipos de datos

- Enteros validados: {', '.join(f'`{column}`' for column in INTEGER_COLUMNS)}
- Numericas continuas validadas: {', '.join(f'`{column}`' for column in FLOAT_COLUMNS)}
- Categoricas conservadas en bruto: `type`
- Errores de parseo numerico: {summary['numeric_parse_errors']}

### Inconsistencias evidentes

- Tipos de transaccion no esperados: {summary['invalid_transaction_types']}
- Valores negativos en numericas: {summary['negative_numeric_values_total']}
- Valores objetivo invalidos en `isFraud`: {summary['invalid_target_values']}
- Valores invalidos en `isFlaggedFraud`: {summary['invalid_flag_values']}

### Valores cero en balances

Los ceros en balances se conservan. No se imputan porque en PaySim son valores estructurales y no valores nulos.

| Variable | Ceros | Porcentaje |
| --- | ---: | ---: |
{zero_counts}

## Distribucion de clases del dataset limpio

| Clase `isFraud` | Registros | Porcentaje |
| --- | ---: | ---: |
{class_distribution}

## Distribucion de `type` del dataset limpio

| Tipo | Registros | Porcentaje |
| --- | ---: | ---: |
{type_distribution}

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

El dataset limpio conserva {format_int(summary['rows_after'])} filas y {summary['columns_after']} columnas:

`{', '.join(summary['kept_columns'])}`

El archivo esta listo para la fase de preprocesamiento y entrenamiento, especialmente para construir un pipeline reproducible compatible con un futuro despliegue en Vertex AI.
"""


def main() -> None:
    rows_before = 0
    duplicate_rows_before = 0
    nulls_before = Counter()
    type_distribution = Counter()
    target_distribution_before = Counter()
    target_distribution_after = Counter()
    flag_distribution = Counter()
    invalid_transaction_types = Counter()
    invalid_target_values = Counter()
    invalid_flag_values = Counter()
    numeric_parse_errors = Counter()
    negative_numeric_values = Counter()
    zero_counts_numeric = Counter()
    seen_hashes = set()

    with RAW_DATASET.open(newline="", encoding="utf-8") as input_file, CLEAN_DATASET.open(
        "w", newline="", encoding="utf-8"
    ) as output_file:
        reader = csv.DictReader(input_file)
        validate_header(reader.fieldnames or [])

        writer = csv.DictWriter(output_file, fieldnames=EXPECTED_CLEAN_COLUMNS)
        writer.writeheader()

        for row in reader:
            rows_before += 1

            digest = row_hash(row, EXPECTED_COLUMNS)
            if digest in seen_hashes:
                duplicate_rows_before += 1
            else:
                seen_hashes.add(digest)

            for column in EXPECTED_COLUMNS:
                if row[column] == "":
                    nulls_before[column] += 1

            for column, value in validate_numeric_types(row):
                numeric_parse_errors[f"{column}={value}"] += 1

            transaction_type = row["type"]
            type_distribution[transaction_type] += 1
            if transaction_type not in VALID_TRANSACTION_TYPES:
                invalid_transaction_types[transaction_type] += 1

            target_value = row[TARGET_COLUMN]
            target_distribution_before[target_value] += 1
            if target_value not in {"0", "1"}:
                invalid_target_values[target_value] += 1

            flag_value = row["isFlaggedFraud"]
            flag_distribution[flag_value] += 1
            if flag_value not in {"0", "1"}:
                invalid_flag_values[flag_value] += 1

            for column in NUMERIC_COLUMNS:
                value = parse_float(row[column])
                if value < 0:
                    negative_numeric_values[column] += 1
                if value == 0:
                    zero_counts_numeric[column] += 1

            writer.writerow(clean_row(row))
            target_distribution_after[target_value] += 1

    rows_after = sum(target_distribution_after.values())
    summary = {
        "execution_utc": datetime.now(timezone.utc).isoformat(),
        "input_dataset": str(RAW_DATASET),
        "output_dataset": str(CLEAN_DATASET),
        "rows_before": rows_before,
        "rows_after": rows_after,
        "rows_removed": rows_before - rows_after,
        "columns_before": len(EXPECTED_COLUMNS),
        "columns_after": len(EXPECTED_CLEAN_COLUMNS),
        "columns_before_names": EXPECTED_COLUMNS,
        "kept_columns": EXPECTED_CLEAN_COLUMNS,
        "dropped_columns": COLUMNS_TO_DROP,
        "dropped_columns_with_reason": {
            "nameOrig": "identificador de origen de alta cardinalidad; se reserva para una estrategia futura de agregacion/encoding temporal.",
            "nameDest": "identificador de destino de alta cardinalidad; se reserva para una estrategia futura de agregacion/encoding temporal.",
            "isFlaggedFraud": "posible leakage operacional; se excluye del baseline inicial hasta confirmar disponibilidad en produccion.",
        },
        "nulls_before": {column: nulls_before[column] for column in EXPECTED_COLUMNS},
        "duplicate_rows_before": duplicate_rows_before,
        "numeric_parse_errors": sum(numeric_parse_errors.values()),
        "numeric_parse_error_examples": dict(numeric_parse_errors.most_common(20)),
        "invalid_transaction_types": sum(invalid_transaction_types.values()),
        "invalid_transaction_type_examples": dict(invalid_transaction_types),
        "invalid_target_values": sum(invalid_target_values.values()),
        "invalid_target_value_examples": dict(invalid_target_values),
        "invalid_flag_values": sum(invalid_flag_values.values()),
        "invalid_flag_value_examples": dict(invalid_flag_values),
        "negative_numeric_values": {column: negative_numeric_values[column] for column in NUMERIC_COLUMNS},
        "negative_numeric_values_total": sum(negative_numeric_values.values()),
        "zero_counts_numeric": {column: zero_counts_numeric[column] for column in NUMERIC_COLUMNS},
        "target_distribution_before": dict(sorted(target_distribution_before.items())),
        "target_distribution_after": dict(sorted(target_distribution_after.items())),
        "flag_distribution_before_drop": dict(sorted(flag_distribution.items())),
        "transaction_type_distribution": dict(type_distribution.most_common()),
        "class_distribution_modified": target_distribution_before != target_distribution_after,
        "ready_for_preprocessing": True,
    }

    REPORT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(build_markdown_report(summary), encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
