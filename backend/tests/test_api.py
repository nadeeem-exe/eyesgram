import io

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


def png_bytes() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (8, 8), (1, 2, 3)).save(output, format="PNG")
    return output.getvalue()


def test_health_endpoint() -> None:
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_rejects_non_image_before_inference() -> None:
    response = TestClient(app).post(
        "/api/analyze",
        files={"file": ("sample.png", b"not a png", "image/png")},
    )
    assert response.status_code == 400
    assert "valid supported image" in response.json()["detail"]


def test_upload_rejects_over_limit_without_analyzing(monkeypatch) -> None:
    import app.main as main

    def should_not_run(*_args):
        raise AssertionError("analyze should not run")

    monkeypatch.setattr(main, "analyze", should_not_run)
    oversized = b"x" * (10 * 1024 * 1024 + 1)
    response = TestClient(app).post(
        "/api/analyze",
        files={"file": ("large.png", oversized, "image/png")},
    )
    assert response.status_code == 413


def test_upload_rejects_oversized_multipart_body() -> None:
    oversized = b"x" * (11 * 1024 * 1024)
    response = TestClient(app).post(
        "/api/analyze",
        files={"file": ("large.png", oversized, "image/png")},
    )
    assert response.status_code == 413


def test_z_analysis_endpoint_rate_limits_per_client(monkeypatch) -> None:
    import app.main as main

    monkeypatch.setattr(main, "analyze", lambda *_args: {"classification": "test"})
    client = TestClient(app, client=("192.0.2.10", 12345))
    responses = [
        client.post(
            "/api/analyze",
            files={"file": ("sample.png", png_bytes(), "image/png")},
        )
        for _ in range(11)
    ]
    assert all(response.status_code == 200 for response in responses[:10])
    assert responses[10].status_code == 429


def test_valid_upload_returns_detector_unavailable_as_explicit_error(monkeypatch) -> None:
    import app.main as main
    from app.detector import DetectorUnavailableError

    monkeypatch.setattr(main, "analyze", lambda *_args: (_ for _ in ()).throw(
        DetectorUnavailableError("model unavailable")
    ))
    response = TestClient(app).post(
        "/api/analyze",
        files={"file": ("sample.png", png_bytes(), "image/png")},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "model unavailable"
