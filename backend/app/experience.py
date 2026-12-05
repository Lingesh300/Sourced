"""Read documented employment details from OCR text."""
import re
from datetime import datetime

PERIOD = r"(?:\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|(?:\d{1,2}(?:st|nd|rd|th)?\s+)?[A-Za-z]{3,9}\s+(?:\d{1,2},?\s+)?\d{4}|\d{4}-\d{2}-\d{2})"
COMPLETION = re.compile(r"\b(?:internship (?:completion|certificate|offer|joining letter)|(?:offer|joining) letter.{0,180}?(?:internship|intern\\b|employment|position)|certificate of (?:internship|employment|apprenticeship)|(?:completed|completing|completion of)\s+(?:(?:his|her|their|an?|the|a|online|virtual|summer|winter|successful|[0-9]+[- ]week)\s+){0,4}(?:[\w+#.-]+\s+){0,4}(?:internship|apprenticeship)|(?:worked|served|was employed) (?:at|as|with|by)|employment verification|experience letter)\b",re.I)

def experience_details(excerpt):
    def get(pattern):
        m=re.search(pattern,excerpt,re.I)
        return m[1].strip(' ,.:;-') if m else ''
    stop=r"(?=\s+(?:from|between|during|as|for|at|with|role\s*:|company\s*:|organization\s*:)|[;|\n]|[.](?:\s|$)|$)"
    company=get(r"(?:\b(?:company|employer|organisation|organization)\s*:\s*|\b(?:internship|apprenticeship|intern|employed|worked)\s+(?:at|with|by)\s+)(.{2,100}?)"+stop)
    if not company:
        company=get(r"\b(?:at|employed by)\s+([A-Za-z][A-Za-z0-9 &.,'-]{1,90}?)"+stop)
    role=get(r"(?:\b(?:role|designation|position)\s*:\s*|\bas (?:an? )?)(.{2,80}?)"+stop)
    if not role:
        role=get(r"\b(?:for the role|for the position)(?: of)?\s+(.{2,80}?)"+stop)
    if not role:
        role=get(r"\b(?:position|role) of (?:an? )?(.{2,80}?)"+stop)
    if not role:
        role='Intern' if re.search('internship',excerpt,re.I) else ('Apprentice' if re.search('apprentice',excerpt,re.I) else '')
    period=re.search(r"("+PERIOD+r")\s*(?:to|until|through|[-\u2013\u2014])\s*("+PERIOD+r"|present)",excerpt,re.I)
    start=period[1] if period else get(r"\b(?:joining date|start date|commencement date)\s*(?:is|:|will be)?\s*("+PERIOD+r")")
    contribution=get(r"\b(?:contributions?|responsibilities|work performed|work completed)\s*:\s*(.{3,300}?)(?=\s+(?:from|start date|end date|company|role)\s*:|[;|\n]|$)")
    return dict(company=company,role=role,start=start,end=period[2] if period else '',description=contribution,current=bool(period and period[2].lower()=='present'))

def experience_text(fields):
    header=' - '.join(filter(None,[fields['company'],fields['role']])) or 'Employment experience'
    dates=' - '.join(filter(None,[fields['start'],fields['end']]))
    return header+('\t'+dates if dates else '')+('\n'+fields['description'] if fields['description'] else '')



def is_experience(row):
    if row.get("category")=="Experience":
        return True
    if (row.get("reason") or "").startswith("Category chosen by you"):
        return False
    return bool(COMPLETION.search(row.get("excerpt") or ""))

def date_key(value):
    value=re.sub(r"(?<=\d)(st|nd|rd|th)\b","",value.lower()).replace(",","").strip()
    for fmt in ("%d.%m.%Y","%d/%m/%Y","%d-%m-%Y","%Y-%m-%d","%d %b %Y","%d %B %Y","%b %d %Y","%B %d %Y","%b %Y","%B %Y"):
        try:
            return datetime.strptime(value,fmt).strftime("%Y-%m" if fmt.startswith(("%b %Y","%B %Y")) else "%Y-%m-%d")
        except ValueError:
            continue
    return value

def same_role(a,b):
    def norm(value):
        return re.sub(r"[\W_]+","",value.casefold())
    if not all(a.get(k) and norm(a[k])==norm(b.get(k,"")) for k in ("company","role")):
        return False
    if not a.get("end") or not b.get("end"):
        return len(date_key(a.get("start","")))==10 and date_key(a["start"])==date_key(b.get("start","")) and bool(a.get("end") or b.get("end"))
    for k in ("start","end"):
        left,right=date_key(a.get(k,"")),date_key(b.get(k,""))
        if not left or not right or not (left==right or (min(len(left),len(right))==7 and left[:7]==right[:7])):
            return False
    return True

def group_roles(lines,sources):
    result=[]
    for original in lines:
        line=dict(original)
        source=sources.get(line.get("source_id"),{})
        if source.get("kind")!="Experience" or line.get("section") not in (None,"experience","achievements"):
            result.append(line)
            continue
        fields=source["experience"]
        old_fields=line.get("experience") or {}
        incomplete=old_fields and any(fields[k] and (not old_fields.get(k) or (k=="role" and old_fields.get(k)=="Intern")) for k in ("company","role","start","end"))
        previous_auto_text=incomplete and line.get("text")==experience_text(old_fields)
        if (line.get("section")!="experience" or previous_auto_text) and not line.get("verified"):
            line.update(section="experience",text=source["formal_text"],experience=fields)
        previous=None
        for candidate in result:
            other=sources.get(candidate.get("source_id"),{})
            if other.get("kind")!="Experience" or candidate.get("section")!="experience":
                continue
            if same_role(other["experience"],fields) or other["text"]==source["text"]:
                previous=candidate
                break
        # Distinct user edits are kept available for manual reconciliation.
        if previous is None or line["text"]!=source["formal_text"] and line["text"]!=previous["text"]:
            result.append(line)
        else:
            first=sources[previous["source_id"]]
            if fields["end"] and not first["experience"]["end"] and previous["text"]==first["formal_text"]:
                previous["experience"]=fields
                previous["text"]=source["formal_text"]
                previous["source_id"],line["source_id"]=line["source_id"],previous["source_id"]
            previous["related_ids"]=list(dict.fromkeys([*previous.get("related_ids",[]),line["source_id"],*line.get("related_ids",[])]))
    return result
