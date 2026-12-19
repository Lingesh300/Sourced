import React,{useEffect,useState} from 'react'
import {client} from './Accounts.jsx'
import './templates.css'

const labels = {
  summary:'Summary', education:'Education', skills:'Skills', experience:'Experience',
  projects:'Projects', achievements:'Certificates', 'additional details':'Additional details'
}

function choose(items){
  return items[Math.floor(Math.random()*items.length)]
}

export function useTemplate(draft,token){
  const [layouts,setLayouts]=useState([])
  const [selection,setSelection]=useState(null)
  const [saving,setSaving]=useState(false)
  const [error,setError]=useState('')
  const [retry,setRetry]=useState(0)
  const id=draft?.id
  const active=selection?.id===id ? selection?.layout : null

  useEffect(()=>{
    if(!id)return
    const abort=new AbortController()
    setSelection(null)
    setError('')
    async function load(){
      const base=(import.meta.env.VITE_API_URL||'http://localhost:8000').replace(/\/$/,'')
      const response=await fetch(base+'/api/v1/resume-templates',{signal:abort.signal})
      if(!response.ok)throw new Error()
      const list=await response.json()
      const preferences=client.from('resume_preferences')
      if(draft.new_draft){
        const saved=await preferences.upsert({draft_id:id,template_key:choose(list).key},
          {onConflict:'draft_id',ignoreDuplicates:true}).abortSignal(abort.signal)
        if(saved.error)throw saved.error
      }
      const {data,error}=await client.from('resume_preferences').select('template_key')
        .eq('draft_id',id).abortSignal(abort.signal).maybeSingle()
      if(error)throw error
      if(abort.signal.aborted)return
      const layout=list.find(item=>item.key===(data?.template_key||'classic'))
      if(!layout)throw new Error()
      setLayouts(list)
      setSelection({id,layout})
    }
    load().catch(()=>{
      if(!abort.signal.aborted)setError('Could not load the saved layout. Retry to enable downloads.')
    })
    return ()=>abort.abort()
  },[id,token,retry])

  async function select(layout){
    if(saving||layout.key===active?.key)return
    setSaving(true)
    setError('')
    try{
      const {error}=await client.from('resume_preferences').upsert({draft_id:id,template_key:layout.key})
      if(error)throw error
      setSelection({id,layout})
    }catch{
      setError('Could not save this layout. Your previous choice is still selected.')
    }finally{setSaving(false)}
  }
  return {layouts,active,saving,select,error,reload:()=>setRetry(n=>n+1)}
}

function paperStyle(layout){
  return {
    '--ink':layout.accent,'--align':layout.centered?'center':'left',
    '--title-size':layout.name_size/12+'em','--gap':layout.spacing/12+'em'
  }
}

function Swatch({layout}){
  return <span className="layout-swatch" aria-hidden="true" style={paperStyle(layout)} data-rule={layout.divider}>
    <b>ALEX LEE</b><i/>
    {layout.order.slice(0,3).map(section=><span key={section}>
      <strong>{labels[section]}</strong><i/><i/>
    </span>)}
  </span>
}

function DraftPreview({draft,layout,sectionOf}){
  return <article className="layout-paper" data-rule={layout.divider} style={paperStyle(layout)}>
    <header><b>{draft.candidate||'Your name'}</b><div>{draft.contact}</div></header>
    {['summary',...layout.order,'additional details'].map(section=>{
      const entries=draft.lines.filter(line=>sectionOf(line)===section && line.text.trim())
      if(!entries.length)return null
      return <div key={section}><strong>{labels[section]}</strong>
        {entries.map((line,index)=>{
          const [first,...rest]=line.text.split('\n')
          let [title,right]=first.split('\t')
          if(section==='projects'&&line.project_date)right=line.project_date
          if(section==='achievements'){
            const date=title.match(/\s*\|\s*((?:[A-Za-z]+\.? )?\d{4})\s*$/)
            if(date){right=date[1];title=title.slice(0,date.index)}
          }
          return <div key={line.id||index}>
            <div className="layout-entry"><span>{title}</span>{right&&<span>{right}</span>}</div>
            {rest.map((text,i)=><div key={i}>{text}</div>)}
          </div>
        })}
      </div>
    })}
  </article>
}

export default function TemplatePicker({draft,templates,working,sectionOf}){
  const {layouts,active,select,error,saving,reload}=templates
  const [expanded,setExpanded]=useState(false)
  if(!active)return <section className="panel" role="status">
    {error?<>{error} <button onClick={reload}>Retry</button></>:'Loading templates…'}
  </section>
  return <section className="panel template-picker">
    <header><div><h2>Resume template</h2>
      <p role="status">{saving?'Saving layout…':active.title}</p></div>
      <div>
        <button disabled={working||saving} onClick={()=>select(choose(layouts.filter(item=>item.key!==active.key)))}>Shuffle</button>
        <button className="primary" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>
          {expanded?'Close preview':'Choose template'}
        </button>
      </div>
    </header>
    {error&&<p role="alert">{error}</p>}
    {expanded&&<div className="layout-browser">
      <div className="layout-options" role="group" aria-label="Resume templates">
        {layouts.map(item=><button type="button" key={item.key} aria-pressed={item.key===active.key}
          disabled={working||saving} onClick={()=>select(item)}>
          <Swatch layout={item}/>{item.title}
        </button>)}
      </div>
      <div className="layout-stage">
        <DraftPreview draft={draft} layout={active} sectionOf={sectionOf}/>
        <p>Layout preview · Approve your resume to see the final PDF.</p>
      </div>
    </div>}
  </section>
}
