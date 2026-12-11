import json
import os
from threading import Lock
from urllib.request import Request, urlopen
from uuid import UUID, uuid4
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from .documents import FORMATS, LIMIT, remote, session
from .reading import classify, read_certificate
from .supabase_api import PROJECT_URL, PUBLIC_KEY

router = APIRouter(prefix="/api/v1/intake")
# PDFium is not thread-safe. One reader also bounds OCR memory on a free server.
reader_lock = Lock()


def write(path, token, payload, method="POST"):
    return remote("/rest/v1/"+path, token, method=method,
                  body=json.dumps(payload).encode(),headers={"Content-Type":"application/json",
                  "Prefer":"return=representation"})


def process(doc, token, retry=False):
    with reader_lock:
        ticket = str(uuid4())
        if not write("rpc/claim_certificate",token,{"doc":doc["id"],"ticket":ticket,"retry_failed":retry}):
            return
        try:
            req = Request(PROJECT_URL+"/storage/v1/object/authenticated/certificates/"+doc["object_path"],
                          headers={"apikey":PUBLIC_KEY,"Authorization":"Bearer "+token})
            with urlopen(req,timeout=30) as response:
                data = response.read(LIMIT+1)
            if len(data)>LIMIT:
                raise ValueError("File exceeds the reading limit.")
            if not any(mime==doc["mime_type"] and data.startswith(signature) for mime,signature in FORMATS.values()):
                raise ValueError("Invalid certificate content.")
            result = classify(*read_certificate(data,doc["mime_type"]))
        except FileNotFoundError:
            result = {"state":"failed","reason":"OCR is unavailable on this server. Retry after Tesseract is installed, or choose a category manually."}
        except Exception:
            result = {"state":"failed","reason":"Could not read this file. View the original, retry, or choose a category manually."}
        result["lease"] = None
        path = f"certificate_reviews?document_id=eq.{doc['id']}&lease=eq.{ticket}"
        try:
            write(path,token,result,"PATCH")
        except HTTPException:
            write(path,token,{"state":"failed","lease":None,"reason":"Could not save the extracted text. Retry reading."},"PATCH")


def schedule_uploaded(path,token):
    rows=remote("/rest/v1/documents?select=id,object_path,mime_type&object_path=eq."+path,token)
    if rows:
        process(rows[0],token)


@router.post("/{doc_id}/read",status_code=202)
def read(doc_id:UUID, background:BackgroundTasks, identity=Depends(session)):
    token=identity[1]
    rows=remote(f"/rest/v1/documents?select=id,object_path,mime_type&id=eq.{doc_id}",token)
    if not rows:
        raise HTTPException(404,"Certificate unavailable.")
    if os.environ.get("VERCEL"):
        process(rows[0],token,True)
    else:
        background.add_task(process,rows[0],token,True)
    return {"accepted":True}


class Choice(BaseModel):
    category: Literal["Achievement","Course completion","Participation","Experience"]


@router.post("/{doc_id}/category")
def choose(doc_id:UUID, choice:Choice, identity=Depends(session)):
    rows=write(f"certificate_reviews?document_id=eq.{doc_id}&state=in.(confirmed,ready,needs_review,failed)",
               identity[1],{"category":choice.category,"state":"confirmed","reason":"Category chosen by you."},"PATCH")
    if not rows:
        raise HTTPException(409,"Refresh the library and check the current review state.")
    return {"state":"confirmed"}


class Selection(BaseModel):
    documents:list[UUID]=Field(min_length=1,max_length=100)


@router.post("/confirm")
def confirm(selection:Selection,identity=Depends(session)):
    count=write("rpc/confirm_certificates",identity[1],{"docs":[str(i) for i in selection.documents]})
    return {"confirmed":count}

