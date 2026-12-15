import hashlib
import io

import pytest
from PIL import Image

from app.image_utils import InvalidImageError, get_hashes, make_ela_preview, validate_image


def image_bytes(image_format: str = "PNG", size: tuple[int, int] = (16, 16)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, (70, 30, 20)).save(output, format=image_format)
    return output.getvalue()


@pytest.mark.parametrize(("image_format", "expected"), [
    ("JPEG", "JPEG"),
    ("PNG", "PNG"),
    ("WEBP", "WEBP"),
])
def test_validate_supported_images(image_format: str, expected: str) -> None:
    detected_format, width, height = validate_image(image_bytes(image_format))
    assert detected_format == expected
    assert (width, height) == (16, 16)


def test_rejects_mismatched_magic_bytes() -> None:
    png = image_bytes()
    with pytest.raises(InvalidImageError, match="valid supported image"):
        validate_image(b"\xff\xd8\xff" + png[3:])


def test_rejects_excessive_pixel_count(monkeypatch) -> None:
    import app.image_utils as image_utils

    monkeypatch.setattr(image_utils, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(InvalidImageError, match="configured pixel limit"):
        validate_image(image_bytes(size=(11, 10)))


def test_rejects_non_image() -> None:
    with pytest.raises(InvalidImageError, match="valid supported image"):
        validate_image(b"not an image")


def test_hashes_match_original_bytes() -> None:
    original = image_bytes()
    hashes = get_hashes(original)
    assert hashes["sha256"] == hashlib.sha256(original).hexdigest()
    assert hashes["md5"] == hashlib.md5(original, usedforsecurity=False).hexdigest()


def test_ela_preview_is_base64_webp() -> None:
    preview = make_ela_preview(image_bytes())
    import base64

    assert base64.b64decode(preview).startswith(b"RIFF")
