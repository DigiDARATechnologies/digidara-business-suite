// All signup, payment and speech providers are mocked. No real accounts/calls.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict');
const origin=process.env.TEST_ORIGIN || 'http://127.0.0.1:5193';
function audio(){const b=Buffer.alloc(44+96000);b.write('RIFF');b.writeUInt32LE(b.length-8,4);b.write('WAVEfmt ',8);b.writeUInt32LE(16,16);b.writeUInt16LE(1,20);b.writeUInt16LE(1,22);b.writeUInt32LE(8000,24);b.writeUInt32LE(16000,28);b.writeUInt16LE(2,32);b.writeUInt16LE(16,34);b.write('data',36);b.writeUInt32LE(b.length-44,40);return b.toString('base64');}
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
 async function setup(newWorkspace=true){
  const context=await browser.newContext({viewport:{width:1440,height:1000}}),writes=[];
  await context.addInitScript(()=>{
   localStorage.setItem('digidara-api-base-url','/mock-api');localStorage.setItem('digidara-theme','dark');
   window.google={accounts:{id:{initialize(c){window.mockGoogleCallback=c.callback;},renderButton(el){const b=document.createElement('button');b.type='button';b.textContent='Mock Google sign-in';b.onclick=()=>window.mockGoogleCallback({credential:'test-only-google'});el.append(b);}}}};
  });
  await context.route('https://accounts.google.com/**',r=>r.fulfill({body:'',contentType:'application/javascript'}));
  let name='Sample Workspace',failAudio=false;
  await context.route('**/mock-api/**',r=>{
   const req=r.request(),path=new URL(req.url()).pathname;let body={};
   if(req.method()!=='GET')writes.push({path,body:req.postDataJSON()});
   if(path.endsWith('/auth/workspaces') || path.endsWith('/auth/google') || path.endsWith('/auth/login'))body={token:'test.only.token',requires_workspace_setup:path.endsWith('/auth/workspaces') || (path.endsWith('/auth/google') && newWorkspace),user:{id:1,tenant_id:42,full_name:'Test Admin',email:'test@example.invalid',tenant_name:name,workspace_slug:'sample-workspace',role_code:'admin'}};
   else if(path.endsWith('/tenants/me/greeting-preview')){
    if(failAudio)return r.fulfill({status:503,json:{detail:'Greeting audio is unavailable because the configured speech service has billing disabled. Contact DigiDARA support.'}});
    body={text:'Hello from '+name,audio_base64:audio(),mime_type:'audio/wav',tenant_name:name,language:req.postDataJSON().language};
   }else if(path.endsWith('/tenants/me')){name=req.postDataJSON().name;body={tenant_name:name};}
   else if(path.endsWith('/billing/subscription'))body={plan_code:'starter',subscription_status:'pending_approval'};
   else if(path.endsWith('/permissions/me'))body={role:'admin',permissions:{}};
   else if(path.includes('notifications'))body={notifications:[]};
   else if(path.endsWith('/auth/status'))body={needs_admin_onboarding:false};
   return r.fulfill({json:body});
  });
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  return {page,context,writes,errors,setFailure:v=>failAudio=v};
 }
 const x=await setup();const {page}=x;
 await page.goto(origin+'/onboarding');
 for(const [label,value] of [['Organization name','Sample Workspace'],['Administrator name','Test Admin'],['Work email','test@example.invalid'],['Password (10+ characters)','test-password-only'],['Confirm password','test-password-only']])await page.getByLabel(label,{exact:true}).fill(value);
 await page.getByRole('button',{name:'Create workspace',exact:true}).click();
 await page.waitForURL('**/settings?section=general&setup=1');
 const tour=page.getByRole('dialog',{name:'Start with your business name'});
 await tour.waitFor();await tour.getByRole('button',{name:'Skip tour',exact:true}).last().click();
 await page.getByRole('heading',{name:'Welcome! Set up your business greeting'}).waitFor();
 assert.equal(await page.getByRole('button',{name:'Play greeting',exact:true}).isEnabled(),false);
 await page.getByLabel('Business / workspace name').fill('Example Business');
 await page.getByRole('button',{name:'Save and confirm name',exact:true}).click();
 await page.getByRole('button',{name:'Play greeting',exact:true}).click();
 await page.getByLabel('Business greeting audio').waitFor();
 assert.equal(await page.getByRole('button',{name:'Complete setup',exact:true}).isEnabled(),false);
 await page.getByLabel('Business greeting audio').dispatchEvent('ended');
 assert.equal(await page.getByRole('button',{name:'Complete setup',exact:true}).isEnabled(),true);
 await page.getByLabel('Greeting language').selectOption('tamil');
 assert.equal(await page.getByRole('button',{name:'Complete setup',exact:true}).isEnabled(),false);
 await page.getByRole('button',{name:'Play greeting',exact:true}).click();await page.getByLabel('Business greeting audio').waitFor();
 await page.screenshot({path:'C:/Users/ranje/Desktop/voice-onboarding-desktop.png',fullPage:true});
 await page.getByLabel('Business / workspace name').fill('Changed Business');
 await page.getByLabel('Business greeting audio').waitFor({state:'hidden'});
 assert.equal(await page.getByRole('button',{name:'Play greeting',exact:true}).isEnabled(),false);
 await page.getByRole('button',{name:'Save name',exact:true}).click();
 x.setFailure(true);await page.getByRole('button',{name:'Play greeting',exact:true}).click();
 await page.getByRole('alert').filter({hasText:'billing disabled'}).waitFor();
 assert.equal(await page.getByRole('button',{name:'Complete setup',exact:true}).isEnabled(),false);
 await page.setViewportSize({width:390,height:844});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.screenshot({path:'C:/Users/ranje/Desktop/voice-onboarding-mobile.png',fullPage:true});
 await page.getByRole('button',{name:'Finish later',exact:true}).click();await page.waitForURL('**/dashboard');
 assert.ok(x.writes.every(w=>['/mock-api/auth/workspaces','/mock-api/tenants/me','/mock-api/tenants/me/greeting-preview'].includes(w.path)));
 assert.deepEqual(x.errors,[]);await x.context.close();
 for(const [path,isNew] of [['/login',true],['/login',false],['/onboarding',true],['/onboarding',false]]){
  const x=await setup(isNew);await x.page.goto(origin+path);
  await x.page.getByRole('button',{name:'Mock Google sign-in'}).click();
  await x.page.waitForURL(isNew?'**/settings?section=general&setup=1':'**/dashboard');
  assert.deepEqual(x.errors,[]);await x.context.close();
 }
 const old=await setup();await old.page.goto(origin+'/login');
 await old.page.getByLabel('Workspace ID',{exact:true}).fill('sample-workspace');await old.page.getByLabel('Work email',{exact:true}).fill('test@example.invalid');await old.page.getByLabel('Password',{exact:true}).fill('test-password-only');await old.page.getByRole('button',{name:'Sign in',exact:true}).click();await old.page.waitForURL('**/dashboard');await old.context.close();
 console.log('PASS: manual/Google new signup redirects, existing Google/password login unchanged, save/preview gates, English/Tamil audio, stale sample cleared, provider-error Finish later, mobile, no calls');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
