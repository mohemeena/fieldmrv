const {chromium,devices}=require('playwright'),assert=require('node:assert/strict'),fs=require('fs'),path=require('path');
const folder=process.env.FIELD_MRV_TEST_DIR||'/tmp/fieldmrv-browser',fixture=JSON.parse(fs.readFileSync(path.join(folder,'fixture.json')));
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const context=await browser.newContext({...devices['iPhone 13']});const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:5063/login');await page.getByLabel('Username',{exact:true}).fill('farmer1');await page.getByLabel('Password',{exact:true}).fill('Farmer123!');await page.getByRole('button',{name:'Log in',exact:true}).click();await page.waitForURL('**/field');await page.waitForFunction(()=>window.fieldMRVOfflineState?.().initialized);
  page.once('dialog',dialog=>dialog.accept());await page.getByRole('button',{name:'Clear saved draft',exact:true}).click();
  await page.locator('#guide-progress').getByText('Report step 1 of 4',{exact:true}).waitFor();assert(await page.locator('#production_date').isHidden());
  await page.selectOption('#project',fixture.project);await page.selectOption('#site',fixture.site);await page.getByRole('button',{name:'Continue',exact:true}).click();
  await page.locator('#guide-progress').getByText('Report step 2 of 4',{exact:true}).waitFor();
  await page.locator('#production_date').fill('2026-10-01');await page.locator('#feedstock').fill('Guided crop');await page.locator('#method').fill('Guided kiln');await page.locator('#quantity_kg').fill('18');
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  await page.locator('#guide-progress').getByText('Report step 3 of 4',{exact:true}).waitFor();
  for(const[category,file]of[['production','red.jpg'],['finished biochar','blue.jpeg']]){
   const section=page.locator('.photo-category').filter({has:page.getByRole('heading',{name:category,exact:true})});await section.getByLabel('Add photos',{exact:true}).setInputFiles(path.join(folder,file));await page.getByText('Photo changes saved on this device.',{exact:false}).waitFor();await section.locator('.photo-metadata').waitFor();
  }
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  await page.locator('#report-summary').getByText('Guided crop',{exact:true}).waitFor();assert.equal(await page.locator('#review-blockers li').count(),0);
  await page.getByRole('button',{name:'Save draft',exact:true}).click();await page.getByText('Saved to your account',{exact:false}).waitFor();
  await page.evaluate(async()=>{await navigator.serviceWorker.ready});await page.getByRole('button',{name:'Check again',exact:true}).click();await page.locator('#offline-readiness[data-ready=true]').waitFor();
  await context.setOffline(true);await page.getByRole('button',{name:'Submit activity →',exact:true}).click();
  await page.locator('#delivery-state').getByText('Report saved on this device; waiting for receipt.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Retry saved submission →',exact:true}).waitFor();
  assert.equal(await page.locator('#delivery-receipts a').count(),0);assert.match(await page.locator('#message').innerText(),/Cannot reach the server/);
  const reportId=await page.evaluate(()=>draft.pending.id);
  await context.setOffline(false);await page.locator('#delivery-state').getByText('The server confirmed your last report.',{exact:true}).waitFor();
  assert((await page.locator('#delivery-receipts a').first().getAttribute('href')).includes(reportId));
  assert.equal(await page.locator('#project').inputValue(),fixture.project);assert.equal(await page.locator('#site').inputValue(),fixture.site);
  await page.reload();await page.locator('#delivery-state').getByText('The server confirmed your last report.',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Start a new report',exact:true}).click();await page.locator('#guide-progress').getByText('Report step 1 of 4',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Show all sections',exact:true}).click();await page.locator('#notes').fill('Keep this unfinished draft.');
  const otherProject=await page.locator('#project option').evaluateAll((options,current)=>options.find(option=>option.value&&option.value!==current)?.value,fixture.project);
  if(otherProject){page.once('dialog',dialog=>dialog.dismiss());await page.selectOption('#project',otherProject);await page.waitForFunction(id=>document.querySelector('#project').value===id,fixture.project);assert.equal(await page.locator('#notes').inputValue(),'Keep this unfinished draft.');}
  await page.getByRole('button',{name:'Use guided steps',exact:true}).click();await page.locator('#report-guide').scrollIntoViewIfNeeded();
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.screenshot({path:path.join(folder,'guided-farmer-phone.png'),fullPage:false});
  const managerContext=await browser.newContext({viewport:{width:1280,height:900}}),manager=await managerContext.newPage();manager.on('pageerror',e=>errors.push(e.message));
  await manager.goto('http://127.0.0.1:5063/login');await manager.getByLabel('Username',{exact:true}).fill('projectmanager1');await manager.getByLabel('Password',{exact:true}).fill('Manager123!');await manager.getByRole('button',{name:'Log in',exact:true}).click();await manager.waitForURL('**/manager');await manager.selectOption('#project',fixture.project);await manager.waitForFunction(()=>document.querySelector('[data-count=review]').textContent!=='—');
  const expected=await(await manager.request.get(`http://127.0.0.1:5063/projects/${fixture.project}/workflow`)).json();
  for(const[name,count]of Object.entries(expected.counts))assert.equal(await manager.locator(`[data-count=${name}]`).innerText(),String(count));
  await manager.locator('button[data-queue=returned]').click();await manager.getByText('activities loaded.',{exact:false}).waitFor();await manager.waitForFunction(()=>document.querySelector('button[data-queue=returned]').getAttribute('aria-pressed')==='true');
  await manager.locator('#setup-checks>summary').click();await manager.getByText('Active workers are assigned.',{exact:true}).waitFor();
  await manager.screenshot({path:path.join(folder,'manager-attention-desktop.png'),fullPage:false});
  assert.deepEqual(errors,[]);await context.close();await managerContext.close();console.log('Guided phone report, photo preflight, offline pending state, confirmed receipt after reconnect/reload, manager queues and setup checks passed.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
