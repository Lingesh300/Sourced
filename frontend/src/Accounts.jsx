import React, {useEffect, useState} from 'react'
import {createClient} from '@supabase/supabase-js'

export const SessionToken = React.createContext(null)
const url = import.meta.env.VITE_SUPABASE_URL
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
const fragment = new URLSearchParams(location.hash.slice(1))
const recovering = fragment.get('type') === 'recovery'
const expiredLink = fragment.has('error') || fragment.has('error_code')
if (expiredLink) history.replaceState(null, '', location.pathname)

// Keep the email-link session out of the normal workspace and browser storage.
export const client = createClient(url, key, {auth:{detectSessionInUrl:!recovering}})
function temporaryAuth(detectSessionInUrl) {
  return createClient(url, key, {auth:{
    storageKey:'sourced-password', persistSession:false, autoRefreshToken:false, detectSessionInUrl
  }}).auth
}
const recoveryAuth = recovering ? temporaryAuth(true) : null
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
      const {error}=await client.auth.resend({type:'signup',email,options:{emailRedirectTo:location.origin+"/app.html"}})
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

function PasswordField({name, label, fresh=false}) {
  const [visible,setVisible] = useState(false)
  return <>
    <label htmlFor={name}>{label}</label>
    <div className="password-field">
      <input id={name} name={name} required type={visible?'text':'password'}
        autoComplete={fresh?'new-password':'current-password'} minLength={fresh?12:undefined}/>
      <button type="button" aria-label={(visible?'Hide ':'Show ')+label.toLowerCase()}
        aria-pressed={visible} onClick={()=>setVisible(!visible)}>
        <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" stroke="currentColor" strokeWidth="1.7" fill="none">
          <path d="M2 12s3.7-7 10-7 10 7 10 7-3.7 7-10 7S2 12 2 12Z"/>
          <circle cx="12" cy="12" r="3"/>{visible&&<path d="M3 3l18 18"/>}
        </svg>
      </button>
    </div>
  </>
}

function ForgotPassword({email,onBack}) {
  const [busy,setBusy] = useState(false)
  const [sent,setSent] = useState(false)
  const [error,setError] = useState('')
  async function send(event) {
    event.preventDefault()
    const address = new FormData(event.currentTarget).get('email').trim()
    setBusy(true)
    setError('')
    try {
      const {error} = await client.auth.resetPasswordForEmail(address,{redirectTo:location.origin+'/app.html'})
      if(error && error.code!=='user_not_found') throw error
      setSent(true)
    } catch {
      setError('Unable to request a link. Wait a minute and try again.')
    } finally { setBusy(false) }
  }
  return <form className="panel auth-form" onSubmit={send}>
    <h2>{sent?'Check your email':'Forgot password?'}</h2>
    {sent?<p role="status">If an account exists for this email, you’ll receive a password reset link. Check your spam folder too.</p>:<>
      <label>Account email<input required name="email" type="email" autoComplete="email" defaultValue={email}/></label>
      <button className="primary" disabled={busy}>{busy?'Sending…':'Send reset link'}</button>
    </>}
    <button type="button" disabled={busy} onClick={onBack}>Back to sign in</button>
    {error&&<p role="alert">{error}</p>}
  </form>
}

function PasswordChange({user,onClose,onUpdated,recovery=false}) {
  const [busy,setBusy] = useState(false)
  const [message,setMessage] = useState('')
  const [done,setDone] = useState(false)
  async function update(event) {
    event.preventDefault()
    const form = event.currentTarget
    const fields = new FormData(form)
    const password = fields.get('new-password')
    const current = fields.get('current-password')
    if(password!==fields.get('confirm-password')) return setMessage('The new passwords must match.')
    if(password===current) return setMessage('Choose a different password.')
    setBusy(true)
    setMessage('')
    const auth = recovery ? recoveryAuth : temporaryAuth(false)
    try {
      if(!recovery) {
        const result = await auth.signInWithPassword({email:user.email,password:current})
        if(result.error || result.data.user?.id!==user.id) return setMessage('Check your current password and try again.')
      }
      const {error} = await auth.updateUser(recovery ? {password} : {password,current_password:current})
      if(error) {
        if(error.code==='same_password') return setMessage('Choose a different password.')
        if(error.code==='weak_password') return setMessage('Choose a stronger password with a mix of characters.')
        throw error
      }
      form.reset()
      setDone(true)
      onUpdated?.()
      await auth.signOut({scope:'global'})
      await client.auth.signOut({scope:'local'})
    } catch {
      setMessage(recovery?'Could not update your password. Request a fresh reset link.':'Could not update your password. Please try again.')
    } finally {
      if(!recovery) await auth.signOut({scope:'local'}).catch(()=>{})
      setBusy(false)
    }
  }
  return <main className="password-page mx-auto"><form className="panel auth-form" onSubmit={update}>
    <h2>{done?'Password updated':recovery?'Reset password':'Change password'}</h2>
    {done?<p role="status">Sign in with your new password.</p>:<>
      <p>{user.email}</p>
      {!recovery&&<PasswordField name="current-password" label="Current password"/>}
      <PasswordField name="new-password" label="New password" fresh/>
      <small>Use at least 12 characters.</small>
      <PasswordField name="confirm-password" label="Confirm new password" fresh/>
      {message&&<p role="alert">{message}</p>}
      <button disabled={busy} className="primary">{busy?'Updating…':'Update password'}</button>
    </>}
    <button type="button" disabled={busy} onClick={onClose}>{done?'Sign in':'Cancel'}</button>
  </form></main>
}

