"""Summarize public application code without including setup instructions in a resume."""
import re
from pathlib import PurePosixPath
from functools import lru_cache
from .dependencies import dependencies,MANIFESTS,PACKAGES

SETUP = re.compile(r"localhost|127\.0\.0\.1|npm\s|npx\s|yarn\s|pnpm\s|pip install|create.react.app|getting started|your browser|development server|installation|https?://|available scripts|open .*browser|^[$>#`]|^cd\s|clone the|build directory",re.I)

def heading_and_features(key, description, paths, code):
    words = " ".join([key,description,*paths]).lower()
    title=re.split(r"[-_]",key.rsplit("/",1)[-1])[0]
    readable=key.rsplit("/",1)[-1].replace("-"," ").replace("_"," ")
    if re.search(r"\b(?:todo|to.do|task[s]?)\b",words):
        tagline="Stress-aware daily task planner" if "stress" in words else "Personal task management application"
    elif "rent" in words and re.search("tenant|landlord|lease",words):
        tagline="Rental management for property owners"
    else:
        title=readable
        clean=re.sub(r"(?i)^.*?\bis (?:a|an) ","",description.strip())
        phrase=re.findall(r"[\w]+(?:-[\w]+)*",clean)
        tagline=" ".join(phrase[:5]) if len(phrase)>=4 and not SETUP.search(clean) else ""
    features=[]
    for pattern,detail in [
        (r"localStorage\.setItem\s*\(","Saves application data in browser storage."),
        (r"Notification\.requestPermission\s*\(","Requests permission for browser notifications."),
        (r"api\.telegram\.org|telegrambot\.sendmessage","Integrates Telegram messaging."),
        (r"serviceWorker\.register\s*\(","Registers a service worker for the web app."),
        (r"createBrowserRouter\s*\(|<BrowserRouter","Uses client-side navigation between views."),
        (r"jwt\.verify\s*\(|verifyWith\s*\(","Validates signed authentication tokens.")
    ]:
        if re.search(pattern,code,re.I):features.append(detail)
    return {"title":title,"tagline":tagline,"features":features[:3]}

@lru_cache(maxsize=128)
def inspect_code(key,branch,description):
    return scan_repository(key,branch,description)


def scan_repository(key,branch,description):
    from .project_reader import github,content,clean_tools
    from urllib.parse import quote
    result=github(key,"/git/trees/"+quote(branch,safe="")+"?recursive=1")
    files=[]
    manifests=[]
    for item in result.get("tree",[]):
        path=PurePosixPath(item["path"])
        if set(path.parts)&{"vendor","node_modules","examples","fixtures","build","target","dist","tests","__tests__",".venv","venv"}:
            continue
        if path.name in MANIFESTS and item.get("type")=="blob" and item.get("size",0)<=120000:
            manifests.append(item)
        if item.get("type")!="blob" or item.get("size",0)>120000 or path.suffix not in {".js",".jsx",".ts",".tsx",".java",".py",".go",".rs"}:continue
        if set(path.parts)&{"dist","build","node_modules","vendor","tests","__tests__",".git"} or re.search(r"\.min\.|\.test\.|\.spec\.",path.name):continue
        files.append(item)
    files.sort(key=lambda x: (not re.search("task|notification|controller|service|route|component|app\\.",x["path"],re.I),x["path"]))
    snippets=[]
    proof={}
    for item in files[:8]:
        data=github(key,"/git/blobs/"+quote(item["sha"],safe=""),True)
        code=content(data)
        snippets.append(code)
        suffix=PurePosixPath(item["path"]).suffix
        if suffix==".py":
            modules=re.findall(r"(?m)^\s*(?:from|import)\s+([\w]+)",code)
        elif suffix in {".js",".jsx",".ts",".tsx"}:
            modules=re.findall(r"""(?:\bfrom\s+|\bimport\s*\(?\s*|\brequire\(\s*)["']([^."'][^"']*)["']""",code)
        else:
            modules=[]
        for module in modules:
            if module.lower() in PACKAGES:proof.setdefault(PACKAGES[module.lower()],item["path"])
    insights=heading_and_features(key,description,[x["path"] for x in files],"\n".join(snippets))
    ordered=sorted(manifests,key=lambda item:(item["path"].count("/"),item["path"]))
    for item in ordered[:12]:
        raw=content(github(key,"/git/blobs/"+quote(item["sha"],safe="")))
        for skill in clean_tools(dependencies(item["path"],raw)):
            proof[skill]=item["path"]
    insights["skill_sources"]=proof
    insights["scan"]={"manifests_read":len(ordered[:12]),"manifests_found":len(ordered),
                      "code_files_read":len(snippets),"tree_truncated":bool(result.get("truncated"))}
    return insights
