import React,{useContext,useEffect,useRef,useState} from 'react'
import {client,SessionToken} from './Accounts.jsx'

const base=(import.meta.env.VITE_API_URL||'http://localhost:8000').replace(/\/$/,'')+'/api/v1/projects'
async function request(token,path,options={}) {
  const response=await fetch(base+path,{...options,headers:{Authorization:'Bearer '+token,...options.headers}})
  const result=await response.json()
  if(!response.ok) throw new Error(typeof result.detail==='string'?result.detail:'Check the project details and try again.')
  return result
}
const jsonPost=payload=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
const labels={title:'Title',tools:'Tools',dates:'Dates',role:'Your role'}
const display=value=>Array.isArray(value)?value.join(', '):value
function changed(a,b){return Object.keys(labels).some(key=>JSON.stringify(a[key])!==JSON.stringify(b[key]))}

function Proposal({row,onSaved}) {
  const token=useContext(SessionToken)
  const [editing,setEditing]=useState(false)
  const [draft,setDraft]=useState({...row.details,tools:display(row.details.tools)})
  const [tier,setTier]=useState(row.tier)
  const [verified,setVerified]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const details={...draft,tools:draft.tools.split(',').map(t=>t.trim()).filter(Boolean)}
  const needsVerification=changed({...details,dates:row.extracted.dates},row.extracted)&&(row.state!=='confirmed'||changed(details,row.details))
  async function confirm(){
    setBusy(true);setError('')
    try {
      const next=await request(token,'/'+row.id+'/confirm',jsonPost({details,tier,verify_edits:verified}))
      setEditing(false);onSaved(next)
    } catch(e){setError(e.message)} finally {setBusy(false)}
  }
  async function refresh(){
    setBusy(true);setError('')
    try{
      const next=await request(token,'/'+row.id+'/refresh',{method:'POST'})
      setDraft({...next.details,tools:display(next.details.tools)})
      onSaved(next)
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  async function source(){
    try {const {url}=await request(token,'/'+row.id+'/source');location.assign(url)}
    catch(e){setError(e.message)}
  }
  return <article className="panel project"><small>{row.source_type==='github'?'GitHub repository':'Project document'} · {row.state==='confirmed'?'Confirmed':'Needs review'}</small>
    <h2>{row.details.title}</h2>
    {Object.entries(labels).map(([key,label])=><div key={key}><strong>{label}</strong>
      {editing||key==='dates'?<input aria-label={label} value={draft[key]} onChange={e=>{setDraft({...draft,[key]:e.target.value});setVerified(false)}}/>:<p>{display(details[key])||'Unspecified'}{JSON.stringify(details[key])!==JSON.stringify(row.extracted[key])?' · Edited by you':''}</p>}</div>)}
    <details><summary>Source evidence</summary><p>{row.source_name}</p>{row.extracted.insights?.scan&&<p>Read {row.extracted.insights.scan.manifests_read} of {row.extracted.insights.scan.manifests_found} discovered manifests and sampled {row.extracted.insights.scan.code_files_read} source files.{row.extracted.insights.scan.tree_truncated?' GitHub returned a partial file list.':''}</p>}
      {row.extracted.skill_sources&&<ul>{Object.entries(row.extracted.skill_sources).map(([skill,path])=><li key={skill}>{skill} - {path}</li>)}</ul>}
      <pre>{row.source_excerpt}</pre><button onClick={source}>{row.source_type==='github'?'Open repository':'Download original'}</button></details>
    {row.source_type==="github"&&<button disabled={busy||editing||changed(details,row.details)} onClick={refresh}>{busy?"Working...":"Re-read repository"}</button>}
    <label>Emphasis<select value={tier} onChange={e=>setTier(e.target.value)}>{['Feature it','Normal','Only if there is space'].map(s=><option key={s}>{s}</option>)}</select></label>
    {needsVerification&&<label><input type="checkbox" checked={verified} onChange={e=>setVerified(e.target.checked)}/> I verify my edits are true.</label>}
    <button disabled={busy} onClick={()=>setEditing(!editing)}>{editing?'Preview':'Edit details'}</button>
    {(row.state!=='confirmed'||editing||changed(details,row.details)||tier!==row.tier)&&<button className="primary" disabled={busy||!draft.title.trim()||(needsVerification&&!verified)} onClick={confirm}>{busy?'Saving…':'Confirm project'}</button>}
    <p role="status">{error}</p></article>
}

async function uploadProject(token,file){
  const mime={pdf:'application/pdf',docx:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}[file.name.split('.').pop().toLowerCase()]
  if(!mime)throw new Error('Choose a PDF or Word .docx file.')
  const {data:{user},error:authError}=await client.auth.getUser()
  if(authError||!user)throw new Error('Sign in to upload your project.')
  const hash=await crypto.subtle.digest('SHA-256',await file.arrayBuffer())
  const digest=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('')
  const {error}=await client.storage.from('project-files').upload(user.id+'/'+digest,file,{contentType:mime,upsert:false})
  if(error && String(error.statusCode)!=='409' && !/already exists|duplicate/i.test(error.message))throw error
  return request(token,'/from-storage',jsonPost({filename:file.name,digest}))
}

export function AddProject(){
  const token=useContext(SessionToken), input=useRef(null)
  const [url,setUrl]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[row,setRow]=useState(null)
  async function read(file){
    setError('')
    if(file&&file.size>10485760){setError('Choose a file of 10 MiB or less.');return}
    setBusy(true);setRow(null)
    try {
      const result=file?await uploadProject(token,file):
        await request(token,'/from-github',jsonPost({url}))
      setRow(result)
    } catch(e){setError(e.message)} finally {setBusy(false)}
  }
  return <><section className="drop" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!busy&&e.dataTransfer.files[0])read(e.dataTransfer.files[0])}}>
    <h2>Drop a project document here</h2><p>PDF or Word (.docx) · Up to 10 MiB</p>
    <input hidden type="file" accept=".pdf,.docx" ref={input} onChange={e=>{if(e.target.files[0])read(e.target.files[0]);e.target.value=''}}/>
    <button className="primary" disabled={busy} onClick={()=>input.current.click()}>Browse project files</button></section>
    <form className="panel project" onSubmit={e=>{e.preventDefault();read(null)}}><label>Public GitHub repository<input type="url" required value={url} placeholder="https://github.com/owner/repo" onChange={e=>setUrl(e.target.value)}/></label>
    <button disabled={busy} className="primary">Read repository</button></form>
    <p role="status">{busy?'Reading project evidence…':error}</p>{row&&<Proposal key={row.id} row={row} onSaved={setRow}/>}</>
}

export function ProjectList(){
  const token=useContext(SessionToken)
  const [rows,setRows]=useState([]),[offset,setOffset]=useState(0),[error,setError]=useState(''),[retry,setRetry]=useState(0)
  useEffect(()=>{
    const abort=new AbortController()
    setError('');setRows([])
    request(token,'?offset='+offset,{signal:abort.signal}).then(setRows).catch(e=>{if(!abort.signal.aborted)setError(e.message)})
    return ()=>abort.abort()
  },[token,offset,retry])
  return <>{error&&<p role="alert">{error} <button onClick={()=>setRetry(retry+1)}>Retry projects</button></p>}
    {rows.length>0&&<h2>Projects</h2>}
    <div className="evidence-grid">{rows.slice(0,30).map(row=><Proposal key={row.id} row={row} onSaved={next=>setRows(old=>old.map(item=>item.id===next.id?next:item))}/>)}</div>
    {offset>0&&<button onClick={()=>setOffset(offset-30)}>Previous projects</button>}
    {rows.length>30&&<button onClick={()=>setOffset(offset+30)}>Next projects</button>}</>
}

