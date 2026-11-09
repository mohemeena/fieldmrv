/* Display server-generated UI translations. Report contents are never sent for translation. */
(() => {
  const locales={en:'English',es:'Español',fr:'Français',hi:'हिन्दी',ur:'اردو',bn:'বাংলা',ta:'தமிழ்',te:'తెలుగు',ne:'नेपाली'};
  const dictionary={};
  let language='en';try{language=localStorage.getItem('fieldmrv.language')||'en';}catch(_){}if(!locales[language])language='en';
  const originals=new WeakMap(), attributes=new WeakMap(), sourceTitle=document.title;
  let translator=FieldMRVTranslationCore.createTranslator(dictionary,language);
  const t=(text,values)=>translator(text,values);
  const excluded='script,style,code,pre,textarea,[translate="no"],.brand,#language-select,#site option:not([value=""]),#project option:not([value=""]),#location-site option:not([value=""]),#person option,dd';
  function translateNode(node){
    if(node.nodeType===Node.TEXT_NODE){
      if(!node.parentElement||node.parentElement.closest(excluded))return;
      const current=node.textContent,old=originals.get(node),source=old&&current===old.rendered?old.source:current;
      const trimmed=source.trim(),rendered=trimmed?source.replace(trimmed,t(trimmed)):source;
      originals.set(node,{source,rendered});if(current!==rendered)node.textContent=rendered;
    }else if(node.nodeType===Node.ELEMENT_NODE&&!node.matches(excluded)){
      for(const attr of ['placeholder','aria-label','title','data-label'])if(node.hasAttribute(attr)){
        const records=attributes.get(node)||{},current=node.getAttribute(attr),old=records[attr],source=old&&current===old.rendered?old.source:current,rendered=t(source);
        records[attr]={source,rendered};attributes.set(node,records);if(current!==rendered)node.setAttribute(attr,rendered);
      }
      for(const child of [...node.childNodes])translateNode(child);
    }
  }
  let observer;
  function apply(){observer?.disconnect();document.documentElement.lang=language;document.documentElement.dir=language==='ur'?'rtl':'ltr';translateNode(document.body);document.title=t(sourceTitle);observer?.observe(document.body,{childList:true,characterData:true,subtree:true});}
  window.FieldMRVLanguage={t,set(code){if(!locales[code])return;language=code;translator=FieldMRVTranslationCore.createTranslator(dictionary,language);try{localStorage.setItem('fieldmrv.language',code);}catch(_){}const picker=document.getElementById('language-select');if(picker)picker.value=code;apply();},get:()=>language,locales};
  const header=document.querySelector('header');if(header){
    const controls=document.createElement('div');controls.className='language-controls';
    if(document.querySelector('meta[name=csrf-token]')&&!['/login','/forgot-password'].includes(location.pathname)&&!location.pathname.startsWith('/reset-password/')&&!location.pathname.startsWith('/signup/')){const a=document.createElement('a');a.href='/people';a.textContent='People & profiles';controls.append(a);}
    const label=document.createElement('label');label.textContent='Language';const select=document.createElement('select');select.id='language-select';select.setAttribute('aria-label','Language');select.translate=false;
    select.append(...Object.entries(locales).map(([code,name])=>new Option(name,code)));select.value=language;select.onchange=()=>window.FieldMRVLanguage.set(select.value);label.append(select);controls.append(label);header.append(controls);
  }
  let scheduled=false;observer=new MutationObserver(()=>{if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;apply();});}});apply();
  fetch('/static/translations/catalog.json', {cache:'no-cache'}).then(response=>{
    if(!response.ok)throw Error('Translation catalog unavailable');return response.json();
  }).then(catalog=>{Object.assign(dictionary,catalog);translator=FieldMRVTranslationCore.createTranslator(dictionary,language);apply();}).catch(()=>{
    // The service worker supplies the catalog offline after setup.
    const notice=document.createElement('p');notice.className='translation-notice';notice.setAttribute('role','status');
    notice.textContent='Translations unavailable. Reconnect and reload to restore your selected language.';
    if(language!=='en')document.querySelector('main')?.prepend(notice);
  });
})();
