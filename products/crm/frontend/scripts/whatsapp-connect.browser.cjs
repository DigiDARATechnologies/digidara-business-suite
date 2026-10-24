const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
(async()=>{const browser=await chromium.launch({channel:'msedge',headless:true});try{
 const page=await browser.newPage();const errors=[];let connections=0;let forwarded;
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('https://connect.facebook.net/**',route=>route.fulfill({contentType:'application/javascript',body:`window.FB={init(){},login(callback){window.mockCallback=callback;}};window.fbAsyncInit();`}));
 await page.route('http://127.0.0.1:5002/api/**',route=>{
  const path=new URL(route.request().url()).pathname;let body={items:[]};
  if(path.endsWith('/auth/me'))body={id:1,name:'Reviewer',role:'admin',tenant:{id:7,name:'Test'},permissions:{settings:{view:true,update:true}}};
  else if(path.endsWith('/billing/subscription'))body={status:'exempt',plan_code:'pro',limits:{}};
  else if(path.endsWith('/settings/company'))body={company_name:'Test'};
  else if(path.endsWith('/settings/integrations'))body={whatsapp:{configured:false},gmail:{},google_reviews:{}};
  else if(path.endsWith('/settings/employee-options'))body={branches:[],departments:[]};
  else if(path.endsWith('/settings/whatsapp/signup-session'))body={app_id:'698441159664391',config_id:'1109732815045379',version:'v23.0',session:'TEST-NONCE-ONLY',expires_in:300};
  else if(path.endsWith('/settings/whatsapp/connect')){connections++;forwarded=route.request().postDataJSON();body={whatsapp:{configured:true,display_phone_number:'+91 9876543210',business_name:'Example business',phone_number_id:'5678',business_account_id:'1234',app_id:'698441159664391'},gmail:{},google_reviews:{}};}
  return route.fulfill({json:body});
 });
 const load=async()=>{await page.goto(process.env.TEST_URL||'http://127.0.0.1:5184/settings');await page.getByRole('button',{name:'Connect WhatsApp',exact:true}).waitFor();};
 await load();
 assert.equal(await page.locator('.whatsapp-advanced').getAttribute('open'),null);
 assert.equal(await page.getByLabel('WhatsApp Business Account ID',{exact:true}).isVisible(),false);
 await page.getByRole('button',{name:'Connect WhatsApp',exact:true}).click();
 // Authorization callback may arrive before the account-details message.
 await page.evaluate(()=>window.mockCallback({authResponse:{code:'ONE-TIME-TEST-CODE'}}));
 await page.evaluate(()=>window.dispatchEvent(new MessageEvent('message',{origin:'https://evilfacebook.com',data:JSON.stringify({type:'WA_EMBEDDED_SIGNUP',event:'FINISH',data:{waba_id:'9999',phone_number_id:'9999'}})})));
 assert.equal(connections,0);
 await page.evaluate(()=>window.dispatchEvent(new MessageEvent('message',{origin:'https://www.facebook.com',data:JSON.stringify({type:'WA_EMBEDDED_SIGNUP',event:'FINISH',data:{waba_id:'1234',phone_number_id:'5678'}})})));
 await page.getByText('Example business',{exact:true}).waitFor();
 assert.equal(connections,1);assert.equal(forwarded.waba_id,'1234');assert.equal(forwarded.session,'TEST-NONCE-ONLY');
 assert.ok(!page.url().includes('ONE-TIME-TEST-CODE'));
 assert.equal(await page.locator('input[value="ONE-TIME-TEST-CODE"]').count(),0);
 // Cancellation is recoverable and never posts a connection.
 await load();await page.getByRole('button',{name:'Connect WhatsApp',exact:true}).click();
 await page.evaluate(()=>window.dispatchEvent(new MessageEvent('message',{origin:'https://www.facebook.com',data:{type:'WA_EMBEDDED_SIGNUP',event:'CANCEL'}})));
 await page.getByRole('alert').filter({hasText:'cancelled'}).waitFor();assert.equal(connections,1);
 await page.getByRole('button',{name:'Connect WhatsApp',exact:true}).waitFor();
 await page.getByRole('button',{name:'Connect WhatsApp',exact:true}).click();
 await page.evaluate(()=>{window.dispatchEvent(new MessageEvent('message',{origin:'https://www.facebook.com',data:{type:'WA_EMBEDDED_SIGNUP',event:'FINISH',data:{waba_id:'1234',phone_number_id:'5678'}}}));window.mockCallback({authResponse:{code:'SECOND-TEST-CODE'}})});
 await page.getByText('Example business',{exact:true}).waitFor();assert.equal(connections,2);
 await page.setViewportSize({width:390,height:844});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);console.log('PASS: guided setup, hidden manual fields, both callback orders, invalid origin rejection, cancellation/retry, workspace session payload, safe number display and mobile width');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});

