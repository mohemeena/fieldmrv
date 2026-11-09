const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync('backend/app/static/field.js', 'utf8');
const shellCache = fs.readFileSync('backend/app/static/sw.js', 'utf8').match(/const CACHE = '([^']+)'/)[1];
const tick = () => new Promise(resolve => setImmediate(resolve));
function harness(saved, network) {
  const elements = new Map();
  class Element {
    constructor() { this.value = ''; this.children = []; this.listeners = {}; this.type = ''; }
    set id(value) { this._id = value; elements.set(value, this); }
    get id() { return this._id; }
    append(...items) { this.children.push(...items); }
    replaceChildren(...items) { this.children = items; }
    addEventListener(name, fn) { this.listeners[name] = fn; }
    reportValidity() { return true; }
    click() {}
    setAttribute(name, value) { this[name] = value; }
  }
  for (const id of ['project', 'site', 'batch', 'notes', 'message', 'project-fields', 'photo-fields', 'evidence-help', 'capture-location', 'submit', 'activity-form', 'save-draft', 'export-backup', 'import-backup', 'fields', 'location-status', 'sync-status', 'draft-conflict', 'use-server-draft', 'keep-device-draft', 'clear-draft']) { const e = new Element(); e.id = id; e.dataset = {}; }
  let persisted = structuredClone(saved);
  const db = {transaction() {
    const tx = {objectStore() { return {
      get() { const req = {result: structuredClone(persisted)}; queueMicrotask(() => tx.oncomplete()); return req; },
      put(value) { persisted = structuredClone(value); const req = {}; queueMicrotask(() => tx.oncomplete()); return req; }
    }; }}; return tx;
  }};
  let cloud = {revision: 0, draft: null}, uuidCounter = 0;
  const context = vm.createContext({
    document: {getElementById: id => elements.get(id), querySelector: () => ({content: 'worker'}), createElement: () => new Element(), querySelectorAll: () => [...elements.values()].filter(e => ['project', 'site', 'batch', 'notes', 'quantity_kg', 'production_date', 'feedstock', 'method'].includes(e.id))},
    indexedDB: {open() { const req = {result: db}; queueMicrotask(() => req.onsuccess()); return req; }},
    localStorage: {getItem: () => null, setItem() {}},
    window: {addEventListener() {}}, navigator: {},
    fetch: async (path, options) => {
      if (path === '/draft' && !network.drafts) {
        if (options?.method === 'PUT') { const body = JSON.parse(options.body); cloud = {revision: cloud.revision + 1, draft: body.draft}; }
        return {ok: true, json: async () => structuredClone(cloud)};
      }
      const response = await network(path, options);
      if (path.startsWith('/activities/') && response.ok && !network.drafts) cloud = {revision: cloud.revision + 1, draft: null};
      return response;
    }, AbortSignal, crypto: {randomUUID: () => `device-uuid-${++uuidCounter}`},
    Option: function(name, value) { this.name = name; this.value = value; }, setTimeout: () => 0, clearTimeout() {}, setInterval() {}, URL, Blob, console
  });
  vm.runInContext(source, context);
  return {context, elements, persisted: () => persisted, run: code => vm.runInContext(code, context)};
}
function draft() {
  return {fields: {project: 'p', site: 's', quantity_kg: '50', feedstock: 'Corn', method: 'Kiln', production_date: '2026-10-01'}, locationData: {captured_lat: 0, captured_lng: 0},
    projects: [{id: 'p', name: 'P', requirements: {activity_type: 'biochar_production', fields: [{key: 'quantity_kg', kind: 'number', label: 'Quantity'}, {key: 'feedstock', kind: 'text', label: 'Feedstock'}, {key: 'method', kind: 'text', label: 'Method'}, {key: 'production_date', kind: 'date', label: 'Date'}], required_fields: [], photos: ['production', 'finished_biochar'], min_photos: 2}}],
    sites: {p: [{id: 's', name: 'S'}]}, photos: {production: [{category: 'production', base64: 'a', content_type: 'image/png'}], finished_biochar: [{category: 'finished_biochar', base64: 'b', content_type: 'image/png'}]}, pending: null};
}
async function ready(h) { for (let i = 0; i < 5; i++) await tick(); }
test('offline reload restores fields, GPS, and photos; submission persists before network failure', async () => {
  const h = harness(draft(), async () => { throw new Error('Disconnected'); }); await ready(h);
  assert.equal(h.elements.get('quantity_kg').value, '50');
  assert.equal(h.elements.get('fields').disabled, false);
  await h.run('submit()');
  assert.match(h.persisted().pending.id, /^device-uuid-/);
  assert.equal(h.persisted().pending.body.photos.length, 2);
  const reload = harness(h.persisted(), async () => { throw new Error('Disconnected'); }); await ready(reload);
  assert.equal(reload.elements.get('quantity_kg').disabled, true);
  assert.equal(reload.persisted().pending.id, h.persisted().pending.id);
});
test('lost server response and retry send identical UUID and evidence', async () => {
  const requests = []; let loseResponse = true;
  const network = async (url, options) => {
    const json = body => ({ok: true, json: async () => body});
    if (url === '/auth/me') return json({id: 'worker', csrf_token: 'fresh'});
    if (url === '/projects') return json(draft().projects);
    if (url.includes('/sites')) return json(draft().sites.p);
    requests.push({url, body: options.body});
    if (loseResponse) throw new Error('Connection interrupted after commit');
    return json({id: 'device-uuid', project_id: 'p', site_id: 's'});
  };
  const h = harness(draft(), network); await ready(h); await h.run('submit()');
  assert.ok(h.persisted().pending);
  loseResponse = false; await h.run('submit()');
  assert.deepEqual(requests[0], requests[1]);
  assert.equal(h.persisted().pending, null);
  assert.deepEqual(h.persisted().photos, {});
});
test('photo verification permits submission without browser GPS and preserves photos', async () => {
  const saved = draft(); saved.locationData = {};
  const h = harness(saved, async () => { throw new Error('Offline'); }); await ready(h); await h.run('submit()');
  assert.ok(h.persisted().pending);
  assert.equal(Object.hasOwn(h.persisted().pending.body, 'captured_lat'), false);
  assert.equal(h.persisted().photos.production.length, 1);
});
test('server validation rejection unlocks saved draft for correction', async () => {
  const h = harness(draft(), async url => ({ok: !url.includes('/activities/'), status: 400, json: async () => url === '/auth/me' ? {id: 'worker', csrf_token: 'fresh'} : url === '/projects' ? draft().projects : url.includes('/sites') ? draft().sites.p : {error: 'quantity invalid'}}));
  await ready(h); await h.run('submit()');
  assert.equal(h.persisted().pending, null);
  assert.equal(h.elements.get('quantity_kg').disabled, false);
  assert.equal(h.persisted().photos.production.length, 1);
});

