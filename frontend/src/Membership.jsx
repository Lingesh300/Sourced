import React,{useEffect,useState} from 'react'
import {client} from './Accounts.jsx'

export default function Membership({request,token}){
  const [plan,setPlan]=useState(null)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const [url,setUrl]=useState('')
  useEffect(()=>{
    if(import.meta.env.VITE_BILLING_SANDBOX!=='true')return
    const controller=new AbortController()
    request(token,'/membership','GET',undefined,controller.signal).then(setPlan).catch(()=>{})
    return ()=>controller.abort()
  },[token,request])
  if(!plan?.sandbox)return null
  async function checkout(){
    setBusy(true)
    setError('')
    try{
      const result=await request(token,'/membership/checkout','POST',{})
      const saved=await client.auth.updateUser({data:{sourced_test_subscription:result.id}})
      if(saved.error)throw saved.error
      setUrl(result.url)
    }catch{setError('Could not open test checkout. Please try again.')}
    finally{setBusy(false)}
  }
  return <section className="panel interview">
    <h2>Sourced Plus · Test mode</h2>
    <p>Monthly plan · 12 simulated payments. Custom templates and sample interview feedback only. No real charges.</p>
    {plan.active?<strong>Test subscription active</strong>:url?
      <><a className="primary" target="_blank" rel="noreferrer" href={url}>Open Razorpay test checkout</a>
      <p>Use test details only. After checkout, save any draft changes and reload to verify access.</p></>:
      <button disabled={busy} onClick={checkout}>{busy?'Preparing…':'Create test subscription'}</button>}
    {error&&<p role="alert">{error}</p>}
  </section>
}
