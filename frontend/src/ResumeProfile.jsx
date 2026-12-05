import React from 'react'

export function wordsRetained(value, original){
  const words=s=>s.toLowerCase().match(/[\p{L}\p{N}_+#]+/gu)||[]
  const source=words(original)
  let index=0
  const edited=words(value)
  return edited.length>0 && edited.every(word=>{
    while(index<source.length && source[index]!==word)index++
    return index++<source.length
  })
}

export function contacts(text){
  const fields={phone:'',linkedin:'',email:'',other:''}
  let rest=text
  for(const [key,regex] of Object.entries({email:/[\w.+-]+@[\w.-]+\.\w+/,linkedin:/(?:LinkedIn:\s*[^|]+|(?:https?:\/\/)?(?:www\.)?linkedin\.com\/\S+)/i,phone:/\+?\d[\d ()-]{6,}\d/})){
    const value=rest.match(regex)?.[0]
    if(value){fields[key]=value.replace(/^LinkedIn:\s*/i,'').trim();rest=rest.replace(value,'')}
  }
  fields.other=rest.split('|').map(x=>x.trim()).filter(Boolean).join(' | ')
  return fields
}

export default function ResumeProfile({draft,change}){
  const contact=draft.contactFields||contacts(draft.contact||'')
  function updateContact(key,value){
    const updated={...contact,[key]:value}
    change({contactFields:updated,...(key==='linkedin'?{profilePatch:{...draft.profilePatch,linkedin:value.trim()}}:{}),contact:[updated.phone,updated.linkedin&&'LinkedIn: '+updated.linkedin,updated.email,updated.other].filter(Boolean).join(' | ')})
  }
  function updateSchool(kind,key,value){
    const previous=draft.lines.find(l=>l.school?.kind===kind)
    const school={kind,...previous?.school,[key]:value}
    const lines=draft.lines.filter(l=>l!==previous)
    const dates=[school.start,school.end].filter(Boolean).join(' - ')
    const title=[kind==='College'?school.institution:[kind,school.institution].filter(Boolean).join(' - '),school.location].filter(Boolean).join(', ')
    const qualification=[school.course,school.score&&(kind==='College'?'CGPA: ':'Percentage: ')+school.score].filter(Boolean).join(' | ')
    if(Object.entries(school).some(([k,v])=>k!=='kind'&&v.trim())){
      lines.push({...previous,localId:previous?.localId||crypto.randomUUID(),section:'education',school,verified:true,text:[title+(dates?'\t'+dates:''),qualification].filter(Boolean).join('\n')})
    }
    change({lines})
  }
  return <><section className="studio-card"><h3>Contact</h3><label>Full name *<input required data-issue="Enter your full name." maxLength={150} value={draft.candidate} onChange={e=>change({candidate:e.target.value,profilePatch:{...draft.profilePatch,full_name:e.target.value.trim()}})}/></label>
    {Object.entries({phone:'Phone number',linkedin:'LinkedIn',email:'Email',other:'Other contact details (optional)'}).map(([key,label])=><label key={key}>{label}<input value={contact[key]} onChange={e=>updateContact(key,e.target.value)}/></label>)}
    </section><section className="studio-card"><h3>Education</h3>{['College','HSC','SSLC'].map(kind=>{
      const school=draft.lines.find(l=>l.school?.kind===kind)?.school||{}
      return <details key={kind} open={kind==='College'} className="school-row"><summary><strong>{kind}</strong><span>{[school.institution,school.course,school.location,[school.start,school.end].filter(Boolean).join(' - '),school.score&&((kind==='College'?'CGPA ':'')+school.score+(kind==='College'?'':'%'))].filter(Boolean).join(' · ')}</span></summary><div className="field-grid">{Object.entries({institution:kind==='College'?'College name':'School name',location:'Location',course:kind==='College'?'Degree and major':'Board or qualification',start:'From year',end:'To year',score:kind==='College'?'CGPA':'Percentage'}).map(([key,label])=><label key={key}>{label}<input value={school[key]||''} onChange={e=>updateSchool(kind,key,e.target.value)}/></label>)}</div></details>
    })}</section></>
}

