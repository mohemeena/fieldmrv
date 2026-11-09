/* Geometry and visual checks against synthetic data only; never submits mail. */
const {chromium}=require('playwright');const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const folder=process.env.FIELD_MRV_TEST_DIR||'/tmp/fieldmrv-browser';const fixture=JSON.parse(fs.readFileSync(path.join(folder,'fixture.json')));const out=path.join(folder,'layout');fs.mkdirSync(out,{recursive:true});
(async()=>{const browser=await chromium.launch({...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{channel:'chrome'}),headless:true});const results=[];try{
 const sizes=[['desktop',1280,900],['tablet',768,1024],['phone',390,844],['small-phone',360,740]];
 for(const [size,width,height] of sizes){
  const context=await browser.newContext({viewport:{width,height},...(width<600?{isMobile:true,hasTouch:true}:{})});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  async function audit(name,{screenshot=true}={}){
   const measured=await page.evaluate(()=>{
    const root=document.querySelector('dialog[open]')||document.body;
    const nodes=[...root.querySelectorAll('button,input:not([type=hidden]):not([type=checkbox]):not([type=radio]),select,textarea,.report-actions a,.button-row a')].filter(el=>{const r=el.getBoundingClientRect();if(!r.width||!r.height||!el.checkVisibility({checkVisibilityCSS:true}))return false;const dialog=el.closest('dialog[open]');if(dialog){const d=dialog.getBoundingClientRect(),header=dialog.querySelector('.detail-heading').getBoundingClientRect();if(!el.closest('.detail-heading')&&(r.top<header.bottom||r.bottom>d.bottom))return false;}const clip=el.closest('.table-wrap');if(clip){const c=clip.getBoundingClientRect();if(r.left<c.left||r.right>c.right)return false;}return true;});
    const controls=nodes.map(el=>{const r=el.getBoundingClientRect();return{tag:el.tagName,id:el.id||el.getAttribute('name')||el.textContent.trim().slice(0,45),x:r.x,y:r.y,w:r.width,h:r.height};});
    const problems=[];
    for(const item of controls)if(item.h<43.5)problems.push('Short control '+item.id+': '+item.h.toFixed(1));
    for(let i=0;i<controls.length;i++)for(let j=i+1;j<controls.length;j++){
      const a=controls[i],b=controls[j];if(a.tag!=='BUTTON'&&b.tag!=='BUTTON')continue;
      const overlapX=Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x),overlapY=Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y);
      if(overlapX>2&&overlapY>2)problems.push('Overlap: '+a.id+' / '+b.id);
      else if(overlapX>4){const gap=Math.max(a.y,b.y)-Math.min(a.y+a.h,b.y+b.h);if(gap>=0&&gap<7.5)problems.push('Vertical gap '+gap.toFixed(1)+': '+a.id+' / '+b.id);}
      else if(overlapY>4){const gap=Math.max(a.x,b.x)-Math.min(a.x+a.w,b.x+b.w);if(gap>=0&&gap<7.5)problems.push('Horizontal gap '+gap.toFixed(1)+': '+a.id+' / '+b.id);}
    }
    return{overflow:document.documentElement.scrollWidth>innerWidth+1,control_count:controls.length,problems};
   });
   assert(!measured.overflow,`${size}/${name}: page overflow`);assert.deepEqual(measured.problems,[],`${size}/${name}: control spacing`);
   if(screenshot)await page.screenshot({path:path.join(out,`${size}-${name}.png`),fullPage:name!=='review-dialog'});
   results.push({size,page:name,...measured});
  }
  await page.addInitScript(()=>localStorage.setItem('fieldmrv.form-layout','all'));await page.goto('http://127.0.0.1:5063/login');await audit('login');
  await page.goto('http://127.0.0.1:5063/forgot-password');await audit('recovery');
  const input=await page.locator('input[type=email]').boundingBox(),button=await page.getByRole('button',{name:'Send reset link',exact:true}).boundingBox();assert(button.y-input.y-input.height>=15.5);assert(Math.abs(input.width-button.width)<1);assert(Math.abs(input.height-button.height)<1);
  await page.getByRole('button',{name:'Send reset link',exact:true}).click();assert.equal(await page.locator('input:invalid').count(),1,'native required validation retained');
  await page.goto('http://127.0.0.1:5063'+fixture.reset_path);await audit('reset-password');await page.goto('http://127.0.0.1:5063'+fixture.signup_path);await audit('signup');
  async function login(username,password){await page.addInitScript(()=>localStorage.setItem('fieldmrv.form-layout','all'));await page.goto('http://127.0.0.1:5063/login');await page.getByLabel('Username',{exact:true}).fill(username);await page.getByLabel('Password',{exact:true}).fill(password);await page.getByRole('button',{name:'Log in',exact:true}).click();await page.waitForURL(username==='farmer1'?'**/field':username==='admin1'?'**/admin':'**/manager');}
  await login('farmer1','Farmer123!');await page.waitForFunction(()=>!document.querySelector('#fields').disabled);await page.selectOption('#project',fixture.project);await page.selectOption('#site',fixture.site);await audit('farmer');const formBox=await page.locator('#activity-form').boundingBox(),queueBox=await page.locator('#activity-form + section.card').boundingBox();assert(queueBox.y-formBox.y-formBox.height>=18,'space below submission actions');
  const category=page.locator('.photo-category').filter({has:page.getByRole('heading',{name:'production',exact:true})});if(await category.getByRole('button',{name:'Remove photo 1',exact:true}).count()===0){await category.getByLabel('Add photos',{exact:true}).setInputFiles(path.join(folder,'red.jpg'));await page.getByText('Photo changes saved on this device.',{exact:false}).waitFor();}await audit('farmer-photo');await page.getByText('Optional file backup',{exact:true}).click();await audit('farmer-backup');
  await page.goto('http://127.0.0.1:5063/field/reports');await page.selectOption('#project',fixture.project);await page.locator('#reports>.card').first().waitFor();await audit('history');await page.goto('http://127.0.0.1:5063/people');await page.locator('#profile-name').getByText('Demo Farmer',{exact:true}).waitFor();await page.locator('#profile-edit>summary').click();await audit('profile');
  await login('projectmanager1','Manager123!');await page.selectOption('#project',fixture.project);await page.waitForFunction(()=>!document.querySelector('#project').disabled);await audit('manager');await page.locator('#project-settings>summary').click();await audit('manager-settings');
  await page.locator('#records button').first().click();await page.locator('#detail[open]').waitFor();await page.waitForFunction(()=>!document.querySelector('#save-review').disabled);await page.getByRole('button',{name:'Add issue flag',exact:true}).click();await audit('review-dialog');assert(await page.getByRole('button',{name:'Close',exact:true}).isVisible());const headerBox=await page.locator('#detail>.detail-heading').boundingBox(),dialogBox=await page.locator('#detail').boundingBox();assert(headerBox.y<=dialogBox.y+2,'sticky header covers dialog top edge');await page.getByRole('button',{name:'Close',exact:true}).click();
  await page.selectOption('#language-select','ur');await page.getByText(require('../../app/static/translations/catalog.json')['PROJECT OVERVIEW'].ur,{exact:true}).waitFor();await audit('manager-urdu');await page.selectOption('#language-select','en');
  await login('admin1','Admin12345!');await page.locator('#users tr').first().waitFor();await audit('admin');await page.selectOption('#language-select','ur');await page.locator('html[dir=rtl]').waitFor();await audit('admin-urdu');
  assert.deepEqual(errors,[],`${size}: JS errors`);await context.close();console.log(size+': account forms, farmer/photos/history/profile, manager/settings/dialog, admin and Urdu layouts passed');
 }
 fs.writeFileSync(path.join(out,'results.json'),JSON.stringify(results,null,2));console.log(results.length+' rendered layout states checked; controls >=44px, action gaps >=8px, no overlap or page overflow.');
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1)});
