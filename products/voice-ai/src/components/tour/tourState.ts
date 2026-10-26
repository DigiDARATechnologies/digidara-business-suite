export type TourStatus = "pending" | "active" | "completed" | "skipped";
export interface TourState {status:TourStatus; step:string; returnTo:string; signup:boolean;}
export const TOUR_EVENT="voice-ai:restart-tour";
interface Account {id?:number;tenant_id?:number;workspace_slug?:string;email?:string;}
export function tourStorageKey(account?:Account):string|null {
 try {
  const user=account || JSON.parse(localStorage.getItem("digidara-user") || "{}");
  const workspace=user.tenant_id || user.workspace_slug, person=user.id || user.email;
  return workspace && person ? `voice-ai:tour:v1:${JSON.stringify([workspace,person])}` : null;
 }catch{return null;}
}
export function readTourState():TourState|null {
 try {
  const key=tourStorageKey();if(!key)return null;
  const value=JSON.parse(localStorage.getItem(key) || "null");
  if(!value || !["pending","active","completed","skipped"].includes(value.status))return null;
  return {status:value.status,step:typeof value.step==="string"?value.step:"business",returnTo:typeof value.returnTo==="string" && /^\/(?!\/)/.test(value.returnTo)?value.returnTo:"/help-center",signup:value.signup===true};
 }catch{return null;}
}
export function storeTourState(value:TourState,account?:Account){
 try{const key=tourStorageKey(account);if(key)localStorage.setItem(key,JSON.stringify(value));}catch{/* Tour remains usable without persistent browser storage. */}
}
export function markSignupTour(account:Account){storeTourState({status:"pending",step:"business",returnTo:"/settings?section=general&setup=1",signup:true},account);}
