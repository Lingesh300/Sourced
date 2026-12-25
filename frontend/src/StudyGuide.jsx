import React,{useState} from 'react'
import './study.css'

export default function StudyGuide({view}){
  const [turns,setTurns]=useState([])
  const [text,setText]=useState('')
  const requirements=view.job.requirements
  if(!requirements.length)return null
  const missing=new Map(view.gaps.map(g=>[g.name,g]))
  const order=r=>(r.priority==='preferred'?4:0)+(missing.has(r.name)?0:1)
  const topics=[...requirements].sort((a,b)=>order(a)-order(b))
  const first=topics[0].name
  function ask(prompt){
    const query=prompt.trim().toLowerCase()
    if(!query)return
    const named=[...topics].sort((a,b)=>b.name.length-a.name.length).find(t=>{
      const name=t.name.toLowerCase()
      for(let i=query.indexOf(name);i>=0;i=query.indexOf(name,i+1)){
        if(!/[a-z0-9+#]/.test(query[i-1]||'')&&!/[a-z0-9+#]/.test(query[i+name.length]||''))return true
      }
      return false
    })
    const topic=named?.name||first
    const gap=missing.get(topic)
    const record=view.matches.find(r=>r.kind==='Project'&&r.skills?.includes(topic))
    const drill=view.drills?.[topic]
    let reply
    if(!named&&/missing|gaps|uncovered/.test(query)){
      reply=view.gaps.length?topics.filter(t=>missing.has(t.name)).map(t=>t.name+' · '+missing.get(t.name).status).join('\n'):'Every recognised requirement has matching project evidence.'
    }else if(named||/first|start|priorit|study|practi[cs]e|question/.test(query)){
      const why=gap?.status|| (record?'Project · '+record.title:'Matching evidence found')
      reply=[topic+' · '+why,gap?.direction||drill?.study,
             drill?.question&&'Practice question — '+drill.question].filter(Boolean).join('\n')
    }else reply='Choose a listed skill or ask “What should I study first?” or “Where are my gaps?”'
    setTurns(old=>[{prompt:prompt.trim(),reply},...old].slice(0,5))
    setText('')
  }
  return <section className="panel study-guide">
    <small>Interview preparation · Rule-based guide</small>
    <h2>What should I study first?</h2>
    <p>Start with <strong>{first}</strong>. Required skills come first, with priority given to those without matching projects.</p>
    <div className="study-topics">
      <button type="button" onClick={()=>ask('Where are my gaps?')}>Show evidence gaps</button>
      {topics.map(t=><button type="button" key={t.name} onClick={()=>ask(t.name)}>{t.name}</button>)}
    </div>
    <form onSubmit={e=>{e.preventDefault();ask(text)}}>
      <input aria-label="Ask the study guide" maxLength={180} placeholder={'Ask about '+first+' or another listed skill'} value={text} onChange={e=>setText(e.target.value)}/>
      <button className="primary" disabled={!text.trim()}>Ask</button>
    </form>
    <div aria-live="polite">{turns.map((t,i)=><article key={i}>
      <strong>{t.prompt}</strong><p>{t.reply}</p></article>)}</div>
    {!!turns.length&&<button type="button" onClick={()=>setTurns([])}>Clear conversation</button>}
  </section>
}
