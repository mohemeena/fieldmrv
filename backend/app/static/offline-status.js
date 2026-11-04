/* Readiness is based on saved data and the actual cached shell, not navigator.onLine. */
(() => {
  const el=id=>document.getElementById(id);if(!el('offline-readiness'))return;
  const cacheName='fieldmrv-shell-v11';
  const assets=['/static/offline.html','/static/field.js','/static/field.css','/static/field-v11.css','/static/languages.js','/static/offline-status.js'];
  let shell=false, checking=false;
  function text(id,value){const node=el(id);if(node&&node.textContent!==value)node.textContent=value;}
  function render(){
    const state=window.fieldMRVOfflineState?.()||{};
    const ready=!!(shell&&state.initialized&&state.storage_ok&&state.catalog_ok);
    el('offline-readiness').dataset.ready=String(ready);
    text('offline-ready-title',ready?'Ready for offline collection':'Offline setup incomplete');
    text('offline-shell',shell?'App files saved':'Open online to save app files');
    text('offline-catalog',state.catalog_ok?'Selected project and site saved':'Choose a project and site while online');
    text('offline-storage',state.storage_ok?'Device saving works':'Device saving has not been verified');
    text('offline-pending',`${state.pending_count||0} reports waiting on this device`);
    const time=el('offline-last-sync');
    if(state.last_sync){time.dateTime=state.last_sync;time.translate=false;text('offline-last-sync',new Date(state.last_sync).toLocaleString(document.documentElement.lang));}
    else text('offline-last-sync','Not synced yet');
    text('offline-sync-warning',state.conflict?'Resolve the draft conflict before syncing':state.dirty?'Latest changes have not reached your account':'');
    el('offline-ready-title').setAttribute('role','status');
  }
  async function check(){
    if(checking)return;checking=true;
    try{
      shell=false;
      if(window.isSecureContext&&navigator.serviceWorker?.controller&&'caches' in window&&await caches.has(cacheName)){
        const cache=await caches.open(cacheName);shell=(await Promise.all(assets.map(path=>cache.match(path)))).every(Boolean);
      }
    }catch(_){shell=false;}finally{checking=false;render();}
  }
  el('check-offline').onclick=check;
  window.addEventListener('online',check);window.addEventListener('offline',check);
  navigator.serviceWorker?.addEventListener('controllerchange',check);
  document.addEventListener('change',render);window.addEventListener('focus',check);
  setInterval(check,5000);check();
})();
