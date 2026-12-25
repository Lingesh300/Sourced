import StudyGuide from './StudyGuide.jsx'
import React,{useContext,useEffect,useState} from 'react'
import {SessionToken} from './Accounts.jsx'
const endpoint=(import.meta.env.VITE_API_URL||'http://localhost:8000').replace(/\/$/,'')+'/api/v1/jobs'
async function request(token,path='',method='GET',body,signal) {
  const response=await fetch(endpoint+path,{method,signal,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
  const data=await response.json()
  if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:'Job Match could not complete the request.')
  return data
}

export default function JobMatch({onDraft}){
  const token=useContext(SessionToken)
  const [text,setText]=useState(''),[history,setHistory]=useState([]),[view,setView]=useState(null)
  const [filter,setFilter]=useState('Best for one page'),[swap,setSwap]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('')
  useEffect(()=>{
    const abort=new AbortController()
    request(token,'','GET',undefined,abort.signal).then(setHistory).catch(e=>{if(!abort.signal.aborted)setError(e.message)})
    return ()=>abort.abort()
  },[token])
  async function act(fn){
    setError('');setBusy(true)
    try{const result=await fn();setView(result);setSwap('')
      setHistory(old=>[result.job,...old.filter(j=>j.id!==result.job.id)])
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  const job=view?.job
  const rows=view?.matches||[]
  const ids=new Set(rows.map(r=>r.id))
  const kept=(job?.kept||[]).filter(id=>ids.has(id))
  const save=next=>act(()=>request(token,'/'+job.id+'/selection','PUT',{revision:job.revision,kept:[...new Set(next)]}))
  const shown=kept.map(id=>rows.find(r=>r.id===id)).filter(Boolean)
  return <><h1>Job Match</h1>
    <form className="panel job-compose" onSubmit={e=>{e.preventDefault();act(()=>request(token,'','POST',{description:text}))}}>
      <label htmlFor="job-posting">Job description</label><textarea id="job-posting" required minLength="10" maxLength="20000" value={text} onChange={e=>setText(e.target.value)} placeholder="Paste the role and its requirements…"/>
      <button className="primary" disabled={busy||text.trim().length<10}>Find matching evidence</button></form>
    {!!history.length&&<label>Saved jobs <select disabled={busy} value={job?.id||''} onChange={e=>{const id=e.target.value;act(()=>request(token,'/'+id))}}><option value="" disabled>Choose a posting</option>{history.map(j=><option key={j.id} value={j.id}>{j.title}</option>)}</select></label>}
    {busy&&<p role="status">Working…</p>}{error&&<p role="alert">{error}</p>}
    {job&&<><section className="panel"><h2>{job.title}</h2><details><summary>Your job description</summary><p className="posting">{job.description}</p></details>
      <p>{job.analysis_mode==='model'?'Model-assisted requirement extraction':'Keyword-based requirement extraction'}</p>
      {job.requirements.length?<ul>{job.requirements.map(r=><li key={r.name}>{r.name} · {r.priority}</li>)}</ul>:<p>No requirements were recognized. Add specific skill names to the posting and try again.</p>}</section>
      <StudyGuide key={job.id} view={view}/>
      <section className="panel"><h2>{rows.length} matching records</h2><p>{kept.length} selected for your resume</p>
      {!!view.pending_certificates?.length&&<aside className="panel"><strong>Matching certificates awaiting review</strong>
        <ul>{view.pending_certificates.map(c=><li key={c.id}>{c.title}</li>)}</ul><a href="#evidence">Review certificates</a></aside>}
      <button className="primary" disabled={busy||(!kept.length&&!view.has_experience)} onClick={()=>onDraft(job.id)}>Write draft resume</button>
      {shown.map(r=><article className="match-row" key={r.id}><strong>{r.title}</strong><p>{r.kind} · {r.reason}</p>
        {kept.includes(r.id)&&rows.some(c=>!kept.includes(c.id))&&<button disabled={busy} onClick={()=>setSwap(swap===r.id?'':r.id)}>Replace</button>}
        {swap===r.id&&<label>Replacement <select disabled={busy} value="" onChange={e=>save(kept.map(id=>id===r.id?e.target.value:id))}><option value="" disabled>Choose matching evidence</option>{rows.filter(c=>!kept.includes(c.id)).map(c=><option key={c.id} value={c.id}>{c.title}</option>)}</select></label>}
      </article>)}{!rows.length&&<p>Add a relevant certificate or project in My Evidence to see matches.</p>}</section>
      {!!view.gaps.length&&<section className="panel"><h2>Evidence gaps</h2>{view.gaps.map(g=><p key={g.name}><strong>{g.name}</strong> · {g.status}<br/>{g.direction}</p>)}</section>}</>}
  </>
}
