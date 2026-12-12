"""tetrio-mp4 public conversion on Modal free Starter credits ($30/month).

Deploy (owner account required, CPU-only needs no GPU/payment activation):
    pip install modal
    modal setup
    modal deploy server/modal/app.py

Endpoint: POST /convert  multipart file=<replay.ttrm>  -> video/mp4
Abuse controls: size cap, 1 concurrent container, short timeout.
Set a Modal workspace spend limit / alerts so usage stops near the free credit.
"""
import subprocess
import tempfile
from pathlib import Path

import modal
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

MAX_BYTES = 20 * 1024 * 1024  # replay upload cap
RELEASE = "https://github.com/muse1215/tetrio-mp4/releases/download/v1/tetrio-mp4-linux.sh"

image = (
    modal.Image.debian_slim()
    .apt_install("ffmpeg", "curl", "ca-certificates")
    .pip_install("fastapi[standard]")
    .run_commands(
        f"curl -fsSL {RELEASE} -o /usr/local/bin/tetrio-mp4-single.sh",
        "chmod +x /usr/local/bin/tetrio-mp4-single.sh",
    )
)

app = modal.App("tetrio-mp4-convert", image=image)
web = FastAPI()


@web.post("/convert")
async def convert(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "replay too large")
    if not (file.filename or "").endswith((".ttrm", ".ttr")):
        raise HTTPException(400, "expected .ttrm/.ttr replay")
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "replay.ttrm"
        src.write_bytes(data)
        out = Path(td) / "replay.mp4"
        proc = subprocess.run(
            ["/usr/local/bin/tetrio-mp4-single.sh", str(src), "-o", str(out)],
            capture_output=True, text=True, timeout=1500,
        )
        if proc.returncode != 0 or not out.exists():
            raise HTTPException(500, (proc.stderr or proc.stdout)[-2000:])
        return FileResponse(out, media_type="video/mp4", filename="replay.mp4")


@app.function(cpu=8.0, memory=8192, timeout=1800, max_containers=1)
@modal.asgi_app()
def fastapi_app():
    return web
