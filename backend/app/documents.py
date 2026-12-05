"""Authenticated certificate uploads and private library reads."""
import base64
import hashlib
import json
from pathlib import PurePath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request as ServerRequest, urlopen
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool

from .supabase_api import PROJECT_URL, PUBLIC_KEY, request_project

router = APIRouter(prefix="/api/v1/documents")
LIMIT = 10 * 1024 * 1024
FORMATS = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".png": ("image/png", bytes.fromhex("89504e470d0a1a0a")),
    ".jpg": ("image/jpeg", bytes.fromhex("ffd8ff")),
}
FORMATS[".jpeg"] = FORMATS[".jpg"]


def session(credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False))):
    if credentials is None:
        raise HTTPException(401, "Sign in to open your library.")
    token = credentials.credentials
    user = request_project("/auth/v1/user", token=token)
    return user["id"], token


def remote(path, token, *, body=None, headers=None, method=None):
    request = ServerRequest(PROJECT_URL.rstrip("/") + path, method=method, data=body, headers={
        "apikey": PUBLIC_KEY, "Authorization": f"Bearer {token}",
        **(headers or {}),
    })
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            info = json.loads(error.read())
        except ValueError:
            info = {}
        if error.code == 409 or info.get("error") in {"Duplicate", "ResourceAlreadyExists"}:
            raise HTTPException(409, "This certificate is already in your library.") from error
        if error.code in (401, 403, 404):
            raise HTTPException(error.code, "Certificate unavailable.") from error
        raise HTTPException(502, "The library service could not complete the request.") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise HTTPException(503, "The library service could not be reached.") from error


@router.post("/uploads", status_code=201)
async def upload(request: Request, background: BackgroundTasks, filename: str = Query(min_length=1,max_length=240),
                 batch_id: UUID | None = None, identity=Depends(session)):
    if "/" in filename or "\\" in filename or any(ord(c)<32 for c in filename):
        raise HTTPException(422, "Invalid filename.")
    fmt = FORMATS.get(PurePath(filename).suffix.lower())
    if fmt is None:
        raise HTTPException(415, "Choose a PDF, JPG or PNG certificate.")
    content = bytearray()
    async for block in request.stream():
        if len(content) + len(block) > LIMIT:
            raise HTTPException(413, "Choose a file of 10 MB or less.")
        content.extend(block)
    if not content.startswith(fmt[1]):
        raise HTTPException(415, "The file content does not match its extension.")
    user, token = identity
    digest = hashlib.sha256(content).hexdigest()
    batch = str(batch_id or uuid4())
    metadata = base64.b64encode(json.dumps({"filename":filename,"batch_id":batch}).encode()).decode()
    await run_in_threadpool(remote, f"/storage/v1/object/certificates/{user}/{digest}", token,
                            body=bytes(content), headers={"Content-Type":fmt[0],"x-metadata":metadata,"x-upsert":"false"})
    from .intake import schedule_uploaded
    background.add_task(schedule_uploaded, f"{user}/{digest}", token)
    return {"batch_id": batch, "filename": filename}


@router.get("")
def documents(offset: int = Query(default=0,ge=0), limit: int = Query(default=30,ge=1,le=100),
              experience:bool=False, identity=Depends(session)):
    query = urlencode({"select":"id,filename,mime_type,size_bytes,created_at,state,category,method,reason,excerpt,started_at","order":"created_at.desc,id.desc",
                       "limit":limit,"offset":offset})
    from .evidence_details import document_source
    from .experience import is_experience,group_roles
    if experience:
        from .jobs import all_rows
        rows=all_rows("/rest/v1/documents?select=*&state=in.(confirmed,ready)",identity[1])
        rows=[r for r in rows if is_experience(r)]
        sources={r["id"]:document_source(r) for r in rows}
        lines=[dict(source_id=r["id"],section="experience",text=sources[r["id"]]["formal_text"]) for r in rows]
        by_id={r["id"]:r for r in rows}
        rows=[{**by_id[l["source_id"]],"related_documents":[{"id":k,"filename":by_id[k]["filename"]} for k in l.get("related_ids",[])]} for l in group_roles(lines,sources)][offset:offset+limit]
    else:
        rows=remote("/rest/v1/documents?"+query,identity[1])
    for row in rows:
        row["key_details"]=document_source(row)["key_details"] if row.get("excerpt") else {}
        if is_experience(row):row["category"]="Experience"
    return rows


@router.get("/{document_id}/download")
def download(document_id: UUID, attachment: bool = True, identity=Depends(session)):
    token = identity[1]
    rows = remote(f"/rest/v1/documents?id=eq.{document_id}&select=filename,object_path",token)
    if not rows:
        raise HTTPException(404, "Certificate unavailable.")
    row = rows[0]
    signed = remote("/storage/v1/object/sign/certificates/"+row["object_path"],token,
                    body=b'{"expiresIn":60}',headers={"Content-Type":"application/json"})
    url = PROJECT_URL.rstrip("/") + "/storage/v1" + signed["signedURL"]
    if attachment:
        url += "&download=" + quote(row["filename"],safe="")
    return {"url":url}

