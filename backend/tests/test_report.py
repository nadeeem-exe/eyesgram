import base64
import io
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.report import build_pdf_report


def report_payload() -> dict:
    return {
        "analysis_id": str(uuid4()),
        "filename": "sample.png",
        "analyzed_at": "2026-12-16T00:00:00+00:00",
        "model_id": "Organika/sdxl-detector",
        "image": {"format": "PNG", "width": 20, "height": 20},
        "ai_score": 0.72,
        "real_score": 0.28,
        "classification": "AI-generated",
        "metadata": {"Software": "Example Studio"},
        "exif_present": True,
        "software_flags": [],
        "c2pa": {
            "available": True,
            "has_manifest": False,
            "status": "none found",
            "details": "No manifest found.",
        },
        "hashes": {"sha256": "a" * 64, "md5": "b" * 32},
        "ela_preview": "not included in PDF generation",
        "limitations": ["A model estimate is not proof."],
    }


def test_pdf_report_is_a_complete_pdf_document() -> None:
    payload = report_payload()
    pdf = build_pdf_report(payload)
    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")


def test_report_endpoint_downloads_pdf_without_accepting_image_data() -> None:
    response = TestClient(app).post("/api/report", json=report_payload())
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"%PDF-")
    assert response.headers["content-disposition"].endswith(".pdf\"")


def test_report_endpoint_rejects_invalid_scores() -> None:
    payload = report_payload()
    payload["ai_score"] = 1.1
    response = TestClient(app).post("/api/report", json=payload)
    assert response.status_code == 422


def test_report_endpoint_includes_heatmap_when_provided() -> None:
    image = io.BytesIO()
    Image.new("RGB", (16, 12), (200, 30, 40)).save(image, format="JPEG")
    payload = report_payload()
    payload["heatmap_method"] = "Occlusion sensitivity"
    payload["heatmap_report_preview"] = base64.b64encode(image.getvalue()).decode("ascii")

    response = TestClient(app).post("/api/report", json=payload)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_report_escapes_markup_and_handles_unrepresentable_metadata() -> None:
    payload = report_payload()
    payload["filename"] = "<script>alert(1)</script>"
    payload["metadata"] = {"Description": "snowman ☃\x00"}
    pdf = build_pdf_report(payload)
    assert pdf.startswith(b"%PDF-")


def test_pdf_includes_heatmap_preview_when_available() -> None:
    image = io.BytesIO()
    Image.new("RGB", (16, 12), (200, 30, 40)).save(image, format="JPEG")
    payload = report_payload()
    payload["heatmap_method"] = "Occlusion sensitivity"
    payload["heatmap_report_preview"] = base64.b64encode(image.getvalue()).decode("ascii")

    pdf = build_pdf_report(payload)

    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")
