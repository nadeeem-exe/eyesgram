from importlib import import_module
from functools import lru_cache
from typing import Any

from app.config import MODEL_ID, MODEL_LOCAL_FILES_ONLY


class DetectorUnavailableError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _load_pipeline() -> Any:
    try:
        transformers = import_module("transformers")
        pipeline = transformers.pipeline
    except ModuleNotFoundError as error:
        missing = error.name or "a detector dependency"
        raise DetectorUnavailableError(
            f"Detector dependency '{missing}' is missing. In the VS Code terminal, "
            "activate .venv and run: python -m pip install -r requirements.txt"
        ) from error
    except ImportError as error:
        raise DetectorUnavailableError(
            "The Transformers detector could not be imported. In the VS Code terminal, "
            "activate .venv and run: python -m pip install -r requirements.txt"
        ) from error

    try:
        image_processor = transformers.AutoImageProcessor.from_pretrained(
            MODEL_ID,
            local_files_only=MODEL_LOCAL_FILES_ONLY,
        )
        model = transformers.AutoModelForImageClassification.from_pretrained(
            MODEL_ID,
            local_files_only=MODEL_LOCAL_FILES_ONLY,
        )
        return pipeline(
            "image-classification",
            model=model,
            image_processor=image_processor,
        )
    except (OSError, RuntimeError, ValueError) as error:
        if MODEL_LOCAL_FILES_ONLY:
            access_help = (
                "Local-only mode is enabled. Turn it off for the first model download, "
                "or confirm the model is already cached."
            )
        else:
            access_help = (
                "Check your internet connection and access to Hugging Face. "
                "The first run downloads model files; subsequent runs use the local cache."
            )
        detail = str(error).splitlines()[0][:300] or type(error).__name__
        raise DetectorUnavailableError(
            f"Could not load model '{MODEL_ID}'. {access_help} "
            f"Model loader said: {detail}"
        ) from error


def scores_from_predictions(predictions: list[dict[str, Any]]) -> tuple[float, float]:
    ai_score: float | None = None
    real_score: float | None = None
    for prediction in predictions:
        label = str(prediction.get("label", "")).casefold().replace("_", " ").strip()
        score = float(prediction["score"])
        if not 0 <= score <= 1:
            raise DetectorUnavailableError("The detector returned an invalid score.")
        if label in {"artificial", "ai", "ai generated", "synthetic", "fake"}:
            ai_score = score
        elif label in {"human", "real", "authentic", "natural"}:
            real_score = score

    if ai_score is None and real_score is None:
        raise DetectorUnavailableError(
            "The selected model must return an artificial/AI and/or human/real label."
        )
    if ai_score is None:
        ai_score = 1 - real_score
    if real_score is None:
        real_score = 1 - ai_score
    return ai_score, real_score


def classify_score(ai_score: float) -> str:
    if not 0 <= ai_score <= 1:
        raise DetectorUnavailableError("The detector returned an invalid score.")
    if 0.4 <= ai_score <= 0.6:
        return "Inconclusive"
    return "AI-generated" if ai_score > 0.6 else "Likely real"


def classify_image(data: bytes) -> tuple[float, float, str]:
    from PIL import Image
    import io

    try:
        with Image.open(io.BytesIO(data)) as image:
            predictions = _load_pipeline()(image.convert("RGB"))
    except DetectorUnavailableError:
        raise
    except (OSError, RuntimeError, ValueError) as error:
        detail = str(error).splitlines()[0][:300] or type(error).__name__
        raise DetectorUnavailableError(
            f"The local detector failed during image analysis: {detail}"
        ) from error

    ai_score, real_score = scores_from_predictions(predictions)
    return ai_score, real_score, classify_score(ai_score)
