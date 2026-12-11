import hashlib
import json
from pathlib import PurePath
from typing import Literal
from urllib.parse import quote,urlencode
from uuid import UUID

from fastapi import APIRouter,Depends,HTTPException,Query,Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .documents import LIMIT,remote,session
from .project_reader import read_file,propose,repository_key,read_repo,clean_tools
from .supabase_api import PROJECT_URL, PUBLIC_KEY
from urllib.request import Request as StorageRequest, urlopen
from urllib.error import HTTPError, URLError

router=APIRouter(prefix="/api/v1/projects")
TABLE="/rest/v1/projects"
MIME={".pdf":"application/pdf",".docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

def project_view(row):
    return {**row,**{k:{**row[k],"tools":clean_tools(row[k].get("tools",[]))} for k in ("details","extracted")}}

def existing(token,kind,key):
    rows=remote(TABLE+"?"+urlencode({"source_type":"eq."+kind,"source_key":"eq."+key}),token)
    return project_view(rows[0]) if rows else None

def save(token,kind,key,name,text,fields):
    fields={**fields,"tools":clean_tools(fields.get("tools",[]))}
    row={"source_type":kind,"source_key":key,"source_name":name,"source_excerpt":text[:24000],
         "extracted":fields,"details":fields}
    try:
        return remote(TABLE,token,body=json.dumps(row).encode(),headers={"Content-Type":"application/json","Prefer":"return=representation"})[0]
    except HTTPException as err:
        if err.status_code==409:
            duplicate=existing(token,kind,key)
            if duplicate: return duplicate
        raise

def import_file(data,name,identity, *, stored=False):
    user,token=identity
    key=hashlib.sha256(data).hexdigest()
    saved=existing(token,"document",key)
    if saved: return saved
    text=read_file(data,name)
    if not text.strip(): raise HTTPException(422,"No readable project text found. Try a clearer document.")
    fields=propose(text,PurePath(name).stem)
    if stored:
        return save(token,"document",key,name,text,fields)
    try:
        remote("/storage/v1/object/project-files/"+user+"/"+key,token,body=data,
               headers={"Content-Type":MIME[PurePath(name).suffix.lower()],"x-upsert":"false"})
    except HTTPException as err:
        if err.status_code!=409: raise
    return save(token,"document",key,name,text,fields)

@router.post("/from-document")
async def document(request:Request, filename:str=Query(min_length=1,max_length=240), identity=Depends(session)):
    if "/" in filename or "\\" in filename or any(ord(c)<32 for c in filename) or PurePath(filename).suffix.lower() not in MIME:
        raise HTTPException(415,"Choose a PDF or Word .docx file.")
    data=bytearray()
    async for block in request.stream():
        if len(block)+len(data)>LIMIT: raise HTTPException(413,"Choose a project file of 10 MiB or less.")
        data.extend(block)
    return await run_in_threadpool(import_file,bytes(data),filename,identity)

class StoredProject(BaseModel):
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    filename: str = Field(min_length=1,max_length=240)

@router.post("/from-storage")
def stored_project(body:StoredProject, identity=Depends(session)):
    user,token=identity
    suffix=PurePath(body.filename).suffix.lower()
    if suffix not in MIME or any(c in "/\\" or ord(c)<32 for c in body.filename):
        raise HTTPException(415,"Choose a PDF or Word .docx file.")
    url=f"{PROJECT_URL}/storage/v1/object/authenticated/project-files/{user}/{body.digest}"
    req=StorageRequest(url,headers={"apikey":PUBLIC_KEY,"Authorization":"Bearer "+token})
    try:
        with urlopen(req,timeout=30) as response:
            data=response.read(LIMIT+1)
    except HTTPError as error:
        raise HTTPException(404 if error.code in (400,403,404) else 502,"Project file unavailable.") from error
    except (URLError,TimeoutError) as error:
        raise HTTPException(503,"Could not reach project storage.") from error
    if len(data)>LIMIT:
        raise HTTPException(413,"Choose a project file of 10 MiB or less.")
    if hashlib.sha256(data).hexdigest()!=body.digest or not data.startswith(b"%PDF-" if suffix==".pdf" else b"PK\x03\x04"):
        raise HTTPException(422,"Project file does not match its upload.")
    return import_file(data,body.filename,identity,stored=True)

class Repository(BaseModel):
    url:str=Field(max_length=300)

@router.post("/from-github")
def repository(body:Repository,identity=Depends(session)):
    token=identity[1]
    key=repository_key(body.url)
    saved=existing(token,"github",key)
    if saved: return refresh_repository(UUID(saved["id"]),identity)
    text,fields=read_repo(key)
    return save(token,"github",key,key,text,fields)

@router.post("/{project_id}/refresh")
def refresh_repository(project_id:UUID,identity=Depends(session)):
    token=identity[1]
    rows=remote(TABLE+f"?id=eq.{project_id}&source_type=eq.github",token)
    if not rows:raise HTTPException(404,"Repository unavailable.")
    row=rows[0]
    text,fields=read_repo(row["source_key"])
    details=row["details"]
    prior={name.casefold() for name in clean_tools(row["extracted"].get("tools",[]))}
    chosen=clean_tools(details.get("tools",[]))
    current={name.casefold() for name in fields["tools"]}
    kept=[name for name in chosen if name.casefold() not in prior or name.casefold() in current]
    refreshed=clean_tools([*kept,*(name for name in fields["tools"] if name.casefold() not in prior)])
    updated={**details,"tools":refreshed[:40]}
    guard={"id":"eq."+str(project_id),"details->tools":"eq."+json.dumps(details.get("tools",[]),separators=(",",":"))}
    for field in ("title","role","dates"):
        guard["details->>"+field]="eq."+details[field] if field in details else "is.null"
    saved=remote(TABLE+"?"+urlencode(guard),token,method="PATCH",
                 body=json.dumps({"details":updated,"extracted":fields,"source_excerpt":text}).encode(),
                 headers={"Content-Type":"application/json","Prefer":"return=representation"})
    if not saved:raise HTTPException(409,"Project details changed during the scan. Reload and retry.")
    return project_view(saved[0])


@router.get("")
def projects(offset:int=Query(0,ge=0),identity=Depends(session)):
    return [project_view(r) for r in remote(TABLE+f"?order=created_at.desc,id.desc&offset={offset}&limit=31",identity[1])]

class Details(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    tools:list[str]=Field(max_length=40)
    dates:str=Field(max_length=200)
    role:str=Field(max_length=200)

class Confirmation(BaseModel):
    details:Details
    tier:Literal["Feature it","Normal","Only if there is space"]="Normal"
    verify_edits:bool=False

@router.post("/{proposal_id}/confirm")
def confirm(proposal_id:UUID,body:Confirmation,identity=Depends(session)):
    d=body.details.model_dump()
    if not d['title'].strip() or any(len(t)>120 for t in d['tools']):
        raise HTTPException(422,"Check the project title and tool names.")
    originals=remote(TABLE+f"?id=eq.{proposal_id}&select=extracted,details,state",identity[1])
    if not originals: raise HTTPException(404,"Project unavailable.")
    original=project_view(originals[0])
    d["tools"]=clean_tools(d["tools"])
    already_verified=original["state"]=="confirmed" and d==original["details"]
    if any(d[k]!=original["extracted"].get(k) for k in ("title","tools","role")) and not (already_verified or body.verify_edits):
        raise HTTPException(422,"Verify your edited details before confirming.")
    payload={"details":d,"tier":body.tier,"state":"confirmed"}
    rows=remote(TABLE+f"?id=eq.{proposal_id}",identity[1],method="PATCH",body=json.dumps(payload).encode(),
                headers={"Content-Type":"application/json","Prefer":"return=representation"})
    if not rows: raise HTTPException(404,"Project unavailable.")
    return project_view(rows[0])

@router.get("/{project_id}/source")
def source(project_id:UUID,identity=Depends(session)):
    user,token=identity
    rows=remote(TABLE+f"?id=eq.{project_id}&select=source_type,source_key,source_name",token)
    if not rows: raise HTTPException(404,"Project unavailable.")
    row=rows[0]
    if row["source_type"]=="github":return {"url":"https://github.com/"+row["source_key"]}
    path="/storage/v1/object/sign/project-files/"+user+"/"+row["source_key"]
    signed=remote(path,token,body=b'{"expiresIn":60}',headers={"Content-Type":"application/json"})
    return {"url":PROJECT_URL.rstrip("/")+"/storage/v1"+signed["signedURL"]+"&download="+quote(row["source_name"],safe="")}

