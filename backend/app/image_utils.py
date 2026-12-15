import base64
import hashlib
import io
from typing import Any

from PIL import ExifTags, Image, ImageChops, UnidentifiedImageError

from app.config import MAX_IMAGE_PIXELS, MAX_UPLOAD_BYTES


class InvalidImageError(ValueError):
    pass


_MAGIC = {
    "JPEG": lambda data: data.startswith(b"\xff\xd8\xff"),
    "PNG": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "WEBP": lambda data: (
        len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    ),
}


def validate_image(data: bytes) -> tuple[str, int, int]:
    if not data:
        raise InvalidImageError("The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise InvalidImageError("Image exceeds the 10 MB upload limit.")

    try:
        with Image.open(io.BytesIO(data)) as image:
            image_format = image.format
            if image_format not in _MAGIC or not _MAGIC[image_format](data):
                raise InvalidImageError("Only valid JPEG, PNG, and WEBP files are supported.")
            width, height = image.size
            if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
                raise InvalidImageError("Image dimensions exceed the configured pixel limit.")
            image.verify()
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise InvalidImageError("The uploaded file is not a valid supported image.") from error

    return image_format, width, height


def get_hashes(data: bytes) -> dict[str, str]:
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "md5": hashlib.md5(data, usedforsecurity=False).hexdigest(),
    }


def _metadata_value(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, (tuple, list)):
        return ", ".join(_metadata_value(item) for item in value)
    return str(value)


def extract_metadata(data: bytes) -> tuple[dict[str, str], list[str]]:
    try:
        with Image.open(io.BytesIO(data)) as image:
            exif = image.getexif()
            metadata = {
                ExifTags.TAGS.get(tag, f"Tag {tag}"): _metadata_value(value)
                for tag, value in exif.items()
            }
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise InvalidImageError("Could not read image metadata.") from error

    software = metadata.get("Software", "")
    ai_software_names = (
        "stable diffusion",
        "midjourney",
        "dall-e",
        "dalle",
        "firefly",
        "generative fill",
        "comfyui",
        "automatic1111",
        "invokeai",
        "novelai",
    )
    software_flags = [
        f"Software tag identifies {software}"
    ] if any(name in software.casefold() for name in ai_software_names) else []
    return metadata, software_flags


def make_ela_preview(data: bytes, quality: int = 90, amplification: int = 10) -> str:
    try:
        with Image.open(io.BytesIO(data)) as source:
            source = source.convert("RGB")
            compressed = io.BytesIO()
            source.save(compressed, format="JPEG", quality=quality)
            compressed.seek(0)
            with Image.open(compressed) as recompressed:
                difference = ImageChops.difference(source, recompressed)
                difference = difference.point(lambda value: min(value * amplification, 255))
                output = io.BytesIO()
                difference.save(output, format="WEBP", quality=80)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise InvalidImageError("Could not generate an ELA preview.") from error
    return base64.b64encode(output.getvalue()).decode("ascii")
