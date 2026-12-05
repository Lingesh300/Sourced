import React, {useContext, useEffect, useState} from 'react'
import {client,SessionToken} from './Accounts.jsx'
import {AddProject,ProjectList} from './Projects.jsx'

const api = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/,'')+'/api/v1/documents'
async function send(token, path, options={}) {
  const response = await fetch(api+path, {...options, headers:{Authorization:'Bearer '+token,...options.headers}})
  const data = await response.json()
  if (!response.ok) {
    const error = new Error(typeof data.detail==='string'?data.detail:'The request failed. Please retry.')
    error.status = response.status
    throw error
  }
  return data
}

export function UploadQueue({files,setFiles}) {
  const token = useContext(SessionToken)
  const [busy,setBusy] = useState(false)
  const [message,setMessage] = useState('')
  async function save() {
    setBusy(true)
    const batch = crypto.randomUUID()
    let saved=0, duplicates=0
    const failures=[]
    for (const file of files) {
      try {
        if(file.size>10485760) throw new Error('Choose a file of 10 MB or less.')
        const ext=file.name.split('.').pop().toLowerCase()
        const mime={pdf:'application/pdf',jpg:'image/jpeg',jpeg:'image/jpeg',png:'image/png'}[ext]
        const bytes=new Uint8Array(await file.arrayBuffer())
        const signature={pdf:[37,80,68,70,45],jpg:[255,216,255],jpeg:[255,216,255],png:[137,80,78,71,13,10,26,10]}[ext]
        if(!signature||!signature.every((v,i)=>bytes[i]===v))throw new Error('Choose a valid PDF, JPG or PNG certificate.')
        const {data:{user},error:authError}=await client.auth.getUser()
        if(authError||!user)throw new Error('Sign in to upload a certificate.')
        const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('')
        const {data,error}=await client.storage.from('certificates').upload(user.id+'/'+digest,file,{contentType:mime,metadata:{filename:file.name,batch_id:batch},upsert:false})
        if(error){
          if(String(error.statusCode)==='409'||error.error==='Duplicate'||/already exists/i.test(error.message)){duplicates++;setFiles(current=>current.filter(f=>f!==file));continue}
          throw error
        }
        // The library also resumes queued reads if this request is interrupted.
        if(data.id)await fetch(api.replace(/documents$/,'intake')+'/'+data.id+'/read',{method:'POST',headers:{Authorization:'Bearer '+token}}).catch(()=>{})
        saved++
      } catch(e) {
        if(e.status===409) duplicates++
        else {failures.push(file.name+' — '+e.message);continue}
      }
      setFiles(current=>current.filter(f=>f!==file))
    }
    setMessage([saved+' saved.',duplicates?duplicates+' already in your library.':'',...failures].filter(Boolean).join(' '))
    setBusy(false)
  }
  return <>{files.length>0&&<section className="panel selected-files"><h2>Selected files ({files.length})</h2><p>PDF, JPG or PNG · Up to 10 MB per certificate</p>
    <ul>{files.map((f,i)=><li key={i}><span>{f.name}</span><button disabled={busy} aria-label={'Remove '+f.name} onClick={()=>setFiles(current=>current.filter(x=>x!==f))}>Remove</button></li>)}</ul>
    <button disabled={busy} className="primary" onClick={save}>{busy?'Saving…':'Save to My Evidence'}</button></section>}
    <div role="status">{message} {message&&<a href="#evidence">Open My Evidence</a>}</div></>
}

