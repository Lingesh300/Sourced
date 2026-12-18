"""Read certificate text locally. Never send source files to a model."""
from .experience import COMPLETION
import io
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageOps
from pypdf import PdfReader

RULES = json.loads((Path(__file__).parent / "rules/certificates.json").read_text())
CATEGORIES = tuple(RULES)


def ocr(image):
    if image.width * image.height > 30_000_000:
        raise ValueError("Image too large to read. Try a smaller scan.")
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2400, 2400))
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    native = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    if native:
        command = [native, "stdin", "stdout", "-l", "eng"]
    elif os.environ.get("VERCEL"):
        import sys
        command = [sys.executable, str(Path(__file__).with_name("ocr_worker.py"))]
    else:
        script = Path(__file__).resolve().parents[1] / "ocr/read.cjs"
        if not (script.parent / "node_modules/tesseract.js").is_dir():
            raise FileNotFoundError("Install the local OCR dependencies.")
        command = ["node", str(script)]
    completed = subprocess.run(
        command,
        input=stream.getvalue(), capture_output=True, timeout=35, check=True,
    )
    return completed.stdout.decode("utf-8", errors="replace")


def read_certificate(data, mime, max_pages=8):
    if mime != "application/pdf":
        with Image.open(io.BytesIO(data)) as image:
            return ocr(image), "OCR"
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted or len(reader.pages) > max_pages:
        raise ValueError("Use an unlocked PDF of up to eight pages, with one certificate per file.")
    parts, methods = [], set()
    for index, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if len(re.sub(r"\s", "", text)) >= 24:
            methods.add("Text")
        else:
            with pdfium.PdfDocument(data) as pdf:
                pdf_page = pdf[index]
                width, height = pdf_page.get_size()
                image = pdf_page.render(scale=min(2.5, 2200/max(width,height))).to_pil()
                text = ocr(image)
            methods.add("OCR")
        parts.append(text)
    return "\n".join(parts), ("Text + OCR" if len(methods)>1 else next(iter(methods),"Text"))


def classify(text, method):
    excerpt = " ".join(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", " ", text).split())
    signals = [("Experience","documented work experience")] if COMPLETION.search(excerpt) and not re.search(r"(?:course|training module) (?:on|in|titled) (?:an? )?internship",excerpt,re.I) else []
    for category, phrases in RULES.items():
        for phrase in phrases:
            if phrase in {"successfully completed","successfully completing"} and not re.search(r"\bcourse\b|\bcurriculum\b",excerpt,re.I):continue
            if re.search(r"\b"+re.escape(phrase)+r"\b", excerpt, re.IGNORECASE):
                signals.append((category, phrase))
                break
    if signals:
        category, phrase = signals[0]
        reason = f'Matched “{phrase}”.'
        if len(signals)>1:
            reason += " Also found: " + ", ".join(p for _,p in signals[1:]) + "."
        state = "confirmed"
    else:
        category, state = None, "needs_review"
        reason = "Choose a category. The wording was unclear." if excerpt else "No readable text found. Check the original and choose a category."
    return dict(category=category,state=state,reason=reason,method=method,excerpt=excerpt[:24000])

