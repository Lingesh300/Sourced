import hashlib
import json
from uuid import UUID

from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from .documents import remote,session
from .study import drill
from .job_analysis import analyse,rank

router=APIRouter(prefix="/api/v1/jobs")
TABLE="/rest/v1/jobs"
HEADERS={"Content-Type":"application/json","Prefer":"return=representation"}

def owned(job,token):
    rows=remote(TABLE+f"?id=eq.{job}",token)
    if not rows:raise HTTPException(404,"Job unavailable.")
    return rows[0]

def all_rows(path,token):
    rows=[]
    while True:
        page=remote(path+f"&order=id&limit=100&offset={len(rows)}",token)
        rows.extend(page)
        if len(page)<100:return rows

def matches(job,token):
    projects=all_rows("/rest/v1/projects?state=eq.confirmed&select=id,details,extracted,tier",token)
    certs=all_rows("/rest/v1/documents?select=id,filename,category,excerpt,method,state",token)
    title, requirements, mode = analyse(job["description"])
    job = {**job, "title":title, "requirements": requirements, "analysis_mode": mode}
    rows=rank(requirements,projects,[c for c in certs if c["state"] in ("confirmed","ready")])
    if not job.get("revision"):
        job["kept"]=[r["id"] for r in rows[:12]]
    pending=rank(requirements,[],[c for c in certs if c["state"] not in ("confirmed","ready")])
    pending_skills={skill for item in pending for skill in item["skills"]}
    proven={skill for r in rows if r['kind']=='Project' for skill in r['skills']}
    supported={skill for r in rows for skill in r['skills']}
    gaps=[dict(name=q['name'],status="Certificate support only" if q['name'] in supported else ("Certificate awaiting review" if q["name"] in pending_skills else "Not evidenced"),
               direction=("Check the pending certificate in My Library before adding new evidence."
                          if q['name'] in pending_skills and q['name'] not in supported
                          else drill(q['name'])['study']))
          for q in job['requirements'] if q['name'] not in proven]
    return dict(job=job,drills={q['name']:drill(q['name']) for q in requirements},has_experience=any(c.get("category")=="Experience" and c["state"] in ("ready","confirmed") for c in certs),matches=rows,gaps=gaps,pending_certificates=pending)

class Posting(BaseModel):
    description:str=Field(min_length=10,max_length=20000)

@router.post("")
def create(body:Posting,identity=Depends(session)):
    token=identity[1];description=body.description.strip()
    if len(description)<10:raise HTTPException(422,"Paste the job description.")
    digest=hashlib.sha256(("auto-selection-v1:"+description).encode()).hexdigest()
    existing=remote(TABLE+"?fingerprint=eq."+digest,token)
    if existing:return matches(existing[0],token)
    title,requirements,mode=analyse(description)
    payload=dict(description=description,fingerprint=digest,title=title,requirements=requirements,analysis_mode=mode)
    try:
        job=remote(TABLE,token,body=json.dumps(payload).encode(),headers=HEADERS)[0]
    except HTTPException as err:
        if err.status_code!=409:raise
        job=remote(TABLE+"?fingerprint=eq."+digest,token)[0]
    return matches(job,token)

@router.get("")
def history(identity=Depends(session)):
    return remote(TABLE+"?select=id,title,created_at&order=created_at.desc&limit=50",identity[1])

@router.get("/{job_id}")
def read(job_id:UUID,identity=Depends(session)):
    return matches(owned(job_id,identity[1]),identity[1])

class Choice(BaseModel):
    revision:int=Field(ge=0)
    kept:list[UUID]=Field(max_length=500)

@router.put("/{job_id}/selection")
def selection(job_id:UUID,body:Choice,identity=Depends(session)):
    token=identity[1]
    view=matches(owned(job_id,token),token)
    allowed={r['id'] for r in view['matches']}
    kept=list(dict.fromkeys(map(str,body.kept)))
    if not set(kept)<=allowed:raise HTTPException(422,"Choose confirmed evidence that matches this posting.")
    updated=remote(TABLE+f"?id=eq.{job_id}&revision=eq.{body.revision}",token,method="PATCH",headers=HEADERS,
                   body=json.dumps(dict(kept=kept,revision=body.revision+1)).encode())
    if not updated:raise HTTPException(409,"Selection changed in another tab. Reopen the saved job and try again.")
    view["job"]=updated[0]
    return view
