"""Draft from kept records, preserving source links until a claim is edited."""
import hashlib
import json
import re
from pathlib import PurePath
from uuid import UUID, uuid4
from typing import Literal
from .layouts import catalog, resolve_layout
from .custom_templates import router as custom_router, check_access
from .pdf_export import render_resume_pdf,render_resume_word

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from .skills import add_document_skills, group_skills, skill_key
from .experience import group_roles,is_experience
from .evidence_details import document_source
from .project_reader import clean_tools
from .repo_summary import SETUP, inspect_code, heading_and_features
from .documents import remote, session
from .jobs import HEADERS, all_rows, owned,matches

router = APIRouter(prefix="/api/v1")
router.include_router(custom_router)
TABLE = "/rest/v1/resume_drafts"


def facts(token, kept, catalog=None):
    sources = {}
    families = {}
    kept_families = {}
    projects = all_rows("/rest/v1/projects?state=eq.confirmed&select=id,source_name,details,extracted,source_excerpt,source_type,source_key",token)
    for row in projects:
        original, edited = row["extracted"], row["details"]
        proof = {skill_key(name): "Project document" for name in clean_tools(original.get("tools", []))}
        if row.get("source_type") == "github":
            proof = dict.fromkeys(proof, "Repository README")
            metadata = (row.get("source_excerpt") or "").splitlines()[1:3]
            for prefix, label, line in zip(("Languages: ", "Dependencies: "), ("GitHub languages", "Repository dependencies"), metadata):
                if line.startswith(prefix):
                    proof.update({skill_key(name): label for name in clean_tools(line[len(prefix):].split(","))})
            proof.update({skill_key(name): origin for name, origin in original.get("skill_sources", {}).items()})
        if row.get("source_type")=="github":
            repo=(row.get("source_key") or row["source_name"]).lower()
            owner,slash,slug=repo.partition("/")
            if slash and slug:
                family=(owner,re.sub(r"[-_.](frontend|backend|front-end|back-end)$","",slug))
                members=families.setdefault(family,{})
                for skill,origin in proof.items():
                    members.setdefault(skill,repo+" - "+origin)
                kept_families[row["id"]]=family
        if catalog is not None:
            for name,origin in proof.items(): catalog.setdefault(skill_key(name),row["source_name"]+" - "+origin)
        if row["id"] not in kept:
            continue
        title = str(original.get("title") or row["source_name"])
        tools = [s for s in original.get("tools",[]) if s in edited.get("tools",[])]
        parts = [title]
        for field in ("role","dates"):
            if original.get(field) and original[field] == edited.get(field):
                parts.append(original[field])
        if tools:
            parts.append("Tools: " + ", ".join(tools))
        sources[row["id"]] = {"kind":"Project","label":title,"text":" · ".join(parts),
                              "short_text":title + (" — " + ", ".join(tools) if tools else "")}
        sources[row["id"]]["skill_sources"] = proof
        names=[name for name in clean_tools(edited.get("tools",[])) if skill_key(name) in proof]
        display = re.sub(r"[-_]+"," ",title).strip()
        details = [display]
        excerpt = row.get("source_excerpt") or ""
        if row.get("source_type") == "github":
            # GitHub reader stores repository, language and dependency metadata before its description.
            excerpt = "\n".join(excerpt.splitlines()[3:])
        description = next((v.strip() for v in excerpt.splitlines() if 20 <= len(v.strip()) <= 350
                            and not v.lstrip().startswith(("#","!","<","[","http","`"))), "")
        if description:
            details.append(description)
        if names:
            details.append("Technology: " + ", ".join(names))
        legacy = "\n".join(details)
        heading = re.search(r"(?m)^# (?![#])([^\n]{2,90})",excerpt)
        name = edited.get("title") or (heading[1] if heading else display)
        if name==title and heading and not re.search(r"getting started|create react app|readme|installation",heading[1],re.I):
            name=re.split(r"\s+[-–|]\s+",heading[1])[0].strip()
        name = re.sub(r"[-_]+", " ", name).strip()
        sentences=[]
        for paragraph in excerpt.splitlines():
            paragraph=paragraph.strip().lstrip("-* ").strip()
            if not paragraph or paragraph.startswith(("#","!","[","<","http","`")):continue
            for sentence in re.split(r"(?<=[.!?])\s+",paragraph):
                if 15<=len(sentence)<=240 and sentence not in sentences and not re.search(r"npm install|getting started|create.react.app|available scripts",sentence,re.I):
                    sentences.append(sentence)
        tagline=""
        for sentence in sentences:
            phrase=re.sub(r"^.*?\b(?:is|provides) (?:a |an )?|^(?:a |an )","",sentence,flags=re.I)
            words=re.findall(r"[\w]+(?:[-’'][\w]+)*",phrase)
            if len(words)>=4:
                tagline=" ".join(words[:5]).rstrip(".,")
                if tagline.split()[-1].lower() in {"and","for","with","to","that","the","a","in","of"}:
                    tagline=" ".join(words[:4])
                break
        if row.get("source_type")=="github":
            key=row.get("source_key") or row["source_name"]
            description=next((v for v in sentences if not SETUP.search(v)),"")
            insights=original.get("insights")
            if not insights and "/" in key:
                try:
                    insights=inspect_code(key,"HEAD",description)
                except (HTTPException,OSError,ValueError):
                    pass
            insights=insights or heading_and_features(key,description,[],"")
            if edited.get("title")==original.get("title"):
                name=insights["title"]
                if title.lower().startswith(name.lower()):name=title[:len(name)]
            tagline=insights["tagline"]
            sentences=insights["features"]
        header=name + (" - "+tagline if tagline else "") + (" ("+", ".join(names)+")" if names else "")
        date=edited.get("dates") or original.get("dates") or ""

        right=" | ".join(v for v in (date,original.get("homepage")) if v)
        if right:header+="\t"+right
        sources[row["id"]]["legacy_skills"]=", ".join(names)
        sources[row["id"]]["legacy_text"]=legacy
        sources[row["id"]]["formal_text"]="\n".join([header,*sentences[:3]])
        user_names=clean_tools(edited.get("tools",[]))
        if user_names!=names:
            draft_header=name + (" - "+tagline if tagline else "") + (" ("+", ".join(user_names)+")" if user_names else "")
            sources[row["id"]]["draft_text"]="\n".join([draft_header+("\t"+right if right else ""),*sentences[:3]])
            sources[row["id"]]["draft_skills"]="Technologies: "+", ".join(user_names) if user_names else ""
        if names:
            sources[row["id"]]["skills_text"] = "Technologies: " + ", ".join(names)
            sources[row["id"]]["summary_text"] = "Project experience with " + ", ".join(names[:4]) + "."
    for project_id in sources.keys() & kept_families.keys():
        local=sources[project_id]["skill_sources"]
        sources[project_id]["skill_sources"]={**families[kept_families[project_id]],**local}
    docs = all_rows("/rest/v1/documents?state=in.(ready,confirmed)&select=id,filename,category,excerpt,method,reason",token)
    for row in docs:
        if catalog is not None: add_document_skills(catalog,row)
        if row["id"] not in kept:
            continue
        sources[row["id"]]=document_source(row)
    return sources


