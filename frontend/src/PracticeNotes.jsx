import React,{useEffect,useState} from 'react'
import {client} from './Accounts.jsx'

export default function PracticeNotes({draft,card,answer,busy,restore}) {
  const [rows,setRows]=useState([])
  const [status,setStatus]=useState('')
  const [saving,setSaving]=useState(false)
  const [refresh,setRefresh]=useState(0)
  const [balance,setBalance]=useState(null)
  useEffect(()=>{
    let active=true
    async function load(){
      const [history,credits]=await Promise.all([
        client.from('preparation_sessions').select('id,content,draft_revision,created_at')
          .eq('draft_id',draft.id).eq('content->>type','personal_note')
          .order('created_at',{ascending:false}).limit(100),
        client.rpc('review_balance')
      ])
      if(!active)return
      if(history.error)setStatus('Could not load notes. Try refreshing.')
      else setRows(history.data)
      if(!credits.error)setBalance(credits.data)
    }
    load().catch(()=>{if(active)setStatus('Could not reach your practice history.')})
    return ()=>{active=false}
  },[draft.id,refresh])

  async function change(row){
    if(row&&!window.confirm('Delete this saved answer?'))return
    setSaving(true)
    setStatus('')
    try{
      const result=row?await client.from('preparation_sessions').delete().eq('draft_id',draft.id).eq('id',row.id).select('id').single()
        :await client.rpc('save_practice_note',{p_draft:draft.id,p_revision:draft.revision,
          p_card:card.id,p_topic:card.topic,p_question:card.question,p_answer:answer.trim()})
      if(result.error)throw result.error
      setStatus(row?'Answer deleted.':'Answer saved.')
      setRefresh(n=>n+1)
    }catch{setStatus('Could not update notes. Check your connection and draft revision.')}
    finally{setSaving(false)}
  }
  return <div className="practice-notes">
    <div className="practice-tools">
      <button disabled={saving||busy||!answer.trim()||rows.length>=100} onClick={()=>change(null)}>Save my answer</button>
      <small>{balance!==null&&<>Review credits · {balance} · </>}Self-practice is free</small>
    </div>
    <small>Only answers you save are kept in your account. Leave out confidential details.</small>
    <div role="status">{status}</div>
    <details><summary>Saved answers ({rows.length}/100)</summary>
      {!rows.length&&<p>Your saved answers for this resume will appear here.</p>}
      {rows.map(row=><article key={row.id}>
        <small>{row.content.topic} · Revision {row.draft_revision} · {new Date(row.created_at).toLocaleString()}</small>
        <p><strong>{row.content.question}</strong></p>
        <p style={{whiteSpace:'pre-wrap'}}>{row.content.answer}</p>
        {row.draft_revision===draft.revision&&card.id===row.content.card&&card.question===row.content.question&&
          <button disabled={busy||saving} onClick={()=>{if(!answer||window.confirm('Replace the current answer?'))restore(row.content.answer)}}>Use answer</button>}
        <button disabled={busy||saving} onClick={()=>change(row)}>Delete saved answer</button>
      </article>)}
    </details>
  </div>
}
