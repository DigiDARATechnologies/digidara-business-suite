// Mocked browser check; never provisions a real number or submits KYC.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
 const browser = await chromium.launch({headless:true, ...(process.env.BROWSER_CHANNEL ? {channel:process.env.BROWSER_CHANNEL}: {})});
 try {
  for (const role of ['admin','agent']) {
   const context = await browser.newContext();
   await context.addInitScript(role => {
    localStorage.setItem('digidara-token','mock.only.token');
    localStorage.setItem('digidara-user',JSON.stringify({full_name:'Test User',role_code:role,workspace_slug:'test'}));
    localStorage.setItem('digidara-api-base-url','/mock-api');
   },role);
   let statusRequests=0,teamRequests=0;
   const writes=[];
   await context.route('**/mock-api/**',route=>{
    const path=new URL(route.request().url()).pathname;
    if(route.request().method()!=='GET') writes.push(path);
    let body={};
    if(path.endsWith('/provisioning/plivo/status')) {statusRequests++;body={status:'accepted',provisioned_number:'918000000000',updated_at:'2026-10-01 12:00:00'};}
    else if(path.endsWith('/system/team')) {teamRequests++;body=[{id:1,full_name:'Example Agent',email:'agent@example.invalid',role_code:'agent',is_active:true}];}
    else if(path.endsWith('/permissions/me'))body={role,permissions:{customers:{view:true}}};
    else if(path.endsWith('/customers'))body={items:[],total:0};
    else if(path.endsWith('/customers/fields'))body=[];
    else if(path.endsWith('/notifications'))body={notifications:[]};
    return route.fulfill({json:body});
   });
   const page=await context.newPage();
   page.on('pageerror',error=>{throw error;});
   const base=process.env.TEST_ORIGIN || 'http://127.0.0.1:5175';
   if(role==='admin'){
    await page.goto(base+'/settings');
    await page.getByRole('heading',{name:'Organization',exact:true}).waitFor();
    const nav=page.getByRole('navigation',{name:'Settings sections'});
    const boxes=await nav.getByRole('button').evaluateAll(nodes=>nodes.map(node=>({top:node.getBoundingClientRect().top,left:node.getBoundingClientRect().left})));
    assert.equal(boxes.length,6);
    assert.ok(boxes.every(box=>Math.abs(box.top-boxes[0].top)<2));
    assert.ok(boxes[1].left>boxes[0].left);
    const navBox=await nav.boundingBox();
    const contentBox=await page.locator('.settings-content').boundingBox();
    assert.ok(contentBox.y>=navBox.y+navBox.height);
    await page.setViewportSize({width:390,height:844});
    await nav.getByRole('button',{name:'AI assistant',exact:true}).scrollIntoViewIfNeeded();
    assert.ok(await nav.evaluate(el=>el.scrollLeft>0 && el.scrollWidth>el.clientWidth));
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.setViewportSize({width:1280,height:720});
    assert.equal(statusRequests,0);
    assert.equal(teamRequests,0);
    assert.equal(await page.locator('.sidebar .nav-groups a[href="/team"]').count(),0);
    await page.getByRole('button',{name:"Team & Roles",exact:true}).click();
    await page.getByRole('heading',{name:'Example Agent',exact:true}).waitFor();
    assert.equal(teamRequests,1);
    assert.equal(statusRequests,0);
    await page.getByRole('button',{name:'Add team member',exact:true}).click();
    await page.getByRole('button',{name:'Cancel',exact:true}).click();
    await page.goto(base+'/team');
    await page.waitForURL('**/settings?section=team');
    await page.getByRole('heading',{name:'Example Agent',exact:true}).waitFor();
    assert.equal(await page.locator('.sidebar .nav-groups a[href="/integrations/plivo-number"]').count(),0);
    await page.getByRole('button',{name:"Calling Number",exact:true}).click();
    await page.getByRole('heading',{name:'Your dedicated calling number is live'}).waitFor();
    assert.match(page.url(),/section=calling-number/);
    assert.equal(statusRequests,1);
    await Promise.all([page.waitForResponse(response=>response.url().includes('/provisioning/plivo/status')), page.getByRole('button',{name:'Refresh',exact:true}).click()]);
    assert.equal(statusRequests,2);
    await page.getByRole('button',{name:"General",exact:true}).click();
    await page.getByRole('heading',{name:'Organization',exact:true}).waitFor();
    await page.waitForTimeout(5500);
    assert.equal(statusRequests,2);
    await page.goto(base+'/integrations/plivo-number');
    await page.waitForURL('**/settings?section=calling-number');
    await page.getByRole('heading',{name:'Your dedicated calling number is live'}).waitFor();
   }else{
    await page.goto(base+'/team');
    await page.waitForURL('**/customers');
    assert.equal(teamRequests,0);
    await page.goto(base+'/integrations/plivo-number');
    await page.waitForURL('**/customers');
    assert.equal(statusRequests,0);
   }
   assert.deepEqual(writes,[]);
   await context.close();
  }
  console.log('PASS: Calling Number and Team Settings, legacy redirects, read-only loading, add-member cancel, status Refresh, off-section no polling, agent blocked, no writes');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