def normalize(text):
    return " ".join(text.split())


def supports_edit(text,source):
    # Accept an ordered subset of source words so removing bullets or tools is quiet.
    words=re.findall(r"[\w+#]+",text.casefold())
    original=iter(re.findall(r"[\w+#]+",source.casefold()))
    return bool(words) and all(word in original for word in words)


def project_claim(text, section):
    if section == "skills":
        return re.sub(r"^(?:technologies|skills|tools|languages):\s*", "", text.strip(), flags=re.I), ""
    if section in ("projects", None):
        match = re.match(r"^([^\n\t]*) \(([^()\n]+)\)(?=\t|\n|$)", text)
        if match:
            return match[2], match[1] + text[match.end():]
    return None, text


def project_support(text, section, src):
    skills, prose = project_claim(text, section)
    if skills is None:
        return None
    items = [skill_key(s) for s in skills.split(",") if s.strip()]
    if not items or any(s not in src["skill_sources"] for s in items):
        return False
    return section == "skills" or supports_edit(prose, project_claim(src["formal_text"], "projects")[1])


def validated(lines, sources):
    result = []
    for line in lines:
        src = sources.get(line.get("source_id"))
        supported = src is not None and any(
            supports_edit(line["text"],src[key])
            for key in ("text","short_text","legacy_skills","legacy_text","previous_certificate","old_certificate","formal_text","skills_text","summary_text") if src.get(key)
        )
        if src and "skill_sources" in src:
            evidence = project_support(line["text"], line.get("section"), src)
            if evidence is not None:
                supported = evidence
        related=[{"id":k,"label":sources[k]["label"]} for k in line.get("related_ids",[]) if k in sources]
        result.append({**line,"related_sources":related,"supported":supported,"source":src if src else None})
    return result


