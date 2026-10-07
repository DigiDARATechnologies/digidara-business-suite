import { useState } from 'react';
import api from '../api/client.js';
export default function InviteStaff({ roles, onSent }) {
 const [form,setForm]=useState({name:'',email:'',phone:'',role:'staff'});const [message,setMessage]=useState('');const [busy,setBusy]=useState(false);
 async function send(e){e.preventDefault();setBusy(true);try{const {data}=await api.post('/employees/invitations',form);setMessage(data.message);onSent();}catch(err){setMessage(err.response?.data?.message||'Invitation could not be sent.');}finally{setBusy(false);}}
 return <section className="account-public"><h2>Invite an employee</h2><p>The employee receives a single-use email link and chooses their own password.</p><form onSubmit={send}>{[['name','Full name','text'],['email','Email address','email'],['phone','Registered phone for login OTP','tel']].map(([key,label,type])=><label key={key}>{label}<input type={type} value={form[key]} onChange={e=>setForm({...form,[key]:e.target.value})} required /></label>)}<label>Role<select value={form.role} onChange={e=>setForm({...form,role:e.target.value})}>{roles.map(role=><option key={role.key} value={role.key}>{role.label}</option>)}</select></label><button disabled={busy}>{busy?'Sending...':'Send invitation'}</button>{message&&<p role="status">{message}</p>}</form></section>;
}
