(() => {
  const el = id => document.getElementById(id);
  let ticket = 0;
  const status = {submitted:'In review',flagged:'In review (flagged)',approved:'Accepted',rejected:'Rejected',draft:'Draft'};
  const roles = {manager:'Project manager',field_worker:'Farmer',admin:'Administrator'};
  async function api(path, data) {
    const response = await fetch(path, {method:data?'PATCH':'GET',headers:{'Content-Type':'application/json','X-CSRF-Token':document.querySelector('meta[name=csrf-token]').content},...(data?{body:JSON.stringify(data)}:{})});
    if(response.status===401){location.assign('/login');throw Error('Please sign in again.');}
    const body=await response.json();if(!response.ok)throw Error(body.error||'Could not load profile.');return body;
  }
  async function load(){
    const current=++ticket;el('profile-message').textContent='Loading profile…';el('profile-reports').replaceChildren();
    try{
      const p=await api(`/api/profiles/${encodeURIComponent(el('person').value)}?days=${el('period').value}`);if(current!==ticket)return;
      el('profile-name').textContent=p.full_name;el('profile-role').textContent=roles[p.role];el('profile-email').textContent=p.email||'';
      el('profile-edit').hidden=!p.is_self;el('full-name').value=p.full_name;
      el('weekly-count').textContent=p.summary.submitted_last_week;el('returned-count').textContent=p.summary.by_status.rejected||0;
      el('profile-projects').replaceChildren(...p.projects.map(project=>{const li=document.createElement('li');li.textContent=project.name;return li;}));
      const names=Object.fromEntries(p.projects.map(project=>[project.id,project.name]));
      for(const report of p.reports){
        const row=document.createElement('tr');
        for(const [i,value] of [names[report.project_id],report.site,report.submitted_by,status[report.status]||report.status,report.last_action_by||'Unassigned',report.review_note||'No review notes'].entries()){
          const td=document.createElement('td');td.dataset.label=['Project','Site','Submitted by','Status','Last action by','Review notes'][i];td.textContent=value;if([0,1,2,4,5].includes(i))td.translate=false;row.append(td);
        }
        const td=document.createElement('td');td.dataset.label='Details';
        if(p.viewer_role!=='admin'){const a=document.createElement('a');a.textContent='View report';a.href=(p.viewer_role==='manager'?'/manager':'/field/reports')+'?report='+encodeURIComponent(report.id);td.append(a);}
        else{td.textContent=report.id;td.translate=false;}
        row.append(td);el('profile-reports').append(row);
      }
      el('profile-empty').hidden=p.reports.length!==0;el('profile-limit').hidden=!p.truncated;el('profile-message').textContent='';
    }catch(error){if(current===ticket)el('profile-message').textContent=error.message;}
  }
  el('person').onchange=load;el('period').onchange=load;
  el('profile-edit-form').onsubmit=async event=>{event.preventDefault();const button=event.submitter;button.disabled=true;try{const updated=await api('/api/profiles/me',{full_name:el('full-name').value});const option=[...el('person').options].find(o=>o.value===updated.id);if(option)option.textContent=updated.full_name;await load();el('profile-message').textContent='Profile saved.';}catch(error){el('profile-message').textContent=error.message;}finally{button.disabled=false;}};
  (async()=>{try{const data=await api('/api/people');el('person').replaceChildren(...data.people.map(p=>new Option(p.full_name,p.id)));el('person').translate=false;const requested=new URL(location.href).searchParams.get('person');el('person').value=data.people.some(p=>p.id===requested)?requested:data.me;await load();}catch(error){el('profile-message').textContent=error.message;}})();
})();
