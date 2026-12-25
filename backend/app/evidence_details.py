import re
from pathlib import PurePath
from .skills import evidence_text
from .experience import experience_details,experience_text,is_experience

def document_source(row):
    label = PurePath(row["filename"]).stem
    excerpt = " ".join(evidence_text(row).split())
    text = (row.get("category") or "Document") + " certificate"
    if excerpt:
        text += " — " + excerpt
    source = {"kind":"Certificate","label":label,"text":text,"formal_text":label + (" — " + excerpt[:400] if excerpt else "")}
    if is_experience(row):
        fields=experience_details(excerpt)
        source.update(kind="Experience",experience=fields,formal_text=experience_text(fields))
        source["key_details"]={k:v for k,v in {"Type":"Internship" if "intern" in excerpt.lower() else ("Apprenticeship" if "apprentice" in excerpt.lower() else "Employment"),"Employer":fields["company"],"Role":fields["role"],"From":fields["start"],"To":fields["end"]}.items() if v}
        return source
    source["old_certificate"]=source["formal_text"]
    clean_label=re.sub(r"^\d{7,}\s*[- ]*","",label)
    course=re.search(r"(?:completed (?:the )?(?:online )?course(?: titled| named)?|course title)\s*[:–-]?\s+(.{3,100}?)(?=\s+(?:on|offered|issued|provided|authorized)\b|[.;]|$)",excerpt,re.I)
    issuer=re.search(r"(?:issued|offered|awarded) by\s+(.{2,60}?)(?=\s+(?:on|for|to)\b|[.;|]|$)",excerpt,re.I)
    distinction=re.search(r"\b(?:Elite(?:\s*\+?\s*(?:Gold|Silver))?|Gold|Silver|Distinction)\b",excerpt,re.I)
    date_match=re.search(r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{4}\b",excerpt,re.I)
    name=course[1].strip() if course else clean_label
    source["previous_certificate"]=" | ".join(filter(None,[name+(" - "+issuer[1].strip() if issuer else ""),distinction[0] if distinction else "",date_match[0] if date_match else ""]))
    # Some course PDFs place the recipient and course before the boilerplate.
    front=re.split(r"\bthe cert(?:i\s*cate|ificate) is awarded|\bthis certificate",excerpt,flags=re.I)[0].strip()
    owner=re.match(r"^([A-Z])\.\s*([^\s]+)\s+(.+)$",clean_label)
    if owner:
        clean_label=owner[3]
        front=re.sub(r"^"+re.escape(owner[2])+r"\s*\.?\s*"+re.escape(owner[1])+r"\.?\s+", "",front,flags=re.I)
    if front!=excerpt and 3<=len(front)<=120:
        name=front
    elif not course or course[1].startswith("on "):
        name=clean_label
    months=r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    date_text=re.split(r"issued on\s*:?",excerpt,flags=re.I)[-1]
    issue=re.search(r"\b("+months+r")\s+(?:\d{1,2}(?:st|nd|rd|th)?[,]?\s+)?(\d{4})\b",date_text,re.I)
    source["formal_text"]=" | ".join(filter(None,[name+(" - "+issuer[1].strip() if issuer else ""),distinction[0] if distinction else ""," ".join(issue.groups()) if issue else (date_match[0] if date_match else "")]))
    source["key_details"]={k:v for k,v in {"Title":name,"Issuer":issuer[1].strip() if issuer else "", "Distinction":distinction[0] if distinction else "", "Issued":" ".join(issue.groups()) if issue else (date_match[0] if date_match else "")}.items() if v}
    return source

