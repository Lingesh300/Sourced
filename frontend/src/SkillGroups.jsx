import React,{useState} from 'react'

const aliases={springboot:'spring boot','spring-boot':'spring boot',html5:'html',css3:'css',postgres:'postgresql',js:'javascript','react.js':'react'}
export function keyOf(name){
  const key=name.toLowerCase().replace(/\s*\((basics?|beginner|intermediate|advanced)\)\s*$/,'').trim().replace(/\s+/g,' ')
  return Object.hasOwn(aliases,key)?aliases[key]:key
}
function parts(row){
  const i=row.text.indexOf(':')
  return {label:row.text.slice(0,i),names:row.text.slice(i+1).split(',').map(s=>s.trim()).filter(Boolean)}
}
function update(row,label,names){
  return {...row,structured_skills:true,text:label+': '+names.join(', ')}
}
function AddSkills({add}){
  const [value,setValue]=useState('')
  function commit(){
    if(value.trim())add(value.split(',').map(v=>v.trim()).filter(Boolean))
    setValue('')
  }
  return <label>Add a skill<input value={value} placeholder="Type a skill, then press Enter" onChange={e=>setValue(e.target.value)}
    onBlur={commit} onKeyDown={e=>{if(['Enter',','].includes(e.key)){e.preventDefault();commit()}}}/></label>
}
export default function SkillGroups({rows,catalog,onChange}){
  const ids=rows.map(r=>r.id||r.localId)
  function edit(i,row){onChange(rows.map((r,j)=>j===i?row:r))}
  function moveGroup(i,direction){
    const next=[...rows]
    next.splice(i+direction,0,next.splice(i,1)[0])
    onChange(next)
  }
  return <section className="studio-card"><h3>Skills</h3>
    <p>List skills you can discuss in an interview. Put your strongest language first.</p>
    {rows.map((row,i)=>{
      const {label,names}=parts(row), confirmed=row.confirmed_skills||[]
      function setNames(list){edit(i,update(row,label,list))}
      return <article className="skill-group-card" aria-label={label||"New skill group"} key={ids[i]}><header><h4>{label||"New skill group"}</h4><span>{names.length} {names.length===1?"skill":"skills"}</span></header><label>Group name<input value={label} maxLength={80} data-issue={names.length?'Name this skills group.':undefined} onChange={e=>edit(i,update(row,e.target.value.replace(/:/g,''),names))}/></label>
        <div className="skill-actions"><button disabled={!i} onClick={()=>moveGroup(i,-1)}>Move group up</button><button disabled={i===rows.length-1} onClick={()=>moveGroup(i,1)}>Move group down</button><button onClick={()=>onChange(rows.filter((_,j)=>i!==j))}>Remove group</button></div>
        {names.map((name,k)=>{
          const key=keyOf(name), origin=Object.hasOwn(catalog,key)?catalog[key]:null
          return <div key={key} className="skill-item"><strong>{name}</strong>
            {origin?<small>{origin}</small>:<label><input type="checkbox" checked={confirmed.includes(key)} data-issue={'Confirm or remove '+name+'.'} onChange={e=>edit(i,{...row,confirmed_skills:e.target.checked?[...confirmed,key]:confirmed.filter(v=>v!==key)})}/> I can discuss {name} in an interview. <small>Added by you</small></label>}
            <div className="skill-actions">{k>0&&<button onClick={()=>setNames([name,...names.filter((_,j)=>j!==k)])}>Make first</button>}
            {rows.length>1&&<select aria-label={'Move '+name+' to group'} value="" onChange={e=>{
              const target=Number(e.target.value),dest=parts(rows[target])
              onChange(rows.map((r,j)=>j===i?update(r,label,names.filter((_,n)=>n!==k)):j===target?
                {...update(r,dest.label,[...dest.names,name]),confirmed_skills:[...(r.confirmed_skills||[]),...(confirmed.includes(key)?[key]:[])]}:r))
            }}><option value="">Move to group</option>{rows.map((r,j)=>i!==j&&<option key={ids[j]} value={j}>{parts(r).label}</option>)}</select>}
            <button aria-label={'Remove '+name} onClick={()=>edit(i,{...update(row,label,names.filter((_,j)=>j!==k)),confirmed_skills:confirmed.filter(v=>v!==key)})}>Remove</button></div></div>
        })}
        <AddSkills add={added=>{
          const existing=new Set(rows.flatMap(r=>parts(r).names.map(keyOf)))
          const fresh=added.filter(n=>{const key=keyOf(n);if(!key||existing.has(key))return false;existing.add(key);return true})
          if(fresh.length)setNames([...names,...fresh])
        }}/>
      </article>
    })}
    <button onClick={()=>onChange([...rows,{localId:crypto.randomUUID(),section:'skills',structured_skills:true,text:'New group: ',confirmed_skills:[]}])}><span aria-hidden="true">+ </span>Add skill group</button>
  </section>
}

