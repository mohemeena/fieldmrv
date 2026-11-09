const $ = id => document.getElementById(id);
let sequence = 0, projects = [], projectSites = [], attentionQueue = "";
let siteMap, sitePin, siteRadius;
function message(text, kind = '') { $('message').textContent = text; $('message').dataset.kind = kind; }
const statusLabel = value => ({submitted: 'In review', flagged: 'In review (flagged)', approved: 'Accepted', rejected: 'Rejected'}[value] || value);
let selectedActivity = null, aiRequest = null, aiAvailable = false, aiFlight = false, reviewDirty = false;
async function api(path, method = 'GET', data) {
  const response = await fetch(path, {method, headers: {'Content-Type': 'application/json', 'X-CSRF-Token': document.querySelector('meta[name=csrf-token]').content}, ...(data === undefined ? {} : {body: JSON.stringify(data)})});
  if (response.status === 401) { window.location.assign('/login'); throw new Error('Please sign in again.'); }
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Could not load records.');
  return body;
}
function showDetail(activity) {
  const fields = {
    'Record ID': activity.id, 'Site': activity.site_name, 'Submitted by': activity.submitted_by_name,
    'Status': statusLabel(activity.status), 'Review delegate': activity.reviewer_name, 'Captured at': activity.captured_at, 'Received at': activity.received_at,
    'Latitude': activity.captured_lat, 'Longitude': activity.captured_lng,
    ...Object.fromEntries(Object.entries(activity.data).map(([key, value]) => [key.replaceAll('_', ' '), value]))
  };
  $('detail-fields').replaceChildren();
  for (const [key, value] of Object.entries(fields)) {
    const term = document.createElement('dt'); term.textContent = key;
    const description = document.createElement('dd');
    description.textContent = value == null || value === '' ? 'Not recorded' : typeof value === 'object' ? JSON.stringify(value) : String(value);
    $('detail-fields').append(term, description);
  }
  for (const photo of activity.photos || []) {
    const term = document.createElement('dt'); term.textContent = photo.category.replaceAll('_', ' ');
    const item = document.createElement('dd'); const img = document.createElement('img');
    img.src = photo.preview_url || photo.url; img.alt = term.textContent; img.style.maxWidth = '100%'; img.loading = 'lazy';
    const location = document.createElement('p'); location.className = 'photo-verification'; location.textContent = photoLocationText(photo);
    const original=document.createElement('a');original.href=photo.url;original.textContent='Download original photo';original.className='correction-link';original.download=photo.id+(photo.content_type==='image/png'?'.png':photo.content_type==='image/webp'?'.webp':['image/heic','image/heif'].includes(photo.content_type)?'.heic':'.jpg');
    item.append(img, location, original); $('detail-fields').append(term, item);
  }
  $('review-history').replaceChildren(reportLinks(activity), reportTimeline(activity));
  prepareReview(activity);
  if (!$('detail').open) $('detail').showModal();
}
function render(rows) {
  $('records').replaceChildren();
  for (const activity of rows) {
    const row = document.createElement('tr');
    for (const value of [activity.data.production_date || activity.data.planting_date || activity.data.activity_date || activity.data.installation_date || '—', activity.site_name, activity.submitted_by_name,
      activity.data.feedstock || activity.data.species || activity.data.practice || activity.data.stove_model || '—', activity.data.quantity_kg != null ? `${activity.data.quantity_kg} kg` : activity.data.tree_count != null ? `${activity.data.tree_count} trees` : activity.data.stove_count != null ? `${activity.data.stove_count} stoves` : `${activity.data.area_ha ?? '—'} ha`, statusLabel(activity.status)]) {
      const cell = document.createElement('td'); cell.textContent = value;
      if (row.children.length < 5) cell.translate = false;
      if (row.children.length === 2) { const link=document.createElement('a');link.href='/people?person='+encodeURIComponent(activity.submitted_by);link.textContent=value;cell.replaceChildren(link); }
      row.append(cell);
    }
    const cell = document.createElement('td');
    const button = document.createElement('button'); button.type = 'button'; button.className = 'secondary'; button.textContent = 'View';
    button.addEventListener('click', () => showDetail(activity)); cell.append(button); row.append(cell); $('records').append(row);
  }
  $('empty').hidden = rows.length !== 0;
  $('count').textContent = rows.length;
  const projectType = projects.find(project => project.id === $('project').value)?.project_type;
  const [key, unit] = {biochar: ['quantity_kg', 'kg'], forestry: ['tree_count', 'trees'], soil_carbon: ['area_ha', 'ha'], cookstoves: ['stove_count', 'stoves']}[projectType] || ['quantity_kg', 'kg'];
  const total = rows.reduce((sum, row) => {
    const quantity = Number(row.data[key]);
    return sum + (!row.corrected_by && Number.isFinite(quantity) && quantity > 0 ? quantity : 0);
  }, 0);
  $('total').textContent = `${total.toLocaleString(undefined, {maximumFractionDigits: 2})} ${unit}`;
}
async function loadRecords() {
  const ticket = ++sequence;
  for(const node of document.querySelectorAll('[data-count]'))node.textContent='—';
  render([]); $('empty').hidden = true;
  if (!$('project').value) { message('No projects assigned to this account.'); return; }
  message('Loading activities…');
  const params = new URLSearchParams();
  if ($('site').value) params.set('site_id', $('site').value);
  if ($('status').value) params.set('status', $('status').value);
  if (attentionQueue) params.set('queue', attentionQueue);
  for (const format of ['csv','pdf']) {
    const link=$('export-'+format);link.hidden=!!attentionQueue;link.href=`/projects/${$('project').value}/export.${format}?${params}`;
  }
  if ($('attention-message')) $('attention-message').textContent=attentionQueue ? 'Showing a focused queue, oldest first. Choose All reports to export the project view.' : 'Unassigned reports are visible to project managers and can still be reviewed.';
  try {
    const rows = await api(`/projects/${$('project').value}/activities?${params}`);
    if (ticket !== sequence) return;
    render(rows); message(`${rows.length} activities loaded.`, 'success');
    await loadWorkflow(ticket);
  } catch (error) { if (ticket === sequence) message(error.message, 'error'); }
}
async function loadProject() {
  attentionQueue='';updateQueueButtons();
  $('setup-message').textContent='Checking project setup…';$('setup-list').replaceChildren();
  $('project').disabled = true; $('refresh').disabled = true;
  for(const input of $('project-settings').querySelectorAll('input,select,textarea,button'))input.disabled=true;
  projectSites = [];
  $('site').replaceChildren(new Option('All sites', ''));
  try {
    if ($('project').value) {
      const sites = await api(`/projects/${$('project').value}/sites`);
      projectSites = sites;
      $('site').append(...sites.map(site => new Option(site.name, site.id)));
    }
    $('location-site').replaceChildren(...projectSites.map(s => new Option(s.name, s.id)));
    showSiteLocation();
    renderFieldEditor();
    await loadRecords();
  } catch (error) { message(error.message, 'error'); }
  finally { $('project').disabled = false; $('refresh').disabled = false; for(const input of $('project-settings').querySelectorAll('input,select,textarea,button'))input.disabled=false; }
}
$('project').addEventListener('change', loadProject);
$('site').addEventListener('change', loadRecords);
$('status').addEventListener('change',()=>{attentionQueue='';updateQueueButtons();loadRecords();});
$('refresh').addEventListener('click', loadRecords);
$('close-detail').addEventListener('click', () => $('detail').close());
(async () => {
  try {
    projects = await api('/projects');
    $('project').replaceChildren(...projects.map(project => new Option(project.name, project.id)));
    const requested = new URL(location.href).searchParams.get('report');
    let requestedReport;
    if (requested) { requestedReport = await api(`/activities/${encodeURIComponent(requested)}`); $('project').value = requestedReport.project_id; }
    await loadProject();
    if (requestedReport) showDetail(requestedReport);
  } catch (error) { message(error.message, 'error'); }
})();

