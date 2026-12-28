import PracticeNotes from './PracticeNotes.jsx'
import React,{useState} from 'react'
import './interview.css'

export default function Interview({draft,request,token}){
  const [plan,setPlan]=useState(null)
  const [index,setIndex]=useState(0)
  const [notes,setNotes]=useState({})
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [consent,setConsent]=useState(false)
  const base='/drafts/'+draft.id+'/practice'
  const card=plan?.cards[index]
  const note=notes[index]||{}
  const answer=note.answer||''
  const done=Object.values(notes).filter(item=>item.done).length
  function update(patch){
    setNotes(previous=>({...previous,[index]:{...previous[index],...patch}}))
  }
  function move(i){
    setIndex(i)
    setError('')
    setConsent(false)
  }
  async function run(review){
    setBusy(true)
    setError('')
    try{
      if(review){
        const feedback=await request(token,base+'/feedback','POST',{revision:draft.revision,card:card.id,answer,consent})
        update({feedback})
        setConsent(false)
      }else setPlan(await request(token,base+'?revision='+draft.revision))
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <section className="panel interview">
    <header><div><h2>Defend your resume</h2>
      <p>Practise explaining your work and spot topics to learn for this role.</p></div>
      {!plan&&<button className="primary" disabled={busy} onClick={()=>run(false)}>{busy?'Preparing…':'Start practice'}</button>}
    </header>
    {plan&&!card&&<p>No matching topics yet. Add a project or a specific skill to your resume.</p>}
    {card&&<>
      <details className="study-map">
        <summary>My study plan · {plan.cards.filter(c=>c.status==='JD only').length} skills missing from this resume</summary>
        <p>These matches compare wording. A missing skill may still be in your library.</p>
        {['JD only','JD and resume','Self-reported entry','Resume entry','Resume only'].map(group=>{
          const items=plan.cards.map((c,i)=>({...c,i})).filter(c=>c.status===group)
          return items.length?<section key={group}>
            <h3>{group}</h3>
            <div className="study-topics">{items.map(c=><button type="button" key={c.id}
              disabled={busy} aria-pressed={index===c.i} onClick={e=>{
                move(c.i)
                const details=e.currentTarget.closest('details')
                details.open=false
                details.querySelector('summary').focus()
              }}>{notes[c.i]?.done?'✓ ':''}{c.topic}{c.priority?' · '+c.priority:' · '+c.context.slice(0,42)}</button>)}</div>
          </section>:null
        })}
      </details>
      <div className="practice-tools">
        <label>Practice topic
          <select disabled={busy} value={index} onChange={e=>move(Number(e.target.value))}>
            {plan.cards.map((item,i)=><option key={item.id} value={i}>{notes[i]?.done?'✓ ':''}{i+1}. {item.topic} · {item.status}</option>)}
          </select>
        </label>
        <div aria-live="polite">{done} of {plan.cards.length} reviewed</div>
      </div>
      <progress value={done} max={plan.cards.length} aria-label="Practice progress"/>
      <div className="practice-prompt">
        <strong>{card.topic} · {card.focus}</strong>
        <p>{card.context}</p>
        <h3>{card.question}</h3>
      </div>
      <label>Your answer
        <textarea rows="4" value={answer} disabled={busy} maxLength={1500}
          onChange={e=>{update({answer:e.target.value,feedback:null,done:false});setError('');setConsent(false)}}
          placeholder="Explain your reasoning in your own words."/>
      </label>
      <PracticeNotes draft={draft} card={card} answer={answer} busy={busy}
        restore={value=>{update({answer:value,feedback:null,done:false});setConsent(false)}}/>
      <details key={card.id}><summary>What to study and how to check your answer</summary>
        <p>{card.study}</p>
        <p>Can you give an example, explain a trade-off and say how you would test it?</p>
      </details>
      {plan.ai?<div className="cloud-review">
        <label><input type="checkbox" disabled={busy} checked={consent} onChange={e=>setConsent(e.target.checked)}/>
          Send this question, topic and answer to the cloud model for feedback. Leave out personal or confidential details.</label>
        <button disabled={!consent||busy||answer.trim().length<10} onClick={()=>run(true)}>{busy?'Reviewing…':'Get AI feedback'}</button>
      </div>:<div className="practice-prompt">
        <strong>Self-practice · Cloud feedback is off</strong>
        <details><summary>See a sample review</summary>
          <small>Example only. Your answer stays here and no credits are used.</small>
          <p><strong>Sample answer</strong> “I tested the login form.”</p>
          <p><strong>Observation</strong> You identified what you tested. The result is missing.</p>
          <p><strong>Try this</strong> Describe one invalid input, the expected response and what actually happened.</p>
          <p><strong>Follow-up</strong> How would you check that a failed login creates no session?</p>
        </details></div>}
      {note.feedback&&<div className="practice-prompt" role="status">
        <strong>AI feedback</strong><p>{note.feedback.observation}</p>
        <strong>Try this</strong><p>{note.feedback.improve}</p>
        <strong>Follow-up</strong><p>{note.feedback.follow_up}</p>
      </div>}
      <footer>
        <button disabled={busy||!index} onClick={()=>move(index-1)}>Previous</button>
        <button disabled={busy} aria-pressed={!!note.done} onClick={()=>update({done:!note.done})}>{note.done?'Review again':'Mark reviewed'}</button>
        <button className="primary" disabled={busy||index===plan.cards.length-1} onClick={()=>move(index+1)}>Next question</button>
      </footer>
    </>}
    {error&&<p role="alert">{error}</p>}
  </section>
}