def get_owned(draft_id, token):
    rows = remote(TABLE+f"?id=eq.{draft_id}",token)
    if not rows:
        raise HTTPException(404,"Draft unavailable.")
    return rows[0]


def present(row,token):
    ids = {key for line in row["lines"] for key in [line.get("source_id"),*line.get("related_ids",[])] if key}
    catalog={}
    sources=facts(token,ids,catalog)
    entries=[]
    for stored in row["lines"]:
        line=dict(stored)
        source=sources.get(line.get("source_id"),{})
        if source.get("kind")=="Project" and not line.get("verified"):
            if line.get("section") in (None,"projects") and line["text"] in {source.get("text"),source.get("short_text"),source.get("formal_text")}:
                line["text"]=source.get("draft_text",source["formal_text"])
            elif line.get("section")=="skills" and not line.get("structured_skills") and line["text"]==source.get("skills_text"):
                line["text"]=source.get("draft_skills",line["text"])
        entries.append(line)
    lines = validated(group_roles(entries,sources),sources)
    lines=group_skills(lines,catalog)
    return {**row,"skill_catalog":catalog,"approved":bool(row.get("approved") and row.get("candidate","").strip() and any(l.get("section")=="summary" and l["text"].strip() for l in lines)),"lines":lines}


@router.post("/jobs/{job_id}/drafts")
def create(job_id:UUID, identity=Depends(session)):
    token = identity[1]
    job = owned(job_id,token)
    if job.get("revision")==0:
        job=matches(job,token)["job"]
    kept = list(dict.fromkeys(job["kept"]))
    documents=all_rows("/rest/v1/documents?state=in.(ready,confirmed)&select=id,filename,category,excerpt,method,reason",token)
    roles=[r for r in documents if is_experience(r)]
    kept=list(dict.fromkeys([*kept,*(r["id"] for r in roles)]))
    if not kept:
        raise HTTPException(422,"Keep at least one matching record first.")
    key = hashlib.sha256(("experience-v1:"+json.dumps(kept)).encode()).hexdigest()
    query = TABLE+f"?job_id=eq.{job_id}&selection_key=eq.{key}"
    rows = remote(query,token)
    if rows:
        return present(rows[0],token)
    catalog={}
    sources = facts(token,set(kept),catalog)
    if set(sources) != set(kept):
        raise HTTPException(409,"Some kept evidence has changed. Update the selection in Job Match.")
    wording={k:sources[k].get("draft_text") or sources[k].get("formal_text", sources[k]["text"]) for k in kept}
    lines = [dict(id=str(uuid4()),text=wording[k],source_id=k,verified=False) for k in kept]
    for line in lines:
        source=sources[line["source_id"]]
        if source["kind"]=="Experience":
            line.update(section="experience",experience=source["experience"])
    skill_sets = set()
    for source_id in kept:
        source = sources[source_id]
        skills = source.get("draft_skills",source.get("skills_text"))
        if not skills or skills in skill_sets:
            continue
        skill_sets.add(skills)
        lines.append(dict(id=str(uuid4()),text=skills,section="skills",source_id=source_id,verified=False))
    previous=remote(TABLE+"?select=lines,candidate,contact&order=created_at.desc&limit=1",token)
    if previous:
        for entry in previous[0]["lines"]:
            if entry.get("section") in {"education","experience"} and not entry.get("source_id"):
                lines.append({**entry,"id":str(uuid4())})
    lines=group_roles(lines,sources)
    payload = dict(job_id=str(job_id),selection_key=key,title=job["title"],lines=lines)
    account=remote("/auth/v1/user",token) or {}
    metadata=account.get("user_metadata") or {}
    prior=previous[0] if previous else {}
    old_link=re.search(r"(?:^|\|)\s*(LinkedIn:\s*[^|]+)",prior.get("contact",""),re.I)
    linkedin=metadata.get("linkedin")
    if linkedin is None and old_link:
        linkedin=old_link[1].split(":",1)[1].strip()
    payload.update(candidate=metadata.get("full_name") or prior.get("candidate",""),
                   contact=" | ".join(filter(None,["LinkedIn: "+linkedin if linkedin else "",account.get("email")])))
    try:
        row = remote(TABLE,token,body=json.dumps(payload).encode(),headers=HEADERS)[0]
    except HTTPException as error:
        if error.status_code!=409: raise
        return present(remote(query,token)[0],token)
    return {**row,"new_draft":True,"skill_catalog":catalog,"lines":group_skills(validated(row["lines"],sources),catalog)}


