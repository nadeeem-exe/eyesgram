import threading
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.staticfiles import StaticFiles

from app.config import MAX_UPLOAD_BYTES
from app.detector import DetectorUnavailableError
from app.image_utils import InvalidImageError
from app.report import build_pdf_report
from app.schemas import ReportRequest
from app.service import analyze


limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="AI Image Detector", version="1.0.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

_analysis_lock = threading.Lock()


class UploadBodyLimitMiddleware:
    def __init__(self, app: ASGIApp, maximum: int) -> None:
        self.app = app
        self.maximum = maximum

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] != "/api/analyze" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > self.maximum:
                    await self._reject(send)
                    return
            except ValueError:
                pass

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.maximum:
                await self._reject(send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        sent = False

        async def replay_body() -> Message:
            nonlocal sent
            if sent:
                return {"type": "http.disconnect"}
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay_body, send)

    @staticmethod
    async def _reject(send: Send) -> None:
        body = b'{"detail":"Request exceeds the upload limit."}'
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        })
        await send({"type": "http.response.body", "body": body})


app.add_middleware(
    UploadBodyLimitMiddleware,
    maximum=MAX_UPLOAD_BYTES + 256 * 1024,
)


FRONTEND_DIST = Path(__file__).resolve().parents[1] / "dist"


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze")
@limiter.limit("10/minute")
async def analyze_upload(request: Request, file: UploadFile = File(...)) -> dict:
    try:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds the 10 MB upload limit.")
        def run_analysis() -> dict:
            with _analysis_lock:
                return analyze(data, file.filename or "image")

        result = await run_in_threadpool(run_analysis)
        return result
    except InvalidImageError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except DetectorUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    finally:
        await file.close()


@app.post("/api/report")
@limiter.limit("10/minute")
def download_report(request: Request, report: ReportRequest) -> Response:
    pdf = build_pdf_report(report.model_dump())
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="analysis-{report.analysis_id}.pdf"',
            "Cache-Control": "no-store",
        },
    )


if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
