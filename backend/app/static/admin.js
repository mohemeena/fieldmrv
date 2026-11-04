const $ = id => document.getElementById(id);
const csrf = document.querySelector('meta[name=csrf-token]').content;
const self = document.querySelector('meta[name=user-id]').content;
let users = [], projects = [], memberSequence = 0, busy = false;
function message(text, kind = '') { $('message').textContent = text; $('message').dataset.kind = kind; }
async function api(path, method = 'GET', body) {
  const response = await fetch(path, {method, headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
    ...(body !== undefined ? {body: JSON.stringify(body)} : {})});
  if (response.status === 401) { window.location.assign('/login'); throw new Error('Please sign in again.'); }
  if (response.status === 204) return null;
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed.');
  return result;
}
const roleName = role => ({admin: 'Admin', manager: 'Project manager', field_worker: 'Field worker'}[role] || role);
function cell(row, value) { const td = document.createElement('td'); td.textContent = value; row.append(td); }
function action(row, label, handler, disabled = false) {
  const td = document.createElement('td'), button = document.createElement('button');
  button.type = 'button'; button.className = 'secondary'; button.textContent = label; button.disabled = disabled;
  button.addEventListener('click', handler); td.append(button); row.append(td);
}
function renderUsers() {
  $('users').replaceChildren();
  for (const user of users) {
    const row = document.createElement('tr');
    for (const value of [user.full_name, user.username || 'No login', user.email, roleName(user.role), user.is_active ? 'Active' : 'Inactive']) cell(row, value);
    for(const td of [...row.children].slice(0,3))td.translate=false;
    const profile=document.createElement('a');profile.href='/people?person='+encodeURIComponent(user.id);profile.textContent=user.full_name;row.children[0].replaceChildren(profile);
    action(row, user.id === self ? 'Your account' : user.is_active ? 'Deactivate' : 'Reactivate', () => mutate(async () => {
      await api(`/admin/users/${user.id}`, 'PATCH', {is_active: !user.is_active});
      await reload(); message(`${user.username || user.full_name} ${user.is_active ? 'deactivated' : 'reactivated'}.`, 'success');
    }), user.id === self);
    $('users').append(row);
  }
  $('member').replaceChildren(new Option('Choose an account', ''), ...users.filter(user => user.is_active && user.role !== 'admin').map(user => new Option(`${user.full_name} · ${user.username || 'No login'} · ${roleName(user.role)}`, user.id)));
}
async function loadMembers() {
  const ticket = ++memberSequence;
  $('members').replaceChildren(); $('empty-members').hidden = true;
  if (!$('project').value) return;
  const projectId = $('project').value;
  const members = await api(`/admin/projects/${projectId}/members`);
  if (ticket !== memberSequence) return;
  for (const member of members) {
    const row = document.createElement('tr');
    for (const value of [member.full_name, member.username || 'No login', roleName(member.project_role), member.is_active ? 'Active' : 'Inactive']) cell(row, value);
    action(row, 'Remove access', () => mutate(async () => {
      await api(`/admin/projects/${projectId}/members/${member.id}`, 'DELETE');
      await loadMembers(); message('Project access removed. Submitted evidence is preserved.', 'success');
    }));
    $('members').append(row);
  }
  $('empty-members').hidden = members.length !== 0;
}
async function reload(selected = $('project').value) {
  [users, projects] = await Promise.all([api('/admin/users'), api('/admin/projects')]);
  renderUsers();
  $('invite-projects').replaceChildren(...projects.map(p => new Option(p.name, p.id)));
  $('project').replaceChildren(new Option('Choose a project', ''), ...projects.map(project => new Option(project.name, project.id)));
  $('project').value = projects.some(project => project.id === selected) ? selected : projects[0]?.id || '';
  await loadMembers();
}
function lock(value) {
  for (const el of document.querySelectorAll('main button, main input, main select, main textarea')) el.disabled = value;
  if (!value) {
    // Preserve the self-deactivation restriction after a request finishes.
    for (const row of $('users').children) {
      const button = row.querySelector('button');
      if (button?.textContent === 'Your account') button.disabled = true;
    }
  }
}
async function mutate(work) {
  if (busy) return;
  busy = true; lock(true); message('Saving…');
  try { await work(); }
  catch (error) { message(error.message, 'error'); }
  finally { busy = false; lock(false); }
}
$('create-user').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget, body = Object.fromEntries(new FormData(form));
  mutate(async () => {
    const user = await api('/admin/users', 'POST', body);
    form.reset(); await reload(); message(`Account ${user.username} created. Assign it to a project below.`, 'success');
  });
});
$('create-project').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget, body = Object.fromEntries(new FormData(form));
  mutate(async () => {
    const project = await api('/admin/projects', 'POST', body);
    form.reset(); await reload(project.id); message('Project created. Assign its manager and field workers below.', 'success');
  });
});
$('assign-member').addEventListener('submit', event => {
  event.preventDefault();
  const project = $('project').value, member = $('member').value;
  mutate(async () => {
    await api(`/admin/projects/${project}/members/${member}`, 'PUT');
    await loadMembers(); message('Project access assigned.', 'success');
  });
});
$('project').addEventListener('change', () => loadMembers().catch(error => message(error.message, 'error')));
$('refresh').addEventListener('click', () => mutate(async () => { await reload(); message('Accounts and projects refreshed.', 'success'); }));
(async () => {
  busy = true; lock(true);
  try { await reload(); message('Ready to manage accounts and project access.', 'success'); }
  catch (error) { message(error.message, 'error'); }
  finally { busy = false; lock(false); }
})();

$('invite-users').addEventListener('submit', event => {
  event.preventDefault(); const form = event.currentTarget;
  const body = {emails: form.elements.emails.value.split(/[\s,;]+/).filter(Boolean), role: form.elements.role.value,
    project_ids: [...$('invite-projects').selectedOptions].map(o => o.value)};
  mutate(async () => {
    const result = await api('/admin/invitations', 'POST', body);
    $('invite-results').textContent = result.results.map(r => `${r.email}: ${r.status.replaceAll('_',' ')}`).join(' · ');
    message('Invitation delivery completed. Check the result for each address.');
  });
});
