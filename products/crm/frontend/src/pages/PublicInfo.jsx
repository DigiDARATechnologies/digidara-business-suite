import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../api/client.js';
export default function PublicInfo({ kind }) {
 const [support,setSupport]=useState({email:''});useEffect(()=>{api.get('/public/support').then(({data})=>setSupport(data)).catch(()=>{});},[]);
 const title=kind==='support'?'Customer support':kind==='terms'?'Terms of Service':'Privacy Policy';
 return <main className="account-public"><Link to="/">DigiDARA CRM</Link><h1>{title}</h1>{kind!=='support'&&<p>This policy is awaiting approval for publication. Please contact us for the current service terms or privacy information before registering.</p>}<p>For login, account access, workspace administration or data-related requests, contact:</p>{support.email?<a href={`mailto:${support.email}`}>{support.email}</a>:<p>Please contact your workspace administrator.</p>}<nav><Link to="/login">Login</Link> · <Link to="/support">Support</Link></nav></main>;
}