export function Library() {
  const [section,setSection]=useState('library')
  const token = useContext(SessionToken)
  const [items,setItems] = useState([])
  const [page,setPage] = useState(0)
  const [retry,setRetry] = useState(0)
  const [busy,setBusy] = useState(true)
  const [error,setError] = useState('')
  const [more,setMore] = useState(false)
  const [saving,setSaving] = useState(false)
  const [notice,setNotice] = useState('')
  useEffect(()=>{
    const abort = new AbortController()
    let timer
    setBusy(true);setError('');setItems([]);setMore(false)
    const attempted=new Map()
    async function refresh() {
      try {
        const rows=await send(token,'?limit=31&offset='+page*30+(section==='experience'?'&experience=true':''),{signal:abort.signal})
        if(abort.signal.aborted) return
        const recoverable=rows.find(row=>(!attempted.has(row.id)||Date.now()-attempted.get(row.id)>360000)&&(row.state==='queued'||(row.state==='processing'&&Date.now()-Date.parse(row.started_at)>300000)))
        if(recoverable){
          attempted.set(recoverable.id,Date.now())
          const result=await fetch(api.replace(/documents$/,'intake')+'/'+recoverable.id+'/read',{method:'POST',signal:abort.signal,headers:{Authorization:'Bearer '+token}})
          if(!result.ok)throw new Error('Could not resume certificate reading. Retry to reconnect.')
        }
        setItems(rows.slice(0,30));setMore(rows.length>30)
        if(rows.some(row=>['queued','processing'].includes(row.state))) timer=setTimeout(refresh,5000)
      } catch(e){if(!abort.signal.aborted)setError(e.message)}
      finally {if(!abort.signal.aborted)setBusy(false)}
    }
    refresh()
    return ()=>{abort.abort();clearTimeout(timer)}
  },[token,page,retry,section])
  async function action(path,payload) {
    setSaving(true);setNotice('');setError('')
    try {
      const res=await fetch(api.replace(/documents$/,'intake')+path,{
        method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
        body:payload?JSON.stringify(payload):undefined
      })
      const data=await res.json()
      if(!res.ok) throw new Error(typeof data.detail==='string'?data.detail:'Could not save your review.')
      if(data.confirmed!==undefined)setNotice(data.confirmed+' confirmed.')
      setRetry(value=>value+1)
    } catch(e){setError(e.message)} finally {setSaving(false)}
  }
  async function open(id,attachment) {
    try {
      const {url} = await send(token,'/'+id+'/download?attachment='+attachment)
      location.assign(url)
    } catch(e){setError(e.message)}
  }
  return <><h1>{section==='project'?'Add project':'Your evidence library'}</h1>
    <div className="evidence-tabs"><button aria-pressed={section==='library'} onClick={()=>{setPage(0);setSection('library')}}>Library</button><button aria-pressed={section==='experience'} onClick={()=>{setPage(0);setSection('experience')}}>Experience</button><a href="#upload">Add certificates</a><button aria-pressed={section==='project'} onClick={()=>setSection('project')}>Add project</button></div>
    {section==='project'?<AddProject/>:<>{section!=='experience'&&<ProjectList/>}
    {error&&<div role="alert">{error} <button onClick={()=>setRetry(retry+1)}>Retry</button></div>}
    {busy?<p role="status">Loading certificates…</p>:!error&&!items.length?<section className="panel"><p>{section==='experience'?'No work experience documents yet. Upload an internship or employment certificate.':'No certificates yet. Add your first certificate.'}</p></section>:null}
    <div role="status">{notice}</div>
    <div className="evidence-grid">{items.map(item=><article className="panel" key={item.id}>
      <small>{item.mime_type==='application/pdf'?'PDF':'IMAGE'} · {item.category==='Experience'?'Experience':'Certificate'}</small><h2>{item.filename}</h2>
      <p>{new Date(item.created_at).toLocaleDateString()} · {Math.ceil(item.size_bytes/1024)} KB</p>
      <p><strong>{{queued:'Waiting to read',processing:'Reading',failed:'Reading failed',needs_review:'Needs review',ready:'Categorized',confirmed:'Categorized'}[item.state]}</strong>
        {item.method&&' · '+item.method}{item.category&&' · '+item.category}</p>
      {item.reason&&<p>{item.reason}</p>}
      {item.key_details&&Object.keys(item.key_details).length>0&&<details><summary>Key details</summary><dl>{Object.entries(item.key_details).map(([key,value])=><React.Fragment key={key}><dt>{key}</dt><dd>{value}</dd></React.Fragment>)}</dl></details>}
      {item.related_documents?.map(d=><button key={d.id} onClick={()=>open(d.id,false)}>View {d.filename}</button>)}
      {['ready','confirmed','needs_review','failed'].includes(item.state)&&<label>Category
        <select disabled={saving} value={item.category||''} onChange={e=>action('/'+item.id+'/category',{category:e.target.value})}>
          <option value="" disabled>Choose category</option>{['Achievement','Course completion','Participation','Experience'].map(c=><option key={c}>{c}</option>)}
        </select></label>}
      {(item.state==='queued'||item.state==='failed'||(item.state==='processing'&&Date.now()-Date.parse(item.started_at)>300000))&&<button disabled={saving} onClick={()=>action('/'+item.id+'/read')}>{item.state==='queued'?'Read certificate':'Retry reading'}</button>}
      <button onClick={()=>open(item.id,false)}>View</button><button onClick={()=>open(item.id,true)}>Download</button>
    </article>)}</div>
    {page>0&&<button disabled={busy} onClick={()=>setPage(page-1)}>Previous</button>}
    {more&&<button onClick={()=>setPage(page+1)}>Next</button>}</>}</>
}