function inputLabel(label, input) {
  const node = document.createElement('label'); node.append(document.createTextNode(label), input); return node;
}
function editableRow(parent, fields) {
  const row = document.createElement('div'); row.className = 'grid';
  for (const [name, label, value, choices] of fields) {
    const input = document.createElement(choices ? 'select' : 'input'); input.name = name;
    if (choices) input.append(...choices.map(([text, val]) => new Option(text, val)));
    input.value = value; row.append(inputLabel(label, input));
  }
  const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'secondary'; remove.textContent = 'Remove';
  remove.onclick = () => row.remove(); row.append(remove); parent.append(row);
}
function addField(field = {key: '', label: '', kind: 'text', required: true}) {
  editableRow($('field-editor'), [['key', 'Field key', field.key], ['label', 'Label', field.label],
    ['kind', 'Type', field.kind, [['Text','text'],['Date','date'],['Number','number'],['Whole number','integer']]],
    ['required', 'Required', String(field.required ?? true), [['Required','true'],['Optional','false']]],
    ['min','Minimum (numbers)',field.min ?? ''],['max','Maximum (numbers)',field.max ?? ''],
    ['unit','Unit',field.unit || ''],['max_length','Maximum text length',field.max_length ?? ''],['help','Farmer guidance',field.help || '']]);
}
function renderFieldEditor() {
  $('field-editor').replaceChildren();
  const project = projects.find(p => p.id === $('project').value);
  const rubric=project?.evidence_config.ai_review||{};
  $('ai-guidance').value=rubric.guidance||'';
  for(const input of $('ai-criteria-form').querySelectorAll('input[name=check]'))input.checked=(rubric.checks||['completeness','consistency','quantities','dates','photo_support']).includes(input.value);
  $('max-photo-age').value=project?.evidence_config.max_photo_age_days ?? 365;
  for (const f of project?.requirements.fields || []) addField({...f, required: project.requirements.required_fields.includes(f.key)});
}
function readRows(id) {
  return [...$(id).children].map(row => ({...Object.fromEntries([...row.querySelectorAll('input, select')].filter(input=>input.name!=='target_ref').map(input => [input.name, input.value])), ...(row.dataset.flagId ? {id: row.dataset.flagId} : {}), ...(id==='flag-editor' && !row.dataset.flagId ? {evidence_refs:row.querySelector('select[name=target_ref]')?.value ? [row.querySelector('select[name=target_ref]').value] : []} : {})}));
}
$('add-field').onclick = () => addField();
$('save-fields').onclick = async () => {
  const project = projects.find(p => p.id === $('project').value); if (!project) return;
  $('save-fields').disabled = true;
  try {
    const rows=readRows('field-editor'), fieldRules={};
    const fields=rows.map(f=>{
      const rule={};for (const key of ['min','max','max_length']) if (f[key]!=='') rule[key]=Number(f[key]);
      for (const key of ['unit','help']) if (f[key]) rule[key]=f[key];
      if (Object.keys(rule).length) fieldRules[f.key]=rule;
      return {key:f.key,label:f.label,kind:f.kind,required:f.required==='true'};
    });
    const config = {...project.evidence_config, fields, field_rules:fieldRules, max_photo_age_days:Number($('max-photo-age').value), required_fields: (project.evidence_config.required_fields || []).filter(key => ['notes','batch_reference'].includes(key))};
    const updated = await api(`/projects/${project.id}/configuration`, 'PATCH', config);
    projects = projects.map(p => p.id === updated.id ? updated : p);
    loadWorkflow();
    $('configuration-message').textContent = 'Fields saved. Workers receive them when they next refresh online.';
  } catch (error) { $('configuration-message').textContent = error.message; }
  finally { $('save-fields').disabled = false; }
};
function addFlag(f = {rule_code: 'manual_check', severity: 'warning', message: '', status: 'open', resolution_note: ''}) {
  editableRow($('flag-editor'), [['rule_code','Issue code',f.rule_code], ['message','Issue',f.message],
    ['severity','Severity',f.severity,[['Info','info'],['Warning','warning'],['Error','error']]],
    ['status','Flag status',f.status,[['Open','open'],['Resolved','resolved'],['Dismissed','dismissed']]],
    ['resolution_note','Resolution note', f.resolution_note || '']]);
  const targetRow=$('flag-editor').lastElementChild;
  if (!f.id) {
    const label=document.createElement('label');label.textContent='Area to check';
    const target=document.createElement('select');target.name='target_ref';
    target.append(new Option('Entire report','report'));
    for (const key of Object.keys(selectedActivity?.data || {})) target.append(new Option('Field: '+key.replaceAll('_',' '),'field:'+key));
    for (const photo of selectedActivity?.photos || []) target.append(new Option('Photo: '+photo.category+' '+photo.id.slice(0,8),'photo:'+photo.id));
    label.append(target);targetRow.append(label);
  } else if (f.evidence_refs?.length) { const refs=document.createElement('p');refs.textContent='Check: '+f.evidence_refs.join(', ');targetRow.append(refs); }
  if (f.id || f.rule_code.startsWith('PHOTO_GPS_')) {
    const row = $('flag-editor').lastElementChild;
    if (f.id) row.dataset.flagId = f.id;
    row.dataset.source = f.source || 'system';
    const source = document.createElement('p'); source.style.gridColumn = '1 / -1';
    source.textContent = f.source === 'llm' ? 'AI suggestion — human review required' : f.source === 'human' ? 'Human-reported issue' : 'System or legacy finding';
    row.prepend(source);
    for (const input of row.querySelectorAll('input, select')) if (['rule_code', 'message', 'severity'].includes(input.name)) input.disabled = true;
    row.querySelector('button').disabled = true;
  }
}
async function prepareReview(activity) {
  for (const el of $('review-form').querySelectorAll('input, select, textarea, button')) el.disabled = false;
  $('save-review').disabled = true;
  reviewDirty = false; aiRequest = null; aiAvailable = false;
  $('ai-include-photos').checked = false; $('run-ai-review').disabled = true; $('ai-review-message').textContent = 'Checking AI review availability…';
  selectedActivity = activity; configureAI(activity); $('review-message').textContent = '';
  $('decision').value = activity.status; $('review-note').value = activity.review_note || '';
  $('delegate').replaceChildren(new Option('Unassigned', '')); $('flag-editor').replaceChildren();
  for (const flag of activity.flags || []) addFlag(flag);
  try {
    const reviewers = await api(`/projects/${activity.project_id}/reviewers`);
    if (selectedActivity !== activity) return;
    $('delegate').append(...reviewers.map(r => new Option(r.full_name, r.id))); $('delegate').value = activity.reviewer_id || ''; $('save-review').disabled = false;
  } catch (error) { $('review-message').textContent = error.message; }
}
$('add-flag').onclick = () => { addFlag(); reviewDirty = true; $('run-ai-review').disabled = true; };
$('review-form').onsubmit = async event => {
  event.preventDefault(); const activity = selectedActivity;
  const button = event.submitter; button.disabled = true;
  try {
    const updated = await api(`/activities/${activity.id}/review`, 'PATCH', {revision: activity.review_revision,
      status: $('decision').value, reviewer_id: $('delegate').value || null, note: $('review-note').value, flags: readRows('flag-editor')});
    showDetail(updated); $('review-message').textContent = 'Review saved.'; await loadRecords();
  } catch (error) { $('review-message').textContent = error.message; }
  finally { button.disabled = false; }
};

