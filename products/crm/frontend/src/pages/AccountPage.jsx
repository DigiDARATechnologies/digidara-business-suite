import { useEffect, useState } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import api from '../api/client.js';
import { PASSWORD_MIN_LENGTH, passwordPolicyError } from '../utils/passwordPolicy.js';
import { useAuth } from '../context/AuthContext.jsx';
export default function AccountPage({ kind }) {
  const { mode }=useParams();const action=kind || mode || 'verify';
  const { user, refreshCurrentUser }=useAuth();const navigate=useNavigate();
  const [token]=useState(()=>new URLSearchParams(window.location.hash.slice(1)).get('token') || '');
  const [email,setEmail]=useState(user?.email || '');const [password,setPassword]=useState('');const [confirm,setConfirm]=useState('');
  const [message,setMessage]=useState('');const [error,setError]=useState('');const [busy,setBusy]=useState(false);
  useEffect(()=>{if(user?.email)setEmail(user.email);},[user?.email]);
  const title=action==='forgot'?'Reset your password':action==='reset'?'Choose a new password':action==='invite'?'Accept your invitation':'Verify your email';
  async function submit(event) {
    event.preventDefault();if(busy)return;if(token&&(action==='reset'||action==='invite')){const policyError=passwordPolicyError(password);if(policyError){setError(policyError);return;}}setBusy(true);setError('');setMessage('');
    const verify=action==='verify';const endpoint=action==='forgot'?'/auth/password-reset/request':verify?(token?'/auth/email-verification/complete':'/auth/email-verification/request'):action==='invite'?'/auth/invitation/accept':'/auth/password-reset/complete';
    try {
      const {data}=await api.post(endpoint,token?{token,password,password_confirmation:confirm}:{email});setMessage(data.message);
      if(verify && token){await refreshCurrentUser().catch(()=>{});window.history.replaceState(null,'',window.location.pathname);}
      if(action==='reset' || action==='invite'){window.history.replaceState(null,'',window.location.pathname);}
    } catch(err){setError(err.response?.data?.message || 'Unable to complete this request. Please try again.');}
    finally{setBusy(false);}
  }
  return <main className="account-public"><Link to="/">DigiDARA AI Powered CRM</Link><h1>{title}</h1>{action==='verify'&&!token&&<p>Check your inbox for the verification link. You can request another email below.</p>}{action==='invite'&&<p>Choose your password to activate your workspace access. Your registered phone is used for login OTP.</p>}<form onSubmit={submit}>
    {!token && <label>Email address<input type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} required /></label>}
    {(action==='reset'||action==='invite')&&<><label>New password<input type="password" minLength={PASSWORD_MIN_LENGTH} maxLength={128} autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)} required /></label><label>Confirm password<input type="password" minLength={PASSWORD_MIN_LENGTH} maxLength={128} autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)} required /></label></>}
    {error&&<p role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
    <button disabled={busy||(Boolean(message)&&Boolean(token))}>{busy?'Please wait...':action==='forgot'?'Send reset link':action==='verify'?(token?'Verify email':'Resend verification email'):'Save password'}</button>
    </form>{message&&action==='verify'&&token&&user&&<button onClick={()=>navigate('/dashboard')}>Continue to workspace</button>}<nav><Link to="/login">Back to login</Link> · <Link to="/support">Contact support</Link></nav></main>;
}
