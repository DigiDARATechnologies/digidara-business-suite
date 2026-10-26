// Tour navigation only; every app API is mocked and no writes are allowed.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict');
const origin=process.env.TEST_ORIGIN || 'http://127.0.0.1:5194';
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
 async function make(role='admin',pending=false){
  const context=await browser.newContext({viewport:{width:1440,height:1000}});const writes=[],gets=[],errors=[];
  await context.addInitScript(({role,pending})=>{
   const user={id:1,tenant_id:42,tenant_name:'Example Business',workspace_slug:'example',full_name:'Tour Test',email:'tour@example.invalid',role_code:role};
   localStorage.setItem('digidara-token','test.only.token');localStorage.setItem('digidara-user',JSON.stringify(user));localStorage.setItem('digidara-api-base-url','/mock-api');localStorage.setItem('digidara-theme','dark');
   const key='voice-ai:tour:v1:'+JSON.stringify([42,1]);
   if(pending && !localStorage.getItem(key))localStorage.setItem(key,JSON.stringify({status:'pending',step:'business',returnTo:'/settings?section=general&setup=1',signup:true}));
  },{role,pending});
  await context.route('https://checkout.razorpay.com/**',r=>r.fulfill({body:'',contentType:'application/javascript'}));
  await context.route('**/mock-api/**',r=>{
   const req=r.request(),path=new URL(req.url()).pathname;let body;
   if(req.method()!=='GET')writes.push(path);else gets.push(path);
   if(path.endsWith('/permissions/me'))body={role,permissions:{customers:{view:true},calls:{view:true}}};
   else if(path.endsWith('/billing/subscription'))body={plan_code:'starter',subscription_status:'pending_approval',paid_by_payment_page:false};
   else if(path.endsWith('/billing/usage'))body={minutes_used:0,minute_limit:30};
   else if(path.endsWith('/billing/auto-renewal'))body={available:false,subscription:null};
   else if(path.endsWith('/billing/numbers'))body={slots:[],price_paise:29900,live_slots:0,numbers_used:0,payment_page:true};
   else if(path.endsWith('/billing/minute-packs'))body={packs:[]};
   else if(path.endsWith('/usage/summary'))body={calls:0,seconds:0,customers:[]};
   else if(path.includes('notifications'))body={notifications:[]};
   else if(path.includes('platform/access'))body={allowed:false};
   else if(/customers|campaigns|call_logs|call-logs|uploads|documents|leads|plans|\/calls$/.test(path))body=[];
   else return r.fulfill({status:503,json:{detail:'Mock read-only endpoint unavailable'}});
   return r.fulfill({json:body});
  });
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));return {page,context,writes,gets,errors};
 }
 const x=await make('admin',true),p=x.page;
 await p.goto(origin+'/settings?section=general&setup=1');
 let d=p.getByRole('dialog');await d.getByRole('heading',{name:'Start with your business name'}).waitFor();
 assert.equal(await d.getByText('Step 1 of 13',{exact:true}).count(),1);
 await p.waitForTimeout(300);
 const hi=await p.locator('.voice-tour-highlight').boundingBox();assert.ok(hi && hi.width>100);
 await p.screenshot({path:'C:/Users/ranje/Desktop/voice-tour-desktop.png'});
 await d.getByRole('button',{name:'Next',exact:true}).click();await d.getByRole('heading',{name:'Hear your call greeting'}).waitFor();
 await p.reload();d=p.getByRole('dialog');await d.getByRole('heading',{name:'Hear your call greeting'}).waitFor();
 await d.getByRole('button',{name:'Back',exact:true}).click();await d.getByRole('heading',{name:'Start with your business name'}).waitFor();
 for(let step=1;step<13;step++){
  await d.getByText(`Step ${step} of 13`,{exact:true}).waitFor();
  await d.getByRole('button',{name:'Next',exact:true}).click();
 }
 await d.getByText('Step 13 of 13',{exact:true}).waitFor();
 await d.getByRole('button',{name:'Start setup',exact:true}).click();
 await p.waitForURL('**/settings?section=general&setup=1');await p.getByRole('dialog').waitFor({state:'hidden'});
 await p.reload();assert.equal(await p.getByRole('dialog').count(),0);
 await p.goto(origin+'/help-center');
 await p.getByRole('button',{name:'Start guided tour',exact:true}).click();
 await p.getByRole('dialog').getByRole('heading',{name:'Start with your business name'}).waitFor();
 await p.keyboard.press('Escape');await p.waitForURL('**/help-center');
 await p.getByRole('dialog').waitFor({state:'hidden'});
 await p.locator('.sidebar').getByRole('button',{name:'Account menu',exact:true}).click();await p.locator('.sidebar').getByRole('button',{name:'Help',exact:true}).click();
 await p.locator('.sidebar').getByRole('button',{name:'Restart tour',exact:true}).click();await p.getByRole('dialog').waitFor();
 await p.setViewportSize({width:390,height:844});await p.waitForTimeout(300);
 let box=await p.locator('.voice-tour-card').boundingBox();assert.ok(box.x>=0 && box.x+box.width<=390 && box.y>=0 && box.y+box.height<=844);
 await p.screenshot({path:'C:/Users/ranje/Desktop/voice-tour-mobile.png'});
 await p.getByRole('dialog').getByRole('button',{name:'Skip tour',exact:true}).last().click();
 assert.deepEqual(x.writes,[]);assert.deepEqual(x.errors,[]);await x.context.close();
 const old=await make();await old.page.goto(origin+'/settings');assert.equal(await old.page.getByRole('dialog').count(),0);await old.context.close();
 const a=await make('agent');await a.page.goto(origin+'/help-center');await a.page.getByRole('button',{name:'Start guided tour',exact:true}).click();
 let ad=a.page.getByRole('dialog');await ad.getByRole('heading',{name:'Keep your customer contacts here'}).waitFor();
 await ad.getByText('Step 1 of 3',{exact:true}).waitFor();
 await ad.getByRole('button',{name:'Next',exact:true}).click();await ad.getByRole('heading',{name:'Review what happened on a call'}).waitFor();
 await ad.getByRole('button',{name:'Next',exact:true}).click();await ad.getByRole('button',{name:'Finish tour',exact:true}).click();
 assert.ok(!a.gets.some(path=>(path.includes('/billing') && !path.endsWith('/billing/usage')) || path.includes('/permissions/agent')));
 assert.deepEqual(a.writes,[]);assert.deepEqual(a.errors,[]);await a.context.close();
 console.log('PASS: signup auto-tour, 13 steps, Back/Next, refresh resume, completed once, skip/Escape, Help restarts, existing account silent, agent permissions, mobile, zero writes');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
