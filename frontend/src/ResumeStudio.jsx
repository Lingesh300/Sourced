import Membership from "./Membership.jsx"
import Interview from "./Interview.jsx"
import TemplatePicker,{useTemplate} from './TemplatePicker.jsx'
import React,{useContext,useEffect,useState} from 'react'
import ResumeProfile,{wordsRetained,contacts} from './ResumeProfile.jsx'
import SkillGroups from "./SkillGroups.jsx"
import ExperienceFields,{emptyRole} from './ExperienceFields.jsx'
import ResumeEntry from './ResumeEntry.jsx'
import {SessionToken,client} from './Accounts.jsx'

const api=(import.meta.env.VITE_API_URL||'http://localhost:8000').replace(/\/$/,'')+'/api/v1'
async function request(token,path,method='GET',body,signal){
  const response=await fetch(api+path,{method,signal,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
  if(!response.ok){const data=await response.json();throw new Error(typeof data.detail==='string'?data.detail:'Check the draft and try again.')}
  return /\.(pdf|docx)$/.test(path.split('?')[0])?response.blob():response.json()
}

export default function ResumeStudio({jobId,onOpened}){
  const token=useContext(SessionToken)
  const [history,setHistory]=useState([]),[draft,setDraft]=useState(null),[working,setWorking]=useState(false)
  const templates=useTemplate(draft,token)
  const templateKey=templates.active?.blocked?null:templates.active?.key
  const [dirty,setDirty]=useState(false),[error,setError]=useState(''),[loading,setLoading]=useState(true)
  const [reload,setReload]=useState(0)
  const [downloadVersion,setDownloadVersion]=useState(0)
  async function openDraft(row){
    if(!row||row.approved){setDraft(row);setDirty(false);return}
    const {data}=await client.auth.getSession()
    const account=data?.session?.user
    const profile=account?.user_metadata||{}
    const fields=contacts(row.contact||'')
    const candidate=row.candidate||profile.full_name||''
    const additions=[]
    if(!fields.linkedin&&profile.linkedin)additions.push('LinkedIn: '+profile.linkedin)
    if(!fields.email&&account?.email)additions.push(account.email)
    const contact=[row.contact,...additions].filter(Boolean).join(' | ')
    setDraft({...row,candidate,contact})
    setDirty(candidate!==(row.candidate||'')||contact!==(row.contact||''))
  }
  useEffect(()=>{
    const abort=new AbortController()
    async function load(){
      setLoading(true);setError('')
      try {
        const created=jobId?await request(token,'/jobs/'+jobId+'/drafts','POST',undefined,abort.signal):null
        const list=await request(token,'/drafts','GET',undefined,abort.signal)
        const first=created||(list.length?await request(token,'/drafts/'+list[0].id,'GET',undefined,abort.signal):null)
        if(!abort.signal.aborted){await openDraft(first);setHistory(list);if(created)onOpened()}
      }catch(e){if(!abort.signal.aborted)setError(e.message)}
      finally{if(!abort.signal.aborted)setLoading(false)}
    }
    load();return ()=>abort.abort()
  },[token,reload])
  const [approving,setApproving]=useState(false),[approvalError,setApprovalError]=useState('')
  const [previewUrl,setPreviewUrl]=useState(''),[previewError,setPreviewError]=useState(''),[previewAttempt,setPreviewAttempt]=useState(0)
  useEffect(()=>{
    setPreviewUrl('');setPreviewError('')
    if(!draft?.approved||!templateKey)return
    const abort=new AbortController()
    let url
    request(token,'/drafts/'+draft.id+'/preview.pdf?template='+templateKey,'GET',undefined,abort.signal).then(blob=>{
      if(!abort.signal.aborted){url=URL.createObjectURL(blob);setPreviewUrl(url)}
    }).catch(e=>{if(!abort.signal.aborted)setPreviewError(e.message)})
    return ()=>{abort.abort();if(url)URL.revokeObjectURL(url)}
  },[token,draft?.id,draft?.revision,draft?.approved,templateKey,previewAttempt])
  function change(patch){setApprovalError('');setDraft({...draft,...patch,approved:false});setDirty(true)}
  function line(index,patch){change({lines:draft.lines.map((l,i)=>i===index?{...l,...patch}:l)})}
  async function run(fn){setWorking(true);setError('');try{await fn()}catch(e){setError(e.message)}finally{setWorking(false)}}
  async function save(){
    const payload={revision:draft.revision,candidate:draft.candidate,contact:draft.contact,lines:draft.lines.filter(l=>l.section!=='skills'||l.text.split(':').slice(1).join(':').trim()).map(l=>({structured_skills:!!l.structured_skills,confirmed_skills:l.confirmed_skills,id:l.id||null,merge_from:l.merge_from||[],text:l.text,experience:l.experience||null,school:l.school||null,project_date:l.project_date||"",section:l.section||null,verify:!!l.verified}))}
    const {data,error:sessionError}=await client.auth.getSession()
    if(sessionError)throw sessionError
    const metadata=data.session?.user.user_metadata||{}
    const updates={...draft.profilePatch}
    if(metadata.full_name===undefined&&draft.candidate.trim())updates.full_name=draft.candidate.trim()
    const linkedin=contacts(draft.contact||'').linkedin
    if(metadata.linkedin===undefined&&linkedin)updates.linkedin=linkedin
    if(Object.keys(updates).some(key=>updates[key]!==metadata[key])){
      const {error}=await client.auth.updateUser({data:updates})
      if(error)throw error
    }
    const saved=await request(token,'/drafts/'+draft.id,'PUT',payload)
    setDraft(saved);setDirty(false)
    return saved
  }
  async function approve(){
    const field=[...document.querySelectorAll('.resume-sheet [data-issue]')].find(el=>el.type==='checkbox'?!el.checked:!el.value.trim())
    if(field){
      let parent=field.parentElement
      while(parent){if(parent.tagName==='DETAILS')parent.open=true;parent=parent.parentElement}
      field.focus({preventScroll:true});field.scrollIntoView({block:'center'})
      field.setCustomValidity(field.dataset.issue);field.reportValidity();field.setCustomValidity('')
      setApprovalError(field.dataset.issue);return
    }
    setWorking(true);setApproving(true);setApprovalError('')
    try{
    const current=dirty?await save():draft
    const updated=await request(token,'/drafts/'+current.id+'/approve','POST',{revision:current.revision})
    setDraft(updated)
    }catch(e){setApprovalError(e.message)}finally{setWorking(false);setApproving(false)}
  }
  async function download(format){
    const blob=await request(token,'/drafts/'+draft.id+'/export.'+format+'?template='+templateKey,'POST')
    const url=URL.createObjectURL(blob),a=document.createElement('a')
    a.href=url;a.download='Sourced-Resume.'+format;a.click();setTimeout(()=>URL.revokeObjectURL(url),10000)
    setDownloadVersion(version=>version+1)
  }
  function claimParts(text, section){
    if(section==='skills')return {list:text.trim().replace(/^(?:technologies|skills|tools|languages):\s*/i,''),prose:''}
    const match=section==='projects'&&text.match(/^([^\n\t]*) \(([^()\n]+)\)(?=\t|\n|$)/)
    return match?{list:match[2],prose:match[1]+text.slice(match[0].length)}:{list:null,prose:text}
  }
  function evidence(l){
    const section=sectionOf(l), {list,prose}=claimParts(l.text,section)
    if(l.source?.skill_sources && list!==null){
      const skills=list.split(',').map(s=>s.trim()).filter(Boolean)
      const missing=skills.filter(s=>!Object.hasOwn(l.source.skill_sources,s.toLowerCase()))
      const wording=section==='projects'&&!wordsRetained(prose,claimParts(l.source.formal_text,'projects').prose)
      return {skills,missing,wording,ok:skills.length>0&&!missing.length&&!wording}
    }
    return {ok:l.source && ['text','short_text','formal_text','legacy_text','legacy_skills','previous_certificate','old_certificate','skills_text','summary_text'].some(key=>l.source[key]&&wordsRetained(l.text,l.source[key]))}}
  const sections={summary:'Summary',education:'Other education entries',skills:'Skills',experience:'Experience',projects:'Projects',achievements:'Certificates','additional details':'Additional details'}
  function sectionOf(l){return l.section||({Project:'projects',Certificate:'achievements',Experience:'experience'}[l.source?.kind])||'additional details'}
  return <><h1>Resume Studio</h1><Membership request={request} token={token}/>
    {error&&<p role="alert">{error} <button disabled={working||dirty} onClick={()=>setReload(n=>n+1)}>Reload</button></p>}
    {loading?<p role="status">Opening drafts…</p>:!draft?<section className="panel"><h2>Start with a job</h2><p>Review the selected evidence in Job Match, then choose Write draft resume.</p><a href="#match" className="primary">Go to Job Match</a></section>:<>
    <label>Saved drafts <select disabled={working||dirty||templates.saving} value={draft.id} onChange={e=>{const id=e.target.value;run(async()=>openDraft(await request(token,'/drafts/'+id)))}}>{history.map(h=><option key={h.id} value={h.id}>{/^experience level\s*:/i.test(h.title)?'Resume draft':h.title} · {new Date(h.created_at).toLocaleDateString()}</option>)}</select></label>
    <TemplatePicker key={draft.id} draft={draft} templates={templates} working={working} sectionOf={sectionOf}/>
    <section className="resume-sheet"><fieldset disabled={working}>
      <ResumeProfile draft={draft} change={change}/>
      {Object.entries(sections).map(([section,label])=>{
        const rows=draft.lines.map((l,i)=>({l,i})).filter(({l})=>!l.school&&sectionOf(l)===section)
        if(section==='skills')return <SkillGroups key={section} rows={rows.map(({l})=>l)} catalog={draft.skill_catalog||{}} onChange={groups=>change({lines:[...draft.lines.filter(l=>sectionOf(l)!=='skills'),...groups]})}/>
        if(!rows.length&&!['experience','summary'].includes(section))return null
        return <section className="studio-card" key={section}><h3>{label}</h3>
          {section==='summary'&&<label>Your summary *<textarea required data-issue="Enter your summary." maxLength={5000} value={rows[0]?.l.text||''} onChange={e=>{
            const text=e.target.value,previous=rows[0]?.l
            change({lines:[...draft.lines.filter(l=>sectionOf(l)!=='summary'),...(text?[{...previous,localId:previous?.localId||crypto.randomUUID(),section,text,verified:false}]:[])]})
          }}/></label>}
          {section==='experience'&&<button type="button" onClick={()=>change({lines:[...draft.lines,{localId:crypto.randomUUID(),section,experience:{...emptyRole},text:'',verified:false}]})}>+ Add experience</button>}
          {rows.filter(()=>section!=='summary').map(({l,i})=>{const proof=evidence(l);return <article key={l.id||l.localId}>{l.experience?<ExperienceFields entry={l} onChange={patch=>line(i,patch)}/>:section!=='summary'&&<label>{section==='projects'?'Project description':label+' entry'} *<textarea required data-issue="Complete or remove this entry." maxLength="5000" value={l.text} onChange={e=>line(i,{text:e.target.value,verified:l.verified&&wordsRetained(e.target.value,l.text)})}/></label>}
        {l.experience&&l.source_id&&rows.some(({l:other})=>other!==l&&other.experience&&other.source_id)&&<label>Attach another letter for this role<select value="" onChange={e=>{
          const other=draft.lines.find(v=>v.id===e.target.value)
          if(!other)return
          const merged={...l,merge_from:[...(l.merge_from||[]),other.id,...(other.merge_from||[])],related_sources:[...(l.related_sources||[]),{id:other.source_id,label:other.source?.label},...(other.related_sources||[])]}
          change({lines:draft.lines.filter(v=>v!==other).map(v=>v===l?merged:v)})
        }}><option value="">Choose a letter to combine</option>{rows.filter(({l:other})=>other!==l&&other.experience&&other.source_id).map(({l:other})=><option key={other.id} value={other.id}>{other.source?.label||other.text}</option>)}</select></label>}
        {section==='projects'&&<label>Project dates<input maxLength={60} value={l.project_date||''} placeholder="e.g. Jan 2025 - Jun 2025" onChange={e=>line(i,{project_date:e.target.value,section:'projects'})}/></label>}
        {l.source&&<details><summary>{l.source.kind} · {l.source.label}</summary><p>{l.source.formal_text||l.source.short_text}</p>{proof.skills&&<ul>{proof.skills.filter(s=>Object.hasOwn(l.source.skill_sources,s.toLowerCase())).map((s,index)=><li key={index}>{s} · {l.source.skill_sources[s.toLowerCase()]}</li>)}</ul>}<button type="button" onClick={()=>run(async()=>{
          const path=l.source.kind==='Project'?'/projects/'+l.source_id+'/source':'/documents/'+l.source_id+'/download?attachment=false'
          location.assign((await request(token,path)).url)
        })}>Open source</button>{l.related_sources?.map(doc=><button key={doc.id} onClick={()=>run(async()=>location.assign((await request(token,'/documents/'+doc.id+'/download?attachment=false')).url))}>View {doc.label}</button>)}</details>}
        {l.text.trim()&&!proof.ok&&<div className="unbacked"><p>{proof.missing?.length?'The saved project evidence does not yet show '+proof.missing.join(', ')+'. ':''}{proof.wording?'The edited project description also needs verification.':(!proof.missing?.length?'No supporting document for this wording.':'')} This warning stays in Sourced.</p><label><input type="checkbox" required data-issue="Verify this entry or remove it before approval." checked={!!l.verified} onChange={e=>line(i,{verified:e.target.checked})}/> I verify this is true. *</label> <a href="#evidence">Add evidence</a></div>}
        <button onClick={()=>change({lines:draft.lines.filter((_,n)=>n!==i)})}>Remove line</button>
      </article>})}</section>})}
      <ResumeEntry onAdd={(section,text)=>{const existing=section==='summary'?draft.lines.filter(l=>l.section!=='summary'):draft.lines;change({lines:[...existing,{localId:crypto.randomUUID(),section,text,verified:false}]})}}/>
      <button onClick={()=>change({lines:[...draft.lines,{localId:crypto.randomUUID(),text:'',verified:false}]})}>Add a line</button></fieldset></section>
      <section className="panel resume-download-actions"><h2>Before you download</h2><p>{draft.approved?'Approved for download.':'Review each line. Source labels and verification notes stay inside Sourced.'}</p>
      <button disabled={working||!dirty} onClick={()=>run(save)}>Save draft</button>
      {approvalError&&<p role="alert">{approvalError}</p>}
      {draft.approved?<><h3>Approved resume</h3>{!templateKey?<p role="status">{templates.error||"Loading layout…"}</p>:previewUrl?<iframe className="resume-preview" title="Approved resume PDF" src={previewUrl}/>:previewError?<p role="alert">{previewError} <button onClick={()=>setPreviewAttempt(v=>v+1)}>Retry preview</button></p>:<button type="button" className="primary" disabled aria-busy="true"><span className="approve-spinner"/>Loading approved resume…</button>}{['pdf','docx'].map(format=><button key={format} className="primary" disabled={working||templates.saving||!templateKey} onClick={()=>run(()=>download(format))}>{format==='pdf'?'Download PDF':'Download Word (.docx)'}</button>)}</>:<button className="primary" disabled={working} aria-busy={approving} onClick={approve}>{approving?<><span className="approve-spinner"/>Approving…</>:'Approve resume'}</button>}</section></>}
    {!loading&&draft?.approved&&<Interview key={draft.id+"-"+draft.revision} draft={draft} token={token} request={request}/>}
    {!loading&&<DownloadHistory key={downloadVersion}/>}
  </>
}

export function DownloadHistory(){
  const token=useContext(SessionToken)
  const [downloads,setDownloads]=useState(null)
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [attempt,setAttempt]=useState(0)
  useEffect(()=>{
    const abort=new AbortController()
    setError('')
    request(token,'/resume-downloads','GET',undefined,abort.signal)
      .then(result=>{if(!abort.signal.aborted)setDownloads(result)})
      .catch(e=>{if(!abort.signal.aborted)setError(e.message)})
    return ()=>abort.abort()
  },[token,attempt])
  async function older(){
    setBusy(true)
    setError('')
    try {
      const page=await request(token,'/resume-downloads?before='+downloads.next)
      setDownloads(previous=>({items:[...previous.items,...page.items],next:page.next}))
    } catch(e){setError(e.message)}
    finally {setBusy(false)}
  }
  return <section className="panel download-log">
    <h2>Download history</h2>
    {error&&<p role="alert">{error} {!downloads&&<button onClick={()=>setAttempt(n=>n+1)}>Retry</button>}</p>}
    {!downloads&&!error&&<p role="status">Loading downloads…</p>}
    {downloads&&(!downloads.items.length?<p>Your downloads will appear here.</p>:<>
      <p>Library totals at the time of each download</p>
      <ul>{downloads.items.map(event=><li key={event.id}>
        <strong>{event.title}</strong>
        <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString()}</time>
        <div>Revision {event.revision} · Certificates {event.certificate_count} · Projects {event.project_count}</div>
      </li>)}</ul>
      {downloads.next&&<button disabled={busy} onClick={older}>Show older downloads</button>}
    </>)}
  </section>
}
