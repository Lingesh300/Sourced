import React, {useEffect, useState} from 'react'
import {createClient} from '@supabase/supabase-js'

export const SessionToken = React.createContext(null)
export const client = createClient(import.meta.env.VITE_SUPABASE_URL, import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY)
const api = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/,'')

function VerifyEmail({email,onBack}) {
  const [code,setCode]=useState('')
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState('')
  const [wait,setWait]=useState(60)
  useEffect(()=>{
    if(!wait)return
    const timer=setTimeout(()=>setWait(wait-1),1000)
    return ()=>clearTimeout(timer)
  },[wait])
  async function submit(event){
    event.preventDefault()
    setBusy(true);setMessage('')
    try{
      const {error}=await client.auth.verifyOtp({email,token:code.trim(),type:'email'})
      if(error)throw error
      sessionStorage.removeItem('applicant.pendingEmail')
    }catch{setMessage('Could not verify this code. Check the code, or request a new one.')}
    finally{setBusy(false)}
  }
  async function resend(){
    setBusy(true);setMessage('')
    try{
      const {error}=await client.auth.resend({type:'signup',email,options:{emailRedirectTo:location.origin+"/app.html",data:{full_name:data.get("full_name").trim(),linkedin:data.get("linkedin").trim()}}})
      if(error)throw error
      setWait(60);setMessage('Check your inbox for the latest email.')
    }catch(e){setMessage(e.message)}finally{setBusy(false)}
  }
  return <form className="panel auth-form" onSubmit={submit}><h2>Verify your email</h2>
    <p>Enter the code sent to {email}. If your email contains a confirmation link, open it to finish.</p>
    <label>Verification code<input required autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6,10}" maxLength={10} value={code} onChange={e=>setCode(e.target.value.replace(/[^0-9]/g,''))}/></label>
    <button disabled={busy} className="primary">Verify email</button>
    <button type="button" disabled={busy||wait>0} onClick={resend}>{wait?'Resend in '+wait+'s':'Resend code'}</button>
    <button type="button" onClick={onBack}>Back to sign in</button><p role="status">{message}</p></form>
}

function SignIn() {
  const [pending,setPending]=useState(()=>sessionStorage.getItem('applicant.pendingEmail')||'')
  const [register,setRegister] = useState(false)
  const [visible,setVisible] = useState(false)
  const [busy,setBusy] = useState(false)
  const [message,setMessage] = useState('')
  async function submit(event) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const credentials = {email:data.get('email').trim(), password:data.get('password')}
    setBusy(true)
    setMessage('')
    try {
      const result = register ? await client.auth.signUp({...credentials,options:{emailRedirectTo:location.origin+"/app.html",data:{full_name:data.get("full_name").trim(),linkedin:data.get("linkedin").trim()}}}) : await client.auth.signInWithPassword(credentials)
      if (result.error) throw result.error
      if (register && !result.data.session) {
        sessionStorage.setItem('applicant.pendingEmail',credentials.email)
        setPending(credentials.email)
      }
    } catch (err) {
      setMessage(err.code==='invalid_credentials'?'That email and password do not match.':err.message)
    } finally { setBusy(false) }
  }
  return <main className="auth-layout mx-auto"><section><p className="area">Sourced</p><h1>Your proof, in one place.</h1><div className="proof-chips"><span>You confirm everything</span><span>Every line has a source</span></div></section>{pending?<VerifyEmail email={pending} onBack={()=>{sessionStorage.removeItem('applicant.pendingEmail');setPending('');setRegister(false);setMessage('')}}/>:<form className="panel auth-form" onSubmit={submit}><h2>{register?'Create an account':'Sign in'}</h2>
    {register&&<><label>Full name *<input required name="full_name" maxLength={150} autoComplete="name"/></label><label>LinkedIn (optional)<input name="linkedin" maxLength={180} placeholder="linkedin.com/in/your-name"/></label></>}
    <label>Email<input required name="email" type="email" autoComplete="email"/></label>
    <label htmlFor="account-password">Password</label><div className="password-field">
      <input required id="account-password" name="password" type={visible?'text':'password'} autoComplete={register?'new-password':'current-password'}/>
      <button type="button" aria-label={visible?'Hide password':'Show password'} aria-pressed={visible} onClick={()=>setVisible(!visible)}>
        <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" stroke="currentColor" strokeWidth="1.7" fill="none"><path d="M2 12s3.7-7 10-7 10 7 10 7-3.7 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>{visible&&<path d="M3 3l18 18"/>}</svg>
      </button></div>
    <button className="primary" disabled={busy}>{busy?'Please wait…':register?'Create account':'Sign in'}</button>
    <button type="button" disabled={busy} onClick={()=>{setRegister(!register);setMessage('')}}>{register?'Back to sign in':'Create an account'}</button><div role="status">{message}</div>
  </form>}</main>
}

export default function Accounts({children}) {
  const [session,setSession] = useState(undefined)
  const [verified,setVerified] = useState(null)
  const [waiting,setWaiting] = useState(false)
  const [error,setError] = useState('')
  const [attempt,setAttempt] = useState(0)
  useEffect(()=>{
    const {data} = client.auth.onAuthStateChange((_event,next)=>{
      if(next) sessionStorage.removeItem('applicant.pendingEmail')
      setSession(next)
    })
    return ()=>data.subscription.unsubscribe()
  },[])
  const token = session?.access_token
  useEffect(()=>{
    const controller = new AbortController()
    setError('')
    setWaiting(false)
    if (token) {
      let retries = 0
      let timer
      async function verify() {
        try {
          const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(30000)])
          const res = await fetch(api+'/api/v1/me',{headers:{Authorization:'Bearer '+token},signal})
          if (controller.signal.aborted) return
          if (res.status === 401) {
            setError('Your session expired. Please sign in again.')
            return
          }
          if (res.status >= 500) throw new Error('API unavailable')
          if (!res.ok) {
            setError('The server could not verify this account.')
            return
          }
          const user = await res.json()
          if (controller.signal.aborted) return
          if (user.id !== session.user.id) {
            setError('Account verification failed.')
            return
          }
          setVerified(token)
        } catch {
          if (controller.signal.aborted) return
          if (retries < 3) {
            retries += 1
            setWaiting(true)
            timer = setTimeout(verify, 3000 * retries)
          } else {
            setError('Could not reach the Sourced server. Check your connection and retry.')
          }
        }
      }
      verify()
      return () => {controller.abort(); clearTimeout(timer)}
    } else setVerified(null)
    return ()=>controller.abort()
  },[token,session?.user.id,attempt])
  async function signOut() {
    const result = await client.auth.signOut({scope:'local'})
    if (result.error) setError(result.error.message)
  }
  if (session===null) return <SignIn/>
  if (!token || verified!==token) return <main className="panel mx-auto" role="status">{error||(waiting ? 'Waiting for Sourced to respond. Retrying automatically.' : 'Opening your workspace…')}{error&&<><button onClick={()=>setAttempt(attempt+1)}>Retry</button><button onClick={signOut}>Sign out</button></>}</main>
  const metadata=session.user.user_metadata || {}
  const accountName=[metadata.full_name,metadata.display_name,metadata.name,session.user.email].find(value=>typeof value==="string" && value.trim()) || "Account"
  return <><div key={session.user.id}><SessionToken.Provider value={token}>{children}</SessionToken.Provider></div><footer className="account-footer"><span title={accountName}>{accountName}</span><button onClick={signOut}>Sign out</button><span role="status">{error}</span></footer></>
}

