import re
from uuid import NAMESPACE_URL, uuid5

CATEGORIES = {
    "Programming languages": "Java|Python|C|C++|C#|JavaScript|TypeScript|Go|Ruby|Kotlin|SQL|Rust",
    "Web technologies": "React|HTML|CSS|Next.js|Tailwind CSS",
    "Backend & databases": "Spring Boot|PostgreSQL|MySQL|MongoDB|SQLite|Supabase|Node.js|Django|Flask|FastAPI",
    "Developer tools": "Git|GitHub|Docker|Maven|Postman|IntelliJ IDEA",
}
ALIASES = {"springboot":"spring boot","spring-boot":"spring boot","html5":"html","css3":"css","postgres":"postgresql","js":"javascript","react.js":"react"}
def skill_key(value):
    value = re.sub(r"\s*\((?:basics?|beginner|intermediate|advanced)\)\s*$", "", value, flags=re.I)
    key = " ".join(value.lower().split())
    return ALIASES.get(key,key)

GROUP = {skill_key(s): label for label,items in CATEGORIES.items() for s in items.split("|")}

def evidence_text(row):
    # Preserve the raw scan for review. Repair only a known OCR token in derived text.
    text = row.get("excerpt") or ""
    if row.get("method") in ("OCR", "Text + OCR"):
        text = re.sub(r"(?<![\w+#])HTMLS5(?![\w+#])", "HTML5", text, flags=re.I)
    return text


def normalize_frameworks(text):
    return re.sub(r"(?<![\w+#])spring(?:\s+|-)?boot(?![\w+#])", "Spring Boot", text, flags=re.I)


def add_document_skills(catalog, row):
    text = normalize_frameworks(evidence_text(row))
    for name in [*GROUP,*ALIASES]:
        if re.search(r"(?<![\w+#])"+re.escape(name)+r"(?![\w+#])",text,re.I):
            catalog.setdefault(skill_key(name),row["filename"])

def group_skills(lines, catalog):
    groups = {}
    seen = set()
    primary = []
    for line in lines:
        if line.get("section") != "skills":
            continue
        for raw in line["text"].splitlines():
            label, sep, value = raw.partition(":")
            if not sep:
                value, label = label, "Technologies"
            label = label.strip() or "Skills"
            for name in map(str.strip,value.split(",")):
                key = skill_key(name)
                if not key or key in seen:
                    continue
                if label.lower()=="primary language": primary.append(key)
                seen.add(key)
                group = label
                if not line.get("structured_skills"):
                    if label.lower() in {"primary language","other languages","other language","languages"}:
                        group = "Programming languages"
                    elif label.lower() in {"skills","technologies"}:
                        group = GROUP.get(key,"Other skills")
                if group not in groups:
                    ident = line["id"] if all(g["id"]!=line["id"] for g in groups.values()) else str(uuid5(NAMESPACE_URL,line["id"]+":"+group))
                    groups[group] = dict(id=ident,section="skills",source_id=line.get("source_id"),structured_skills=True,names=[],confirmed_skills=[])
                target = groups[group]
                target["names"].append(name)
                if key in line.get("confirmed_skills",[]) or ("confirmed_skills" not in line and line.get("verified")):
                    target["confirmed_skills"].append(key)
    for label,line in groups.items():
        names = line.pop("names")
        if label=="Programming languages" and not any(l.get("structured_skills") for l in lines):
            names.sort(key=lambda n:skill_key(n) not in primary)
        line["text"] = label+": "+", ".join(names)
        missing = {skill_key(n) for n in names} - catalog.keys()
        line["supported"] = not missing
        line["verified"] = missing.issubset(line["confirmed_skills"])
    return [l for l in lines if l.get("section")!="skills"] + list(groups.values())

