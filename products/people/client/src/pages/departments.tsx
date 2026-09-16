import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function Departments() {
 const [items,setItems]=useState<any[]>([]),[name,setName]=useState('');
 const [error,setError]=useState(''),[isLoading,setIsLoading]=useState(true);
 const { toast } = useToast();
 const load=async()=>{
   try {
     setError('');
     const r=await fetchWithAuth('/api/departments?include_inactive=true');
     const v=await r.json().catch(()=>({}) as any);
     if(!r.ok||v.success===false){ setError(v.message||'Failed to load departments. Please try again.'); return; }
     setItems(v.data||[]);
   } catch {
     setError('Unable to reach the server. Please check your connection and try again.');
   } finally { setIsLoading(false); }
 };
 useEffect(()=>{load()},[]);
 const create=async()=>{
   if(!name.trim()) return;
   try{
     const r=await fetchWithAuth('/api/departments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
     const v=await r.json().catch(()=>({}) as any);
     if(!r.ok||v.success===false){ toast({title:'Could not add department',description:v.message||'Please review the name and try again.',variant:'destructive'}); return; }
     setName(''); load();
   } catch {
     toast({title:'Could not add department',description:'Unable to reach the server. Please try again.',variant:'destructive'});
   }
 };
 const toggle=async(x:any)=>{
   try{
     const r=await fetchWithAuth(`/api/departments/${x.id}/active`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({is_active:!x.is_active})});
     const v=await r.json().catch(()=>({}) as any);
     if(!r.ok||v.success===false){ toast({title:'Update failed',description:v.message||'Please try again.',variant:'destructive'}); return; }
     load();
   } catch {
     toast({title:'Update failed',description:'Unable to reach the server. Please try again.',variant:'destructive'});
   }
 };
 return <Layout><div className="space-y-6"><div><h1 className="text-2xl font-bold">Departments</h1><p className="text-muted-foreground">Manage active department choices for employee profiles.</p></div>
 {error&&<div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700">{error}</div>}
 <Card><CardHeader><CardTitle>Add department</CardTitle></CardHeader><CardContent className="flex gap-2"><Input value={name} onChange={e=>setName(e.target.value)} placeholder="Department name" onKeyDown={e=>{if(e.key==='Enter')create();}}/><Button onClick={create} disabled={!name.trim()}>Add</Button></CardContent></Card>
 <Card><CardContent className="pt-6 space-y-3">
   {isLoading?<p className="py-4 text-sm text-muted-foreground">Loading departments…</p>:
   items.length===0?<p className="py-4 text-sm text-muted-foreground">No departments yet. Add your first department above — it will become selectable on employee profiles.</p>:
   items.map(x=><div className="flex justify-between border-b pb-2" key={x.id}><span>{x.name} {!x.is_active&&<small className="text-muted-foreground">(inactive)</small>}</span><Button size="sm" variant="outline" onClick={()=>toggle(x)}>{x.is_active?'Deactivate':'Activate'}</Button></div>)}
 </CardContent></Card></div></Layout>;
}