function photoLocationText(photo) {
  const v = photo.location_verification || {status: 'not_checked'};
  const label = {matched: 'GPS matches site', outside_site: 'GPS outside allowed distance', missing_gps: 'No embedded GPS', invalid_metadata: 'Invalid or unreadable photo metadata', site_unconfigured: 'Site location not configured', not_checked: 'GPS not checked (older report)'}[v.status] || v.status;
  return `${label}${v.latitude != null ? ` · Photo: ${v.latitude.toFixed(6)}, ${v.longitude.toFixed(6)}` : ''}${v.distance_m != null ? ` · ${v.distance_m} m from site (allowed ${v.radius_m} m)` : ''}`;
}
function initSiteMap() {
  if (siteMap || !window.L) return;
  siteMap = L.map('site-map').setView([20, 0], 2);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'}).addTo(siteMap);
  siteMap.on('click', event => {
    if (!$('location-site').value) return;
    $('site-lat').value = event.latlng.lat.toFixed(6); $('site-lng').value = event.latlng.wrap().lng.toFixed(6);
    updateSitePin(); $('site-location-message').textContent = 'Pin changed. Save the site location to apply it.';
  });
}
function updateSitePin(recenter = false) {
  initSiteMap(); if (!siteMap) return;
  if (sitePin) { siteMap.removeLayer(sitePin); sitePin = null; }
  if (siteRadius) { siteMap.removeLayer(siteRadius); siteRadius = null; }
  const lat = Number($('site-lat').value), lng = Number($('site-lng').value), radius = Number($('site-radius').value);
  if (!$('site-lat').value || !$('site-lng').value || !Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) return;
  sitePin = L.circleMarker([lat, lng], {radius: 7, color: '#145c43', fillOpacity: 1}).addTo(siteMap);
  if (Number.isFinite(radius) && radius >= 1 && radius <= 100000) siteRadius = L.circle([lat, lng], {radius, color: '#145c43', fillOpacity: 0.1}).addTo(siteMap);
  if (recenter) siteMap.setView([lat, lng], 16);
}
function showSiteLocation() {
  const site = projectSites.find(s => s.id === $('location-site').value);
  $('site-lat').value = site?.latitude ?? ''; $('site-lng').value = site?.longitude ?? '';
  $('site-address').value = site?.address || ''; $('site-radius').value = site?.verification_radius_m ?? 100;
  $('save-site-location').disabled = !site;
  $('site-location-message').textContent = !site ? 'No sites in this project.' : site.latitude == null ? 'Pin this site before photo locations can be matched.' : 'Saved site location loaded.';
  updateSitePin(true);
  if (!window.L) $('site-location-message').textContent += ' Map unavailable; enter coordinates above.';
}
$('location-site').addEventListener('change', showSiteLocation);
for (const id of ['site-lat', 'site-lng', 'site-radius']) $(id).addEventListener('input', () => updateSitePin());
$('site-location-form').addEventListener('submit', async event => {
  event.preventDefault(); const site = projectSites.find(s => s.id === $('location-site').value); if (!site) return;
  $('save-site-location').disabled = true;
  try {
    const updated = await api(`/projects/${site.project_id}/sites/${site.id}`, 'PATCH', {
      latitude: Number($('site-lat').value), longitude: Number($('site-lng').value),
      verification_radius_m: Number($('site-radius').value), address: $('site-address').value});
    projectSites = projectSites.map(s => s.id === updated.id ? updated : s);
    loadWorkflow();
    $('site-location-message').textContent = 'Site location saved. New photo submissions will be compared with this point.';
  } catch (error) { $('site-location-message').textContent = error.message; }
  finally { $('save-site-location').disabled = false; }
});