test('restores an exported backup including photos while offline', async () => {
  const saved = draft(); saved.photos = {};
  const h = harness(saved, async () => { throw new Error('Offline'); }); await ready(h);
  const input = h.elements.get('import-backup');
  input.files = [{size: 100, text: async () => JSON.stringify({version: 1, user: 'worker', draft: draft()})}];
  await input.listeners.change({target: input});
  assert.equal(h.persisted().photos.production.length, 1);
});
test('prevents restoring another account backup', async () => {
  const h = harness(draft(), async () => { throw new Error('Offline'); }); await ready(h);
  const input = h.elements.get('import-backup');
  input.files = [{size: 100, text: async () => JSON.stringify({version: 1, user: 'other', draft: draft()})}];
  await input.listeners.change({target: input});
  assert.match(h.elements.get('message').textContent, /signed-in account/);
});

test('service worker serves a neutral offline shell without caching authenticated pages or APIs', async () => {
  const handlers = {}, fetched = [], cached = [], removed = [];
  const context = vm.createContext({
    self: {location: {origin: 'https://field.example'}, addEventListener: (name, fn) => { handlers[name] = fn; }, skipWaiting() {}, clients: {claim() {}}},
    caches: {open: async name => ({addAll: async urls => cached.push(...urls), match: async url => ({shell:url,cache:name})}),
      keys:async()=>['fieldmrv-shell-v8',shellCache,'unrelated-cache'],delete:async name=>removed.push(name)},
    fetch: async request => { fetched.push(request); throw new Error('Offline'); }, URL
  });
  vm.runInContext(fs.readFileSync('backend/app/static/sw.js', 'utf8'), context);
  let install; handlers.install({waitUntil: promise => { install = promise; }}); await install;
  assert.ok(cached.includes('/static/offline.html'));
  assert.ok(!cached.includes('/field'));
  let activate;handlers.activate({waitUntil:promise=>{activate=promise;}});await activate;
  assert.deepEqual(removed,['fieldmrv-shell-v8']);
  let fallback; handlers.fetch({request: {url: 'https://field.example/field', method: 'GET', mode: 'navigate'}, respondWith: promise => { fallback = promise; }});
  const offline=await fallback;assert.equal(offline.shell, '/static/offline.html');
  assert.equal(offline.cache,shellCache);
  let intercepted = false;
  handlers.fetch({request: {url: 'https://field.example/auth/me', method: 'GET'}, respondWith: () => { intercepted = true; }});
  handlers.fetch({request: {url: 'https://field.example/activities/id', method: 'PUT'}, respondWith: () => { intercepted = true; }});
  assert.equal(intercepted, false);
});

