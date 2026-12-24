"""Private beta. Replace the allowlist with verified billing entitlements at launch."""
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from .documents import session
from .membership import active
from .layouts import LAYOUTS, resolve_layout

router = APIRouter(prefix="/resume-templates")
MAX_BYTES = 3*1024*1024


def permitted(identity):
    return (bool(identity[0]) and str(identity[0]) in os.getenv("TEMPLATE_BETA_USERS","").split(",")) or active(identity)


def check_access(identity, key):
    if key not in LAYOUTS and not permitted(identity):
        raise HTTPException(403, "Custom layouts require template access.")


def describe(key):
    try:
        return dict(key=key, **asdict(resolve_layout(key)))
    except ValueError:
        raise HTTPException(422, "Choose a supported resume template.") from None


@router.get("/custom")
def custom(response: Response, key: str="", identity=Depends(session)):
    response.headers["Cache-Control"]="private, no-store"
    allowed = permitted(identity)
    return {"allowed":allowed, "layout":describe(key) if key and allowed else None}


def read_layout(data):
    try:
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("template_reader.py"))],
            input=data, capture_output=True, timeout=8, check=True,
            env={k:os.environ[k] for k in ("PATH","SystemRoot","LD_LIBRARY_PATH","PYTHONPATH") if k in os.environ})
        return describe(result.stdout.decode().strip())
    except subprocess.TimeoutExpired:
        raise HTTPException(422, "Reading took too long. Try a simpler resume.") from None
    except subprocess.CalledProcessError:
        raise HTTPException(422, "Use an unlocked, text-based resume with at least two standard English section headings.") from None
    except OSError:
        raise HTTPException(503, "Template reading is currently unavailable.") from None


@router.post("/custom")
async def upload(request: Request, response: Response, identity=Depends(session)):
    await run_in_threadpool(check_access,identity, "custom")
    response.headers["Cache-Control"]="private, no-store"
    data = bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>MAX_BYTES:
            raise HTTPException(413, "Choose a file up to 3 MB.")
        data.extend(chunk)
    if not data.startswith((b"%PDF-",b"PK\x03\x04")):
        raise HTTPException(415, "Choose a PDF or DOCX file.")
    return await run_in_threadpool(read_layout, bytes(data))
