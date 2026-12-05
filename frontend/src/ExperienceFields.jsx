import React from 'react'

export const emptyRole={company:'',role:'',start:'',end:'',description:'',current:false}

export default function ExperienceFields({entry,onChange}){
  const fields=entry.experience
  function update(key,value){
    const next={...fields,[key]:value}
    const dates=[next.start,next.current?'Present':next.end].filter(Boolean).join(' - ')
    const header=[next.company,next.role].filter(Boolean).join(' - ')
    const text=[header+(dates?'\t'+dates:''),next.description].filter(Boolean).join('\n')
    onChange({experience:next,text,verified:false})
  }
  return <div className="field-grid">{Object.entries({company:'Employer',role:'Role',start:'Start date',end:'End date'}).map(([key,label])=><label key={key}>{label}{key==='company'?' *':''}<input required={key==='company'} data-issue={key==='company'?'Enter the employer or remove this experience.':undefined} maxLength={['start','end'].includes(key)?80:200} value={fields[key]} disabled={key==='end'&&fields.current} onChange={e=>update(key,e.target.value)}/></label>)}
    <label className="field-wide"><input type="checkbox" checked={fields.current} onChange={e=>update('current',e.target.checked)}/> Currently working here</label>
    <label className="field-wide">What you worked on<textarea maxLength={3500} value={fields.description} onChange={e=>update('description',e.target.value)}/></label>
  </div>
}
