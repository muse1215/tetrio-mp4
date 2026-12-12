"""tetrio-mp4 public conversion on Modal Starter free credits ($30/month).

Owner deploy (account required; CPU-only, no GPU):
    pip install modal
    modal setup            # browser auth with owner's Modal account
    modal deploy server/modal/app.py

API (CORS-open for GitHub Pages frontend server.html):
    GET  /health                 -> {"ok": true}
    POST /jobs  multipart file=<replay.ttrm> -> {"job_id": "..."}
    GET  /jobs/{job_id}          -> {"status": queued|running|done|error, ...}
    GET  /jobs/{job_id}/download -> video/mp4 (repeatable until 3-day expiry)

Abuse / cost controls:
    - upload cap 20 MB, .ttr/.ttrm only, basic JSON sanity check
    - at most MAX_CONCURRENT conversion containers (default 2)
    - per-IP: 1 running job, RATE_LIMIT jobs/hour (in-memory, best effort)
    - generous 6-hour job timeout (async job, not tied to HTTP request;
      closing the page does not stop conversion)
    - status/output retained 3 days for resume after reopening the page
    - Modal workspace spend limit MUST be set by owner before publicizing
      (see README.md) so usage stops instead of billing past free credits.
"""
import json
import os
import re
import subprocess
import tempfile
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

import modal
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

MAX_BYTES = 20 * 1024 * 1024
MAX_CONCURRENT = int(os.environ.get("MAX_CONCURRENT", "2"))
RATE_LIMIT_PER_HOUR = int(os.environ.get("RATE_LIMIT_PER_HOUR", "6"))
JOB_TIMEOUT = 6 * 3600  # generous: long replays must finish
OUTPUT_TTL = 3 * 24 * 3600  # keep result 3 days for page-reopen resume
RELEASE = "https://github.com/muse1215/tetrio-mp4/releases/download/v2/tetrio-mp4-linux.sh"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "curl", "ca-certificates")
    .pip_install("fastapi[standard]")
    .run_commands(
        f"curl -fsSL {RELEASE} -o /tmp/tetrio-mp4-linux.sh",
        "chmod +x /tmp/tetrio-mp4-linux.sh",
        # Install once at image build so each job skips self-extraction.
        "HOME=/root /tmp/tetrio-mp4-linux.sh install --yes || HOME=/root /tmp/tetrio-mp4-linux.sh install",
        "ls -la /root/.local/bin/tetrio-mp4",
    )
)

app = modal.App("tetrio-mp4-convert", image=image)
jobs = modal.Dict.from_name("tetrio-mp4-jobs", create_if_missing=True)
volume = modal.Volume.from_name("tetrio-mp4-outputs", create_if_missing=True)
OUT_DIR = Path("/outputs")



OPTION_CHOICES = {
    "background": {"on", "off", "transparent"},
    "audio": {"stereo", "mono", "off"},
    "resolution": {"1080p", "720p"},
    "fps": {"30", "60"},
    "bitrate": {"16", "10", "6"},
    "shake": {"on", "off"}, "stats": {"on", "off"},
    "countdown": {"on", "off"}, "intro": {"on", "off"}, "score": {"on", "off"},
    "bgm": {"replay", "none"},
    "mode": {"auto", "league", "room", "quickplay", "40l", "blitz", "default"},
    "player": {"both", "1", "2"}, "right": {"1", "2"},
    "qpresult": {"real", "full"},
}

