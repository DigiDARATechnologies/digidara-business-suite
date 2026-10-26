// Read-only UI verification. All app APIs are mocked; no email is sent.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 const origin=process.env.TEST_ORIGIN || 'http://127.0.0.1:5191';
 try{
 for(const role of ['admin','agent']){
  const context=await browser.newContext({viewport:{width:1440,height:1000},permissions:['clipboard-read','clipboard-write']});
  await context.addInitScript(role=>{
   localStorage.setItem('digidara-token','test.only.token');
   localStorage.setItem('digidara-user',JSON.stringify({full_name:'Help Test',email:'help@example.invalid',workspace_slug:'test',role_code:role}));
   localStorage.setItem('digidara-api-base-url','/mock-api');
   localStorage.setItem('digidara-theme','dark');
  },role);
  const writes=[];
  await context.route('**/mock-api/**',r=>{
   const req=r.request();if(req.method()!=='GET')writes.push(req.url());
   let body={};
   if(req.url().includes('/billing/subscription'))body={plan_code:'pro',subscription_status:'active'};
   if(req.url().includes('/permissions/me'))body={role,permissions:{}};
   if(req.url().includes('notifications'))body={notifications:[]};
   return r.fulfill({json:body});
  });
  const page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(origin+'/help-center');
  await page.getByRole('heading',{name:'How can we help?',exact:true}).waitFor();
  assert.equal(await page.locator('.vh-categories>a').count(),8);
  await page.locator('.sidebar').getByRole('button',{name:'Account menu',exact:true}).click();
  await page.locator('.sidebar').getByRole('button',{name:'Help',exact:true}).click();
  const menu=page.locator('.sidebar').getByRole('navigation',{name:'Help menu'});
  assert.equal(await menu.getByRole('link').count(),6);
  const menuBox=await menu.boundingBox();assert.ok(menuBox.x>=0 && menuBox.x+menuBox.width<=1440);
  assert.ok(menuBox.y>=0 && menuBox.y+menuBox.height<=1000);
  const visiblePoint=await menu.evaluate(el=>{const r=el.getBoundingClientRect();return el.contains(document.elementFromPoint(r.left+r.width/2,r.top+25));});
  assert.ok(visiblePoint,'flyout must not be clipped by the sidebar');
  if(role==='admin')await page.screenshot({path:'C:/Users/ranje/Desktop/voice-help-menu-desktop.png'});
  await menu.getByRole('link',{name:'Help Center',exact:true}).click();
  if(role==='admin'){
   await page.getByRole('button',{name:'Toggle complete light or dark theme'}).click();
   await page.screenshot({path:'C:/Users/ranje/Desktop/voice-help-light.png'});
   await page.getByRole('button',{name:'Toggle complete light or dark theme'}).click();
   const categories=await page.locator('.vh-categories>a').evaluateAll(es=>es.map(e=>e.getAttribute('href')));
   let checked=0;
   for(const category of categories){
    await page.goto(origin+category);
    const articles=await page.locator('.vh-list>a').evaluateAll(es=>es.map(e=>e.getAttribute('href')));
    for(const article of articles){await page.goto(origin+article);await page.getByRole('heading',{name:'Step by step',exact:true}).waitFor();checked++;}
   }
   assert.ok(checked>=22);
   await page.goto(origin+'/help-center');
  }
  await page.getByLabel('Search Voice AI help').fill('authorisation');
  await page.getByRole('heading',{name:'Search results',exact:true}).waitFor();
  assert.ok(await page.locator('.vh-list>a').count()>0);
  await page.getByRole('link',{name:/Continue or cancel an existing subscription/}).click();
  await page.getByRole('heading',{name:'Step by step',exact:true}).waitFor();
  assert.ok(await page.locator('.vh-document ol li').count()>=5);
  await page.goto(origin+'/help-center?section=settings&article=team');
  assert.equal(await page.getByRole('link',{name:'Open Team & Roles',exact:true}).count(),role==='admin'?1:0);
  await page.getByLabel('Search Voice AI help').fill('no_such_guide_987');
  await page.getByRole('heading',{name:'No articles found'}).waitFor();
  await page.getByRole('button',{name:'Clear search',exact:true}).click();
  await page.goto(origin+'/contact-support?topic=bug');
  await page.getByRole('heading',{name:'Report a Bug',exact:true}).waitFor();
  await page.getByLabel('What is not working?').fill('Call summary did not appear. Expected a summary after the call.');
  await page.getByText('Preview email',{exact:true}).click();
  assert.match(await page.locator('.vh-preview pre').innerText(),/DigiDARA Voice AI bug report/);
  const emailHref=await page.getByRole('link',{name:'Open Gmail',exact:true}).getAttribute('href');
  assert.match(emailHref,/support%40digidaraaiagents.com/);
  assert.ok(new URL(emailHref).searchParams.get('body').includes('Technical details'));
  await page.getByRole('button',{name:'Copy email',exact:true}).click();
  await page.getByRole('button',{name:'Copied',exact:true}).waitFor();
  for(const [path,title] of [['support','Release Notes'],['terms','DigiDARA Voice AI Terms of Service'],['privacy','DigiDARA Voice AI Privacy Policy']]){
   await page.goto(origin+'/'+path);await page.getByRole('heading',{name:title,exact:true}).waitFor();
  }
  await page.goto(origin+'/help-center');
  if(role==='admin')await page.screenshot({path:'C:/Users/ranje/Desktop/voice-help-home-desktop.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.getByRole('button',{name:'Open menu',exact:true}).click();
  const drawer=page.locator('.mobile-drawer');
  await drawer.getByRole('button',{name:'Account menu',exact:true}).click();
  await drawer.getByRole('button',{name:'Help',exact:true}).click();
  const mobileMenu=drawer.getByRole('navigation',{name:'Help menu'});
  await mobileMenu.getByRole('link',{name:'Contact Support',exact:true}).click();
  await page.locator('.mobile-drawer').waitFor({state:'hidden'});
  await page.getByRole('heading',{name:'Contact Support',exact:true}).waitFor();
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  if(role==='admin')await page.screenshot({path:'C:/Users/ranje/Desktop/voice-help-support-mobile.png',fullPage:true});
  assert.deepEqual(writes,[]);assert.deepEqual(errors,[]);
  await context.close();
 }
 console.log('PASS: admin/agent Help menus, 8 categories, full-text search, article, permissions, bug email preview/copy, release/legal pages, mobile navigation, zero writes');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