async function configureAI(activity) {
  try {
    const config = await api('/ai-review/config');
    if (selectedActivity !== activity) return;
    aiAvailable = config.enabled && activity.status !== 'approved' && !activity.corrected_by;
    $('run-ai-review').disabled = !aiAvailable || aiFlight || reviewDirty;
    $('ai-review-message').textContent = !config.enabled ? 'AI review is unavailable. Ask your administrator to enable it.' :
      activity.status === 'approved' || activity.corrected_by ? 'Open the current report awaiting review to use AI.' :
      (() => { const latest = [...(activity.history || [])].reverse().find(event => event.details.ai_review); return latest ? `Last AI review: ${latest.details.ai_review.summary}` : 'Ready. AI suggestions are added to the report and recorded in its history.'; })();
  } catch (error) { if (selectedActivity === activity) $('ai-review-message').textContent = error.message; }
}
$('review-form').addEventListener('input', () => {
  reviewDirty = true; $('run-ai-review').disabled = true;
  $('ai-review-message').textContent = 'Save your review changes before running AI review.';
});
$('run-ai-review').addEventListener('click', async () => {
  const activity = selectedActivity; if (!activity || aiFlight || reviewDirty || !aiAvailable) return;
  const includePhotos = $('ai-include-photos').checked;
  if (!aiRequest || aiRequest.activity !== activity.id || aiRequest.revision !== activity.review_revision || aiRequest.include_photos !== includePhotos) {
    aiRequest = {activity: activity.id, request_id: crypto.randomUUID(), revision: activity.review_revision, include_photos: includePhotos};
  }
  const sent = aiRequest; aiFlight = true; $('run-ai-review').disabled = true; $('ai-include-photos').disabled = true;
  $('ai-review-message').textContent = 'AI is reviewing this report…';
  // Keep human review edits from being overwritten when the completed review reloads.
  const controls = [...$('review-form').querySelectorAll('input, select, textarea, button')];
  const previous = controls.map(el => el.disabled); controls.forEach(el => { el.disabled = true; });
  try {
    const result = await api(`/activities/${activity.id}/ai-review`, 'POST', {request_id: sent.request_id, revision: sent.revision, include_photos: sent.include_photos});
    if (selectedActivity !== activity) return;
    if (result.run.status === 'running') {
      $('ai-review-message').textContent = 'This AI review is still running. Try the button again shortly to retrieve the same request.';
    } else if (result.run.status === 'completed') {
      controls.forEach((el, index) => { el.disabled = previous[index]; });
      showDetail(result.activity);
      $('ai-review-message').textContent = `AI review complete: ${result.run.summary} Review any AI suggestions below.`;
      await loadRecords();
    } else {
      aiRequest = null; $('ai-review-message').textContent = 'That AI review did not complete. Refresh the report and try again.';
    }
  } catch (error) {
    if (selectedActivity === activity) {
      $('ai-review-message').textContent = error.message;
      if (error.message && /changed|did not complete|already running/i.test(error.message)) aiRequest = null;
    }
  } finally {
    aiFlight = false; $('ai-include-photos').disabled = false;
    if (selectedActivity === activity) controls.forEach((el, index) => { el.disabled = previous[index]; });
    $('run-ai-review').disabled = !aiAvailable || reviewDirty;
  }
});

