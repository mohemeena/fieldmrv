const {chromium,devices}=require('playwright');
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const dir=process.env.FIELD_MRV_TEST_DIR || '/tmp/fieldmrv-browser',fixture=JSON.parse(fs.readFileSync(path.join(dir,'fixture.json')));
(async()=>{
 const b=await chromium.launch({...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{channel:'chrome'}),headless:true});
 try{
  const c=await b.newContext({...devices['iPhone 13']});const p=await c.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));
  await p.addInitScript(()=>localStorage.setItem('fieldmrv.form-layout','all'));await p.goto('http://127.0.0.1:5063/login');await p.getByLabel('Username').fill('farmer1');await p.getByLabel('Password').fill('Farmer123!');await p.getByRole('button',{name:'Log in',exact:true}).click();await p.waitForURL('**/field');
  await p.waitForFunction(()=>document.querySelector('#fields')?.disabled===false);await p.selectOption('#project',fixture.project);await p.selectOption('#site',fixture.site);
  await p.evaluate(async()=>await navigator.serviceWorker.ready);await p.reload();await p.waitForFunction(()=>document.querySelector('#fields')?.disabled===false);
  await c.setOffline(true);
  async function fill(quantity,first){
   await p.locator('#production_date').fill('2026-10-01');await p.locator('#feedstock').fill('Queued crop');await p.locator('#method').fill('Queued kiln');await p.locator('#quantity_kg').fill(String(quantity));
   for(const [category,file]of[['production',first],['finished biochar','blue.jpeg']]){
    await p.locator('.photo-category').filter({has:p.getByRole('heading',{name:category,exact:true})}).getByLabel('Add photos',{exact:true}).setInputFiles(path.join(dir,file));
    await p.getByText('Photo changes saved on this device.',{exact:false}).waitFor();
   }
   await p.getByRole('button',{name:'Save to queue & start next report',exact:true}).click();
  }
  await fill(31,'large.jpg');await p.locator('#queue-count').getByText('1 reports waiting on this device',{exact:true}).waitFor();
  await fill(32,'green.JPG');await p.locator('#queue-count').getByText('2 reports waiting on this device',{exact:true}).waitFor();
  const ids=await p.locator('#report-queue .photo-item').evaluateAll(rows=>rows.map(row=>row.dataset.reportId));assert.equal(new Set(ids).size,2);
  await p.reload();await p.locator('#queue-count').getByText('2 reports waiting on this device',{exact:true}).waitFor();
  let interrupted=false,firstUpload=null;const offsets=[];
  await p.route('**/uploads/*/chunks?offset=*',async route=>{
   const url=new URL(route.request().url());const id=url.pathname.split('/')[2],offset=Number(url.searchParams.get('offset'));
   if(!firstUpload)firstUpload=id;
   if(id===firstUpload)offsets.push(offset);
   if(id===firstUpload&&offset===262144&&!interrupted){interrupted=true;await route.abort('failed');}else await route.continue();
  });
  await c.setOffline(false);await p.getByRole('button',{name:'Sync queued reports',exact:true}).click();
  await p.locator('#queue-progress').getByText('Cannot reach the server.',{exact:false}).waitFor();assert(interrupted);
  // Reload, then retry: server offset and device upload ID must resume the original session.
  await p.reload();await p.locator('#queue-count').getByText('0 reports waiting on this device',{exact:true}).waitFor({timeout:60000});
  assert.equal(offsets.filter(n=>n===0).length,1,'The first chunk must not be retransmitted after the interruption');
  for(const id of ids){const result=await p.request.get('http://127.0.0.1:5063/activities/'+id);assert.equal(result.status(),200);}
  assert.deepEqual(errors,[]);await p.screenshot({path:path.join(dir,'multi-report-queue.png'),fullPage:true});
  console.log('Phone queue: two offline reports, reload persistence, interrupted multi-chunk upload, resume without resending chunk zero, and two confirmed immutable reports passed.');
 }finally{await b.close();}
})().catch(error=>{console.error(error);process.exit(1);});
