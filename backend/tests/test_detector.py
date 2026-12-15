from types import SimpleNamespace

import pytest

import app.detector as detector
from app.detector import (
    DetectorUnavailableError,
    classify_score,
    scores_from_predictions,
)


def test_maps_organika_labels_and_scores() -> None:
    ai, real = scores_from_predictions([
        {"label": "human", "score": 0.2},
        {"label": "artificial", "score": 0.8},
    ])
    assert ai == pytest.approx(0.8)
    assert real == pytest.approx(0.2)


def test_infers_complement_for_single_known_label() -> None:
    ai, real = scores_from_predictions([{"label": "human", "score": 0.55}])
    assert (ai, real) == pytest.approx((0.45, 0.55))


def test_rejects_unrecognized_swappable_model_labels() -> None:
    with pytest.raises(DetectorUnavailableError, match="must return"):
        scores_from_predictions([{"label": "cat", "score": 0.5}])


@pytest.mark.parametrize("score", [0.4, 0.5, 0.6])
def test_inconclusive_threshold_includes_both_boundaries(score: float) -> None:
    assert classify_score(score) == "Inconclusive"


def test_classifies_scores_outside_inconclusive_range() -> None:
    assert classify_score(0.39) == "Likely real"
    assert classify_score(0.61) == "AI-generated"


def test_missing_dependency_error_gives_venv_install_command(monkeypatch) -> None:
    def missing_transformers(_name: str):
        raise ModuleNotFoundError("No module named 'torch'", name="torch")

    monkeypatch.setattr(detector, "import_module", missing_transformers)
    detector._load_pipeline.cache_clear()
    try:
        with pytest.raises(DetectorUnavailableError, match="pip install -r requirements.txt") as error:
            detector._load_pipeline()
        assert "'torch' is missing" in str(error.value)
    finally:
        detector._load_pipeline.cache_clear()


def test_model_access_error_explains_first_download(monkeypatch) -> None:
    def fail_pipeline(*_args, **_kwargs):
        raise OSError("network unavailable")

    transformers = SimpleNamespace(
        pipeline=lambda *_args, **_kwargs: None,
        AutoImageProcessor=SimpleNamespace(from_pretrained=fail_pipeline),
        AutoModelForImageClassification=SimpleNamespace(from_pretrained=fail_pipeline),
    )
    monkeypatch.setattr(detector, "import_module", lambda _name: transformers)
    detector._load_pipeline.cache_clear()
    try:
        with pytest.raises(DetectorUnavailableError, match="internet connection") as error:
            detector._load_pipeline()
        assert "network unavailable" in str(error.value)
    finally:
        detector._load_pipeline.cache_clear()
