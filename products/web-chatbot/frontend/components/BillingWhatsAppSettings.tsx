"use client";
import { useEffect, useState, type FormEvent } from "react";
import { fetchBillingWhatsApp, saveBillingWhatsApp } from "../lib/billing";

type Preferences = { phone: string | null; consent: boolean | number };
async function load(token?:string|null):Promise<Preferences>{if(!token)throw new Error("Sign in");return fetchBillingWhatsApp(token);}
async function save(token:string|null|undefined,p:Preferences):Promise<Preferences>{if(!token)throw new Error("Sign in");return saveBillingWhatsApp(token,p);}

export function BillingWhatsAppSettings({ token }: { token?: string | null }) {
 const [consent,setConsent]=useState(false);
 const [loaded,setLoaded]=useState(false);
 const [busy,setBusy]=useState(false);
 const [message,setMessage]=useState("");
 const [allowed,setAllowed]=useState(true);
 useEffect(()=>{
  let active=true;
  load(token).then(p=>{if(active){setConsent(Boolean(p.consent));setLoaded(true);}})
   .catch(()=>{if(active)setAllowed(false);});
  return ()=>{active=false;};
 },[token]);
 if(!allowed)return null;
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();setBusy(true);setMessage("");
  try{const p=await save(token,{phone:null,consent});setConsent(Boolean(p.consent));setMessage("WhatsApp billing preferences saved.");}
  catch{setMessage("Could not save your notification preference. Please try again.");}
  finally{setBusy(false);}
 }
 return <section className="rounded-xl border p-5" aria-label="WhatsApp billing notifications">
  <h3 className="font-semibold">WhatsApp billing alerts</h3>
  <p className="text-sm">Billing alerts use the phone number entered at Razorpay checkout. No need to enter it again here.</p>
  <form onSubmit={submit} className="mt-3 flex flex-col gap-3">
   <label className="flex items-start gap-2"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)} disabled={!loaded||busy}/><span>Send WhatsApp billing alerts to the number I use at Razorpay checkout. I can turn this off here.</span></label>
   <button type="submit" disabled={!loaded||busy} className="rounded border px-4 py-2">{busy?"Saving...":"Save notification settings"}</button>
   <p role="status" aria-live="polite">{message}</p>
  </form>
 </section>;
}