def validate_options(raw: dict) -> dict:
    opts = {}
    for key, choices in OPTION_CHOICES.items():
        val = str(raw.get(key) or "").strip()
        if val:
            if val not in choices:
                raise HTTPException(400, f"invalid {key}: {val}")
            opts[key] = val
    rounds = str(raw.get("rounds") or "").strip()
    if rounds:
        if not re.fullmatch(r"[0-9]+([,-][0-9]+)*", rounds.replace(" ", "")):
            raise HTTPException(400, "invalid rounds (e.g. 1,3,5-7)")
        opts["rounds"] = rounds.replace(" ", "")
    gap = str(raw.get("gap") or "").strip()
    if gap:
        try:
            g = float(gap)
        except ValueError:
            raise HTTPException(400, "invalid gap")
        if not 0 <= g <= 10:
            raise HTTPException(400, "gap must be 0-10 seconds")
        opts["gap"] = str(g)
    return opts

def build_args(opts: dict):
    args, ext = [], "mp4"
    if opts.get("background") == "transparent":
        args.append("--transparent"); ext = "webm"
    elif opts.get("background"):
        args += ["--background", opts["background"]]
    if opts.get("audio"): args += ["--audio", opts["audio"]]
    if opts.get("resolution") == "720p": args.append("--720p")
    if opts.get("fps"): args += ["--fps", opts["fps"]]
    if opts.get("bitrate"): args += ["--bitrate", opts["bitrate"]]
    for k in ("shake", "stats", "countdown", "intro", "score"):
        if opts.get(k): args += [f"--{k}", opts[k]]
    if opts.get("rounds"): args += ["--rounds", opts["rounds"]]
    if opts.get("gap"): args += ["--gap", opts["gap"]]
    if opts.get("bgm"): args += ["--bgm", opts["bgm"]]
    if opts.get("mode") and opts["mode"] != "auto": args += ["--mode", opts["mode"]]
    if opts.get("player") and opts["player"] != "both": args += ["--player", opts["player"]]
    if opts.get("right"): args += ["--right", opts["right"]]
    if opts.get("qpresult"): args += ["--qpresult", opts["qpresult"]]
    return args, ext

@app.function(cpu=8.0, memory=8192, timeout=JOB_TIMEOUT + 300,
              max_containers=MAX_CONCURRENT, volumes={str(OUT_DIR): volume})
def convert_job(job_id: str, data: bytes, filename: str, options: dict | None = None):
    jobs[job_id] = {"status": "running", "started": time.time()}
    try:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "replay.ttrm"
            src.write_bytes(data)
            extra_args, ext = build_args(options or {})
            out = Path(td) / f"replay.{ext}"
            proc = subprocess.Popen(
                ["/root/.local/bin/tetrio-mp4", str(src), "-o", str(out),
                 "--jobs", "8", "--preset", "ultrafast", "--renderer", "skia", *extra_args],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                env={**os.environ, "HOME": "/root"},
            )
            tail_lines = []
            last_update = 0.0
            assert proc.stdout is not None
            for line in proc.stdout:
                tail_lines.append(line)
                tail_lines = tail_lines[-50:]
                # Gauge lines look like: 生成 [████] 42% 123/456 frames ...
                if "%" in line and time.time() - last_update > 10:
                    last_update = time.time()
                    info = jobs.get(job_id) or {}
                    info.update(status="running", progress=line.strip()[-120:])
                    jobs[job_id] = info
            proc.wait(timeout=JOB_TIMEOUT)
            if proc.returncode != 0 or not out.exists():
                tail = "".join(tail_lines)[-1500:]
                jobs[job_id] = {"status": "error", "error": tail,
                                "finished": time.time()}
                return
            dest = OUT_DIR / f"{job_id}.{ext}"
            dest.write_bytes(out.read_bytes())
            volume.commit()
            jobs[job_id] = {"status": "done", "size": dest.stat().st_size, "ext": ext,
                            "finished": time.time(),
                            "expires": time.time() + OUTPUT_TTL}
    except subprocess.TimeoutExpired:
        jobs[job_id] = {"status": "error", "error": "conversion timed out",
                        "finished": time.time()}
    except Exception as e:  # noqa: BLE001 - report to user, don't crash silently
        jobs[job_id] = {"status": "error", "error": str(e)[-1500:],
                        "finished": time.time()}


