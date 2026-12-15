<div align="center">
  <img src="./assets/banner.svg" alt="NoirLens AI Image Detector" width="100%">
</div>

# AI Image Detector

NoirLens is a local-first web app that estimates whether an image may be AI-generated. It combines a swappable Hugging Face image classifier with EXIF/software tags, C2PA Content Credentials, file hashes, an Error Level Analysis (ELA) preview, and an animated AI-score gauge.

**Live app:** https://eyesgram-production.up.railway.app

> **Not a verdict.** Detector scores can be wrong. ELA is an editing clue only. Missing EXIF is not proof of AI generation, and C2PA credentials do not establish that an image depicts the truth.

## Project layout

```text
backend/
  app/
    c2pa_reader.py    # C2PA manifest/validation reader, no remote manifest fetch
    config.py         # Upload, pixel, and model settings
    detector.py       # Local Transformers inference and score mapping
    heatmap.py        # CNN Grad-CAM and transformer occlusion maps
    image_utils.py    # Magic-byte validation, EXIF, hashes, ELA
    main.py           # FastAPI endpoints and request rate limits
    report.py         # PDF report generation
    schemas.py        # Bounded report request validation
    service.py        # Analysis orchestration
  tests/              # Backend and report tests
frontend/
  src/
    App.tsx           # Responsive React interface
    index.css         # Noir theme and Tailwind layers
    types.ts          # API result shape
  package.json
requirements.txt      # Python dependencies
```

## Setup

Use Python 3.11 or newer and Node.js 20 or newer. From the project root, create a virtual environment and install the backend dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

In a second terminal, install the frontend dependencies:

```bash
cd frontend
npm install
```

Start the API from the project root:

```bash
source .venv/bin/activate
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Start the web app in another terminal:

```bash
cd frontend
npm run dev
```

Open the local address printed by Vite (normally `http://127.0.0.1:5173`). Keep the API bound to loopback; this development app is not configured for public deployment.

The detector loads `Organika/sdxl-detector` by default. The first inference downloads model weights/configuration from Hugging Face if they are not cached; **the image itself is passed only to the local API and is not sent to Hugging Face or another image-analysis service**. Subsequent inference runs locally. To require cached files and disable model downloads:

```bash
EYESGRAM_MODEL_LOCAL_ONLY=true uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

To select another compatible Transformers image-classification model:

```bash
EYESGRAM_MODEL_ID=organization/model-name uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

The selected model must return an `artificial`/`AI` and/or `human`/`real` label. The bundled model's card reports lower performance on some non-SDXL generators and says the model is intended for non-commercial, personal or educational fair use; review its current terms before use.

### Troubleshooting detector setup

On Windows in the VS Code PowerShell terminal, install the project dependencies into its virtual environment and check the detector packages:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -c "import torch, transformers; print('torch', torch.__version__, 'transformers', transformers.__version__)"
```

If PowerShell says script execution is disabled, allow activation for this terminal only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

The first analysis needs internet access to download model files from Hugging Face. If loading fails, check the API terminal for the model loader's reason. `EYESGRAM_MODEL_LOCAL_ONLY=true` prevents downloads and only works after the model has already been cached.

## Analysis and privacy

- Accepts JPEG, PNG, and WEBP, checked by file signature and image decoding; maximum upload size is 10 MiB and maximum decoded image size is 25 megapixels.
- Requests are limited to 10 per minute per client IP. No proxy forwarding headers are trusted by default.
- The upload is read for analysis and the request upload is closed after the response. The app does not save originals or analysis reports to disk.
- C2PA remote manifest fetching and certificate-anchor trust are disabled. The report indicates that certificate trust is not established; a credential manifest is not a guarantee of truth.
- SHA-256 and MD5 are computed over the original uploaded bytes. MD5 is included only as a legacy fingerprint, not a security guarantee.
- ELA compares the image with a JPEG recompression and amplifies differences for display; it is not an authenticity test.
- A model sensitivity map uses Grad-CAM for supported CNN model types and occlusion sensitivity for transformer models such as the default Swin detector. It visualizes model behavior, not image provenance or authenticity.
- A PDF includes the sensitivity visualization and method with an explicit interpretation caveat. It does not include or re-upload the original image.

## Tests and production build

Run backend tests from the project root:

```bash
source .venv/bin/activate
python -m pytest -q backend/tests
```

Build and type-check the frontend:

```bash
cd frontend
npm run build
```

Model inference requires downloading/installing the model and is intentionally not invoked by the unit tests.
