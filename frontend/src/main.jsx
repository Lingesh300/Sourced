import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import '@fontsource/inter/400.css'
import '@fontsource/inter/600.css'
import '@fontsource/space-grotesk/600.css'
import './styles.css'
import Accounts,{client} from './Accounts.jsx'
import {AddProject} from './Projects.jsx'
import JobMatch from './JobMatch.jsx'
import ResumeStudio,{DownloadHistory} from './ResumeStudio.jsx'
import {Library,UploadQueue} from './Documents.jsx'

const pages = {workspace:'Dashboard',evidence:'My Library',match:'Job Match',studio:'Resume Studio',history:'History'}
const compact = {workspace:'Home',evidence:'Library',match:'Match',studio:'Resume',history:'History'}
const paths = {
  workspace:'M3 10 12 3l9 7v10H15v-7H9v7H3z',
  evidence:'m12 3 9 5-9 5-9-5z M3 12l9 5 9-5 M3 16l9 5 9-5',
  match:'M12 3a9 9 0 1 0 9 9 M12 7a5 5 0 1 0 5 5 M12 12l8-8 M16 4h4v4',
  studio:'M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8 M8 17h6',
  history:'M3 12a9 9 0 1 1 2.6 6.4M3 5v7h7M12 7v5l4 2',
  upload:'M12 16V3 M7 8l5-5 5 5 M4 15v5h16v-5',
}
function Icon({name}) {
  return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>
}
function currentPage() {
  const key = location.hash.slice(1)
  return (Object.hasOwn(pages,key)||key==='upload'||key==='project') ? key : 'workspace'
}
function useHealth() {
  const [message,setMessage] = useState('')
  useEffect(()=>{
    const controller = new AbortController()
    let retry
    const waking = setTimeout(()=>setMessage('Starting up, this can take up to a minute.'),1500)
    async function check() {
      try {
        const url = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/,'')
        const response = await fetch(url+'/health',{signal:AbortSignal.any([controller.signal,AbortSignal.timeout(10000)])})
        if (!response.ok || (await response.json()).status !== 'ok') throw new Error()
        clearTimeout(waking)
        if (!controller.signal.aborted) setMessage('')
      } catch {
        if (controller.signal.aborted) return
        clearTimeout(waking)
        setMessage('Waiting for the Sourced server. Retrying…')
        retry = setTimeout(check,5000)
      }
    }
    check()
    return ()=>{ controller.abort(); clearTimeout(retry); clearTimeout(waking) }
  },[])
  return message
}
function Upload({files,setFiles}) {
  const input = useRef(null)
  const [warning,setWarning] = useState('')
  const [drag,setDrag] = useState(false)
  function add(list) {
    const items = Array.from(list)
    const accepted = items.filter(f=>/\.(pdf|jpeg|jpg|png)$/i.test(f.name))
    const rejected = items.length - accepted.length
    setWarning(rejected ? 'Choose PDF, JPG, or PNG files.' : '')
    setFiles(old=>[...new Map([...old,...accepted].map(f=>[JSON.stringify([f.name,f.size,f.lastModified]),f])).values()])
  }
  return <>
    <h1>Let’s start with your certificates.</h1>
    <section className={'drop '+(drag?'hover':'')} onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);add(e.dataTransfer.files)}}>
      <div className="upload-icon"><Icon name="upload"/></div>
      <h2>Drop certificates here</h2><p>PDF or image · One certificate per file</p>
      <input ref={input} hidden multiple type="file" accept=".pdf,.jpg,.jpeg,.png" onChange={e=>{add(e.target.files);e.target.value=''}}/>
      <button className="primary" onClick={()=>input.current.click()}>Browse files</button>
    </section>
    <div className="upload-actions"><a className="pill" href="#project">Add a project instead</a></div>
    <p role="status">{warning}</p>
    <UploadQueue files={files} setFiles={setFiles}/>
    <ol className="steps">{['Upload','Review categories','Paste a job description'].map((s,i)=><li key={s}><b>{i+1}</b>{s}</li>)}</ol>
  </>
}
function Workspace() {
  const [dashboard,setDashboard]=useState(null)
  const [error,setError]=useState('')
  useEffect(()=>{
    let active=true
    async function load(){
      const results=await Promise.all(['documents','projects','jobs','resume_drafts'].map(table=>
        client.from(table).select('id',{count:'exact',head:true})))
      const events=await client.from('resume_downloads').select('id,title,created_at').order('id',{ascending:false}).limit(5)
      if(!active)return
      if(results.some(result=>result.error)||events.error){setError('Could not load workspace totals.');return}
      setDashboard({counts:results.map(result=>result.count),events:events.data})
    }
    load().catch(()=>{if(active)setError('Could not load workspace totals.')})
    return ()=>{active=false}
  },[])
  if(error)return <p role="alert">{error} <a href="#upload">Upload certificates</a></p>
  if(!dashboard)return <p role="status">Opening your workspace.</p>

  const cards=[['Certificates','evidence','evidence'],['Projects','evidence','workspace'],['Job Matches','match','match'],['Resume Drafts','studio','studio']]
  return <><h1>Dashboard</h1><div className="dashboard-cards">{cards.map(([label,route,icon],i)=>
    <a className="panel dashboard-card" href={'#'+route} key={label}><div><Icon name={icon}/><strong>{dashboard.counts[i]}</strong></div><h2>{label}</h2></a>)}</div>
    <div className="dashboard-grid"><section className="panel"><h2>Recent downloads</h2><a className="history-link" href="#history">View history →</a>{dashboard.events.length?
      <ul>{dashboard.events.map(e=><li key={e.id}>{e.title}<span>{new Date(e.created_at).toLocaleDateString()}</span></li>)}</ul>:<p>Your resume downloads will appear here.</p>}</section>
      <div><section className="panel"><h2>Quick actions</h2><div className="upload-actions"><a className="pill" href="#upload">Add certificates</a><a className="pill" href="#project">Add a project</a></div></section>
      <section className="panel ready"><h2>Ready to apply?</h2><p>See which evidence fits a job description.</p><a className="pill" href="#match">Match a Job</a></section></div></div></>
}
function App() {
  const [page,setPage] = useState(currentPage)
  const [files,setFiles] = useState([])
  const health = useHealth()
  useEffect(()=>{
    const change = ()=>setPage(currentPage())
    window.addEventListener('hashchange',change)
    return ()=>window.removeEventListener('hashchange',change)
  },[])
  const active = pages[page] ? page : 'evidence'
  const [collapsed,setCollapsed] = useState(()=>localStorage.getItem('sourced.sidebar')==='compact')
  const [draftJob,setDraftJob] = useState(null)
  useEffect(()=>{
    document.title='Sourced · '+pages[active]
    window.scrollTo(0,0)
  },[page,active])
  function toggleSidebar(){
    localStorage.setItem('sourced.sidebar',collapsed?'expanded':'compact')
    setCollapsed(!collapsed)
  }
  function content(){
    switch(page){
      case 'upload': return <div className="onboarding"><Upload files={files} setFiles={setFiles}/></div>
      case 'project': return <><h1>Add project</h1><AddProject/></>
      case 'evidence': return <Library/>
      case 'match': return <JobMatch onDraft={id=>{setDraftJob(id);location.hash='studio'}}/>
      case 'studio': return <ResumeStudio jobId={draftJob} onOpened={()=>setDraftJob(null)}/>
      case 'history': return <><h1>History</h1><DownloadHistory/></>
      default: return <Workspace/>
    }
  }
  return <div className="workspace-shell" data-compact={collapsed}>
    <aside className="workspace-rail">
      <div className="rail-heading">
        <a href="#workspace" aria-label="Sourced dashboard">Sourced<span>.</span></a>
        <button type="button" onClick={toggleSidebar} aria-expanded={!collapsed} aria-controls="workspace-nav"
          aria-label={collapsed?'Expand sidebar':'Collapse sidebar'}>{collapsed?'›':'‹'}</button>
      </div>
      <nav id="workspace-nav" aria-label="Main navigation">
        {Object.entries(pages).map(([key,label])=>
          <a href={'#'+key} key={key} aria-label={label} title={label} aria-current={active===key?'page':undefined}>
            <Icon name={key}/><span className="wide-label">{label}</span><span className="short-label">{compact[key]}</span>
          </a>)}
      </nav>
    </aside>
    <main className="mx-auto">{content()}<p className="status" role="status">{health}</p></main>
  </div>
}
createRoot(document.getElementById('root')).render(<Accounts><App/></Accounts>)

