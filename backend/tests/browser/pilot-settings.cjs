const {chromium,devices}=require('playwright');const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const folder=process.env.FIELD_MRV_TEST_DIR || '/tmp/fieldmrv-browser',f=JSON.parse(fs.readFileSync(path.join(folder,'fixture.json')));
(async()=>{const b=await chromium.launch({...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{channel:'chrome'}),headless:true});
 try{
  const context=await b.newContext({...devices['iPhone 13']});const p=await context.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));
  async function signIn(page,username,password){await page.addInitScript(()=>localStorage.setItem('fieldmrv.form-layout','all'));await page.goto('http://127.0.0.1:5063/login');await page.getByLabel('Username').fill(username);await page.getByLabel('Password').fill(password);await page.getByRole('button',{name:'Log in',exact:true}).click();}
  await signIn(p,'projectmanager1','Manager123!');await p.waitForURL('**/manager');await p.selectOption('#project',f.project);await p.getByText('activities loaded.',{exact:false}).waitFor();
  await p.locator('#project-settings>summary').click();const fields=p.locator('#field-editor>.grid');const keys=await fields.evaluateAll(rows=>rows.map(row=>row.querySelector('input[name=key]').value));
  const index=keys.indexOf('quantity_kg');assert(index>=0);const quantity=fields.nth(index);
  await quantity.locator('input[name=min]').fill('1');await quantity.locator('input[name=max]').fill('100');await quantity.locator('input[name=unit]').fill('kg');
  await quantity.locator('input[name=help]').fill('Check the scale before reporting.');await p.getByRole('button',{name:'Save project fields',exact:true}).click();await p.getByText('Fields saved.',{exact:false}).waitFor();
  const project=(await(await p.request.get('http://127.0.0.1:5063/projects/'+f.project)).json());assert.equal(project.requirements.fields.find(x=>x.key==='quantity_kg').max,100);
  await p.locator('#new-site-name').fill('Pilot extra site');await p.getByRole('button',{name:'Create site',exact:true}).click();await p.getByText('Site created.',{exact:false}).waitFor();
  const targetRow=p.locator('#records tr').filter({has:p.getByText('32 kg',{exact:true})});assert.equal(await targetRow.count(),1);await targetRow.getByRole('button',{name:'View',exact:true}).click();
  const id=(await p.locator('#detail-fields dd').first().innerText()).trim();
  await p.getByRole('button',{name:'Add issue flag',exact:true}).click();const flag=p.locator('#flag-editor>.grid:not([data-flag-id])');assert.equal(await flag.count(),1);
  await flag.locator('input[name=message]').fill('Please confirm this quantity against the scale.');await flag.locator('select[name=target_ref]').selectOption('field:quantity_kg');
  await p.locator('#decision').selectOption('rejected');await p.locator('#review-note').fill('Correct the quantity or explain how it was measured.');await p.getByRole('button',{name:'Save review',exact:true}).click();await p.getByText('Review saved.',{exact:true}).waitFor();
  const workerContext=await b.newContext({...devices['iPhone 13']});const worker=await workerContext.newPage();worker.on('pageerror',e=>errors.push(e.message));
  await signIn(worker,'farmer1','Farmer123!');await worker.waitForURL('**/field');await worker.goto('http://127.0.0.1:5063/field/reports?report='+id);
  const article=worker.locator('#reports>.card').filter({has:worker.getByText(id,{exact:true})});await article.getByText('Check quantity kg: 32',{exact:true}).waitFor();
  await article.getByRole('link',{name:'Correct this report and replace photos',exact:true}).waitFor();await worker.locator('#notifications-heading').getByText('unread',{exact:false}).waitFor();
  assert((await worker.locator('#notifications').innerText()).includes('returned for corrections'));
  await worker.screenshot({path:path.join(folder,'targeted-feedback-inbox.png'),fullPage:true});assert.deepEqual(errors,[]);
  console.log('Pilot phone settings: configurable quantity bounds/units, site creation, field-targeted correction request, private worker inbox and feedback links passed.');
 }finally{await b.close();}})().catch(e=>{console.error(e);process.exit(1)});
