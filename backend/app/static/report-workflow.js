/* Guidance is a view over the existing saved draft and immutable submission queue. */
(() => {
  const el=id=>document.getElementById(id);if(!el('report-guide'))return;
  let guided=true, step=0, invalidating=false;
  try{guided=localStorage.getItem('fieldmrv.form-layout')!=='all';}catch(_){}
  function showStep(value, focus=false){
    step=Math.max(0,Math.min(3,Number(value)||0));refresh();
    if(focus){const panel=document.querySelector(`[data-report-step="${step}"]`);panel?.scrollIntoView({behavior:'smooth',block:'start'});panel?.querySelector('input,select,textarea')?.focus({preventScroll:true});}
  }
  function addSummary(label,value,raw=false){
    const term=document.createElement('dt'),text=document.createElement('dd');term.textContent=label;text.textContent=value||'Not recorded';if(raw)text.translate=false;el('report-summary').append(term,text);
  }
  function refresh(){
    const state=window.fieldMRVOfflineState?.()||{};
    for(const panel of document.querySelectorAll('[data-report-step]'))panel.hidden=guided&&Number(panel.dataset.reportStep)!==step;
    for(const button of document.querySelectorAll('[data-step-target]'))button.setAttribute('aria-current',Number(button.dataset.stepTarget)===step&&guided?'step':'false');
    el('toggle-guide').textContent=guided?'Show all sections':'Use guided steps';
    el('guide-progress').textContent=guided?`Report step ${step+1} of 4`:'All sections are shown. You can switch to guided steps at any time.';
    el('guide-back').hidden=!guided||step===0;el('guide-next').hidden=!guided||step===3;
    el('guide-next').disabled=!state.initialized;el('guide-back').disabled=!state.initialized;
    el('submit').hidden=guided&&step!==3;if(el('queue-report'))el('queue-report').hidden=guided&&step!==3;
    el('report-summary').replaceChildren();
    const project=draft.projects.find(item=>item.id===el('project').value),site=draft.sites[el('project').value]?.find(item=>item.id===el('site').value);
    addSummary('Project',project?.name,true);addSummary('Site',site?.name,true);
    for(const field of project?.requirements.fields||[]){const input=el(field.key);addSummary(field.label,input?.value,true);}
    if(el('batch').value)addSummary('Batch / record reference',el('batch').value,true);
    if(el('notes').value)addSummary('Field notes',el('notes').value,true);
    const config=project?.requirements,photos=Object.values(draft.photos).flat();
    addSummary('Photo evidence',String(photos.length));el('review-blockers').replaceChildren();
    const issues=[];
    if(!project||!site)issues.push('Select a project and site before sending.');
    if([...el('activity-form').querySelectorAll('input:not([type=file]),select,textarea')].some(input=>!input.disabled&&!input.validity.valid))issues.push('Complete all required fields and check the entered values.');
    if(config&&(photos.length<config.min_photos||config.photos.some(category=>!draft.photos[category]?.length)))issues.push('Add all required photo evidence.');
    for(const text of issues){const li=document.createElement('li');li.textContent=text;el('review-blockers').append(li);}
    renderDelivery(state);
  }
  function renderDelivery(state){
    let title,detail='';
    const activeWork=Object.values(draft.photos).some(items=>items.length)||Object.entries(draft.fields).some(([key,value])=>!['project','site'].includes(key)&&value);
    if(!state.initialized){title='Preparing your saved reports.';}
    else if(!state.storage_ok){title='Device saving needs attention.';detail='Export a backup before closing this page. The last successfully saved copy is preserved.';}
    else if(conflict){title='Choose which draft to keep.';detail='Resolve the account draft conflict before sending reports.';}
    else if(sendingReportId){title='Uploading report evidence.';detail='Keep this page open until the server confirms receipt.';}
    else if(draft.pending){title='Report saved on this device; waiting for receipt.';detail=navigator.onLine===false?'Reconnect to send this saved report.':'Retry sending this report. It may already have reached the server; retries keep the same report ID.';}
    else if((draft.queue||[]).length){title='Reports are waiting on this device.';detail='Queued reports have not all been confirmed. Reconnect and use Sync queued reports.';}
    else if(!activeWork&&(draft.receipts||[]).length){title='The server confirmed your last report.';detail='You can open the receipt below or start a new report. Saving a new draft does not submit it.';}
    else{title='Draft saved on this device.';detail='A saved draft has not been submitted. Review and submit when you are ready.';}
    el('delivery-state').textContent=title;el('delivery-detail').textContent=detail;
    el('start-report').hidden=!(draft.receipts||[]).length||!!draft.pending;
    const retry=el('retry-delivery');retry.hidden=!draft.pending;retry.disabled=busy||preparingSubmit||!!conflict||!state.initialized;
    const receipts=el('delivery-receipts');receipts.replaceChildren();
    for(const receipt of (draft.receipts||[]).slice(0,3)){
      const row=document.createElement('p'),link=document.createElement('a'),id=document.createElement('span');
      link.className='correction-link';link.href='/field/reports?report='+encodeURIComponent(receipt.id);link.textContent='Open received report';
      id.translate=false;id.textContent=' · '+receipt.id;row.append(link,id);receipts.append(row);
    }
  }
  el('toggle-guide').onclick=()=>{guided=!guided;try{localStorage.setItem('fieldmrv.form-layout',guided?'guided':'all');}catch(_){}refresh();};
  el('report-guide').addEventListener('click',event=>{const target=event.target.closest('[data-step-target]');if(!target)return;guided=true;showStep(target.dataset.stepTarget,true);});
  el('guide-back').onclick=()=>showStep(step-1,true);
  el('guide-next').onclick=()=>{
    const inputs=[...document.querySelectorAll(`[data-report-step="${step}"] input, [data-report-step="${step}"] select, [data-report-step="${step}"] textarea`)];
    const invalid=inputs.find(input=>!input.disabled&&!input.checkValidity());if(invalid){invalid.reportValidity();return;}
    if(step===2){const config=rules(),photos=Object.values(draft.photos).flat();if(config&&(photos.length<config.min_photos||config.photos.some(category=>!draft.photos[category]?.length))){el('guide-message').textContent='Add all required photo evidence.';return;}}
    el('guide-message').textContent='';showStep(step+1,true);
  };
  el('activity-form').addEventListener('invalid',event=>{
    // Hidden controls must be revealed before native form validation tries to focus them.
    if(!guided||invalidating)return;
    const panel=event.target.closest('[data-report-step]');if(panel){invalidating=true;showStep(panel.dataset.reportStep);setTimeout(()=>{invalidating=false;},0);}
  },true);
  el('activity-form').addEventListener('input',refresh);el('activity-form').addEventListener('change',refresh);
  el('retry-delivery').onclick=()=>submit();
  el('start-report').onclick=()=>{guided=true;showStep(0,true);};
  window.addEventListener('online',refresh);window.addEventListener('offline',refresh);
  window.fieldMRVWorkflow={refresh,showAll(){guided=false;refresh();},beforeSubmit(){if(guided&&step!==3&&!draft.pending){showStep(3,true);return false;}return true;}};
  refresh();
})();
