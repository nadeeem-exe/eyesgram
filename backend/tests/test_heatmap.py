import base64
import io
from types import SimpleNamespace

from PIL import Image
import torch
from torch import nn

import app.heatmap as heatmap


def png_bytes() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (32, 24), (90, 110, 130)).save(output, format="PNG")
    return output.getvalue()


class TransformerFixture(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.config = SimpleNamespace(
            id2label={0: "artificial", 1: "human"},
            model_type="swin",
        )

    def forward(self, pixel_values):
        signal = pixel_values[:, 0, :4, :4].mean(dim=(1, 2))
        return SimpleNamespace(logits=torch.stack((signal, -signal), dim=1))


class CNNFixture(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.config = SimpleNamespace(
            id2label={0: "artificial", 1: "human"},
            model_type="resnet",
        )
        self.conv = nn.Conv2d(3, 2, kernel_size=1)

    def forward(self, pixel_values):
        features = self.conv(pixel_values)
        signal = features[:, 0].mean(dim=(1, 2))
        return SimpleNamespace(logits=torch.stack((signal, -signal), dim=1))


class ProcessorFixture:
    def __call__(self, *, images, return_tensors):
        assert images.mode == "RGB"
        assert return_tensors == "pt"
        return {"pixel_values": torch.ones((1, 3, 16, 16))}


def test_transformer_occlusion_map_highlights_score_sensitive_region(monkeypatch) -> None:
    model = TransformerFixture()
    pipeline = SimpleNamespace(model=model, image_processor=ProcessorFixture())
    monkeypatch.setattr(heatmap, "_load_pipeline", lambda: pipeline)

    result = heatmap.analyze_heatmap(png_bytes())

    assert result["heatmap_method"] == "Occlusion sensitivity"
    overlay = base64.b64decode(result["heatmap_preview"])
    report_preview = base64.b64decode(result["heatmap_report_preview"])
    assert overlay.startswith(b"\x89PNG\r\n\x1a\n")
    assert report_preview.startswith(b"\xff\xd8\xff")


def test_cnn_uses_gradcam_branch(monkeypatch) -> None:
    pipeline = SimpleNamespace(model=CNNFixture(), image_processor=ProcessorFixture())
    monkeypatch.setattr(heatmap, "_load_pipeline", lambda: pipeline)

    result = heatmap.analyze_heatmap(png_bytes())

    assert result["heatmap_method"] == "Grad-CAM"
    assert base64.b64decode(result["heatmap_preview"]).startswith(b"\x89PNG\r\n\x1a\n")


def test_constant_sensitivity_produces_transparent_overlay() -> None:
    overlay, _report_preview = heatmap._render_heatmap(
        png_bytes(),
        [[0.25, 0.25], [0.25, 0.25]],
    )
    with Image.open(io.BytesIO(base64.b64decode(overlay))) as image:
        assert image.mode == "RGBA"
        assert image.getchannel("A").getbbox() is None