function Recovery() {
  const [user,setUser] = useState(undefined)
  useEffect(()=>{
    recoveryAuth.getUser().then(({data,error})=>setUser(error?null:data.user)).catch(()=>setUser(null))
  },[])
  function leave() {
    recoveryAuth.signOut({scope:'local'}).finally(()=>location.replace('/app.html'))
  }
  if(user===undefined) return <main role="status">Checking your reset link…</main>
  if(!user) return <main className="password-page mx-auto panel">This link is invalid or expired. <a href="/app.html">Return to sign in and request another link.</a></main>
  return <PasswordChange user={user} recovery onClose={leave}/>
}

function SignIn({notice}) {
  const [pending,setPending]=useState(()=>sessionStorage.getItem('applicant.pendingEmail')||'')
  const [register,setRegister] = useState(false)
  const [forgot,setForgot] = useState(false)
  const [email,setEmail] = useState('')
  const [busy,setBusy] = useState(false)
  const [message,setMessage] = useState(notice)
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
  return <main className="auth-layout mx-auto"><section><p className="area">Sourced</p><h1>Your proof, in one place.</h1><div className="proof-chips"><span>You confirm everything</span><span>Every line has a source</span></div></section>{forgot?<ForgotPassword email={email} onBack={()=>setForgot(false)}/>:pending?<VerifyEmail email={pending} onBack={()=>{sessionStorage.removeItem('applicant.pendingEmail');setPending('');setRegister(false);setMessage('')}}/>:<form className="panel auth-form" onSubmit={submit}><h2>{register?'Create an account':'Sign in'}</h2>
    {register&&<><label>Full name *<input required name="full_name" maxLength={150} autoComplete="name"/></label><label>LinkedIn (optional)<input name="linkedin" maxLength={180} placeholder="linkedin.com/in/your-name"/></label></>}
    <label>Email<input required name="email" type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label>
    <PasswordField key={String(register)} name="password" label="Password" fresh={register}/>
    {register?<small>Use at least 12 characters.</small>:<button type="button" className="forgot" disabled={busy} onClick={()=>setForgot(true)}>Forgot password?</button>}
    <button className="primary" disabled={busy}>{busy?'Please wait…':register?'Create account':'Sign in'}</button>
    <button type="button" disabled={busy} onClick={()=>{setRegister(!register);setMessage('')}}>{register?'Back to sign in':'Create an account'}</button><div role="status">{message}</div>
  </form>}</main>
}

export default function Accounts({children}) {
  return recoveryAuth ? <Recovery/> : <WorkspaceAccount>{children}</WorkspaceAccount>
}

function WorkspaceAccount({children}) {
  const [changing,setChanging] = useState(false)
  const [notice,setNotice] = useState(expiredLink?'This email link has expired or is invalid. Request a new one.':'')
  const [session,setSession] = useState(undefined)
  const [verified,setVerified] = useState(null)
  const [waiting,setWaiting] = useState(false)
  const [error,setError] = useState('')
  const [attempt,setAttempt] = useState(0)
  useEffect(()=>{
    const {data} = client.auth.onAuthStateChange((_event,next)=>{
      if(next) sessionStorage.removeItem('applicant.pendingEmail')
      if(!next) setChanging(false)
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
  if (session===null) return <SignIn notice={notice}/>
  if (!token || verified!==token) return <main className="panel mx-auto" role="status">{error||(waiting ? 'Waiting for Sourced to respond. Retrying automatically.' : 'Opening your workspace…')}{error&&<><button onClick={()=>setAttempt(attempt+1)}>Retry</button><button onClick={signOut}>Sign out</button></>}</main>
  if(changing) return <PasswordChange user={session.user} onClose={()=>setChanging(false)} onUpdated={()=>setNotice("Password updated. Sign in with your new password.")}/>
  const metadata=session.user.user_metadata || {}
  const accountName=[metadata.full_name,metadata.display_name,metadata.name,session.user.email].find(value=>typeof value==="string" && value.trim()) || "Account"
  return <><div key={session.user.id}><SessionToken.Provider value={token}>{children}</SessionToken.Provider></div><footer className="account-footer"><details className="account-menu"><summary title={accountName}>{accountName}</summary>
    <button onClick={()=>setChanging(true)}>Change password</button>
  </details><button onClick={signOut}>Sign out</button><span role="status">{error}</span></footer></>
}

