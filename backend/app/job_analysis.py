"""Extract explicitly named requirements locally."""
import re

from .project_reader import TOOLS
from .skills import evidence_text, normalize_frameworks, skill_key

SKILLS = tuple(dict.fromkeys((*TOOLS,"SQL","REST","Git","Linux","Kubernetes","AWS","Azure","Excel","Power BI",
                             "Tableau","Machine learning","Communication","Leadership","Teamwork","Go","Rust",
                             "Django","MongoDB","Redis","GraphQL","HTML","CSS","CI/CD","Agile","Generative AI","Oracle Cloud Infrastructure","Data structures","Data analysis")))
ALIASES={"Generative AI":("GenAI","Gen AI","Generative Artificial Intelligence"),"Oracle Cloud Infrastructure":("OCI",),"Data structures":("DS","DSA","Data structure"),"HTML":("HTML5",),"CSS":("CSS3",),"React":("React.js","ReactJS"),"JavaScript":("ECMAScript","JS"),"PostgreSQL":("Postgres",),
         "REST":("RESTful",),"Node.js":("NodeJS",),"Kubernetes":("K8s",),"Go":("Golang",)}

def mentions(text,skill):
    if skill == "Spring Boot":
        text = normalize_frameworks(text)
    names=(skill,*ALIASES.get(skill,()))
    return any(re.search(r"(?<![\w+#])"+re.escape(n)+r"(?![\w+#])",text,re.I) for n in names)

def analyse(text):
    lines=[line.strip() for line in re.split(r"[\n;]+",text) if line.strip()]
    labelled=next((m[1] for line in lines if (m:=re.match(r"^(?:job title|job description|position|role)\s*:\s*(.+)",line,re.I))),"")
    title=(labelled or next((v for v in lines if not re.match(r"^(?:experience level|experience required|location|salary|requirements)\s*:",v,re.I)),"Resume draft"))[:120]
    found={}
    preferred=False
    for line in lines:
        if re.search(r"preferred|nice.to.have|bonus|desirable",line,re.I): preferred=True
        elif re.search(r"required|must.have|essential|requirements",line,re.I): preferred=False
        for skill in SKILLS:
            if mentions(line,skill) and (skill not in found or not preferred):
                found[skill]="preferred" if preferred else "required"
    return title,[{"name":k,"priority":v} for k,v in found.items()],"keyword"

def rank(requirements,projects,certificates):
    records=[]
    for p in projects:
        original=p['extracted']
        # Use source-derived tools that the owner retained. Personal edits do not establish skills.
        retained = {skill_key(t) for t in p['details'].get('tools', [])}
        tools = {t for t in original.get('tools', []) if skill_key(t) in retained}
        records.append((p['id'],p['details']['title'],'Project',p['tier'],0," ".join(sorted(tools))))
    for c in certificates:
        category=c.get('category') or 'Certificate'
        records.append((c['id'],c['filename'],category,'Normal',
                       {'Achievement':1,'Course completion':2,'Participation':3}.get(category,4),evidence_text(c) + ' ' + re.sub(r'[_-]', ' ', c['filename'])))
    result=[]
    required={r['name'] for r in requirements if r['priority']=='required'}
    for ident,title,kind,tier,strength,source in records:
        hits=[r['name'] for r in requirements if mentions(source,r['name'])]
        if not hits:continue
        reason=('Project evidence lists ' if kind=='Project' else 'Certificate mentions ')+', '.join(hits)+'.'
        result.append(((-len(required.intersection(hits)),strength,-len(hits),
                        {'Feature it':0,'Normal':1,'Only if there is space':2}.get(tier,1),title.casefold(),ident),
                       dict(id=ident,title=title,kind=kind,tier=tier,skills=hits,reason=reason)))
    return [row for _,row in sorted(result,key=lambda x:x[0])]

