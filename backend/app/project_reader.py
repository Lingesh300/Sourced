"""Read project evidence without assuming who authored a repository."""
import base64
import io
import json
import re
import tomllib
import zipfile
from pathlib import PurePath
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from docx import Document
from fastapi import HTTPException

from .intake import reader_lock
from .reading import read_certificate
from .skills import normalize_frameworks

TOOLS = ("React","Next.js","JavaScript","TypeScript","Python","Java","C++","C#","FastAPI","Spring Boot",
         "PostgreSQL","Supabase","Docker","Node.js","Tailwind CSS","HTML","CSS","Flask","Django","SQLite")

def read_file(data, name):
    try:
        if name.lower().endswith(".pdf"):
            if not data.startswith(b"%PDF-"):
                raise ValueError()
            with reader_lock:
                text, _ = read_certificate(data, "application/pdf", max_pages=40)
            return text
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries)>3000 or sum(e.file_size for e in entries)>40*1024*1024:
                raise ValueError()
            if "word/document.xml" not in archive.namelist():
                raise ValueError()
        doc = Document(io.BytesIO(data))
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            lines.extend(" ".join(c.text for c in row.cells) for row in table.rows)
        return "\n".join(lines)
    except Exception as error:
        raise HTTPException(422,"Could not read this project. Use an unlocked PDF of up to 40 pages or a valid Word .docx file.") from error


def propose(text, suggested_title, extra_tools=(), *, repository=False):
    lines = [line.strip().strip("#").strip() for line in text.splitlines() if line.strip()]
    def labelled(labels):
        for line in lines:
            match = re.match(r"^(?:"+labels+r")\s*[:–-]\s*(.+)",line,re.I)
            if match:
                return match[1][:200]
        return ""
    title = labelled("project title|project name|title") or suggested_title
    if not repository and not labelled("project title|project name|title") and lines and len(lines[0])<=120:
        title = lines[0]
    text = normalize_frameworks(text)
    tools = [tool for tool in TOOLS if re.search(r"(?<![\w])"+re.escape(tool)+r"(?![\w])",text,re.I)]
    return {"title":title[:200],"tools":list(dict.fromkeys([*tools,*extra_tools]))[:40],
            "dates":"" if repository else labelled("project dates|dates|duration|project period"),
            "role":"" if repository else labelled("my role|role|project role")}


def repository_key(url):
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]{1,39})/([\w.-]{1,100})/?",url.strip(),re.ASCII|re.I)
    if not match or match[2] in {".",".."}:
        raise HTTPException(422,"Enter a public GitHub repository URL, such as https://github.com/owner/repo.")
    repo = match[2].removesuffix(".git")
    if not repo or repo in {".",".."}:
        raise HTTPException(422,"Enter the repository home URL.")
    return match[1].lower()+"/"+repo.lower()


def github(key, suffix="", optional=False):
    req=Request("https://api.github.com/repos/"+key+suffix,headers={"User-Agent":"Applicant-project-reader","Accept":"application/vnd.github+json"})
    try:
        with urlopen(req,timeout=12) as response:
            raw=response.read(2_000_001)
        if len(raw)>2_000_000:
            if optional: return None
            raise HTTPException(422,"Repository metadata exceeds the reading limit.")
        return json.loads(raw)
    except HTTPError as e:
        if e.code==404 and optional: return None
        if e.code==404: raise HTTPException(404,"Public repository not found.") from e
        if e.code in (403,429): raise HTTPException(429,"GitHub is limiting requests. Try again later.") from e
        raise HTTPException(502,"GitHub could not return this repository.") from e
    except (OSError, ValueError) as e:
        raise HTTPException(503,"GitHub is unavailable. Please retry.") from e


def content(blob):
    if not blob or not isinstance(blob,dict) or blob.get("encoding")!="base64": return ""
    return base64.b64decode(blob["content"]).decode("utf8",errors="replace")[:50000]


def uses_spring_boot(raw):
    return bool(re.search(r"<groupId>\s*org\.springframework\.boot\s*</groupId>|[\x22\x27]org\.springframework\.boot(?:\x22|\x27|:)",raw))


def uses_postgresql(raw):
    return bool(re.search(r"<groupId>\s*org\.postgresql\s*</groupId>|[\x22\x27]org\.postgresql:postgresql\b",raw))


def read_repo(key):
    meta=github(key)
    if meta.get("private") is not False:
        raise HTTPException(404,"Public repository not found.")
    readme=content(github(key,"/readme",True))
    languages=github(key,"/languages") or {}
    from .repo_summary import scan_repository
    insights=scan_repository(key,meta.get("default_branch") or "HEAD",meta.get("description") or "")
    proof={skill:"GitHub languages" for skill in languages}
    proof.update(insights["skill_sources"])
    deps=list(insights["skill_sources"])
    excerpt=(meta["full_name"]+"\nLanguages: "+", ".join(languages)+"\nDependencies: "+", ".join(deps)+"\n"+(meta.get("description") or "")+"\n"+readme)[:24000]
    fields=propose(readme,meta["name"],repository=True)
    fields["tools"]=clean_tools([*proof,*fields["tools"]])[:40]
    fields.update(skill_sources=proof,insights=insights)
    homepage=meta.get("homepage") or ""
    if homepage.startswith(("http://","https://")):
        fields["homepage"]=homepage
    if meta.get("created_at"):
        fields["repository_created"]=meta["created_at"][:10]
    return excerpt,fields


def clean_tools(items):
    result={}
    for item in items:
        key=item.strip().casefold()
        if not key or key.startswith(("@testing-library/","@types/","eslint-","babel-")) or key in {"react-dom","react-scripts","web-vitals","jest-dom"}:
            continue
        label={"react":"React","spring boot":"Spring Boot","javascript":"JavaScript","html":"HTML","css":"CSS"}.get(key,item.strip())
        result.setdefault(key,label)
    return list(result.values())
