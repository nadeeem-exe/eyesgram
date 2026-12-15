import base64
import io
from typing import Any

from PIL import Image, ImageFilter

from app.detector import DetectorUnavailableError, _load_pipeline


_CNN_MODEL_TYPES = {
    "convnext",
    "convnextv2",
    "densenet",
    "efficientnet",
    "mobilenet_v1",
    "mobilenet_v2",
    "regnet",
    "resnet",
}


def _ai_class_index(model: Any) -> int:
    labels = getattr(model.config, "id2label", {})
    for index, label in labels.items():
        normalized = str(label).casefold().replace("_", " ").strip()
        if normalized in {"artificial", "ai", "ai generated", "synthetic", "fake"}:
            return int(index)
    raise DetectorUnavailableError(
        "The selected model does not expose a recognized AI class label for heatmap analysis."
    )


def _model_device(model: Any):
    import torch

    try:
        return next(model.parameters()).device
    except StopIteration:
        return torch.device("cpu")


def _occlusion_grid(model: Any, pixels: Any, ai_index: int) -> list[list[float]]:
    import torch

    _, _, height, width = pixels.shape
    window = max(1, min(height, width) // 4)
    stride = max(1, window // 2)

    def positions(length: int) -> list[int]:
        values = list(range(0, max(1, length - window + 1), stride))
        final = length - window
        if values[-1] != final:
            values.append(final)
        return values

    rows = positions(height)
    columns = positions(width)
    patches = [(top, left) for top in rows for left in columns]
    device_pixels = pixels.to(_model_device(model))

    with torch.inference_mode():
        baseline = model(pixel_values=device_pixels).logits.softmax(dim=-1)[0, ai_index].item()
        changes: list[float] = []
        batch_size = 8
        for start in range(0, len(patches), batch_size):
            batch_patches = patches[start : start + batch_size]
            masked = device_pixels.repeat(len(batch_patches), 1, 1, 1)
            for batch_index, (top, left) in enumerate(batch_patches):
                masked[
                    batch_index,
                    :,
                    top : top + window,
                    left : left + window,
                ] = 0
            scores = model(pixel_values=masked).logits.softmax(dim=-1)[:, ai_index]
            changes.extend(abs(baseline - float(score)) for score in scores.tolist())

    return [
        changes[index : index + len(columns)]
        for index in range(0, len(changes), len(columns))
    ]


def _gradcam_grid(model: Any, pixels: Any, ai_index: int) -> list[list[float]]:
    import torch
    from torch import nn

    target_layer = next(
        (
            layer
            for layer in reversed(list(model.modules()))
            if isinstance(layer, nn.Conv2d)
        ),
        None,
    )
    if target_layer is None:
        raise DetectorUnavailableError(
            "Grad-CAM was selected for this CNN, but it exposes no convolution layer."
        )

    captured: dict[str, Any] = {}

    def capture_activation(_module: Any, _inputs: Any, output: Any) -> None:
        if not isinstance(output, torch.Tensor) or output.ndim != 4:
            raise DetectorUnavailableError(
                "The CNN Grad-CAM layer did not produce a spatial feature map."
            )
        captured["activation"] = output
        output.register_hook(lambda gradient: captured.__setitem__("gradient", gradient))

    hook = target_layer.register_forward_hook(capture_activation)
    original_training_state = model.training
    model.eval()
    try:
        model.zero_grad(set_to_none=True)
        with torch.enable_grad():
            outputs = model(pixel_values=pixels.to(_model_device(model)))
            outputs.logits[0, ai_index].backward()
        activation = captured["activation"].detach()
        gradient = captured["gradient"].detach()
        weights = gradient.mean(dim=(2, 3), keepdim=True)
        cam = torch.relu((weights * activation).sum(dim=1))[0].cpu()
        return cam.tolist()
    finally:
        hook.remove()
        model.zero_grad(set_to_none=True)
        model.train(original_training_state)


def _render_heatmap(data: bytes, grid: list[list[float]]) -> tuple[str, str]:
    if not grid or not grid[0]:
        raise DetectorUnavailableError("The model did not produce a heatmap.")
    flattened = [max(0.0, value) for row in grid for value in row]
    low, high = min(flattened), max(flattened)
    if high <= low:
        intensities = [0] * len(flattened)
    else:
        intensities = [
            round(((value - low) / (high - low)) * 255)
            for value in flattened
        ]

    grayscale = Image.new("L", (len(grid[0]), len(grid)))
    grayscale.putdata(intensities)
    try:
        with Image.open(io.BytesIO(data)) as source:
            original = source.convert("RGB")
            original.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    except (OSError, Image.DecompressionBombError) as error:
        raise DetectorUnavailableError("Could not render the image heatmap.") from error

    grayscale = grayscale.resize(original.size, Image.Resampling.BICUBIC)
    grayscale = grayscale.filter(
        ImageFilter.GaussianBlur(radius=max(2, min(original.size) / 32))
    )
    red = grayscale.point(lambda value: min(255, 190 + value // 4))
    green = grayscale.point(lambda value: value // 3)
    blue = grayscale.point(lambda value: 16 + value // 8)
    alpha = grayscale.point(lambda value: value * 3 // 4)
    overlay = Image.merge("RGBA", (red, green, blue, alpha))

    overlay_output = io.BytesIO()
    overlay.save(overlay_output, format="PNG", optimize=True)
    composite = Image.alpha_composite(original.convert("RGBA"), overlay)
    report_output = io.BytesIO()
    composite.convert("RGB").save(report_output, format="JPEG", quality=86, optimize=True)
    return (
        base64.b64encode(overlay_output.getvalue()).decode("ascii"),
        base64.b64encode(report_output.getvalue()).decode("ascii"),
    )


def analyze_heatmap(data: bytes) -> dict[str, str]:
    from PIL import Image

    pipeline = _load_pipeline()
    model = pipeline.model
    processor = pipeline.image_processor
    ai_index = _ai_class_index(model)
    model_type = str(getattr(model.config, "model_type", "")).casefold()

    try:
        with Image.open(io.BytesIO(data)) as image:
            inputs = processor(images=image.convert("RGB"), return_tensors="pt")
    except (OSError, ValueError, TypeError) as error:
        raise DetectorUnavailableError("Could not prepare the image for heatmap analysis.") from error

    pixels = inputs.get("pixel_values")
    if pixels is None:
        raise DetectorUnavailableError(
            "The selected model's image processor did not return pixel values for heatmap analysis."
        )

    if model_type in _CNN_MODEL_TYPES:
        grid = _gradcam_grid(model, pixels, ai_index)
        method = "Grad-CAM"
    else:
        grid = _occlusion_grid(model, pixels, ai_index)
        method = "Occlusion sensitivity"

    overlay, report_preview = _render_heatmap(data, grid)
    return {
        "heatmap_preview": overlay,
        "heatmap_report_preview": report_preview,
        "heatmap_method": method,
        "heatmap_note": (
            "Highlights regions where model output changes with occlusion or Grad-CAM. "
            "This is an interpretation clue, not proof of image origin."
        ),
    }
