// Mocked checkout only: never opens real Razorpay or charges a customer.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL || 'msedge',headless:true});
 try {
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  await context.route('https://checkout.razorpay.com/**',r=>r.fulfill({body:'',contentType:'application/javascript'}));
  await context.addInitScript(()=>{
   localStorage.setItem('digidara-token','test.only.token');
   localStorage.setItem('digidara-user',JSON.stringify({full_name:'Test User',email:'test@example.invalid',role_code:'admin',workspace_slug:'test'}));
   localStorage.setItem('digidara-api-base-url','/mock-api');
   window.Razorpay=class {constructor(options){window.mockCheckout=options;}open(){window.checkoutOpened=true;}};
  });
  let recurring=null,paidWorkspace=true;const writes=[];
  await context.route('**/mock-api/**',async route=>{
   const path=new URL(route.request().url()).pathname;const method=route.request().method();let body={};
   if(method==='POST')writes.push({path,data:route.request().postDataJSON()});
   if(path.endsWith('/billing/auto-renewal/resume'))body={url:'https://rzp.io/rzp/mock-authorisation'};
   else if(path.endsWith('/billing/auto-renewal/cancel')){recurring=null;body={message:'Cancelled'};}
   else if(path.endsWith('/billing/auto-renewal')){
    if(method==='POST'){recurring={plan_code:route.request().postDataJSON().product,status:'created',next_charge_at:'2026-11-24T00:00:00',cancel_at_period_end:false};body={razorpay_subscription_id:'sub_mock',razorpay_key_id:'rzp_live_mock',first_charge_at:'2026-11-24T00:00:00Z',amount_paise:176882};}
    else body={available:true,subscription:recurring};
   }
   else if(path.endsWith('/billing/plans'))body=[['starter',149900,200],['pro',499900,700],['premium',1299900,1900]].map(([code,price,minutes])=>({code,name:code,price_inr_paise:price,monthly_minute_limit:minutes,monthly_call_limit:500,seat_limit:2,campaign_limit:1,payment_page:true,checkout_enabled:true,phone_number_price_paise:29900}));
   else if(path.endsWith('/billing/subscription'))body={plan_code:'starter',subscription_status:paidWorkspace?'active':'pending_approval',paid_by_payment_page:paidWorkspace,current_period_end:paidWorkspace?'2026-11-24T00:00:00':null};
   else if(path.endsWith('/billing/numbers'))body={price_paise:29900,live_slots:1,numbers_used:1,slots:[{id:5,source:'manual',status:'active',paid_until:'2026-11-24T00:00:00',cancel_at_period_end:false}],checkout_enabled:true,payment_page:true};
   else if(path.endsWith('/billing/usage'))body={plan_code:'starter',minutes_used:0,minute_limit:200};
   else if(path.endsWith('/billing/minute-packs'))body={packs:[]};
   else if(path.endsWith('/usage/summary'))body={calls:0,seconds:0,customers:[]};
   else if(path.endsWith('/permissions/me'))body={role:'admin',permissions:{billing:{view:true}}};
   else if(path.includes('notifications'))body={notifications:[]};
   return route.fulfill({json:body});
  });
  const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  page.on('dialog',d=>d.accept());
  await page.goto(process.env.TEST_ORIGIN || 'http://127.0.0.1:5186/billing');
  await page.getByRole('heading',{name:'Monthly plans',exact:true}).waitFor();
  const buttons=page.getByRole('button',{name:'Subscribe',exact:true});
  assert.equal(await buttons.count(),1);
  assert.equal(await page.getByRole('button',{name:'Current plan must end first',exact:true}).count(),2); // Paid Starter cannot switch early.
  await page.getByRole('button',{name:'Add a number',exact:true}).waitFor();
  assert.equal(await page.locator('iframe').count(),0);
  await buttons.first().click();
  await page.waitForFunction(()=>window.checkoutOpened===true);
  assert.equal((await page.evaluate(()=>window.mockCheckout)).subscription_id,'sub_mock');
  await page.getByText('Auto-renewal: created',{exact:true}).waitFor();
  await context.route('https://rzp.io/rzp/mock-authorisation',route=>route.fulfill({body:'Mock Razorpay authorisation',contentType:'text/html'}));
  await page.getByRole('button',{name:'Continue authorisation',exact:true}).click();
  await page.waitForURL('https://rzp.io/rzp/mock-authorisation');
  await page.goto(process.env.TEST_ORIGIN || 'http://127.0.0.1:5186/billing');
  await page.getByText('Auto-renewal: created',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:/Pay once|OneTime|One-Time/}).count(),0);
  assert.equal(await page.getByRole('button',{name:/Cancel auto-renewal|Cancel subscription/}).count(),0);
  paidWorkspace=false;
  await page.reload();
  await page.getByRole('heading',{name:'Monthly plans',exact:true}).waitFor();
  const choices=page.getByRole('button',{name:'Subscribe',exact:true});
  assert.equal(await choices.count(),3);
  assert.ok(await choices.nth(1).isEnabled(),'Unpaid checkout must allow another plan');
  await choices.nth(1).click();
  await page.waitForFunction(()=>window.mockCheckout.description.includes('pro plan'));
  assert.equal(writes[2].data.product,'pro');
  await page.getByRole('button',{name:'Add a number',exact:true}).click();
  await page.waitForFunction(()=>window.mockCheckout.description.includes('Dedicated'));
  assert.equal(writes.length,4);assert.equal(writes[3].data.product,'phone_number');
  await page.evaluate(()=>{delete window.Razorpay;});
  await page.getByRole('button',{name:'Add a number',exact:true}).click();
  await page.getByText('Payment widget failed to load. Please refresh and try again.',{exact:true}).waitFor();
  assert.equal(writes.length,4,'Missing SDK must not create a mandate');
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);
  await page.screenshot({path:process.env.SCREENSHOT_PATH || 'auto-renewal-mobile.png',fullPage:true});
  console.log('PASS: monthly-only plan and number checkout, prepaid restriction, unpaid plan switching, resume, no cancellation buttons, SDK failure creates no mandate, mobile; no live payment');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
