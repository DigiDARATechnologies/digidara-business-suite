// Local mocked navigation check. No real account or messaging actions.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
(async()=>{const browser=await chromium.launch({channel:'msedge',headless:true});try{
 const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('http://127.0.0.1:5002/api/**',route=>{
  const path=new URL(route.request().url()).pathname;
  let body={items:[]};
  if(path.endsWith('/auth/me'))body={id:1,name:'Reviewer',role:'admin',tenant:{id:7,name:'Test'},permissions:{communication:{view:true},whatsapp_messages:{view:true},settings:{view:true}}};
  if(path.endsWith('/billing/subscription'))body={status:'exempt',plan_code:'pro',limits:{}};
  if(path.endsWith('/communication/message-log'))body=[];
  return route.fulfill({json:body});
 });
 for(const width of [1920,1280,390]){
  await page.setViewportSize({width,height:900});
  for(const [path,label] of [['/communication/whatsapp','WhatsApp messages'],['/communication','Customer Communication'],['/communication/whatsapp?view=all','WhatsApp messages']]){
   await page.goto((process.env.TEST_URL||'http://127.0.0.1:5180')+path);
   const active=page.locator('.sidebar nav a.active');
   await page.waitForFunction(expected=>{const links=document.querySelectorAll('.sidebar nav a.active');return links.length===1 && links[0].textContent.trim()===expected},label);
   assert.equal(await active.count(),1);
   assert.equal(await active.innerText(),label);
   assert.equal(await active.getAttribute('aria-current'),'page');
   if(width>1100){
    const a=await page.locator('.sidebar nav a[href="/communication"]').boundingBox();
    const b=await page.locator('.sidebar nav a[href="/communication/whatsapp"]').boundingBox();
    assert.ok(a.y+a.height<=b.y+1,'navigation rows must not overlap');
   }
  }
 }
 assert.deepEqual(errors,[]);console.log('PASS: exactly one active item on both pages, query strings, desktop/mobile, no overlapping rows or runtime errors');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});
