import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function Departments() {
 const [items,setItems]=useState<any[]>([]),[name,setName]=useState('');
 const load=()=>fetchWithAuth('/api/departments?include_inactive=true').then(r=>r.json()).then(v=>setItems(v.data||[]));useEffect(()=>{load()},[]);
 const create=async()=>{const r=await fetchWithAuth('/api/departments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});if(r.ok){setName('');load();}};
 const toggle=async(x:any)=>{await fetchWithAuth(`/api/departments/${x.id}/active`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({is_active:!x.is_active})});load();};
 return <Layout><div className="space-y-6"><div><h1 className="text-2xl font-bold">Departments</h1><p className="text-muted-foreground">Manage active department choices for employee profiles.</p></div><Card><CardHeader><CardTitle>Add department</CardTitle></CardHeader><CardContent className="flex gap-2"><Input value={name} onChange={e=>setName(e.target.value)} placeholder="Department name"/><Button onClick={create} disabled={!name.trim()}>Add</Button></CardContent></Card><Card><CardContent className="pt-6 space-y-3">{items.map(x=><div className="flex justify-between border-b pb-2" key={x.id}><span>{x.name} {!x.is_active&&<small className="text-muted-foreground">(inactive)</small>}</span><Button size="sm" variant="outline" onClick={()=>toggle(x)}>{x.is_active?'Deactivate':'Activate'}</Button></div>)}</CardContent></Card></div></Layout>;
}
