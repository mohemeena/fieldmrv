/* Persist the complete immutable request before attempting network delivery. */
const $ = id => document.getElementById(id);
// getRandomValues remains available on local HTTP; randomUUID requires HTTPS.
function draftUUID() {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
}
let user = document.querySelector('meta[name=user-id]').content || localStorage.getItem('fieldmrv:active-user');
let draft = {fields: {}, locationData: {}, photos: {}, pending: null, projects: [], sites: {}, queue: [], uploads: {}}, busy = false;
let resumableSupported = false, queueFlight = null, queueing = false, preparingSubmit = false, renderedProjectId = '';
const database = new Promise((resolve, reject) => {
  const req = indexedDB.open('fieldmrv-evidence', 1);
  req.onupgradeneeded = () => req.result.createObjectStore('drafts');
  req.onsuccess = () => resolve(req.result); req.onerror = () => reject(req.error);
});
async function storage(mode, value) {
  const db = await database;
  return new Promise((resolve, reject) => {
    const tx = db.transaction('drafts', mode), store = tx.objectStore('drafts');
    const req = mode === 'readonly' ? store.get(user) : store.put(value, user);
    tx.oncomplete = () => resolve(req.result); tx.onerror = () => reject(tx.error); tx.onabort = () => reject(tx.error);
  });
}
function message(text, kind = '') { $('message').textContent = text; $('message').dataset.kind = kind; }
let initialized = false, syncTimer = null, syncFlight = null, conflict = null, syncFailure = null, deviceSaveHealthy = false;
window.fieldMRVOfflineState = () => ({initialized, storage_ok:deviceSaveHealthy,
  catalog_ok:!!draft.projects.find(p=>p.id===$('project').value)&&!!draft.sites[$('project').value]?.some(s=>s.id===$('site').value),
  pending_count:(draft.queue||[]).length+(draft.pending?1:0), last_sync:syncMeta().last_synced_at||null,
  conflict:!!conflict, dirty:!!syncMeta().dirty});
