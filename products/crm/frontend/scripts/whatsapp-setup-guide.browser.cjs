// Mocked local Settings check; no Meta authorization or real credentials.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
 const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL || 'msedge'});
 try {
  const page=await browser.newPage();
  const errors=[]; const writes=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('http://127.0.0.1:5002/api/**',route=>{
   const path=new URL(route.request().url()).pathname;
   if(path.endsWith('/whatsapp/signup-session')) return route.fulfill({status:503,json:{message:'Not enabled for this test'}});
   if(route.request().method()!=='GET') writes.push(path);
   let body={};
   if(path.endsWith('/code')) return route.fulfill({json:{code:'TEST-ONLY-CODE',expires_at:'2099-01-01T00:00:00Z'}});
   if(path.endsWith('/auth/me'))body={id:1,full_name:'Guide Reviewer',role:'admin',tenant:{id:7,name:'Test workspace'},permissions:{settings:{view:true,update:true}}};
   else if(path.endsWith('/billing/subscription'))body={status:'exempt',plan_code:'pro',limits:{voice_webhooks:true}};
   else if(path.endsWith('/settings/company'))body={company_name:'Test workspace'};
   else if(path.endsWith('/settings/integrations'))body={whatsapp:{configured:false},gmail:{},google_reviews:{}};
   else if(path.endsWith('/settings/employee-options'))body={branches:[],departments:[]};
   else if(path.endsWith('/integrations/connections'))body={items:[]};
   else if(path.includes('notifications'))body={items:[],unread_count:0};
   return route.fulfill({json:body});
  });
  await page.goto(process.env.TEST_URL || 'http://127.0.0.1:5178/settings');
  const advanced=page.locator('#whatsapp-integration details');
  assert.equal(await advanced.getAttribute('open'),null);
  await advanced.locator('summary').click();
  const link=page.getByRole('link',{name:'Open Meta App Dashboard'});
  await link.waitFor();
  assert.equal(await link.getAttribute('href'),'https://developers.facebook.com/apps/');
  assert.equal(await link.getAttribute('target'),'_blank');
  assert.equal(await page.locator('#whatsapp-integration details').count(),1);
  const help=page.locator('.field').getByRole('button',{name:/^Help for /});
  assert.equal(await help.count(),4);
  assert.equal(await page.getByRole('tooltip').count(),0);
  for (const button of await help.all()) {
    await button.hover();
    await page.getByRole('tooltip').waitFor();
    assert.ok((await page.getByRole('tooltip').innerText()).length<400);
    await link.hover();
    assert.equal(await page.getByRole('tooltip').count(),0);
  }
  await help.first().focus();
  await page.getByRole('tooltip').waitFor();
  await page.keyboard.press('Escape');
  assert.equal(await page.getByRole('tooltip').count(),0);
  for (const width of [1920, 1024]) {
    await page.setViewportSize({width,height:1080});
    for (const label of ['Connected Products','Voice AI','Automation']) {
      const button=page.getByRole('button',{name:`Help for ${label}`,exact:true});
      await button.hover();
      const tip=page.getByRole('tooltip');
      await tip.waitFor();
      const icon=await button.boundingBox();
      const box=await tip.boundingBox();
      assert.ok(Math.abs(box.x-icon.x)<2, `${label}: hint must start at icon`);
      assert.ok(Math.abs(box.y-(icon.y+icon.height))<2, `${label}: hint must be below icon`);
      await page.mouse.move(0,0);
    }
  }
  await page.setViewportSize({width:390,height:844});
  await page.mouse.move(0,0);
  await help.last().click();
  await page.getByRole('tooltip').waitFor();
  const bounds=await page.getByRole('tooltip').boundingBox();
  assert.ok(bounds.x>=0 && bounds.x+bounds.width<=390);
  await page.getByRole('tooltip').hover();
  assert.equal(await page.getByRole('tooltip').count(),1);
  if(process.env.SCREENSHOT_PATH) await page.screenshot({path:process.env.SCREENSHOT_PATH});
  await link.click({trial:true});
  await page.getByRole('heading',{name:'WhatsApp Business',exact:true}).click();
  assert.equal(await page.getByRole('tooltip').count(),0);
  assert.equal(await page.getByLabel(/^Access token/).getAttribute('type'),'password');
  for (const label of ['Connected Products','Voice AI','Automation']) {
    const button=page.getByRole('button',{name:`Help for ${label}`,exact:true});
    await button.click();
    const tip=page.getByRole('tooltip');
    await tip.waitFor();
    const text=await tip.innerText();
    assert.ok(text.length<350);
    if(label==='Voice AI') assert.ok(text.includes('Sync Voice AI') && text.includes('Integrations'));
    if(label==='Automation') assert.ok(text.includes('CRM connection') && text.includes('Messenger'));
    if(label==='Connected Products') assert.ok(text.includes('single-use') && text.includes('expires'));
    const rect=await tip.boundingBox();
    assert.ok(rect.x>=0 && rect.x+rect.width<=390, label);
    await page.keyboard.press('Escape');
    assert.equal(await page.getByRole('tooltip').count(),0);
  }
  assert.deepEqual(writes,[]);
  for (const [label, name, href] of [
    ['Voice AI','open Voice AI integration settings','https://voiceai.digidaraaibusiness.com/settings?section=integrations'],
    ['Automation','open Automation CRM connection','https://automation.digidaraaibusiness.com/dashboard?view=crm-connection']
  ]) {
    const section=page.getByRole('region',{name:`${label} connection`,exact:true});
    assert.equal(await section.getByRole('link',{name}).count(),0);
    await section.getByRole('button',{name:'Generate connect code',exact:true}).click();
    const destination=section.getByRole('link',{name});
    await destination.waitFor();
    assert.equal(await destination.getAttribute('href'),href);
    assert.equal(await destination.getAttribute('target'),'_blank');
    assert.ok(await destination.evaluate(el=>getComputedStyle(el).textDecorationLine.includes('underline')));
    assert.equal(await destination.locator('svg').count(),1);
    assert.ok((await destination.getAttribute('rel')).includes('noopener'));
    assert.ok(!href.includes('TEST-ONLY-CODE'));
  }
  assert.deepEqual(writes,['/api/integrations/connections/voice-ai/code','/api/integrations/connections/automation/code']);
  assert.deepEqual(errors,[]);
  console.log('PASS: WhatsApp and Connected Products hints, product-specific steps, Escape/outside dismissal, mobile bounds, Meta link, masked token, no writes');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