$('create-site-form').addEventListener('submit',async event=>{
  event.preventDefault();const project=$('project').value,name=$('new-site-name').value.trim();if(!project)return;
  const button=event.submitter;button.disabled=true;
  try{await api(`/projects/${project}/sites`,'POST',{name});$('new-site-name').value='';await loadProject();message('Site created. Select it in site settings and pin its location.','success');}
  catch(error){message(error.message,'error');}finally{button.disabled=false;}
});

$('project-settings').addEventListener('toggle',()=>{if($('project-settings').open&&siteMap)requestAnimationFrame(()=>siteMap.invalidateSize());});
$('ai-criteria-form').addEventListener('submit',async event=>{
  event.preventDefault();const project=projects.find(p=>p.id===$('project').value);if(!project)return;
  const button=event.submitter;button.disabled=true;
  try{
    const ai_review={checks:[...event.currentTarget.querySelectorAll('input[name=check]:checked')].map(input=>input.value),guidance:$('ai-guidance').value.trim()};
    const updated=await api(`/projects/${project.id}/configuration`,'PATCH',{...project.evidence_config,ai_review});
    projects=projects.map(p=>p.id===updated.id?updated:p);$('ai-criteria-message').textContent='AI review criteria saved.';
  }catch(error){$('ai-criteria-message').textContent=error.message;}finally{button.disabled=false;}
});