web = FastAPI(title="tetrio-mp4-convert")
web.add_middleware(
    CORSMiddleware, allow_origins=["https://muse1215.github.io"],
    allow_methods=["GET", "POST"], allow_headers=["*"],
)
_ip_hits: dict[str, deque] = defaultdict(deque)
_ip_running: dict[str, str] = {}


@web.get("/health")
async def health():
    return {"ok": True, "max_concurrent": MAX_CONCURRENT}


@web.post("/jobs")
async def create_job(request: Request, file: UploadFile = File(...),
                     background: str = Form(""), audio: str = Form(""),
                     resolution: str = Form(""), fps: str = Form(""),
                     bitrate: str = Form(""), shake: str = Form(""),
                     stats: str = Form(""), countdown: str = Form(""),
                     intro: str = Form(""), score: str = Form(""),
                     rounds: str = Form(""), gap: str = Form(""),
                     bgm: str = Form(""), mode: str = Form(""),
                     player: str = Form(""), right: str = Form(""),
                     qpresult: str = Form("")):
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() \
        or (request.client.host if request.client else "unknown")
    now = time.time()
    hits = _ip_hits[ip]
    while hits and hits[0] < now - 3600:
        hits.popleft()
    if len(hits) >= RATE_LIMIT_PER_HOUR:
        raise HTTPException(429, "rate limit: try again later")
    running = _ip_running.get(ip)
    if running and (jobs.get(running) or {}).get("status") in ("queued", "running"):
        raise HTTPException(429, "previous conversion still running")
    if not (file.filename or "").lower().endswith((".ttrm", ".ttr")):
        raise HTTPException(400, "expected .ttrm/.ttr replay")
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "replay too large (max 20 MB)")
    try:
        json.loads(data[:200000].decode("utf-8", "ignore").rstrip("\x00") or "{}")
    except Exception:
        pass  # replay may not be plain JSON head; converter validates fully
    options = validate_options(locals())
    job_id = uuid.uuid4().hex
    jobs[job_id] = {"status": "queued", "created": now, "options": options}
    hits.append(now)
    _ip_running[ip] = job_id
    convert_job.spawn(job_id, data, file.filename or "replay.ttrm", options)
    return {"job_id": job_id, "status": "queued"}


@web.get("/jobs/{job_id}")
async def job_status(job_id: str):
    info = jobs.get(job_id)
    if not info:
        raise HTTPException(404, "job not found")
    return {"job_id": job_id, **{k: v for k, v in info.items()}}


@web.get("/jobs/{job_id}/download")
async def job_download(job_id: str):
    info = jobs.get(job_id)
    if not info or info.get("status") != "done":
        raise HTTPException(404, "not ready")
    volume.reload()
    ext = info.get("ext") or "mp4"
    path = OUT_DIR / f"{job_id}.{ext}"
    if not path.exists():
        raise HTTPException(410, "output expired")

    if info.get("expires") and time.time() > info["expires"]:
        raise HTTPException(410, "output expired")
    # Keep output until expiry so reopening the page can download again.
    return FileResponse(path, media_type="video/webm" if ext == "webm" else "video/mp4", filename=f"replay.{ext}")


@app.function(cpu=1.0, memory=1024, timeout=300, max_containers=2,
              volumes={str(OUT_DIR): volume})
@modal.asgi_app()
def fastapi_app():
    return web


@app.function(cpu=1.0, memory=512, timeout=600,
              volumes={str(OUT_DIR): volume},
              schedule=modal.Cron("0 3 * * *"))
def cleanup_expired():
    """Delete outputs/status past expiry (daily)."""
    now = time.time()
    volume.reload()
    for path in list(OUT_DIR.glob("*.mp4")) + list(OUT_DIR.glob("*.webm")):
        info = jobs.get(path.stem) or {}
        if info.get("expires", 0) < now:
            path.unlink(missing_ok=True)
    volume.commit()