@router.get("/drafts")
def history(identity=Depends(session)):
    from .job_analysis import analyse
    rows=remote(TABLE+"?select=id,title,approved,created_at,jobs(description)&order=created_at.desc&limit=100",identity[1])
    for row in rows:
        job=row.pop("jobs",None)
        if job and re.match(r"experience level\s*:",row["title"],re.I):
            row["title"]=analyse(job["description"])[0]
    return rows


@router.get("/drafts/{draft_id}")
def read(draft_id:UUID,identity=Depends(session)):
    return present(get_owned(draft_id,identity[1]),identity[1])


@router.get("/resume-downloads")
def downloads(before: int | None = Query(default=None, gt=0), identity=Depends(session)):
    path = "/rest/v1/resume_downloads?select=id,title,revision,certificate_count,project_count,created_at&order=id.desc&limit=21"
    if before is not None:
        path += f"&id=lt.{before}"
    rows = remote(path, identity[1])
    return {"items": rows[:20], "next": rows[19]["id"] if len(rows) > 20 else None}


class Revision(BaseModel):
    revision:int=Field(ge=0)


class School(BaseModel):
    kind:Literal["College","HSC","SSLC","Other"]
    institution:str=Field(default="",max_length=160)
    location:str=Field(default="",max_length=100)
    course:str=Field(default="",max_length=160)
    score:str=Field(default="",max_length=50)
    start:str=Field(default="",max_length=20)
    end:str=Field(default="",max_length=20)

class Experience(BaseModel):
    company:str=Field(default="",max_length=200)
    role:str=Field(default="",max_length=200)
    start:str=Field(default="",max_length=80)
    end:str=Field(default="",max_length=80)
    current:bool=False
    description:str=Field(default="",max_length=3500)

class Line(BaseModel):
    confirmed_skills:list[str] | None=Field(default=None,max_length=500)
    structured_skills:bool=False
    merge_from:list[UUID]=Field(default_factory=list,max_length=500)
    experience:Experience | None=None
    school:School | None=None
    project_date:str=Field(default="",max_length=60)
    id:UUID | None=None
    text:str=Field(max_length=5000)
    section:Literal["summary","education","skills","experience","projects","achievements","additional details"] | None=None
    verify:bool | None=None


class Changes(Revision):
    candidate:str=Field(max_length=150)
    contact:str=Field(max_length=300)
    lines:list[Line]=Field(max_length=500)


def save(draft_id,rev,token,patch):
    rows=remote(TABLE+f"?id=eq.{draft_id}&revision=eq.{rev}",token,method="PATCH",
                headers=HEADERS,body=json.dumps({**patch,"revision":rev+1}).encode())
    if not rows:
        raise HTTPException(409,"The draft changed. Reload it before saving.")
    return rows[0]


@router.put("/drafts/{draft_id}")
def edit(draft_id:UUID,body:Changes,identity=Depends(session)):
    token=identity[1]
    row=get_owned(draft_id,token)
    old={l["id"]:l for l in present(row,token)["lines"]}
    lines=[]; seen=set()
    retained={str(item.id) for item in body.lines if item.id}
    merged=set()
    for item in body.lines:
        ident=str(item.id or uuid4())
        if ident in seen or (item.id and ident not in old):
            raise HTTPException(422,"Invalid draft line.")
        seen.add(ident)
        prior=old.get(ident,{})
        related=list(prior.get("related_ids",[]))
        for other_id in map(str,item.merge_from):
            other=old.get(other_id,{})
            if (other_id in retained or other_id in merged or not item.experience or
                not other.get("experience") or not prior.get("source_id") or not other.get("source_id")):
                raise HTTPException(422,"Choose two uploaded experience letters in this draft.")
            merged.add(other_id)
            related.extend([other["source_id"],*other.get("related_ids",[])])
        same=supports_edit(item.text,prior.get("text",""))
        lines.append(dict(id=ident,related_ids=list(dict.fromkeys(related)),experience=item.experience.model_dump() if item.experience else None,school=item.school.model_dump() if item.school else None,project_date=item.project_date,section=item.section if "section" in item.model_fields_set else prior.get("section"),text=item.text.strip(),source_id=prior.get("source_id"),
                          verified=item.verify if item.verify is not None else bool(same and prior.get("verified"))))
        if item.section=="skills" and item.structured_skills:
            lines[-1].update(structured_skills=True,confirmed_skills=item.confirmed_skills or [])
    row=save(draft_id,body.revision,token,dict(candidate=body.candidate.strip(),contact=body.contact.strip(),lines=lines,approved=False))
    return present(row,token)


