from datetime import datetime, timezone
from uuid import uuid4

from app.c2pa_reader import inspect_c2pa
from app.config import MODEL_ID
from app.detector import classify_image
from app.heatmap import analyze_heatmap
from app.image_utils import extract_metadata, get_hashes, make_ela_preview, validate_image


def analyze(data: bytes, filename: str) -> dict:
    image_format, width, height = validate_image(data)
    ai_score, real_score, classification = classify_image(data)
    heatmap = analyze_heatmap(data)
    metadata, software_flags = extract_metadata(data)
    return {
        "analysis_id": str(uuid4()),
        "filename": filename,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "model_id": MODEL_ID,
        "image": {"format": image_format, "width": width, "height": height},
        "ai_score": ai_score,
        "real_score": real_score,
        "classification": classification,
        **heatmap,
        "metadata": metadata,
        "exif_present": bool(metadata),
        "software_flags": software_flags,
        "c2pa": inspect_c2pa(data, image_format),
        "hashes": get_hashes(data),
        "ela_preview": make_ela_preview(data),
        "limitations": [
            "This model estimates AI generation and can be wrong, especially on unfamiliar generators or edited images.",
            "A missing EXIF record is not evidence that an image is AI-generated.",
            "ELA differences are editing clues only and cannot establish image authenticity.",
            "C2PA credentials are not proof that all image content is true or unaltered.",
        ],
    }
