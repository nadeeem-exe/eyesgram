import io
import json
from typing import Any


def inspect_c2pa(data: bytes, image_format: str) -> dict[str, Any]:
    try:
        import c2pa
    except ImportError:
        return {
            "available": False,
            "has_manifest": False,
            "status": "unavailable",
            "details": "Install c2pa-python to enable Content Credentials verification.",
        }

    mime_type = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}[
        image_format
    ]
    try:
        settings = c2pa.Settings.from_dict(
            {"verify": {"remote_manifest_fetch": False, "verify_cert_anchors": False}}
        )
        with c2pa.Context(settings) as context:
            with c2pa.Reader(mime_type, io.BytesIO(data), context=context) as reader:
                report = json.loads(reader.detailed_json())
    except (c2pa.C2paError, OSError, ValueError, TypeError) as error:
        return {
            "available": True,
            "has_manifest": False,
            "status": "unavailable",
            "details": f"Credentials could not be verified: {type(error).__name__}.",
        }

    manifests = report.get("manifests", {})
    has_manifest = bool(manifests)
    status = report.get("validation_status") or report.get("validation_state")
    if isinstance(status, list):
        status = "; ".join(
            str(item.get("code", item)) if isinstance(item, dict) else str(item)
            for item in status
        )
    return {
        "available": True,
        "has_manifest": has_manifest,
        "status": str(status) if status else ("present; trust not established" if has_manifest else "none found"),
        "details": "Signature and manifest validation only; certificate trust is not established.",
    }
