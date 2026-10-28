const $ = id => document.getElementById(id);
const statusLabel = s => ({submitted:'In review', flagged:'In review (flagged)', approved:'Accepted', rejected:'Rejected'}[s] || s);
async function api(path, method = 'GET', data) {
  const response = await fetch(path, {method, headers: {'Content-Type':'application/json', 'X-CSRF-Token':document.querySelector('meta[name=csrf-token]').content}, ...(data ? {body: JSON.stringify(data)} : {})});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Could not load reports.');
  return body;
}
let sequence = 0;
async function load() {
  const ticket = ++sequence; $('reports').replaceChildren();
  if (!$('project').value) { $('message').textContent = 'No assigned projects.'; return; }
  $('message').textContent = 'Loading reports…';
  try {
    const rows = await api(`/projects/${$('project').value}/activities`);
    if (ticket !== sequence) return;
    for (const a of rows) {
      const article = document.createElement('section'); article.className = 'card';
      const heading = document.createElement('h2'); heading.textContent = `${a.site_name} · ${statusLabel(a.status)}`; article.append(heading);
      const details = document.createElement('dl');
      const values = {'Report ID': a.id, 'Submitted': a.received_at, 'Review delegate': a.reviewer_name || 'Unassigned', 'Review notes': a.review_note || 'No review notes', ...a.data};
      for (const [key, value] of Object.entries(values)) {
        const dt = document.createElement('dt'), dd = document.createElement('dd'); dt.textContent = key.replaceAll('_',' '); dd.textContent = String(value ?? ''); details.append(dt,dd);
      }
      article.append(details);
      for (const f of a.flags) {
        const text = document.createElement('p'); text.textContent = `${f.source === 'llm' ? 'AI suggestion · ' : ''}${f.severity} · ${f.status}: ${f.message}${f.resolution_note ? ' — ' + f.resolution_note : ''}`; article.append(text,flagEvidenceLinks(f,a));
      }
      const photos = document.createElement('details'), summary = document.createElement('summary'); summary.textContent = 'Photo evidence'; photos.append(summary);
      for (const p of a.photos) {
        const img = document.createElement('img'); img.src = p.url; img.alt = p.category; img.loading = 'lazy'; img.style.maxWidth = '100%'; const text = document.createElement('p');
        const v = p.location_verification || {status: 'not_checked'};
        text.textContent = `${p.category.replaceAll('_',' ')}: ${v.status.replaceAll('_',' ')}${v.latitude != null ? ` · GPS ${v.latitude}, ${v.longitude}` : ''}${v.distance_m != null ? ` · ${v.distance_m} m from site; allowed ${v.radius_m} m` : ''}`;
        photos.append(text, img);
      }
      article.append(photos, reportLinks(a), reportTimeline(a));
      if (['flagged','rejected'].includes(a.status) && !a.corrected_by) {
        const link=document.createElement('a'); link.className='correction-link'; link.href=`/field?correct=${a.id}`; link.textContent='Correct this report and replace photos'; article.append(link);
      }
      if (a.corrected_by) { const note=document.createElement('p'); note.textContent='This report has a newer correction. The original evidence is preserved.'; article.append(note); }
      const form = document.createElement('form'); form.className='human-flag-form';
      const label=document.createElement('label'); label.textContent='Report an issue with this report';
      const input=document.createElement('textarea'); input.required=true; input.maxLength=1000; input.rows=2; label.append(input);
      const button=document.createElement('button'); button.type='submit'; button.className='secondary'; button.textContent='Flag for manager review';
      const note=document.createElement('p'); note.setAttribute('role','status'); form.append(label,button,note);
      const flagId=crypto.randomUUID();
      form.addEventListener('submit',async event => {
        event.preventDefault(); button.disabled=true;
        try { await api(`/activities/${a.id}/flags`,'POST',{id:flagId,revision:a.review_revision,message:input.value.trim()}); await load(); }
        catch(error) { note.textContent=error.message; button.disabled=false; }
      });
      article.append(form); $('reports').append(article);
    }
    $('message').textContent = rows.length ? `${rows.length} reports` : 'You have not submitted reports for this project.';
  } catch (error) { if (ticket === sequence) $('message').textContent = error.message; }
}
$('project').onchange = load; $('refresh').onclick = async()=>{await load();await loadInbox();};
(async () => {
  try {
    const projects = await api('/projects'); $('project').append(...projects.map(p => new Option(p.name,p.id)));
    const requested=new URL(window.location.href).searchParams.get('report');
    if(requested){const report=await api(`/activities/${encodeURIComponent(requested)}`);$('project').value=report.project_id;}
    await load();await loadInbox();
  } catch (error) { $('message').textContent = error.message; }
})();

async function loadInbox(){
  try{
    const notices=await api('/notifications');$('notifications').replaceChildren();
    for(const notice of notices){
      const row=document.createElement('p');const link=document.createElement('a');link.href='/field/reports?report='+notice.activity_id;link.textContent=notice.message;row.append(link);
      if(!notice.read_at){const button=document.createElement('button');button.type='button';button.className='secondary';button.textContent='Mark read';button.onclick=async()=>{try{await api('/notifications/'+notice.id,'PATCH',{read:true});await loadInbox();}catch(error){$('message').textContent=error.message;}};row.append(button);}
      $('notifications').append(row);
    }
    $('notifications-heading').textContent=`Review updates (${notices.filter(n=>!n.read_at).length} unread)`;
  }catch(error){$('notifications').textContent=error.message;}
}