def check_approval(row):
    if not row.get("candidate","").strip():
        raise HTTPException(422,"Enter your full name.")
    if not any(l.get("section")=="summary" and l["text"].strip() for l in row["lines"]):
        raise HTTPException(422,"Enter your summary.")
    for line in row["lines"]:
        if line.get("experience") and not line["experience"].get("company","").strip():
            raise HTTPException(422,"Enter the employer or remove this experience.")
        if not line["text"].strip():
            raise HTTPException(422,"Complete or remove the empty entry.")
        if line.get("section")!="summary" and not line["supported"] and not line["verified"]:
            raise HTTPException(422,"Verify the unsupported entry before approval.")


@router.post("/drafts/{draft_id}/approve")
def approve(draft_id:UUID,body:Revision,identity=Depends(session)):
    token=identity[1]
    row=present(get_owned(draft_id,token),token)
    check_approval(row)
    stored=save(draft_id,body.revision,token,{"approved":True})
    return {**stored,"skill_catalog":row["skill_catalog"],"lines":row["lines"]}


@router.get("/resume-templates")
def templates():
    return catalog()


def render_pdf(row,format="pdf",template="classic"):
    try:
        resolve_layout(template)
    except ValueError:
        raise HTTPException(422, "Choose a supported resume template.")
    bullets = []
    def education_order(line):
        return {"College":0,"HSC":1,"SSLC":2}.get((line.get("school") or {}).get("kind"),3)
    for line in sorted(row["lines"],key=education_order):
        source = line.get("source")
        section = line.get("section") or ({"Project":"projects","Certificate":"achievements","Experience":"experience"}.get(source["kind"]) if source else None)
        text=line["text"]
        if section=="projects" and line.get("project_date"):
            header,*rest=text.splitlines()
            left,_,right=header.partition("\t")
            url=next((v for v in right.split(" | ") if re.search(r"https?://|www\.",v)),"")
            text="\n".join([left+"\t"+" | ".join(filter(None,[line["project_date"],url])),*rest])
        bullets.append({"section":section or "additional details","text":text})
    if format=="docx":return render_resume_word(row["candidate"],row["contact"],bullets,template)
    return render_resume_pdf(row["candidate"],row["contact"],None,bullets,template)


@router.get("/drafts/{draft_id}/preview.pdf")
def preview(draft_id:UUID,identity=Depends(session),template:str="classic"):
    check_access(identity, template)
    row=present(get_owned(draft_id,identity[1]),identity[1])
    if not row["approved"]:
        raise HTTPException(409,"Approve the draft to preview it.")
    check_approval(row)
    return Response(render_pdf(row,template=template),media_type="application/pdf",headers={"Cache-Control":"private, no-store"})

@router.get("/drafts/{draft_id}/export.pdf")
@router.post("/drafts/{draft_id}/export.{format}")
def export(draft_id:UUID,identity=Depends(session),format:Literal["pdf","docx"]="pdf",template:str="classic"):
    check_access(identity, template)
    row=present(get_owned(draft_id,identity[1]),identity[1])
    if not row["approved"]:
        raise HTTPException(409,"Review and approve this draft before downloading.")
    check_approval(row)
    pdf = render_pdf(row,format,template)
    try:
        remote("/rest/v1/resume_downloads", identity[1], headers=HEADERS,
               body=json.dumps({"draft_id": str(draft_id), "revision": row["revision"]}).encode())
    except HTTPException as error:
        if error.status_code == 409:
            raise HTTPException(409, "The draft changed. Reload before downloading.") from error
        raise
    return Response(pdf,media_type="application/pdf" if format=="pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={
        "Content-Disposition":f'attachment; filename="Sourced-Resume.{format}"',"Cache-Control":"private, no-store"})