function syncMeta() { return draft._sync ||= {revision: 0, dirty: false, generation: 0, mutation: null}; }
function syncStatus(text) { $('sync-status').textContent = text; }
async function saveDraft(changed = true) {
  if (changed) { const meta = syncMeta(); meta.dirty = true; meta.generation++; }
  try {
    await storage('readwrite', draft);
    deviceSaveHealthy = true;
    window.fieldMRVWorkflow?.refresh();
    if (changed && initialized) {
      syncStatus('Saved on this device · waiting to save to your account');
      clearTimeout(syncTimer); syncTimer = setTimeout(() => syncDraft(), 1000);
    }
    return true;
  } catch (error) { deviceSaveHealthy = false; message(error?.name === 'QuotaExceededError' ? 'Device storage is full. Your last saved draft is preserved. Export a backup before closing this page, then free space or sync waiting reports.' : 'Device storage failed. Export a backup before closing this page.', 'error'); return false; }
}
function payload() {
  const result = JSON.parse(JSON.stringify({fields: draft.fields, locationData: draft.locationData, photos: draft.photos, pending: draft.pending, ...(draft.record_id ? {record_id: draft.record_id} : {})}));
  if (result.pending) delete result.pending.body.photos; // Send photo bytes once.
  return result;
}
function showConflict(remote) {
  conflict = remote; $('draft-conflict').hidden = false;
  syncStatus('Another device changed your account draft. Choose which draft to keep.');
  lock();
}
function applyRemote(remote) {
  const catalog = {projects: draft.projects, sites: draft.sites, queue: draft.queue || [], uploads: draft.uploads || {}, receipts: draft.receipts || []};
  if (remote.draft?.pending) remote.draft.pending.body.photos = Object.values(remote.draft.photos).flat();
  draft = {...(remote.draft || {fields: {}, locationData: {}, photos: {}, pending: null}), ...catalog,
    record_id: remote.draft?.record_id || draftUUID(),
    _sync: {revision: remote.revision, dirty: false, generation: 0, mutation: null, last_synced_at:new Date().toISOString()}};
}
async function syncDraft() {
  if (!initialized || conflict || queueFlight || busy && draft.pending && resumableSupported) return false;
  if (syncFlight) return syncFlight;
  syncFailure = null;
  syncFlight = (async () => {
    try {
      const me = await api('/auth/me');
      if (me.id !== user) throw new Error('Sign in with the account that owns this draft.');
      while (syncMeta().dirty || syncMeta().mutation) {
        const meta = syncMeta();
        if (!meta.mutation) {
          meta.mutation = {id: draftUUID(), revision: meta.revision, generation: meta.generation, draft: payload()};
          if (!await saveDraft(false)) return false;
        }
        const sent = meta.mutation;
        syncStatus('Saving draft and photos to your account…');
        const remote = await api('/draft', {method: 'PUT', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': me.csrf_token},
          body: JSON.stringify({revision: sent.revision, mutation_id: sent.id, draft: sent.draft})});
        meta.revision = remote.revision; meta.mutation = null; meta.dirty = meta.generation !== sent.generation;
        meta.last_synced_at = new Date().toISOString();
        if (!await saveDraft(false)) return false;
      }
      syncStatus('Saved to your account · available on your other devices'); return true;
    } catch (error) {
      syncFailure = error;
      if ([400, 413].includes(error.status)) { syncMeta().mutation = null; await saveDraft(false); }
      if (error.status === 409) showConflict(error.body);
      else syncStatus(`Saved on this device only · ${error.status === 401 ? 'sign in again to sync' : error.message}`);
      return false;
    }
  })();
  try { return await syncFlight; } finally { syncFlight = null; }
}
$('use-server-draft').addEventListener('click', async () => {
  if (!conflict) return;
  applyRemote(conflict); conflict = null; $('draft-conflict').hidden = true;
  await saveDraft(false); render(); syncStatus('Account draft restored automatically.');
});
$('keep-device-draft').addEventListener('click', async () => {
  if (!conflict) return;
  syncMeta().revision = conflict.revision; syncMeta().mutation = null;
  conflict = null; $('draft-conflict').hidden = true;
  await saveDraft(); lock(); await syncDraft();
});
function rules() { return draft.projects.find(p => p.id === $('project').value)?.requirements; }
function collect() {
  for (const input of document.querySelectorAll('#activity-form input:not([type=file]), #activity-form select, #activity-form textarea')) draft.fields[input.id] = input.value;
}
async function api(path, options = {}) {
  let response;
  try {response = await fetch(path, {...options, signal: AbortSignal.timeout(30000)});}
  catch (cause) {
    const error=new Error(cause?.name==='TimeoutError'||cause?.name==='AbortError' ? 'The connection timed out. Keep this page open and retry when connected.' : 'Cannot reach the server. Check your internet connection and try again.');
    error.network=true;throw error;
  }
  let body;
  try { body = await response.json(); }
  catch { const error = new Error(`The server could not process the request (${response.status}). Try again; contact your project manager if it continues.`); error.status = response.status; throw error; }
  if (!response.ok) { const error = new Error(body.error || `Request failed (${response.status})`); error.status = response.status; error.body = body; throw error; }
  return body;
}
function options(id, rows, prompt, selected = '') {
  $(id).replaceChildren(new Option(prompt, ''), ...rows.map(row => new Option(row.name, row.id))); $(id).value = selected;
}
function lock() {
  for (const el of document.querySelectorAll('#activity-form input, #activity-form select, #activity-form textarea')) el.disabled = !!draft.pending || busy || !!conflict || !initialized;
  for (const button of document.querySelectorAll('#photo-fields button')) button.disabled = !!draft.pending || busy || !!conflict || !initialized;
  $('capture-location').disabled = !!draft.pending || busy || !!conflict || !initialized;
  if ($('queue-report')) $('queue-report').disabled = busy || queueing || preparingSubmit || !!conflict || !initialized;
  window.fieldMRVWorkflow?.refresh();
  $('submit').disabled = busy || preparingSubmit || queueing || !!conflict || !initialized; $('submit').textContent = draft.pending ? (busy || preparingSubmit || queueing ? 'Saving / sending report…' : 'Retry saved submission →') : 'Submit activity →';
}
function renderFields() {
  const config = rules(); $('project-fields').replaceChildren(); $('photo-fields').replaceChildren();
  if (!config) return;
  if (!draft.pending) {
    const allowed = new Set(['project', 'site', 'batch', 'notes', 'correction_of', 'correction_revision', ...config.fields.map(f => f.key)]);
    for (const key of Object.keys(draft.fields)) if (!allowed.has(key)) delete draft.fields[key];
  }
  $('batch').required = config.required_fields.includes('batch_reference');
  $('notes').required = config.required_fields.includes('notes');
  for (const f of config.fields) {
    const label = document.createElement('label'); label.textContent = f.label;
    const input = document.createElement('input'); input.id = f.key; input.required = config.required_fields.includes(f.key);
    input.type = ['number', 'integer'].includes(f.kind) ? 'number' : f.kind === 'date' ? 'date' : 'text';
    if (input.type === 'number') { input.min = String(f.min ?? (f.kind === 'integer' ? 1 : 0.000001)); input.max = String(f.max ?? 1000000000); input.step = f.kind === 'integer' ? '1' : 'any'; }
    if (input.type === 'text') input.maxLength = f.max_length || 200;
    if (input.type === 'date') input.max = new Date().toISOString().slice(0, 10);
    input.value = draft.fields[f.key] || ''; label.append(input);
    if (f.unit || f.help) { const hint=document.createElement('small'); hint.textContent=[f.unit,f.help].filter(Boolean).join(' · ');label.append(hint); } $('project-fields').append(label);
  }
  $('evidence-help').textContent = `Provide at least ${config.min_photos} photos, covering ${config.photos.join(', ').replaceAll('_', ' ')}. Original photos with embedded GPS are compared with the site's saved location. Missing GPS or location mismatches are flagged for review.`;
  renderPhotos(config);
  for (const key of config.required_fields) if ($(key)) $(key).required = true;
  lock();
}
const PHOTO_ACCEPT = '.jpg,.jpeg,.png,.webp,.heic,.heif,image/jpeg,image/jpg,image/png,image/webp,image/heic,image/heif';
async function readPhoto(file, category) {
  if (!file.size || file.size > 10 * 1024 * 1024) throw new Error('Each photo must be at most 10 MB.');
  const header = new Uint8Array(await file.slice(0, 128).arrayBuffer());
  const brand=at=>String.fromCharCode(...header.slice(at,at+4));
  const boxSize=header.length>=16?new DataView(header.buffer).getUint32(0):0;
  const brands=[brand(8),...Array.from({length:Math.max(0,Math.floor((Math.min(boxSize,header.length)-16)/4))},(_,i)=>brand(16+i*4))];
  const heif=brand(4)==='ftyp'&&boxSize>=16&&boxSize<=file.size&&!brands.some(value=>['avif','avis'].includes(value))&&brands.some(value=>['heic','heix','hevc','hevx','mif1','msf1'].includes(value));
  const mime = header[0] === 255 && header[1] === 216 && header[2] === 255 ? 'image/jpeg' :
    header[0] === 137 && header[1] === 80 && header[2] === 78 && header[3] === 71 ? 'image/png' :
    String.fromCharCode(...header.slice(0,4)) === 'RIFF' && String.fromCharCode(...header.slice(8,12)) === 'WEBP' ? 'image/webp' : heif ? 'image/heic' : '';
  if (!mime) throw new Error('Choose JPG/JPEG, PNG, WebP, or an original HEIC/HEIF photo.');
  const base64 = await new Promise((resolve, reject) => {
    const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = () => reject(new Error('Could not read that photo. Please choose it again.'));
    reader.onabort = () => reject(new Error('Photo selection was interrupted. Please try again.'));
    reader.readAsDataURL(file);
  });
  return {category, content_type: mime, base64};
}
const MAX_DEVICE_PHOTO_BYTES = 64 * 1024 * 1024;
function encodedPhotoBytes(photos) {
  return Object.values(photos || {}).flat().reduce((total, photo) => total + (photo.base64?.length || 0), 0);
}
function devicePhotoBytes(photos = draft.photos) {
  // Pending photos share the active photos. Queued records are separate evidence.
  return encodedPhotoBytes(photos) + (draft.queue || []).reduce((total, record) =>
    total + (record.body.photos || []).reduce((n, photo) => n + (photo.base64?.length || 0), 0), 0);
}
async function photoCapacity(photos) {
  return checkPhotoCapacity(devicePhotoBytes(photos), devicePhotoBytes());
}
async function checkPhotoCapacity(proposed, current = devicePhotoBytes()) {
  // Always allow removal/replacement with smaller evidence, even when already over limit.
  if (proposed <= current) return;
  if (proposed > MAX_DEVICE_PHOTO_BYTES) throw new Error('Device photo limit reached. Sync waiting reports or remove an unneeded photo before adding more.');
  let estimate;
  try { estimate = await navigator.storage?.estimate(); } catch (_) { return; }
  if (estimate?.quota && Number.isFinite(estimate.usage)) {
    // Base64 and structured-clone representations can require additional space.
    const needed = (proposed - current) * 2 + 1024 * 1024;
    if (estimate.quota - estimate.usage < needed) throw new Error('Not enough device storage for these photos. Your saved evidence is unchanged. Sync waiting reports or export a backup first.');
  }
}
async function refreshPhotoStorage() {
  const node = $('photo-storage'); if (!node) return;
  const total = devicePhotoBytes();
  node.textContent = `Photo storage on this device: ${(total / 1024 / 1024).toFixed(1)} / 64 MB (encoded evidence).`;
  node.dataset.kind = total > MAX_DEVICE_PHOTO_BYTES * 0.8 ? 'error' : '';
  try {
    const estimate = await navigator.storage?.estimate();
    if (estimate?.quota && Number.isFinite(estimate.usage)) node.textContent += ` About ${Math.max(0, (estimate.quota - estimate.usage) / 1024 / 1024).toFixed(0)} MB browser space available.`;
  } catch (_) { /* Estimates are optional; actual IndexedDB failures remain handled. */ }
}
$('protect-storage')?.addEventListener('click', async () => {
  const status = $('storage-protection');
  try {
    const granted = await navigator.storage?.persist?.();
    status.textContent = granted ? 'Persistent storage enabled. Keep backups of unsent reports.' : 'This browser did not grant persistent storage. Keep backups of unsent reports.';
  } catch (_) { status.textContent = 'Storage protection unavailable. Keep backups of unsent reports.'; }
});
async function changePhotos(category, photos) {
  const previous = draft.photos[category];
  const count = Object.entries(draft.photos).filter(([key]) => key !== category).reduce((n, [, items]) => n + items.length, photos.length);
  if (count > 8) throw new Error('Choose at most 8 photos total. Remove a photo before adding another.');
  const all = [...Object.entries(draft.photos).filter(([key]) => key !== category).flatMap(([, items]) => items), ...photos];
  if (new Set(all.map(photo => photo.base64)).size !== all.length) throw new Error('That photo is already attached. Use distinct evidence photos.');
  await photoCapacity({...draft.photos, [category]: photos});
  draft.photos[category] = photos;
  if (!await saveDraft()) { draft.photos[category] = previous || []; return false; }
  renderPhotos(rules()); message('Photo changes saved on this device. Account sync will follow when connected.', 'success');
  return true;
}
function renderPhotos(config) {
  refreshPhotoStorage();
  $('photo-fields').replaceChildren(); if (!config) return;
  for (const category of config.photos) {
    const section = document.createElement('section'); section.className = 'photo-category';
    const heading = document.createElement('h3'); heading.textContent = category.replaceAll('_', ' '); section.append(heading);
    const items = draft.photos[category] || [];
    const count = document.createElement('p'); count.textContent = `${items.length} photos saved`; section.append(count);
    function picker(labelText, camera, replaceIndex) {
      const label = document.createElement('label'); label.textContent = labelText;
      const input = document.createElement('input'); input.type = 'file'; input.accept = PHOTO_ACCEPT;
      input.multiple = replaceIndex == null && !camera; if (camera) input.setAttribute('capture', 'environment');
      input.disabled = !!draft.pending || busy || !!conflict || !initialized;
      input.addEventListener('change', async () => {
        const files = [...(input.files || [])]; if (!files.length || busy || draft.pending || conflict) return;
        busy = true; lock();
        try {
          if (files.length + (replaceIndex == null ? Object.values(draft.photos).flat().length : Object.values(draft.photos).flat().length - 1) > 8) throw new Error('Choose at most 8 photos total. Remove a photo before adding another.');
          if (files.some(file => !file.size || file.size > 10 * 1024 * 1024)) throw new Error('Each photo must be at most 10 MB.');
          const replacedBytes = replaceIndex == null ? 0 : (draft.photos[category]?.[replaceIndex]?.base64.length || 0);
          const addedBytes = files.reduce((total, file) => total + Math.ceil(file.size / 3) * 4, 0);
          await checkPhotoCapacity(devicePhotoBytes() - replacedBytes + addedBytes);
          const loaded = [];
          for (const file of files) loaded.push(await readPhoto(file, category));
          const next = [...(draft.photos[category] || [])];
          if (replaceIndex != null) next.splice(replaceIndex, 1, loaded[0]); else next.push(...loaded);
          await changePhotos(category, next);
        } catch (error) { message(error.message, 'error'); }
        finally { busy = false; input.value = ''; lock(); renderPhotos(rules()); }
      });
      label.append(input); return label;
    }
    section.append(picker('Add photos', false), picker('Take a photo', true));
    items.forEach((photo, index) => {
      const item = document.createElement('div'); item.className = 'photo-item';
      const details = document.createElement('details'), summary = document.createElement('summary'), img = document.createElement('img');
      summary.textContent = `Preview photo ${index + 1}`; img.alt = `${category.replaceAll('_',' ')} photo ${index + 1}`;
      const previewHelp=document.createElement('p');previewHelp.hidden=true;previewHelp.textContent='This browser cannot preview this original photo. It is still attached and will have a viewable preview after upload.';
      img.onerror=()=>{img.hidden=true;previewHelp.hidden=false;};
      details.addEventListener('toggle', () => { img.hidden=false;previewHelp.hidden=true;img.src = details.open ? `data:${photo.content_type};base64,${photo.base64}` : ''; });
      details.append(summary, img, previewHelp); item.append(details, picker(`Replace photo ${index + 1}`, false, index));
      const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'secondary'; remove.textContent = `Remove photo ${index + 1}`;
      remove.disabled = !!draft.pending || busy || !!conflict || !initialized;
      remove.addEventListener('click', async () => {
        if (busy || draft.pending || conflict) return; busy = true; lock();
        try { await changePhotos(category, (draft.photos[category] || []).filter((_, i) => i !== index)); }
        catch (error) { message(error.message, 'error'); }
        finally { busy = false; lock(); renderPhotos(rules()); }
      });
      const info=document.createElement('p');info.className='photo-metadata';
      const bytes=Math.floor(photo.base64.length*3/4)-(photo.base64.endsWith('==')?2:photo.base64.endsWith('=')?1:0);
      const preview=window.FieldMRVPhotoInfo?.inspect(photo);
      info.textContent=`${photo.content_type} · ${(bytes/1024/1024).toFixed(2)} MB. `;
      const guidance=document.createElement('span');
      guidance.textContent=preview?.status==='available'?'Embedded GPS found. The server will compare it with the site after upload.':preview?.status==='missing'?'No embedded GPS found. This photo may be flagged for review.':'GPS preview unavailable. The server will check the original photo after upload.';
      info.append(guidance);item.append(info,remove); section.append(item);
    });
    $('photo-fields').append(section);
  }
}
function render() {
  options('project', draft.projects, 'Choose a project', draft.fields.project || draft.projects[0]?.id || '');
  options('site', draft.sites[$('project').value] || [], 'Choose a site', draft.fields.site || '');
  renderedProjectId = $('project').value;
  $('batch').value = draft.fields.batch || ''; $('notes').value = draft.fields.notes || '';
  renderFields(); renderQueue(); $('fields').disabled = false; lock();
  const gps = draft.locationData;
  $('location-status').textContent = gps.captured_lat != null ? `GPS: ${gps.captured_lat.toFixed(5)}, ${gps.captured_lng.toFixed(5)}` : 'Photo GPS is checked automatically after upload. Browser location is optional and does not verify a photo.';
}
async function refresh() {
  const me = await api('/auth/me');
  if (me.id !== user) throw new Error('Sign in with the account that owns this saved record.');
  resumableSupported = me.resumable_uploads === true;
  const projects = await api('/projects'), sites = {};
  await Promise.all(projects.map(async p => { sites[p.id] = await api(`/projects/${p.id}/sites`); }));
  draft.projects = projects; draft.sites = sites; await saveDraft(false); return me.csrf_token;
}
$('project').addEventListener('change', async () => {
  if (draft.fields.correction_of) { $('project').value = draft.fields.project; message('A correction stays in its original project.', 'error'); return; }
  const hasEvidence=Object.values(draft.photos).some(items=>items.length)||Object.entries(draft.fields).some(([key,value])=>!['project','site'].includes(key)&&value);
  if(renderedProjectId&&renderedProjectId!==$('project').value&&hasEvidence&&!window.confirm('Changing projects clears this unfinished report and its photos. Save it to the queue or export a backup first. Continue?')){
    $('project').value=renderedProjectId;collect();await saveDraft();return;
  }
  draft.fields = {project: $('project').value}; draft.photos = {}; draft.locationData = {}; render(); collect(); await saveDraft();
});
$('activity-form').addEventListener('input', event => { if (event.target.type !== 'file') { collect(); saveDraft(); } });
$('save-draft').addEventListener('click', async () => { collect(); if (await saveDraft()) await syncDraft(); });
$('export-backup').addEventListener('click', () => {
  collect(); const backupDraft = {...draft, ...payload()}; delete backupDraft._sync;
  const url = URL.createObjectURL(new Blob([JSON.stringify({version: 1, user, draft: backupDraft})], {type: 'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = 'fieldmrv-backup.json'; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
});
$('import-backup').addEventListener('change', async event => {
  const file = event.target.files[0]; if (!file || busy) return;
  if (draft.pending) { message('Confirm your pending submission before restoring another backup.', 'error'); return; }
  busy = true; lock();
  try {
    if (file.size > 256 * 1024 * 1024) throw new Error('Backup is too large.');
    const backup = JSON.parse(await file.text());
    if (backup.version !== 1 || backup.user !== user) throw new Error('Choose a FieldMRV backup for this signed-in account.');
    const restored = backup.draft;
    if (!restored || !restored.fields || !restored.photos || !restored.locationData || !Array.isArray(restored.projects) || !restored.sites) throw new Error('Backup is incomplete.');
    if (restored.queue && (!Array.isArray(restored.queue) || restored.queue.length > 8)) throw new Error('Invalid report queue backup.');
    if (restored.pending) restored.pending.body.photos = Object.values(restored.photos).flat();
    const previous = draft; draft = {...restored, _sync: {...syncMeta(), mutation: null}};
    if (await saveDraft()) { render(); message('Backup restored, including photos and pending submission.', 'success'); }
    else draft = previous;
  } catch (error) { message(error.message, 'error'); }
  finally { busy = false; event.target.value = ''; lock(); }
});
$('capture-location').addEventListener('click', () => {
  if (!navigator.geolocation) return message('GPS requires a browser with location support.', 'error');
  $('capture-location').disabled = true;
  navigator.geolocation.getCurrentPosition(async position => {
    draft.locationData = {captured_lat: position.coords.latitude, captured_lng: position.coords.longitude};
    $('location-status').textContent = `GPS: ${position.coords.latitude.toFixed(5)}, ${position.coords.longitude.toFixed(5)}`;
    await saveDraft(); lock();
  }, error => { message(`GPS unavailable: ${error.message}. Save your draft and capture GPS before submitting.`, 'error'); lock(); }, {enableHighAccuracy: true, timeout: 15000});
});
async function preparePending() {
  if (!draft.pending) {
    if (!$('activity-form').reportValidity()) return;
    const config = rules(); if (!config) return;
    const photos = Object.values(draft.photos).flat();
    if (photos.length < config.min_photos || config.photos.some(category => !draft.photos[category]?.length)) return message('Add all required photo evidence.', 'error');
    if (typeof crypto.randomUUID !== 'function') return message('Open this site using HTTPS to collect evidence on your phone.', 'error');
    collect(); const data = {batch_reference: $('batch').value.trim(), notes: $('notes').value.trim()};
    for (const f of config.fields) if ($(f.key).value !== '') data[f.key] = ['number', 'integer'].includes(f.kind) ? Number($(f.key).value) : $(f.key).value.trim();
    const correction = draft.fields.correction_of ? {correction_of: draft.fields.correction_of, correction_revision: Number(draft.fields.correction_revision)} : {};
    draft.pending = {id: draftUUID(), body: {...correction, ...(draft.record_id ? {draft_id:draft.record_id} : {}), project_id: $('project').value, site_id: $('site').value, activity_type: config.activity_type, captured_at: new Date().toISOString(), ...draft.locationData, data, photos}};
    lock();
    if (!await saveDraft()) { draft.pending = null; lock(); return; }
  }
  return !!draft.pending;
}

async function submit(event) {
  event?.preventDefault(); if (window.fieldMRVWorkflow?.beforeSubmit() === false) return; if (busy || conflict || !initialized) return;
  if (preparingSubmit || queueing) return;
  preparingSubmit=true;lock();
  try {
  if (!await preparePending()) return;
  busy = true; lock(); message('Submission saved. Waiting for server confirmation…');
  try {
    const csrf = await refresh();
    if (resumableSupported && syncFlight) await syncFlight;
    if (!resumableSupported && !await syncDraft()) throw syncFailure || new Error('Account draft is not synced yet. Check the draft save status');
    if (conflict) throw new Error('Resolve the account draft conflict before submitting.');
    const activity = await sendActivity(draft.pending,csrf);
    rememberReceipt(activity);
    // Clear only after acknowledgement; a lost response safely retries the same UUID.
    if (draft.uploads) delete draft.uploads[draft.pending.id];
    draft.record_id=draftUUID();
    draft.pending = null; draft.photos = {}; draft.locationData = {}; draft.fields = {project: activity.project_id, site: activity.site_id};
    try { const remote=await api('/draft');applyRemote(remote);if(!remote.draft)draft.fields={project:activity.project_id,site:activity.site_id}; } catch { draft._sync = {revision: syncMeta().revision, dirty: false, generation: 0, mutation: null}; }
    if (await saveDraft(false)) { render(); syncStatus('Submission confirmed. Ready for a new draft.'); message(`Submitted; photo GPS verification is available in My past reports. Record ID: ${activity.id}`, 'success'); }
  } catch (error) {
    if (error.status === 409 && draft.pending?.body.correction_of) {
      const originalId = draft.pending.body.correction_of;
      draft.pending = null; await saveDraft();
      try {
        const refreshed = await api(`/activities/${originalId}/correction`);
        draft.fields.correction_revision = String(refreshed.correction_revision); await saveDraft();
        message('The manager changed the review while you were editing. Your edits and photos are preserved. Check the latest review in My past reports, then submit again.', 'error');
      } catch {
        message('The original report changed or already has a newer correction. Your edits and photos are preserved. Open My past reports; export a backup before clearing this draft.', 'error');
      }
    }
    else if ([400, 413].includes(error.status)) { draft.pending = null; await saveDraft(); render(); message(`${error.message}. Correct the saved draft.`, 'error'); }
    else message(`${error.message}. Record and photos remain saved. Reconnect and retry; sign in again if needed.`, 'error');
  } finally { busy = false; lock(); }
  } finally {preparingSubmit=false;lock();}
}
$('activity-form').addEventListener('submit', submit);
window.addEventListener('offline', () => {
  syncStatus('Browser reports offline · account saving is paused');
  message('Browser reports offline. Keep this page open; drafts and photos stay on this device.');
});
window.addEventListener('online', async () => { if (draft.pending && !conflict) await submit(); else await syncDraft(); await flushQueue(); });
window.addEventListener('focus', () => { if (initialized && syncMeta().dirty) syncDraft(); });
setInterval(() => { if (initialized && !busy) { if (syncMeta().dirty) syncDraft(); flushQueue(); } }, 30000);
(async () => {
  try {
    if (!user) throw new Error('Open this site and sign in online once before using it offline.');
    localStorage.setItem('fieldmrv:active-user', user);
    const saved = await storage('readonly'); draft = saved || draft;
    draft.queue ||= []; draft.uploads ||= {}; draft.record_id ||= draftUUID();
    if (!draft._sync) draft._sync = {revision: 0, dirty: !!saved && (!!draft.pending || Object.keys(draft.photos).length > 0 || Object.keys(draft.fields).some(key => !['project', 'site'].includes(key) && draft.fields[key])), generation: 0, mutation: null};
    // Migrate text-only drafts from the previous form.
    const legacy = JSON.parse(localStorage.getItem(`fieldmrv:draft:${user}`) || 'null');
    if (legacy && !Object.keys(draft.fields).length) {
      draft.fields = {...legacy.fields, production_date: legacy.fields['production-date'], quantity_kg: legacy.fields.quantity};
      delete draft.fields['production-date']; delete draft.fields.quantity;
      draft.locationData = legacy.locationData || {}; draft.pending = legacy.pending || null; syncMeta().dirty = true;
    }
    if (draft.projects.length) render();
    try { await refresh(); } catch (error) { if (!draft.projects.length) throw error; message(`Using saved project data. ${error.message}`); }
    initialized = true;
    try {
      if (syncMeta().dirty || syncMeta().mutation) await syncDraft();
      else { applyRemote(await api('/draft')); await saveDraft(false); syncStatus('Account draft restored · changes save automatically'); }
    } catch (error) {
      syncStatus(navigator.onLine === false
        ? 'Offline · draft saved on this device; account sync will resume when connected'
        : `Account draft unavailable · ${error.message}. Local changes are preserved.`);
    }
    await loadCorrection();
    render();
    await saveDraft(false);
    if (draft.queue.length) flushQueue();
    if ('serviceWorker' in navigator) await navigator.serviceWorker.register('/sw.js');
    if (!new URL(window.location?.href || 'http://localhost/field').searchParams.has('correct')) message(draft.pending ? 'Saved submission awaits confirmation. Retry when connected.' : 'Ready. Drafts save automatically on this device and sync to your account.');
  } catch (error) { message(error.message, 'error'); }
})();

async function loadCorrection() {
  const id = new URL(window.location?.href || 'http://localhost/field').searchParams.get('correct');
  if (!id || draft.fields.correction_of === id) return;
  const existing = draft.pending || Object.values(draft.photos).some(items => items.length) || Object.entries(draft.fields).some(([key, value]) => !['project','site'].includes(key) && value);
  if (existing) { message('A draft is already saved. Submit it or export a backup and clear it before starting a correction.', 'error'); return; }
  try {
    const original = await api(`/activities/${encodeURIComponent(id)}/correction`);
    const fields = {project: original.project_id, site: original.site_id, batch: original.data.batch_reference || '', notes: original.data.notes || '',
      correction_of: original.correction_of, correction_revision: String(original.correction_revision)};
    const config = draft.projects.find(p => p.id === original.project_id)?.requirements;
    for (const f of config?.fields || []) fields[f.key] = String(original.data[f.key] ?? '');
    const photos = {};
    for (const photo of original.photos) if (config?.photos.includes(photo.category)) (photos[photo.category] ||= []).push(photo);
    draft.fields = fields; draft.photos = photos; draft.locationData = {};
    await saveDraft();
    message('Correction loaded. Edit details or replace photos, then submit. The original report will be preserved.');
  } catch (error) { message(error.message, 'error'); }
}

$('clear-draft').addEventListener('click', async () => {
  if (busy || conflict || draft.pending) { message('Confirm the pending submission or resolve the draft conflict before clearing.', 'error'); return; }
  if (!window.confirm('Clear this draft and its photos? Export a backup first if you need a copy.')) return;
  draft.record_id=draftUUID();
  draft.fields = {project: $('project').value, site: $('site').value}; draft.photos = {}; draft.locationData = {};
  if (await saveDraft()) { render(); await syncDraft(); message('Draft cleared. Submitted reports are preserved.'); }
});


let sendingReportId = null;
function rememberReceipt(activity) {
  draft.receipts=[{id:activity.id,project_id:activity.project_id,site_id:activity.site_id,received_at:activity.received_at || new Date().toISOString()},...(draft.receipts||[]).filter(item=>item.id!==activity.id)].slice(0,10);
}
async function sendActivity(record, csrf) {
  sendingReportId=record.id;window.fieldMRVWorkflow?.refresh();
  try { return await deliverActivity(record,csrf); } finally { sendingReportId=null;window.fieldMRVWorkflow?.refresh(); }
}
async function deliverActivity(record, csrf) {
  const headers={'Content-Type':'application/json','X-CSRF-Token':csrf};
  let body=record.body;
  if (resumableSupported) {
    try { return await api(`/activities/${record.id}`); } catch(error) { if (error.status!==404) throw error; }
    const references=[];
    draft.uploads ||= {}; draft.uploads[record.id] ||= {};
    for (const [index,photo] of body.photos.entries()) {
      const bytes=Uint8Array.from(atob(photo.base64),c=>c.charCodeAt(0));
      const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).map(n=>n.toString(16).padStart(2,'0')).join('');
      const mapping=draft.uploads[record.id];
      if (!mapping[digest]) { mapping[digest]=draftUUID(); if (!await saveDraft(false)) throw new Error('Device saving failed; upload paused.'); }
      let status;
      const start=()=>api('/uploads',{method:'POST',headers,body:JSON.stringify({id:mapping[digest],project_id:body.project_id,
        category:photo.category,content_type:photo.content_type,total_bytes:bytes.length,sha256:digest})});
      try { status=await start(); }
      catch(error) {
        if (error.status!==410) throw error;
        mapping[digest]=draftUUID(); if (!await saveDraft(false)) throw new Error('Device saving failed; upload paused.'); status=await start();
      }
      if (status.status==='used') throw new Error('Evidence was already submitted. Refresh your past reports before retrying.');
      while (status.received_bytes<bytes.length) {
        const offset=status.received_bytes,chunk=bytes.slice(offset,offset+status.chunk_bytes);
        status=await api(`/uploads/${status.id}/chunks?offset=${offset}`,{method:'PUT',headers:{'Content-Type':'application/octet-stream','X-CSRF-Token':csrf},body:chunk});
        if ($('queue-progress')) $('queue-progress').textContent=`Uploading photo ${index+1}/${body.photos.length}: ${Math.round(100*status.received_bytes/bytes.length)}%`;
      }
      if (status.status!=='complete') {
        try { status=await api(`/uploads/${status.id}/complete`,{method:'POST',headers}); }
        catch(error) {
          if (error.status===400) { try {await api(`/uploads/${status.id}`,{method:'DELETE',headers});delete mapping[digest];await saveDraft(false);} catch {} }
          throw error;
        }
      }
      references.push({upload_id:status.id,category:photo.category});
    }
    body={...body,photos:references};
  }
  return api(`/activities/${record.id}`,{method:'PUT',headers,body:JSON.stringify(body)});
}

function renderQueue() {
  if (!$('report-queue')) return;
  $('report-queue').replaceChildren();
  const records=draft.queue || [];
  $('queue-count').textContent=`${records.length} reports waiting on this device`;
  for (const record of records) {
    const row=document.createElement('section'); row.className='photo-item';row.dataset.reportId=record.id;
    const label=document.createElement('p');
    const project=draft.projects.find(p=>p.id===record.body.project_id);
    label.textContent=`${project?.name || 'Project'} · ${record.id} · ${record.state==='needs_changes' ? 'Needs changes' : 'Waiting to sync'}${record.error ? ': '+record.error : ''}`;
    row.append(label);
    const edit=document.createElement('button');edit.type='button';edit.className='secondary';edit.textContent='Edit queued report';
    edit.disabled=!!queueFlight || busy || !!draft.pending;
    edit.addEventListener('click',async()=>{
      if (queueFlight || busy || draft.pending || conflict) return;
      collect();
      if (Object.values(draft.photos).some(p=>p.length) || Object.entries(draft.fields).some(([key,value])=>!['project','site'].includes(key)&&value)) {
        message('Save this draft to the queue or clear it before opening another report.','error');return;
      }
      const previous=draft,fields={project:record.body.project_id,site:record.body.site_id,batch:record.body.data.batch_reference || '',notes:record.body.data.notes || ''};
      if (record.body.correction_of) Object.assign(fields,{correction_of:record.body.correction_of,correction_revision:String(record.body.correction_revision)});
      const project=draft.projects.find(p=>p.id===record.body.project_id);
      for (const f of project?.requirements.fields || []) fields[f.key]=String(record.body.data[f.key] ?? '');
      const photos={};for (const photo of record.body.photos) (photos[photo.category] ||= []).push(photo);
      draft={...draft,fields,photos,locationData:{},record_id:record.body.draft_id || draftUUID(),pending:null,queue:records.filter(r=>r.id!==record.id)};
      // A validated rejection can be edited. Connectivity failures may have committed;
      // retain the original immutable ID until an acknowledgement is checked.
      if (record.state!=='needs_changes') draft.pending={id:record.id,body:record.body};
      if (!await saveDraft()) draft=previous;
      render();message(record.state==='needs_changes' ? 'Queued report opened for correction.' : 'Retry this immutable report first; it may already have been received.');
    });
    row.append(edit);$('report-queue').append(row);
  }
}

async function queueCurrent() {
  if (busy || conflict || !initialized || queueing || preparingSubmit) return;
  queueing=true;lock();
  try {
  if ((draft.queue || []).length>=8) return message('This device already has eight queued reports. Sync some before adding more.','error');
  const wasPending=draft.pending;
  if (!await preparePending()) return;
  const record={id:draft.pending.id,body:draft.pending.body,state:'waiting'};
  const encoded=[...(draft.queue||[]),record].reduce((sum,r)=>sum+r.body.photos.reduce((n,p)=>n+p.base64.length,0),0);
  if (encoded>64*1024*1024) { if(!wasPending) {draft.pending=null;await saveDraft();lock();} return message('The offline queue is near its photo storage limit. Submit online before adding more evidence.','error'); }
  const previous=draft;
  draft={...draft,queue:[...(draft.queue||[]),record],record_id:draftUUID(),pending:null,fields:{project:record.body.project_id,site:record.body.site_id},photos:{},locationData:{}};
  if (!await saveDraft()) {draft=previous;return;}
  render();message('Report saved in the device queue. You can collect the next report.','success');
  if (navigator.onLine!==false) flushQueue();
  } finally {queueing=false;lock();}
}

async function flushQueue() {
  if (!initialized || queueFlight || busy || conflict || navigator.onLine===false || !(draft.queue||[]).some(r=>r.state!=='needs_changes')) return;
  let queueError=null;
  queueFlight=(async()=>{
    try {
      if (syncFlight) await syncFlight;
      if (conflict) return;
      const csrf=await refresh();
      for (const record of [...draft.queue]) {
        if (record.state==='needs_changes') continue;
        try {
          const activity=await sendActivity(record,csrf);
          rememberReceipt(activity);
          draft.queue=draft.queue.filter(r=>r.id!==record.id);delete draft.uploads[record.id];
          if (resumableSupported) {
            const remote=await api('/draft');
            if (remote.revision!==syncMeta().revision) {
              if (!remote.draft && draft.record_id!==record.body.draft_id) {
                const meta=syncMeta();meta.revision=remote.revision;meta.mutation=null;meta.dirty=true;meta.generation++;
              } else showConflict(remote);
            }
          }
          if (!await saveDraft(false)) break;
        } catch(error) {
          record.error=error.message;queueError=error.message;
          if ([400,413].includes(error.status) || error.status===409 && record.body.correction_of) record.state='needs_changes';
          await saveDraft(false);
          if (record.state!=='needs_changes') break;
        }
      }
    } catch(error) {queueError=error.message;if ($('queue-progress')) $('queue-progress').textContent=error.message;}
  })();
  renderQueue();
  try {await queueFlight;} finally {queueFlight=null;renderQueue();if ($('queue-progress')) $('queue-progress').textContent=queueError || (draft.queue.length ? 'Some reports are still waiting on this device. Keep the page open and retry when connected.' : 'All queued reports were received by the server. Check My past reports.');window.fieldMRVWorkflow?.refresh();}
}
$('queue-report')?.addEventListener('click',queueCurrent);
$('sync-queue')?.addEventListener('click',flushQueue);