function updateQueueButtons() {
  for (const button of document.querySelectorAll('#attention-queues button')) button.setAttribute('aria-pressed',String(button.dataset.queue===attentionQueue));
}
async function loadWorkflow(ticket=sequence) {
  if (!$('project').value) return;
  const projectId=$('project').value, params=new URLSearchParams();if($('site').value)params.set('site_id',$('site').value);
  try {
    const result=await api(`/projects/${projectId}/workflow?${params}`);
    if(ticket!==sequence||projectId!==$('project').value)return;
    for(const [key,value] of Object.entries(result.counts)){
      const counter=document.querySelector(`[data-count="${key}"]`);if(counter)counter.textContent=value;
    }
    const setup=result.setup, list=$('setup-list');list.replaceChildren();
    const items=[setup.site_count ? 'Project has sites.' : 'Create at least one site in Project settings.',
      setup.unlocated_sites.length ? 'Pin each site location in Project settings so photo GPS can be compared.' : 'All existing sites have location coordinates.',
      setup.active_workers ? 'Active workers are assigned.' : 'Ask an administrator to assign an active farmer to this project.',
      setup.required_field_count ? 'Required report fields are configured.' : 'Review required fields before collecting reports.'];
    for(const text of items){const li=document.createElement('li');li.textContent=text;list.append(li);}
    if(setup.unlocated_sites.length){const li=document.createElement('li');const label=document.createElement('span');label.textContent='Sites needing location: ';const names=document.createElement('span');names.translate=false;names.textContent=setup.unlocated_sites.map(site=>site.name).join(', ');li.append(label,names);list.append(li);}
    $('setup-message').textContent=setup.ready?'Project setup checks passed.':'Some project setup checks need attention.';
    $('setup-checks').dataset.ready=String(setup.ready);
  } catch(error){if(ticket===sequence)$('setup-message').textContent='Could not check project setup. Refresh records to try again.';}
}
$('attention-queues')?.addEventListener('click',event=>{
  const button=event.target.closest('button[data-queue]');if(!button)return;
  attentionQueue=button.dataset.queue;$('status').value='';updateQueueButtons();loadRecords();
});
$('open-project-settings')?.addEventListener('click',()=>{
  $('project-settings').open=true;$('project-settings').scrollIntoView({behavior:'smooth',block:'start'});
  requestAnimationFrame(()=>siteMap?.invalidateSize());
});