function cloudNetwork(initial = {revision: 0, draft: null}) {
  let cloud = structuredClone(initial), lastMutation = null;
  const calls = [];
  const network = async (url, options) => {
    const json = (body, status = 200) => ({ok: status < 400, status, json: async () => structuredClone(body)});
    if (url === '/auth/me') return json({id: 'worker', csrf_token: 'fresh'});
    if (url === '/projects') return json(draft().projects);
    if (url.includes('/sites')) return json(draft().sites.p);
    if (url === '/draft') {
      if (options?.method === 'PUT') {
        const body = JSON.parse(options.body); calls.push(body);
        if (body.mutation_id === lastMutation) return json(cloud);
        if (body.revision !== cloud.revision) return json({...cloud, error: 'Changed on another device'}, 409);
        lastMutation = body.mutation_id; cloud = {revision: cloud.revision + 1, draft: body.draft};
      }
      return json(cloud);
    }
    throw new Error(`Unexpected request: ${url}`);
  };
  network.drafts = true; network.cloud = () => cloud; network.calls = calls;
  return network;
}
function accountPayload() {
  const saved = draft(); return {fields: saved.fields, photos: saved.photos, locationData: saved.locationData, pending: null};
}
test('new device automatically restores account fields, GPS and photos without a file', async () => {
  const network = cloudNetwork({revision: 3, draft: accountPayload()});
  const h = harness(null, network); await ready(h);
  assert.equal(h.elements.get('feedstock').value, 'Corn');
  assert.equal(h.persisted().photos.production.length, 1);
  assert.equal(h.persisted().locationData.captured_lat, 0);
  assert.equal(h.persisted()._sync.revision, 3);
  assert.match(h.elements.get('sync-status').textContent, /restored/);
});
test('offline edits sync to account after connection returns', async () => {
  const server = cloudNetwork(); let offline = true;
  const network = async (...args) => { if (offline) throw new Error('Offline'); return server(...args); }; network.drafts = true;
  const h = harness(draft(), network); await ready(h);
  h.elements.get('feedstock').value = 'Rice'; await h.run('collect(); saveDraft()');
  assert.equal(server.cloud().draft, null);
  offline = false; assert.equal(await h.run('syncDraft()'), true);
  assert.equal(server.cloud().draft.fields.feedstock, 'Rice');
  assert.equal(h.persisted()._sync.dirty, false);
  assert.match(h.elements.get('sync-status').textContent, /Saved to your account/);
});
test('a newer device draft causes a conflict and preserves the local copy until chosen', async () => {
  const remote = accountPayload(); remote.fields.feedstock = 'Website rice';
  const network = cloudNetwork({revision: 2, draft: remote});
  const h = harness(draft(), network); await ready(h);
  assert.equal(h.persisted().fields.feedstock, 'Corn');
  assert.equal(h.elements.get('draft-conflict').hidden, false);
  await h.elements.get('use-server-draft').listeners.click();
  assert.equal(h.elements.get('feedstock').value, 'Website rice');
  assert.equal(h.persisted()._sync.dirty, false);
});
test('choosing the device draft resolves a conflict with a revision-checked save', async () => {
  const remote = accountPayload(); remote.fields.feedstock = 'Remote';
  const network = cloudNetwork({revision: 2, draft: remote});
  const h = harness(draft(), network); await ready(h);
  await h.elements.get('keep-device-draft').listeners.click();
  assert.equal(network.cloud().draft.fields.feedstock, 'Corn');
  assert.equal(network.calls.at(-1).revision, 2);
  assert.equal(h.persisted()._sync.dirty, false);
});
test('lost draft-save acknowledgement retries the same mutation without a conflict', async () => {
  const server = cloudNetwork(); let lose = true;
  const network = async (url, options) => {
    const response = await server(url, options);
    if (url === '/draft' && options?.method === 'PUT' && lose) { lose = false; throw new Error('Acknowledgement lost'); }
    return response;
  }; network.drafts = true;
  const h = harness(draft(), network); await ready(h);
  assert.ok(h.persisted()._sync.mutation);
  assert.equal(await h.run('syncDraft()'), true);
  assert.deepEqual(server.calls[0], server.calls[1]);
  assert.equal(h.persisted()._sync.dirty, false);
});
test('further edits use a new mutation and replace the account draft', async () => {
  const network = cloudNetwork(); const h = harness(draft(), network); await ready(h);
  h.elements.get('feedstock').value = 'Changed'; await h.run('collect(); saveDraft()');
  assert.equal(await h.run('syncDraft()'), true);
  assert.equal(network.cloud().draft.fields.feedstock, 'Changed');
  assert.notEqual(network.calls[0].mutation_id, network.calls.at(-1).mutation_id);
});
test('edits during an upload are saved in the next revision', async () => {
  const server = cloudNetwork(); let release, paused = false;
  const network = async (url, options) => {
    if (url === '/draft' && options?.method === 'PUT' && !paused) {
      paused = true; await new Promise(resolve => { release = resolve; });
    }
    return server(url, options);
  }; network.drafts = true;
  const h = harness(draft(), network); await tick(); await tick();
  assert.ok(release);
  h.elements.get('feedstock').value = 'Edited during upload'; await h.run('collect(); saveDraft()');
  release(); await ready(h);
  assert.equal(server.cloud().draft.fields.feedstock, 'Edited during upload');
  assert.equal(h.persisted()._sync.dirty, false);
  assert.equal(server.calls.length, 2);
});
test('draft validation failure unlocks pending submission for correction', async () => {
  const server = cloudNetwork(); let reject = false;
  const network = async (url, options) => {
    if (url === '/draft' && options?.method === 'PUT' && reject) return {ok: false, status: 400, json: async () => ({error: 'Invalid required evidence'})};
    return server(url, options);
  }; network.drafts = true;
  const h = harness(draft(), network); await ready(h); reject = true;
  await h.run('submit()');
  assert.equal(h.persisted().pending, null);
  assert.equal(h.elements.get('feedstock').disabled, false);
  assert.match(h.elements.get('message').textContent, /Correct/);
});
test('optional numeric fields stay empty rather than submitting zero', async () => {
  const saved = draft(); saved.fields.quantity_kg = '';
  saved.projects[0].requirements.required_fields = ['feedstock'];
  const h = harness(saved, async () => { throw new Error('Disconnected'); }); await ready(h);
  assert.equal(h.elements.get('quantity_kg').required, false);
  assert.equal(h.elements.get('feedstock').required, true);
  await h.run('submit()');
  assert.equal(Object.hasOwn(h.persisted().pending.body.data, 'quantity_kg'), false);
});
test('refreshing changed project fields removes obsolete draft fields', async () => {
  const saved = draft();
  saved.projects[0].requirements.fields = saved.projects[0].requirements.fields.filter(f => f.key !== 'method');
  const h = harness(saved, async () => { throw new Error('Disconnected'); }); await ready(h);
  await h.run('saveDraft(false)');
  assert.equal(Object.hasOwn(h.persisted().fields, 'method'), false);
  assert.equal(h.persisted().fields.feedstock, 'Corn');
});
test('adding and replacing photos preserves other categories through offline reload', async () => {
  const h=harness(draft(),async()=>{throw new Error('Offline')}); await ready(h);
  await h.run("changePhotos('production', [...draft.photos.production, {category:'production',content_type:'image/jpeg',base64:'c'}])");
  assert.equal(h.persisted().photos.production.length,2);
  await h.run("changePhotos('production', [{category:'production',content_type:'image/jpeg',base64:'replacement'}, draft.photos.production[1]])");
  const restored=harness(h.persisted(),async()=>{throw new Error('Offline')}); await ready(restored);
  assert.equal(restored.persisted().photos.production[0].base64,'replacement');
  assert.equal(restored.persisted().photos.finished_biochar[0].base64,'b');
});
test('removing a photo persists the removal without clearing another category', async () => {
  const h=harness(draft(),async()=>{throw new Error('Offline')}); await ready(h);
  await h.run("changePhotos('production', [])");
  assert.equal(h.persisted().photos.production.length,0);
  assert.equal(h.persisted().photos.finished_biochar.length,1);
  await h.run('submit()');
  assert.equal(h.persisted().pending,null);
  assert.match(h.elements.get('message').textContent,/required photo/);
});
test('duplicate and excessive photo choices preserve the saved evidence', async () => {
  const h=harness(draft(),async()=>{throw new Error('Offline')}); await ready(h);
  await assert.rejects(h.run("changePhotos('production', [draft.photos.finished_biochar[0]])"),/already attached/);
  await assert.rejects(h.run("changePhotos('production', Array.from({length:8},(_,i)=>({category:'production',content_type:'image/jpeg',base64:'photo-'+i})))"),/at most 8/);
  assert.equal(h.persisted().photos.production[0].base64,'a');
  assert.equal(h.persisted().photos.finished_biochar[0].base64,'b');
});
test('stale correction refreshes review revision while preserving edits and photos', async () => {
  const saved=draft(); saved.fields.correction_of='original-report'; saved.fields.correction_revision='0';
  const json=body=>({ok:true,json:async()=>body});
  const h=harness(saved, async url=> {
    if(url==='/auth/me') return json({id:'worker',csrf_token:'test'});
    if(url==='/projects') return json(saved.projects);
    if(url.includes('/sites')) return json(saved.sites.p);
    if(url==='/activities/original-report/correction') return json({correction_revision:2});
    return {ok:false,status:409,json:async()=>({error:'Report changed'})};
  });
  await ready(h); await h.run('submit()');
  assert.equal(h.persisted().pending,null);
  assert.equal(h.persisted().fields.correction_revision,'2');
  assert.equal(h.persisted().fields.quantity_kg,'50');
  assert.equal(h.persisted().photos.production[0].base64,'a');
  assert.match(h.elements.get('message').textContent,/edits and photos are preserved/);
});
test('restoring a large pending backup rehydrates photo bytes for the same immutable request', async () => {
  const empty=draft(); empty.fields={project:'p',site:'s'};empty.photos={};
  const h=harness(empty,async()=>{throw new Error('Offline')});await ready(h);
  const backup=draft();backup.pending={id:'original-request-id',body:{project_id:'p',site_id:'s',data:{quantity_kg:50}}};
  const input=h.elements.get('import-backup');input.files=[{size:60*1024*1024,text:async()=>JSON.stringify({version:1,user:'worker',draft:backup})}];
  await input.listeners.change({target:input});
  assert.equal(h.persisted().pending.id,'original-request-id');
  assert.equal(h.persisted().pending.body.photos.length,2);
  assert.equal(h.persisted().pending.body.photos[0].base64,'a');
});
test('multiple offline reports retain separate IDs and survive reload with the active draft', async () => {
  const h=harness(draft(),async()=>{throw new Error('Offline')});await ready(h);
  await h.run('navigator.onLine=false; queueCurrent()');
  assert.equal(h.persisted().queue.length,1);const first=h.persisted().queue[0];assert.equal(first.body.data.quantity_kg,50);
  await h.run("draft.fields={project:'p',site:'s',quantity_kg:'75',feedstock:'Oak',method:'Kiln',production_date:'2026-10-01'};draft.photos={production:[{category:'production',content_type:'image/png',base64:'c'}],finished_biochar:[{category:'finished_biochar',content_type:'image/png',base64:'d'}]};render();");
  await h.run('queueCurrent()');assert.equal(h.persisted().queue.length,2);
  assert.notEqual(h.persisted().queue[0].id,h.persisted().queue[1].id);
  assert.equal(h.persisted().queue[1].body.data.quantity_kg,75);
  const restored=harness(h.persisted(),async()=>{throw new Error('Offline')});await ready(restored);
  assert.equal(restored.persisted().queue.length,2);assert.equal(restored.persisted().queue[0].id,first.id);
});
test('queue reconnect only removes confirmed reports and preserves the UUID after a lost response', async () => {
  const saved=draft();saved.fields={project:'p',site:'s'};saved.photos={};
  const record={id:'queued-original-uuid',state:'waiting',body:{project_id:'p',site_id:'s',data:{quantity_kg:50},photos:[]}};saved.queue=[record];
  let acknowledge=false;const sent=[];
  const json=body=>({ok:true,json:async()=>body});
  const h=harness(saved,async(url,options)=>{
    if(url==='/auth/me')return json({id:'worker',csrf_token:'test'});
    if(url==='/projects')return json(saved.projects);
    if(url.includes('/sites'))return json(saved.sites.p);
    sent.push(options.body);if(!acknowledge)throw new Error('Response lost');return json({id:record.id});
  });await ready(h);await h.run('flushQueue()');assert.equal(h.persisted().queue.length,1);
  acknowledge=true;await h.run('flushQueue()');assert.equal(h.persisted().queue.length,0);
  assert.equal(sent[0],sent[sent.length-1]);
});
test('invalid queued reports pause for editing while another queued report can still sync', async () => {
  const saved=draft();saved.fields={project:'p',site:'s'};saved.photos={};saved.queue=[
    {id:'bad',state:'waiting',body:{project_id:'p',site_id:'s',photos:[],data:{quantity_kg:0}}},
    {id:'good',state:'waiting',body:{project_id:'p',site_id:'s',photos:[],data:{quantity_kg:10}}}];
  const json=body=>({ok:true,json:async()=>body});
  const h=harness(saved,async url=>{
    if(url==='/auth/me')return json({id:'worker',csrf_token:'test'});
    if(url==='/projects')return json(saved.projects);
    if(url.includes('/sites'))return json(saved.sites.p);
    if(url==='/activities/bad')return {ok:false,status:400,json:async()=>({error:'Quantity must be positive'})};
    return json({id:'good'});
  });await ready(h);await h.run('flushQueue()');
  assert.equal(h.persisted().queue.length,1);assert.equal(h.persisted().queue[0].id,'bad');
  assert.equal(h.persisted().queue[0].state,'needs_changes');
});

 test('local HTTP creates valid draft UUIDs without crypto.randomUUID', async () => {
  const h = harness(draft(), async () => { throw new Error('Disconnected'); });
  await ready(h);
  h.context.crypto.randomUUID = undefined;
  h.context.crypto.getRandomValues = require('node:crypto').webcrypto.getRandomValues.bind(require('node:crypto').webcrypto);
  const ids = Array.from({length: 50}, () => h.run('draftUUID()'));
  assert.equal(new Set(ids).size, 50);
  for (const id of ids) assert.match(id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  await h.run('saveDraft()');
  assert.doesNotMatch(h.elements.get('sync-status').textContent || '', /randomUUID/);
});

test('photo storage pressure rejects additions without changing saved evidence', async () => {
  const h = harness(draft(), async () => { throw new Error('Disconnected'); }); await ready(h);
  h.context.navigator.storage = {estimate: async () => ({quota: 1000, usage: 990})};
  const before = h.persisted();
  await assert.rejects(h.run("changePhotos('production', [{category:'production',base64:'longer-evidence'}])"), /Not enough device storage/);
  assert.deepEqual(h.persisted(), before);
  await h.run("changePhotos('production', [])");
  assert.equal(h.persisted().photos.production.length, 0);
});

test('photo storage estimates are optional and device limit includes queued evidence', async () => {
  const h = harness(draft(), async () => { throw new Error('Disconnected'); }); await ready(h);
  await h.run("photoCapacity({...draft.photos, production:[{base64:'larger'}]})");
  await assert.rejects(h.run("photoCapacity({production:[{base64:'a'.repeat(64*1024*1024+1)}]})"), /Device photo limit reached/);
  const total = h.run("draft.queue=[{body:{photos:[{base64:'1234567890'}]}}];devicePhotoBytes()");
  assert.equal(total, 12);
});

test('server receipts survive account draft refresh and keep only confirmed report IDs',async()=>{
 const network=async(url,options)=>{
  const json=body=>({ok:true,json:async()=>body});
  if(url==='/auth/me')return json({id:'worker',csrf_token:'fresh'});
  if(url==='/projects')return json(draft().projects);
  if(url.includes('/sites'))return json(draft().sites.p);
  if(url.startsWith('/activities/')&&options?.method==='PUT')return json({id:url.split('/').pop(),project_id:'p',site_id:'s'});
  throw Error('Unexpected request');
 };
 const h=harness(draft(),network);await ready(h);await h.run('submit()');
 const receipt=h.persisted().receipts?.[0];assert(receipt?.id);
 assert.equal(h.persisted().fields.project,'p');assert.equal(h.persisted().fields.site,'s');
 const id=receipt.id;h.run("applyRemote({revision:99,draft:null})");
 assert.equal(h.run('draft.receipts[0].id'),id);
 const offline=harness(h.persisted(),async()=>{throw new Error('Disconnected')});await ready(offline);
 assert.equal(offline.persisted().receipts[0].id,id);
});

test('HEIC and HEIF files are accepted by signature without rewriting their contents',async()=>{
 const h=harness(draft(),async()=>{throw Error('Disconnected')});await ready(h);
 const bytes=new Uint8Array([0,0,0,24,102,116,121,112,104,101,105,99,0,0,0,0,104,101,105,99,109,105,102,49]);
 h.context.heicFile={size:40,type:'',name:'camera.HEIC',slice:()=>({arrayBuffer:async()=>bytes.buffer})};
 h.context.FileReader=class{readAsDataURL(){this.result='data:image/heic;base64,original-file-bytes';this.onload();}};
 const result=await h.run("readPhoto(heicFile,'production')");
 assert.equal(result.content_type,'image/heic');assert.equal(result.base64,'original-file-bytes');
 assert(h.run('PHOTO_ACCEPT').includes('.heic'));assert(h.run('PHOTO_ACCEPT').includes('.heif'));
});
