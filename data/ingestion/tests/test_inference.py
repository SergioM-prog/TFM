"""Unit tests for the pure prediction-record shaping logic.

These do not need the ML stack (joblib/sklearn/lightgbm): score_dataframe's
heavy imports are lazy, so importing the module and exercising
_build_prediction_records works anywhere.
"""
from data.ingestion.inference import _build_prediction_records

_EXPECTED_KEYS = {
    "batch_id", "model_id", "row_index", "probability",
    "prediction", "threshold", "model_source", "predicted_at",
}


def test_build_prediction_records_applies_threshold():
    recs = _build_prediction_records(
        [0.1, 0.8, 0.5],
        threshold=0.5,
        batch_id="b1",
        model_id="credit",
        model_source="local",
        predicted_at="2026-07-05T00:00:00+00:00",
    )
    assert [r["prediction"] for r in recs] == [0, 1, 1]  # 0.5 >= 0.5 -> positive
    assert [r["row_index"] for r in recs] == [0, 1, 2]
    assert recs[1]["probability"] == 0.8
    assert all(r["batch_id"] == "b1" for r in recs)
    assert all(r["threshold"] == 0.5 for r in recs)


def test_build_prediction_records_schema_and_types():
    recs = _build_prediction_records(
        [0.42], threshold=0.3, batch_id="b2", model_id="credit", model_source="registry",
    )
    assert len(recs) == 1
    rec = recs[0]
    assert set(rec) == _EXPECTED_KEYS
    assert isinstance(rec["probability"], float)
    assert isinstance(rec["prediction"], int)
    assert isinstance(rec["predicted_at"], str)


def test_build_prediction_records_empty():
    assert _build_prediction_records([], threshold=0.5, batch_id="b", model_id="credit", model_source="local") == []
