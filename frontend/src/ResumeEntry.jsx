import React,{useState} from 'react'

const sections={
  summary:['Degree and major','Primary language','Core technology stack','Practical or internship experience'],
  education:['Institution or exam','School or location','Year range','Degree, board and score'],
  skills:['Category','Skills'],
  experience:['Company','Role','Dates','Responsibilities (one per line)'],
  projects:['Project name','Four or five word description','Tech stack','Dates or live URL','Implementation details (one per line)'],
  achievements:['Certificate name','Issuer','Tier or distinction','Month and year']
}
const labels={summary:'Summary',education:'Education',skills:'Skills',experience:'Experience',projects:'Projects',achievements:'Certificates'}

function entry(section, values){
  const [a,b,c,d,e]=values.map(v=>v.trim())
  const dated=(left,right)=>right?left+'\t'+right:left
  switch(section){
    case 'summary':return [a+(b?' with '+b+' as my primary language':'')+'.',
      'I use '+c+' in my work, including '+d.replace(/[.!?]+$/,'')+'.'].join(' ')
    case 'education':return [dated(a+(b?', '+b:''),c),d].filter(Boolean).join('\n')
    case 'skills':return a+': '+b
    case 'experience':return [dated(a+(b?' - '+b:''),c),d].filter(Boolean).join('\n')
    case 'projects':return [dated(a+' - '+b+(c?' ('+c+')':''),d),e].filter(Boolean).join('\n')
    case 'achievements':return [a+(b?' - '+b:''),c,d].filter(Boolean).join(' | ')
  }
}

export default function ResumeEntry({onAdd}){
  const [section,setSection]=useState('education'),[values,setValues]=useState({})
  const fields=sections[section], text=fields.map((_,i)=>values[i]||'')
  const valid=text[0].trim()&&(section!=='skills'||text[1].trim())&&
    (section!=='projects'||[4,5].includes(text[1].trim().split(/\s+/).length))&&
    (section!=='summary'||text.every(v=>v.trim()))
  return <details><summary>Add a formatted entry</summary>
    <label>Resume section<select value={section} onChange={e=>{setSection(e.target.value);setValues({})}}>
      {Object.entries(labels).filter(([key])=>!['summary','experience','skills'].includes(key)).map(([key,name])=><option key={key} value={key}>{name}</option>)}</select></label>
    {fields.map((name,i)=><label key={name}>{name}<textarea rows={1} value={text[i]} onChange={e=>setValues({...values,[i]:e.target.value})}/></label>)}
    <button type="button" disabled={!valid} onClick={()=>{onAdd(section,entry(section,text));setValues({})}}>Add entry</button>
  </details>
}
