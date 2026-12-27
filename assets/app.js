'use strict';

const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const state = {
  user: null, csrf: '', collections: [], rows: [], deleted: [], record: null, editing: false,
  page: new URLSearchParams(location.search).get('page') === 'documents' ? 'documents' : 'dashboard', settingsOpen: false, collection: '', query: '', status: '', draft: null, dirty: false,
  selected: new Set(), selecting: false, deletedSelected: new Set(), deletedSelecting: false,
  navigation: [], importSelected: new Set(), importSelecting: false, departmentsOpen: false, department: '', departments: [], directory: [], inboxScope:'all', year:'', date:'', registerKind:'', registerKey:'', catalog:[], internalOpen:false, externalOpen:false, internalDirection:'', sortColumn:''
};
const departments = {ORD:'Office of the Regional Director', AFS:'Administrative and Finance Section', OPS:'Operations'};
const mappingLabels = {
  hard:'Hard copy routed', reference:'Reference no.', subject:'Subject',
  assigned:'Assigned to', action:'Requested actions', status:'Status'
};
const actions = [
  'Approved', 'Disapproved', 'Request Initial/Signature', 'Appropriate Staff Action',
  'Comment/Recommendation', 'Rewrite/Redraft', 'For Reference/Information', 'See Me / Call Me', 'File'
];
const standard = ['Hard Copy Routed', 'Ref. No.', 'Subject', 'Assigned to', 'Requested Actions',
  'Action Taken', 'MOV 1', 'MOV 2', 'Status'];
const actionTakenOptions = ['Acknowledged receipt', 'Under review', 'Coordinated with concerned office',
  'Prepared response', 'Submitted required document', 'Forwarded for approval', 'Filed', 'Completed'];
const shapes = {
  settings:'<path d="m9 3-.5 3-2 1-2.8-1-2 3 2.3 2v2L1.7 15l2 3 2.8-1 2 1 .5 3h4l.5-3 2-1 2.8 1 2-3-2.3-2v-2l2.3-2-2-3-2.8 1-2-1-.5-3z"/><circle cx="11" cy="12" r="3"/>',
  travel:'<path d="m3 12 7-2 4-7 3 1-2 6 6 3-1 2-7-1-4 5-2-1 1-5-5 1z"/>',
  back:'<path d="m12 5-7 7 7 7M5 12h15"/>',
  chevron:'<path d="m9 5 7 7-7 7"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  file:'<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/>',
  upload:'<path d="M12 16V3m-4 4 4-4 4 4M4 16v5h16v-5"/>',
  download:'<path d="M12 3v13m-4-4 4 4 4-4M4 16v5h16v-5"/>',
  trash:'<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>',
  users:'<circle cx="9" cy="8" r="3"/><path d="M3 21v-2a6 6 0 0 1 12 0v2m1-17a3 3 0 0 1 0 6m3 11v-2a6 6 0 0 0-3-5"/>',
  user:'<circle cx="12" cy="7" r="4"/><path d="M4 21v-2a8 8 0 0 1 16 0v2Z"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  check:'<path d="m5 12 4 4 10-10"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  print:'<path d="M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1"/>',
  refresh:'<path d="M20 7v5h-5M4 17v-5h5M5 7a8 8 0 0 1 13-2l2 2M4 17l2 2a8 8 0 0 0 13-2"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10h.01"/>',
  help:'<circle cx="12" cy="12" r="9"/><path d="M9.5 8a2.5 2.5 0 0 1 5 0c0 2-2.5 2-2.5 4m0 4h.01"/>',
  logout:'<path d="M9 3H4v18h5m0-9h12m-4-4 4 4-4 4"/>',
  lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4m-4 5v2"/>',
  eye:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
  eyeoff:'<path d="m3 3 18 18M10.6 5.1 12 5c6 0 10 7 10 7a20 20 0 0 1-3.2 3.7M6.1 6.1C3.5 8.2 2 12 2 12s4 7 10 7a11 11 0 0 0 5.9-1.9M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  close:'<path d="m6 6 12 12M6 18 18 6"/>',
  folderplus:'<path d="M3 6h7l2 3h9v12H3zM16 12v6m-3-3h6"/>',
  layers:'<path d="m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5"/>',
  archive:'<rect x="3" y="3" width="18" height="4" rx="1"/><path d="M5 7v14h14V7M9 11h6"/>',
  folder:'<path d="M3 6h7l2 3h9v12H3z"/>',
  edit:'<path d="m14 5 5 5M4 20l5-1L21 7l-5-5L4 14v6Z"/>'
};
const icon = name => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + shapes[name] + '</svg>';
const button = (label, action, variant = '', symbol = '') =>
  '<button type="button" class="btn ' + variant + '" data-action="' + action + '">' +
  (symbol ? icon(symbol) : '') + label + '</button>';
const opts = (values, selected = '') => values.map(item => {
  const [value, label] = Array.isArray(item) ? item : [item, item];
  return '<option value="' + esc(value) + '"' + (value === selected ? ' selected' : '') + '>' + esc(label) + '</option>';
}).join('');
const editor = () => ['admin', 'records'].includes(state.user?.role);
const mapped = (r, key) => String(r.cells[r.mappings[key]] || '').trim();
const statuses = ['For routing', 'Received', 'Pending', 'Ongoing', 'Completed', 'For Comment', 'For Signature'];
const statusNames = {forrouting:'For routing',routed:'For routing',received:'Received',pending:'Pending',ongoing:'Ongoing',completed:'Completed',forcomment:'For Comment',forsignature:'For Signature',forcommentrecommendation:'For Comment',signatureinitial:'For Signature'};
const canonicalStatus = value => Object.hasOwn(statusNames,normalize(value)) ? statusNames[normalize(value)] : value || 'For routing';
const statusOf = r => r.preserve_source&&!mapped(r,'status')?'':canonicalStatus(mapped(r, 'status'));
const departmentName = code => code==='__unassigned__' ? 'Documents awaiting division assignment' : state.departments.find(d=>d.code===code)?.name || departments[code] || code;
const inDepartment = (record,code) => !code || (code==='__unassigned__' ? !record.departments?.length : record.departments?.includes(code));
const inInbox = (record,scope=state.inboxScope) => scope==='classification' ? Boolean(record.needs_classification || (record.register_key==='internal-1'&&!record.internal_direction)) : scope==='interdivision' ? Boolean(record.is_inter_division ?? record.departments?.length>1) : scope==='personal' ? (record.assigned_user_ids||[record.assigned_user_id]).includes(state.user.id) : scope==='department' ? (record.shared_divisions||(!record.assigned_user_id?record.departments:[])).includes(state.user.department) : true;
const newBadge = record => record.is_new ? '<span class="new-badge">New</span>' : '';
const inPeriod = record => (!state.year || String(record.year||String(record.created||'').slice(0,4))===state.year) && (!state.date || record.routed_date===state.date);
function yearFilter() {
  const years=[...new Set((state.page==='dashboard'?(state.dashboard?.years||[]):[...state.rows,...state.deleted].map(r=>String(r.year||String(r.created||'').slice(0,4)))).concat(state.year).filter(v=>/^\d{4}$/.test(v)))].sort();
  return '<label class="year-filter" title="Reference-number year; otherwise routed date or registration year. On Dashboard, Year filters register overview, not daily activity or current tasks."><span>Year</span><select data-year-filter aria-label="Filter record year">'+opts([['','All years'],...years],state.year)+'</select></label>';
}
function dateFilter() {
  return '<label class="date-filter" title="On Dashboard: activity day (blank means today); register overview uses routed date. On register: Hard Copy Routed, falling back to registration date."><span>Date</span><input type="date" data-date-filter aria-label="Filter routed date" value="'+esc(state.date)+'"></label>';
}
function commentField(value,editable,status) {
  return '<section class="comment-section full" data-comment-section '+(status!=='For Comment'&&!value?'hidden':'')+'><label><span class="field-label">Comments / recommendations</span>'+
    (editable?'<textarea name="commentText" maxlength="20000" rows="4" placeholder="Enter your comments or recommendations…">'+esc(value)+'</textarea>':'<div class="display-value">'+esc(value||'No comments yet.')+'</div>')+
    '</label><small>Saved with the editor’s name and time in Activity history. Earlier comments remain available after a status change.</small></section>';
}
function updateCommentVisibility() {
  const form=$('newForm')||$('recordForm');
  if(!form)return;
  const draft=$('newForm')?state.newDraft:state.record,section=form.querySelector('[data-comment-section]');
  if(!section||!draft)return;
  const index=draft.columns.indexOf(draft.mappings.status),input=form.elements['cell'+index];
  const status=input?canonicalStatus(formCell(form,index)):canonicalStatus(state.draft?.[draft.mappings.status]);
  section.hidden=status!=='For Comment'&&!(form.elements.commentText?.value||draft.comment_text);
}
document.addEventListener('change',e=>{
  if(e.target.matches('[data-year-filter]')){state.year=e.target.value;state.collection='';render();return;}
  if(e.target.matches('[data-date-filter]')){state.date=e.target.value;render();return;}
  if(e.target.type!=='file')return;
  const zone=e.target.closest('.file-drop'),label=zone?.querySelector('.drop-selection');
  if(label)label.textContent=[...e.target.files].map(f=>f.name).join(' · ');
  if(e.target.hasAttribute('data-launch-import')&&e.target.files.length)importDialog(e.target.files);
});
const fileDrag = e => [...(e.dataTransfer?.types||[])].includes('Files');
document.addEventListener('dragover',e=>{
  if(!fileDrag(e))return;e.preventDefault();
  const zone=e.target.closest('.file-drop');
  if(zone){zone.classList.add('drag-active');e.dataTransfer.dropEffect='copy';}
});
document.addEventListener('dragleave',e=>{
  const zone=e.target.closest('.file-drop');if(zone&&!zone.contains(e.relatedTarget))zone.classList.remove('drag-active');
});
document.addEventListener('drop',e=>{
  if(!fileDrag(e))return;e.preventDefault();
  document.querySelectorAll('.drag-active').forEach(zone=>zone.classList.remove('drag-active'));
  const zone=e.target.closest('.file-drop'),input=zone?.querySelector('input[type=file]'),files=e.dataTransfer.files;
  if(!input)return toast('Drop files into an import, source or attachment area.');
  if(input.disabled||zone.querySelector('[data-action=sourcefile]:disabled'))return toast('Wait for the current file operation to finish.');
  if(!files.length)return toast('Drop files, rather than a folder.');
  if(!input.multiple&&files.length>1)return toast('Import one source file at a time. Supporting attachments accept multiple files.');
  if([...files].some(f=>f.size>25*1024*1024))return toast('Each file must be up to 25 MB.');
  input.files=files;input.dispatchEvent(new Event('change',{bubbles:true}));
});
const documentSelection = () => state.page==='deleted' ? state.deletedSelected : state.selected;
const isSelecting = () => state.page==='deleted' ? state.deletedSelecting : state.selecting;
const subjectOf = r => mapped(r, 'subject') || Object.values(r.cells).find(Boolean) || 'Untitled document';
const refOf = r => mapped(r, 'reference') || r.id.slice(0, 8).toUpperCase();
const normalize = s => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');
const pill = status => '<span class="pill ' + normalize(status) + '">' + esc(status||'—') + '</span>';
function formatDate(value) {
  const date = new Date(value);
  return isNaN(date) ? value : new Intl.DateTimeFormat('en-PH', {dateStyle:'medium', timeStyle:'short'}).format(date);
}
function toast(message) {
  $('toast').textContent = message;
  $('toast').hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $('toast').hidden = true, 5000);
}
async function api(path, body) {
  const config = body === undefined ? {} : {
    method: 'POST', headers: {'X-CSRF-Token': state.csrf},
    body: body instanceof FormData ? body : JSON.stringify(body)
  };
  if (body !== undefined && !(body instanceof FormData)) config.headers['Content-Type'] = 'application/json';
  const response = await fetch(path, config);
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'The request could not be completed.');
  return result;
}
function modal(title, subtitle, content, footer = '', size = 'medium') {
  $('dialog').dataset.size = size;
  $('dialog').innerHTML = '<header><div><h2 id="modalTitle">' + esc(title) + '</h2>' +
    (subtitle ? '<p>' + esc(subtitle) + '</p>' : '') + '</div>' +
    '<button type="button" class="btn icon" data-action="close" aria-label="Close dialog">' + icon('close') + '</button></header>' +
    '<div class="dialog-body">' + content + '</div><footer><div id="modalError" class="error" role="alert" hidden></div>' +
    '<div class="footer-actions">' + footer + '</div></footer>';
  $('dialog').setAttribute('aria-labelledby', 'modalTitle');
  if (!$('dialog').open) $('dialog').showModal();
  $('dialog').scrollTop = 0;
}
function showError(error) {
  const el = $('modalError');
  if(!$('dialog').open&&$('newError')){$('newError').hidden=false;$('newError').textContent=error.message;return;}
  if(!$('dialog').open&&$('recordError')){$('recordError').hidden=false;$('recordError').textContent=error.message;return;}
  if (el && $('dialog').open) {
    el.hidden = false;
    el.textContent = error.message;
  } else toast(error.message);
}
function dashboardQuery(extra={}){
  return new URLSearchParams({day:state.date,year:state.year,...extra}).toString();
}
async function loadDashboardData(){
  const key=dashboardQuery(), user=state.user?.id, csrf=state.csrf;
  const data=await api('/api/dashboard?'+key);
  if(state.user?.id===user && state.csrf===csrf && dashboardQuery()===key){
    state.dashboard=data;state.dashboardKey=key;
  }
}
async function loadData() {
  const user=state.user?.id, csrf=state.csrf;
  clearEvidenceCache();
  const [collections,rows,departmentList,directory,deleted,catalog] = await Promise.all([
    api('/api/collections'), api('/api/register?compact=1'), api('/api/departments'), api('/api/directory'),
    editor() ? api('/api/register?deleted=1&compact=1') : Promise.resolve([]), api('/api/register-catalog')]);
  if(state.user?.id!==user || state.csrf!==csrf)return;
  const byCollection=new Map(collections.map(c=>[c.id,c]));
  for(const r of [...rows,...deleted]){const c=byCollection.get(r.collection_id);if(c){r.columns=c.columns;r.mappings=c.mappings;r.collection_name=c.name;}}
  Object.assign(state,{collections,rows,departments:departmentList,directory,deleted,catalog,fullLoaded:true,dashboardKey:null});
  for (const [selection, rows] of [[state.selected,state.rows],[state.deletedSelected,state.deleted]]) {
    const available=new Set(rows.map(r=>r.id));
    for (const id of selection) if (!available.has(id)) selection.delete(id);
  }
  const sources=new Set(state.collections.filter(c=>c.count>0).map(c=>c.id));
  for (const id of state.importSelected) if (!sources.has(id)) state.importSelected.delete(id);
  if (state.collection && !state.collections.some(c => c.id === state.collection)) state.collection = '';
}
async function start() {
  try {
    const me = await api('/api/me');
    state.user = me.user;
    state.csrf = me.csrf;
    Object.assign(state,{fullLoaded:false,dashboard:null,dashboardKey:null,loadingWorkspace:null,workspaceTicket:null,dashboardTab:'actions',rows:[],deleted:[],collections:[],catalog:[],departments:[],directory:[]});
    if (!me.user) return login(me.setup);
    if(state.page==='dashboard'){
      [state.departments,state.directory,state.catalog]=await Promise.all([api('/api/departments'),api('/api/directory'),api('/api/register-catalog')]);
      await loadDashboardData();
    }else await loadData();
    render();
  } catch (err) { toast(err.message); }
}

/* Department login and offline recovery */
function passwordInput(name, label, autocomplete = 'current-password', loginField = false) {
  return '<label' + (loginField ? ' class="login-field"' : '') + '>' +
    (loginField ? '<span class="login-label">' + label + '</span>' : label) +
    '<span class="password-wrap">' + (loginField ? '<span class="login-input-icon">' + icon('lock') + '</span>' : '') +
    '<input type="password" name="' + name + '"' + (loginField ? ' placeholder="Enter your password"' : '') +
    ' required minlength="8" autocomplete="' + autocomplete + '">' +
    '<button type="button" data-reveal="' + name + '" aria-pressed="false" aria-label="Show ' + label.toLowerCase() + '">' + icon('eye') +
    '</button></span></label>';
}
function login(setup = false) {
  const form = setup
    ? '<form id="loginForm" class="stack"><label>Your full name<input name="name" required autocomplete="name"></label>' +
      '<label>Your username<input name="username" required autocomplete="username" placeholder="e.g. maria.santos"></label>' +
      passwordInput('password', 'Password', 'new-password') +
      '<div class="error" id="loginError" role="alert" hidden></div><button class="btn primary login-submit">Create administrator account</button></form>'
    : '<form id="loginForm" class="stack"><label class="login-field"><span class="login-label">Username</span>' +
      '<span class="login-input-wrap"><span class="login-input-icon">' + icon('user') + '</span>' +
      '<input name="username" placeholder="Enter your username" required autocomplete="username" spellcheck="false" autocapitalize="none"></span></label>' +
      passwordInput('password', 'Password', 'current-password', true) +
      '<div class="login-links"><button type="button" class="btn link" data-action="forgot">Forgot password?</button></div>' +
      '<div class="error" id="loginError" role="alert" hidden></div><button class="btn primary login-submit">Log in</button></form>';
  $('app').innerHTML = '<main class="login"><div class="login-shell">' +
    '<header class="login-header"><div class="login-brand">' +
    '<span class="login-seal"><img src="/assets/ncsc-official-logo.webp" alt="National Commission of Senior Citizens seal" width="1995" height="1995"></span>' +
    '<div class="login-agency"><span>Republic of the Philippines</span>' +
    '<strong>NATIONAL COMMISSION<br>OF SENIOR CITIZENS</strong></div></div>' +
    '<div class="login-office">Regional Office I</div></header>' +
    '<div class="login-content"><section class="login-story" aria-labelledby="loginTitle"><div class="login-title-block"><h1 id="loginTitle"><span>Document Routing &amp;</span>' +
    '<span class="login-title-highlight">Tracking System</span></h1><p class="login-tagline">Track. Route. Manage.</p></div></section>' +
    '<section class="login-panel" aria-labelledby="loginHeading">' +
    '<h2 id="loginHeading">' + (setup ? 'Set up your workspace' : 'Welcome back') + '</h2><p class="intro">' +
    (setup ? 'Create your administrator account under ORD to get started.' : 'Log in to your NCSC RO1 workspace.') +
    '</p>' + form + '<p class="login-foot">For authorized NCSC personnel only</p></section></div></div></main>';
  $('loginForm').onsubmit = async e => {
    e.preventDefault();
    e.submitter.disabled = true;
    try {
      const result = await api(setup ? '/api/setup' : '/api/login', Object.fromEntries(new FormData(e.target)));
      await start();
      if (result.recovery_codes) recoveryCodes(result.recovery_codes);
    } catch (err) {
      $('loginError').hidden = false;
      $('loginError').textContent = err.message;
    } finally { e.submitter.disabled = false; }
  };
}
function recoveryCodes(codes) {
  modal('Save your account recovery code', 'Store your recovery code securely.',
    '<p class="notice">Your recovery code verifies password changes and lets you reset your password offline. Each successful change or reset replaces the code. Keep a copy in a secure place.</p>' +
    '<div class="recovery-grid">' + Object.entries(codes).map(([name, code]) =>
      '<div><label>' + esc(name) + '</label><div class="recovery-code">' + esc(code) + '</div></div>').join('') + '</div>',
    button('Download codes', 'downloadcodes', '', 'download') + button('Codes saved', 'close', 'primary'),'compact');
  $('dialog').dataset.codes = JSON.stringify(codes);
}
function requestLogout() {
  modal('Log out?', 'End your current workspace session.',
    '<div class="logout-confirmation"><span class="logout-confirmation-icon" aria-hidden="true">'+icon('logout')+'</span>'+
    '<div><p>Log out of <strong>'+esc(state.user.name)+'’s</strong> account?</p><p class="muted">You can log in again when you’re ready to continue.</p></div></div>',
    button('Cancel','close')+button('Log out','confirmlogout','logout-danger','logout'),'confirmation');
}
function forgotPassword() {
  modal('Reset your password', 'Use your saved recovery code or request a replacement from the account administrator.',
    '<form id="recoverForm" class="stack"><label>Username<input name="username" required placeholder="Your username" autocomplete="username"></label>' +
    '<label>Recovery code<input name="code" required autocomplete="off" spellcheck="false" placeholder="XXXXXX-XXXXXX-XXXXXX-XXXXXX"></label>' +
    passwordInput('password', 'New password', 'new-password') + '</form>',
    button('Cancel', 'close') + '<button form="recoverForm" class="btn primary">Reset password</button>','compact');
  $('recoverForm').onsubmit = async e => {
    e.preventDefault();
    e.submitter.disabled = true;
    try {
      const body = Object.fromEntries(new FormData(e.target));
      const result = await api('/api/recover', body);
      recoveryCodes({[body.username.toUpperCase()]: result.recovery_code});
      toast('Password reset. Log in with the new password.');
    } catch (err) { showError(err); e.submitter.disabled = false; }
  };
}

/* Workspace navigation and document register */
function navItem(page, text, symbol, count) {
  const active = state.page===page && !(page==='documents' && (state.department||state.inboxScope!=='all'||state.registerKind||state.registerKey));
  return '<button type="button" class="nav-item ' + (active ? 'active' : '') +
    '" data-page="' + page + '"' + (active ? ' aria-current="page"' : '') + '>' +
    icon(symbol) + text + (count !== undefined ? '<span class="count">' + count + '</span>' : '') + '</button>';
}
const workspaceRouteKeys = ['page','department','inboxScope','collection','query','status','year','date','settingsOpen','departmentsOpen','registerKind','registerKey','internalDirection','sortColumn'];
function workspaceRoute() {
  return Object.fromEntries(workspaceRouteKeys.map(key=>[key,state[key]]));
}
function navigateWorkspace(changes) {
  if(state.page==='record'){if(state.dirty&&!window.confirm('Discard unsaved changes to this document?'))return;state.dirty=false;Object.assign(state,state.recordReturn||{page:'documents'});}
  if(state.page==='new'){if(state.dirty&&!window.confirm('Discard unsaved changes to this document?'))return;state.dirty=false;Object.assign(state,state.newReturn||{page:'dashboard'});}
  const current=workspaceRoute(), next={...current,...changes};
  if (['page','department','inboxScope','collection','registerKind','registerKey','internalDirection'].some(key=>current[key]!==next[key])) {
    state.navigation.push(current);
    if (state.navigation.length>50) state.navigation.shift();
  }
  Object.assign(state,next);if(state.page==='dashboard')state.dashboardKey=null;render();
}
function backWorkspace() {
  if(state.page==='new')return closeNewDocument();
  if(state.page==='record')return closeRecord();
  Object.assign(state,state.navigation.pop()||{page:'dashboard',department:'',inboxScope:'all',collection:'',query:'',status:''});
  if(state.page==='dashboard')state.dashboardKey=null;
  render();
}
function scopeLink(key,label,direction='',symbol='file',division='') {
  const active=state.page==='documents'&&state.registerKey===key&&state.internalDirection===direction&&state.department===division;
  return '<button type="button" class="nav-item worksheet-link '+(active?'active':'')+'" data-register-key="'+esc(key)+'" data-direction="'+direction+'"'+(division?' data-division="'+esc(division)+'"':'')+(active?' aria-current="page"':'')+'>'+icon(symbol)+'<span>'+esc(label)+'</span></button>';
}
function registerLinks(kind,division='') {
  if(kind==='internal')return scopeLink('internal-1','Incoming','incoming','file',division)+scopeLink('internal-1','Outgoing','outgoing','file',division)+scopeLink('internal-2','Travel Orders','','travel',division)+
    ((state.page==='dashboard'?state.dashboard?.unclassified_divisions.includes(division):state.rows.some(r=>r.register_key==='internal-1'&&!r.internal_direction&&(!division||inDepartment(r,division))))?scopeLink('internal-1','Needs classification','unclassified','file',division):'');
  return state.catalog.filter(t=>t.kind===kind).map(t=>scopeLink(t.key,t.name,'','file',division)).join('');
}
function divisionNavigation(division) {
  state.expandedDivisions ||= new Set();
  const open=state.expandedDivisions.has(division.code)||state.department===division.code;
  return '<details class="division-nav" data-division-tree="'+esc(division.code)+'" '+(open?'open':'')+'><summary aria-label="'+esc(division.code)+' division">'+icon('folder')+'<span>'+esc(division.code)+'</span>'+icon('chevron')+'</summary><div class="division-branches"><button class="nav-item worksheet-link" data-department="'+esc(division.code)+'">All '+esc(division.code)+' documents</button>'+['internal','external'].map(kind=>
    '<details class="division-register"'+(state.department===division.code&&state.registerKind===kind?' open':'')+'><summary aria-label="'+esc(division.code)+' '+kind+' register">'+icon('folder')+'<span>'+(kind==='internal'?'Internal':'External')+'</span>'+icon('chevron')+'</summary><div class="division-worksheet-links">'+
    '<button class="nav-item worksheet-link" data-division-kind="'+kind+'" data-division="'+esc(division.code)+'">All '+(kind==='internal'?'Internal records':'External worksheets')+'</button>'+registerLinks(kind,division.code)+'</div></details>').join('')+'</div></details>';
}
document.addEventListener('toggle',e=>{if(e.target.matches('[data-division-tree]')){state.expandedDivisions ||= new Set();state.expandedDivisions[e.target.open?'add':'delete'](e.target.dataset.divisionTree);}},true);

function divisionWorksheetFilters() {
  if(!state.department||!state.registerKind)return '';
  if(state.registerKind==='external')return '<div class="division-worksheet-filter"><label>External worksheet<select id="divisionWorksheetFilter" aria-label="Filter division by External worksheet">'+opts([['','All External worksheets'],...state.catalog.filter(t=>t.kind==='external').map(t=>[t.key,t.name])],state.registerKey)+'</select></label></div>';
  const choices=[['internal-1','Incoming','incoming'],['internal-1','Outgoing','outgoing'],['internal-2','Travel Orders','']];
  if(state.rows.some(r=>r.register_key==='internal-1'&&!r.internal_direction&&inDepartment(r,state.department)))choices.push(['internal-1','Needs classification','unclassified']);
  return '<div class="division-correspondence-tabs" role="group" aria-label="Internal records in '+esc(state.department)+'"><button type="button" data-division-kind="internal" data-division="'+esc(state.department)+'" aria-pressed="'+!state.registerKey+'">All Internal records</button>'+choices.map(([key,label,direction])=>
    '<button type="button" data-register-key="'+key+'" data-direction="'+direction+'" data-division="'+esc(state.department)+'" aria-pressed="'+(state.registerKey===key&&state.internalDirection===direction)+'">'+label+'</button>').join('')+'</div>';
}
function render() {
  // Open the dashboard without requesting the full active/deleted registers.
  // On first navigation to existing register workflows, load their usual data.
  const dashboard=state.page==='dashboard';
  const needsLoad=dashboard?state.dashboardKey!==dashboardQuery():!state.fullLoaded;
  if(needsLoad){
    const key=dashboard?'dashboard:'+dashboardQuery():'register';
    if(state.loadingWorkspace===key)return;
    const ticket={key,user:state.user?.id};state.loadingWorkspace=key;state.workspaceTicket=ticket;
    const content=$('content');if(content)content.innerHTML='<p class="action-empty" role="status">Loading workspace…</p>';
    (dashboard?loadDashboardData():loadData()).then(()=>{
      if(state.workspaceTicket!==ticket||state.user?.id!==ticket.user)return;
      state.loadingWorkspace=null;render();
    }).catch(error=>{
      if(state.workspaceTicket!==ticket)return;
      state.loadingWorkspace=null;toast(error.message);
      if(content)content.innerHTML='<p class="action-empty" role="alert">Could not load workspace. '+esc(error.message)+'</p>'+button('Retry','retryworkspace');
    });return;
  }
  const sidebarScroll=document.querySelector('.sidebar-navigation')?.scrollTop||0;
  const u=state.user;
  $('app').innerHTML='<header class="app-header"><div class="header-right"><div class="header-profile">'+icon('user')+'<span>'+esc(u.name)+' · '+esc(u.department)+'</span></div></div></header><div class="workspace">'+
    '<aside class="sidebar"><div class="sidebar-identity"><img src="/assets/ncsc-official-logo.webp" alt="Official NCSC seal"><small>Republic of the Philippines</small><strong>NATIONAL COMMISSION<br>OF SENIOR CITIZENS</strong><span>Regional Office I</span></div><div class="sidebar-navigation"><p class="nav-label">WORKSPACE</p><nav aria-label="Main navigation"><div class="nav-section nav-section-primary">'+navItem('dashboard','Dashboard','grid')+navItem('documents',editor()?'Document Register':'Assigned documents','file',(dashboard?state.dashboard.total:state.rows.filter(inPeriod).length))+'</div>'+
    '<div class="nav-section nav-section-registers">'+['internal','external'].map(kind=>'<div class="register-nav"><button type="button" class="nav-item register-toggle" data-toggle-register="'+kind+'" aria-expanded="'+state[kind+'Open']+'" aria-controls="'+kind+'Worksheets">'+icon('folder')+'<strong>'+ (kind==='internal'?'Internal':'External')+'</strong><span class="nav-chevron">'+icon('chevron')+'</span></button><div id="'+kind+'Worksheets" class="worksheet-links" '+(!state[kind+'Open']?'hidden':'')+'>'+registerLinks(kind)+'</div></div>').join('')+'</div>'+
    (u.role==='staff'?'<div class="nav-section">'+['personal','department','interdivision'].map((scope,i)=>'<button class="nav-item" data-inbox-scope="'+scope+'">'+icon(i===0?'user':'folder')+['My Assignments','Division Inbox','Inter-Division Routing'][i]+'</button>').join('')+'</div>':'<div class="nav-section nav-section-records"><button class="nav-item register-toggle" data-action="departments" aria-expanded="'+state.departmentsOpen+'" aria-controls="departmentsMenu">'+icon('folder')+'Divisions<span class="nav-chevron">'+icon('chevron')+'</span></button><div id="departmentsMenu" class="settings-items" '+(!state.departmentsOpen?'hidden':'')+'>'+state.departments.map(divisionNavigation).join('')+'</div>'+ (editor()?navItem('imports','Imported Files','upload')+'<button class="nav-item" data-inbox-scope="classification">'+icon('folder')+'Needs Classification<span class="count">'+(dashboard?state.dashboard.classification:state.rows.filter(r=>inInbox(r,'classification')).length)+'</span></button>':'')+'</div>')+
    '<div class="nav-settings"><button class="nav-item register-toggle" data-action="settings" aria-expanded="'+state.settingsOpen+'" aria-controls="settingsMenu">'+icon('settings')+'Settings<span class="nav-chevron">'+icon('chevron')+'</span></button><div id="settingsMenu" class="settings-items" '+(!state.settingsOpen?'hidden':'')+'>'+(u.role==='admin'?navItem('accounts','Account Management','users'):'')+'<button class="nav-item" data-action="password">'+icon('lock')+'Change password</button><button class="nav-item" data-action="guide">'+icon('help')+'User Guide</button>'+(editor()?navItem('deleted','Deleted Documents','trash'):'')+'</div></div></nav></div><div class="sidebar-bottom"><div class="profile"><span class="avatar">'+esc(u.department)+'</span><div><strong>'+esc(u.name)+'</strong><small>'+esc(u.username)+' · '+esc(u.department)+'</small></div></div><button class="nav-item logout-item" data-action="logout">'+icon('logout')+'Log out</button></div></aside><main class="content" id="content" data-page="'+esc(state.page)+'"></main></div>';
  if(state.page==='record'){
    document.querySelector('.app-header').classList.add('registry-header');
    document.querySelector('.app-header').insertAdjacentHTML('afterbegin','<div class="registry-agency"><img src="/assets/ncsc-official-logo.webp" alt="Official NCSC seal"><div><strong>National Commission of Senior Citizens</strong><span>Regional Office I</span></div></div><div class="registry-system">NCSC Regional Office I<strong>Document Routing &amp; Tracking System</strong></div>');
  }
  document.body.toggleAttribute('data-record-page',state.page==='record');
  if(state.page==='new')renderNewDocument();else if(state.page==='record')renderRecord(state.recordTab||'details');else if(state.page==='dashboard')renderDashboard();else if(state.page==='imports')renderImports();else if(state.page==='accounts')renderAccounts();else renderDocuments();
  document.querySelector('.sidebar-navigation').scrollTop=sidebarScroll;
}
function pageHeading(title, subtitle, actionsMarkup = '') {
  if (title === 'Dashboard') {
    return '<div class="page-heading dashboard-heading"><div class="dashboard-heading-main"><span class="dashboard-heading-icon" aria-hidden="true">' + icon('grid') +
      '</span><div><h1>' + esc(title) + '</h1>' +
      '<p class="dashboard-department">' + esc(subtitle) + '</p></div></div><div class="tools">' + actionsMarkup +
      '</div></div><p class="breadcrumb dashboard-breadcrumb">NCSC RO1 / ' + esc(title) + '</p>';
  }
  return '<p class="breadcrumb">NCSC RO1 / ' + esc(title) + '</p><div class="page-heading"><div class="page-heading-main"><button type="button" class="page-back" data-action="pageback" aria-label="Back to previous page" title="Back to previous page">'+icon('back')+'</button><div><h1>' + esc(title) +
    '</h1><p>' + esc(subtitle) + '</p></div></div><div class="tools">' + actionsMarkup + '</div></div>';
}
function statsMarkup() {
  const rows = state.rows.filter(r=>inPeriod(r)&&(state.page!=='documents'||inDepartment(r,state.department)&&inInbox(r)&&inRegister(r)));
  const stats = [
    ['All documents', rows.length, 'file', '', ''],
    ['For routing', rows.filter(r => statusOf(r) === 'For routing').length, 'clock', 'orange', 'For routing'],
    ['Pending', rows.filter(r => statusOf(r) === 'Pending').length, 'clock', 'orange', 'Pending'],
    ['Completed', rows.filter(r => statusOf(r) === 'Completed').length, 'check', 'green', 'Completed'],
    ['For Comment', rows.filter(r => statusOf(r) === 'For Comment').length, 'file', '', 'For Comment'],
    ['For Signature', rows.filter(r => statusOf(r) === 'For Signature').length, 'edit', 'red', 'For Signature']
  ];
  return '<section class="stats" aria-label="Document summary">' + stats.map(([label, count, symbol, color, filter]) =>
    '<button class="stat ' + (filter && state.status === filter ? 'active' : '') + '" data-status="' + filter + '">' +
    '<span><span class="label">' + label + '</span><strong>' + count + '</strong></span><span class="stat-icon ' + color + '">' + icon(symbol) + '</span></button>').join('') + '</section>';
}
const inRegister = r => (!state.registerKind || r.register_kind===state.registerKind) && (!state.registerKey || r.register_key===state.registerKey) && (!state.internalDirection || (state.internalDirection==='unclassified'?!r.internal_direction:r.internal_direction===state.internalDirection));
function registerCard(kind) {
  const d=state.dashboard;
  const entries=kind==='internal'?[
    {key:'internal-1',name:'Incoming',direction:'incoming'}, {key:'internal-1',name:'Outgoing',direction:'outgoing'},
    {key:'internal-2',name:'Travel Orders',direction:''},
    ...(d.registers['internal-1:unclassified']?[{key:'internal-1',name:'Needs classification',direction:'unclassified'}]:[])
  ]:state.catalog.filter(t=>t.kind===kind);
  return '<section class="card register-card"><div class="card-head"><span class="register-emblem">'+icon('folder')+'</span><div><h2>'+ (kind==='internal'?'Internal Documents':'External Documents')+'</h2><small>'+(kind==='internal'?'Office records':'External correspondence')+'</small></div><span class="register-total">'+(d.kinds[kind]||0)+'</span></div><div class="register-card-links">'+entries.map(t=>'<button type="button" data-register-key="'+esc(t.key)+'" data-direction="'+(t.direction||'')+'">'+icon(t.key==='internal-2'?'travel':'file')+'<span>'+esc(t.name)+'</span><b>'+(d.registers[t.key+(t.direction?':'+t.direction:'')]||0)+'</b></button>').join('')+'</div></section>';
}
function divisionFolders() {
  const summaries=state.departments.map(d=>({...d,count:state.dashboard.divisions[d.code]||0}));
  const unassigned=state.dashboard.divisions.__unassigned__||0;
  if(unassigned)summaries.push({code:'__unassigned__',name:'Awaiting division assignment',count:unassigned});
  return summaries.map(d=>'<button type="button" class="department-summary division-folder" data-department="'+esc(d.code)+'" aria-label="Open '+esc(d.code)+'; '+d.count+' documents"><span class="folder-mini"><span class="division-folder-art" aria-hidden="true"><span class="division-folder-back"></span><span class="division-folder-paper paper-one"></span><span class="division-folder-paper paper-two"></span><span class="division-folder-front"><span class="division-folder-code">'+esc(d.code==='__unassigned__'?'To assign':d.code)+'</span><span class="division-folder-open">'+icon('chevron')+'</span></span></span></span><span class="department-summary-copy"><strong>'+esc(d.code==='__unassigned__'?'Unassigned':d.code)+'</strong><small>'+esc(d.name)+'</small><span class="division-folder-count">'+d.count+' documents</span></span></button>').join('');
}
const dailyMetrics=[
  ['received','Received','file','','Documents with an explicit Date Received on the activity date. A Hard Copy Routed value is not a receipt date.'],
  ['registered','Registered','clock','orange','Documents manually registered on the activity date; bulk workbook imports are separate.'],
  ['forwarded','Forwarded','clock','orange','Documents with a recorded routing event on the activity date.'],
  ['acknowledged','Acknowledged','check','green','Documents with a recorded acknowledgement on the activity date.'],
  ['updated','Updated','file','','Documents saved on the activity date.'],
  ['completed','Completed','edit','red','Documents whose status changed to Completed on the activity date. Historical completion dates are not guessed.']
];
const dashboardActions={
  classification:['Needs Classification','Review records needing register or division classification.','file',''],
  routing:['Awaiting Routing','Route documents explicitly marked for routing with no recipient.','clock','orange'],
  unacknowledged:['Unacknowledged Assignments','Follow up on current assignments without acknowledgement.','check','orange'],
  my_unacknowledged:['New Assignments','Acknowledge documents sent to you or shared with your division.','check','green'],
  followups:['My Follow-ups','Review assigned pending, ongoing, comment or signature documents.','file','orange'],
  deadlines:['Deadline Monitoring','Review overdue documents and deadlines within the next 7 days.','clock','green']
};
const activityLabels={received:'Received',registered:'Registered',forwarded:'Forwarded',acknowledged:'Acknowledged',updated:'Updated',completed:'Completed',imported:'Imported',classified:'Classified'};
function dashboardStats(){
  const d=state.dashboard, isToday=d.day===d.today;
  return '<section class="stats dashboard-stats" aria-label="Document activity for '+esc(d.day)+'">'+dailyMetrics.map(([key,label,symbol,color,description])=>
    '<button class="stat" data-dashboard-detail="'+key+'" title="'+esc(description)+'"><span><span class="label">'+label+(isToday?' Today':'')+'</span><strong>'+d.metrics[key]+'</strong></span><span class="stat-icon '+color+'">'+icon(symbol)+'</span></button>').join('')+'</section>';
}
function dashboardType(r){
  return '<span class="dashboard-type '+r.kind.toLowerCase()+'">'+esc(r.kind)+'</span>';
}
function actionCenter(){
  const d=state.dashboard, recent=state.dashboardTab==='recent';
  const tabs='<div class="action-tabs" role="group" aria-label="Action Center"><button type="button" data-dashboard-tab="actions" aria-pressed="'+!recent+'">Action Items</button><button type="button" data-dashboard-tab="recent" aria-pressed="'+recent+'">Recent Activity</button></div>';
  const content=recent?'<div class="action-recent" aria-label="Recent activity on '+esc(d.day)+'">'+(d.recent.length?d.recent.map(r=>
    '<button type="button" class="recent-row" data-record="'+esc(r.id)+'"><span class="recent-event">'+esc(activityLabels[r.activity])+'</span><span class="recent-subject">'+esc(r.subject)+'</span>'+dashboardType(r)+'<time>'+esc(new Intl.DateTimeFormat('en-PH',{timeZone:'Asia/Manila',hour:'numeric',minute:'2-digit'}).format(new Date(r.at)))+'</time>'+icon('chevron')+'</button>').join(''):'<p class="action-empty">No recorded activity on this date.</p>')+'</div>':
    '<div class="action-items">'+Object.entries(d.actions).map(([key,count])=>{
      const [label,description,symbol,color]=dashboardActions[key];
      return '<button type="button" class="action-item" data-dashboard-detail="'+key+'"><span class="action-icon '+color+'">'+icon(symbol)+'</span><span class="action-copy"><strong>'+label+'</strong><small>'+description+'</small></span><span class="action-count">'+count+'</span>'+icon('chevron')+'</button>';
    }).join('')+'</div>';
  return '<section class="card work-queue action-center"><div class="card-head"><h2>'+icon('file')+'Action Center</h2>'+tabs+'<small class="action-date">'+(recent?esc(d.day):'Current tasks')+'</small></div>'+content+'</section>';
}
async function dashboardDetail(key,page=1){
  const entry=dailyMetrics.find(m=>m[0]===key), label=entry?entry[1]:dashboardActions[key][0], description=entry?entry[4]:dashboardActions[key][1];
  const scope=entry?' · '+state.dashboard.day:' · Current tasks';
  modal(label+' documents',description+scope,'<p role="status">Loading documents…</p>',button('Close','close'),'wide');
  const loading=$('dialog').querySelector('.dialog-body');
  try{
    const d=await api('/api/dashboard?'+dashboardQuery({metric:key,page}));
    if(!$('dialog').open || state.page!=='dashboard' || $('dialog').querySelector('.dialog-body')!==loading)return;
    const pages=Math.max(1,Math.ceil(d.total/d.page_size));
    const rows=d.rows.map(r=>'<tr><td><button class="subject-link" data-record="'+esc(r.id)+'">'+esc(r.subject)+'</button><small class="dashboard-reference">'+esc(r.reference)+'</small></td><td>'+dashboardType(r)+'</td><td>'+esc(r.worksheet)+(r.direction?' · '+esc(r.direction):'')+'</td><td>'+pill(r.status)+'</td>'+(key==='deadlines'?'<td>'+esc(r.deadline||'—')+'</td>':'')+'</tr>').join('');
    const table='<div class="table-wrap" tabindex="0" aria-label="Matching documents"><table><thead><tr><th>Subject / Reference</th><th>Register</th><th>Worksheet</th><th>Status</th>'+(key==='deadlines'?'<th>Deadline</th>':'')+'</tr></thead><tbody>'+rows+'</tbody></table></div>';
    const pager='<div class="dashboard-pages"><span>'+d.total+' matching documents · Page '+d.page+' of '+pages+'</span><button class="btn" data-dashboard-detail="'+key+'" data-dashboard-page="'+(page-1)+'" '+(page<=1?'disabled':'')+'>Previous</button><button class="btn" data-dashboard-detail="'+key+'" data-dashboard-page="'+(page+1)+'" '+(page>=pages?'disabled':'')+'>Next</button></div>';
    modal(label+' documents',description+scope,(d.rows.length?table:'<p class="action-empty">No matching documents.</p>')+pager,button('Close','close'),'wide');
  }catch(error){if($('dialog').open && $('dialog').querySelector('.dialog-body')===loading)showError(error);}
}
function renderDashboard() {
  if(state.user.role==='staff')return renderStaffDashboard();
  $('content').innerHTML=pageHeading('Dashboard',departmentName(state.user.department),yearFilter()+dateFilter()+(editor()?button('New document','new','','plus')+button('Import file','import','primary','upload'):button('Refresh','refresh','','refresh')))+dashboardStats()+
    '<div class="desk-dashboard"><div class="register-overview">'+registerCard('internal')+registerCard('external')+'<section class="card desk-divisions"><div class="card-head"><h2>'+icon('users')+'Division Summary</h2></div><div class="division-summary-list">'+divisionFolders()+'</div></section></div>'+actionCenter()+'</div>';
}
function renderStaffDashboard() {
  const sections=[['personal','My Assignments','Documents assigned specifically to your account.'],['department','Division Inbox','Documents shared with your division, with no selected personnel in that division.'],['interdivision','Inter-Division Routing','Documents routed to multiple divisions that you can access.']];
  $('content').innerHTML=pageHeading('Dashboard',departmentName(state.user.department),yearFilter()+dateFilter()+button('Refresh','refresh','','refresh'))+dashboardStats()+
    '<div class="desk-dashboard"><div class="staff-inboxes workspace-panel">'+sections.map(([scope,title,description])=>{
      const r=state.dashboard.inboxes[scope];
      return '<section class="card"><div class="card-head"><div><h2>'+title+' <span class="inbox-total">'+r.total+'</span></h2><small>'+description+'</small></div><button class="btn link" data-inbox-scope="'+scope+'">View all</button></div>'+
        '<div class="inbox-summary"><span>'+r.new+' new · '+r.pending+' pending · '+r.completed+' completed</span></div>'+
        (r.rows.length?'<div class="assignment-list">'+r.rows.map(doc=>'<button type="button" class="assignment-card" data-record="'+esc(doc.id)+'">'+newBadge(doc)+'<strong>'+esc(doc.subject)+'</strong><small>'+esc(doc.reference)+'</small>'+pill(doc.status)+'</button>').join('')+'</div>':'<div class="account-group-empty">No assignments yet.</div>')+'</section>';
    }).join('')+'</div>'+actionCenter()+'</div>';
}
function emptyMarkup(deleted = false) {
  return '<div class="empty"><div class="empty-icon">' + icon(deleted ? 'trash' : 'folder') + '</div><h2>' +
    (deleted ? 'No deleted documents' : state.user.role === 'staff' ? 'No assigned documents yet' : 'Your register starts here') +
    '</h2><p>' + (deleted ? 'Documents moved here can be restored with their files and history.' :
      state.user.role === 'staff' ? 'Documents routed to your division will appear here. Use Refresh to load the latest assignments.' :
      'Import your existing Excel matrix or an incoming document. Review the rows, then start tracking and routing.') +
    '</p>' + (!deleted && editor() ? button('Import your first file', 'import', 'primary', 'upload') : '') + '</div>';
}
const columnRole = {'Hard Copy Routed':'hard','Ref. No.':'reference','Subject':'subject','Assigned to':'assigned','Requested Actions':'action','Status':'status'};
const columnOf = (record,column) => Object.hasOwn(record.cells,column)?column:(record.mappings[columnRole[column]]||column);
function compareDates(a,b) {
  const key=state.sortColumn;
  const av=(key?a.date_values?.[columnOf(a,key)]:a.sort_date)||'9999-12-31',bv=(key?b.date_values?.[columnOf(b,key)]:b.sort_date)||'9999-12-31';
  return av.localeCompare(bv)||String(a.created||'').localeCompare(b.created||'')||subjectOf(a).localeCompare(subjectOf(b),undefined,{numeric:true});
}
function filteredRows() {
  const rows = state.page === 'deleted' ? state.deleted : state.rows;
  const query = state.query.toLowerCase();
  return rows.filter(r => inRegister(r) && (!state.collection || r.collection_id === state.collection) &&
    inPeriod(r) && inDepartment(r,state.department) && inInbox(r) &&
    (!query || [...Object.values(r.cells),r.source?.filename,r.source?.sender].some(v => String(v || '').toLowerCase().includes(query))) &&
    (!state.status || (state.status === 'active' ? ['Received', 'Pending', 'Ongoing'].includes(statusOf(r)) : state.status==='__other__' ? !statuses.includes(statusOf(r)) : statusOf(r) === state.status))).sort(compareDates);
}
function isRowNumber(column) { return ['no','rowno','rownumber','sourcerowno','sourcerownumber','serialno','serialnumber','sno'].includes(normalize(column)); }
function rowNumber(record,index = state.rows.findIndex(r=>r.id===record.id)) {
  const column = record.columns.find(c=>isRowNumber(c) && String(record.cells[c] || '').trim());
  return column ? record.cells[column] : String(Math.max(0,index)+1);
}
function shownColumns() {
  const template = state.catalog.find(t=>t.key===state.registerKey);
  const collection = state.collections.find(c => c.id === state.collection);
  if (collection) return ['No.',...collection.columns.filter(c=>!isRowNumber(c))];
  const rows = (state.page === 'deleted' ? state.deleted : state.rows).filter(inRegister);
  const schemas=[...new Map(rows.map(r=>[r.collection_id,r.columns])).values()].flat();
  if(template)return ['No.',...[...new Set((rows.length?schemas:template.columns).filter(c=>!isRowNumber(c)))]];
  const layouts=[...new Map(rows.map(r=>[r.collection_id,r])).values()];
  const core=rows.length?standard.filter(c=>layouts.some(r=>r.columns.includes(columnOf(r,c)))):standard;
  const extras=layouts.flatMap(r=>r.columns.filter(c=>!isRowNumber(c)&&!standard.includes(c)&&!Object.values(r.mappings).includes(c)));
  return ['No.',...core,...[...new Set(extras)].sort((a,b)=>a.localeCompare(b))];
}
function renderDocuments() {
  const deleted = state.page === 'deleted';
  const relevantIds=new Set((deleted?state.deleted:state.rows).filter(r=>inPeriod(r)&&inDepartment(r,state.department)&&inInbox(r)&&inRegister(r)).map(r=>r.collection_id));
  const worksheets=state.collections.filter(c=>relevantIds.has(c.id));
  const template=state.catalog.find(t=>t.key===state.registerKey);
  const title = state.inboxScope==='classification' ? 'Needs Classification' : template ? (template.travel?'Travel Orders':template.name==='INCOMING_OUTGOING'?'Internal — '+(state.internalDirection==='unclassified'?'Needs classification':state.internalDirection==='outgoing'?'Outgoing':state.internalDirection==='incoming'?'Incoming':'All correspondence'):template.name) : state.registerKind ? (state.registerKind==='internal'?'Internal Documents':'External Documents') : deleted ? 'Deleted Documents' : state.inboxScope==='personal' ? 'My Assignments' : state.inboxScope==='department' ? 'Division Inbox' : state.inboxScope==='interdivision' ? 'Inter-Division Routing' : state.department==='__unassigned__' ? 'Unassigned documents' : state.department ? state.department+' documents' : editor() ? 'Document Register' : 'Assigned documents';
  const actionsMarkup = yearFilter()+dateFilter()+(deleted ? '' : editor() ?
    button('New document', 'new', '', 'plus') + button('Import file', 'import', 'primary', 'upload') :
    button('Refresh', 'refresh', '', 'refresh'));
  $('content').innerHTML = pageHeading(state.department&&state.registerKind?state.department+' — '+title:title, deleted ? 'Restore documents, or permanently delete them with administrator access.' :
    state.department ? departmentName(state.department) : 'Review, route, and track correspondence across the regional office.', actionsMarkup) +
    (!deleted ? statsMarkup() : '') + (state.department?'<div class="division-scope-tabs" role="group" aria-label="Division document register">'+[['','All documents'],['internal','Internal'],['external','External']].map(([key,label])=>'<button type="button" data-division-kind="'+key+'" data-division="'+esc(state.department)+'" aria-pressed="'+(state.registerKind===key)+'">'+label+'</button>').join('')+'</div>':'') + divisionWorksheetFilters() + '<section class="card workspace-panel records-panel">' +
    '<div class="card-head"><div><h2>' + (deleted ? 'Recently deleted' : 'Tracking matrix') +
    '</h2><small>Worksheet columns retain their original order and values.</small></div><div class="tools">' +
    ((deleted ? state.deleted : state.rows).length ? button(isSelecting() ? 'Done selecting' : 'Select documents', 'selectmode', isSelecting() ? 'primary' : '', 'file') +
      (!deleted ? button('Print matrix', 'printmatrix', '', 'print') + button('Export file', 'export', '', 'download') : '') : '') + '</div></div>' +
    ((deleted ? state.deleted : state.rows).length ? '<div class="filters"><label class="search">' + icon('search') +
      '<input id="search" type="search" aria-label="Search all columns" placeholder="Search reference, subject, or any detail…" value="' + esc(state.query) + '"></label>' +
      '<select id="collectionFilter" aria-label="Filter worksheet">' + opts([['', 'All worksheets'], ...worksheets.map(c => [c.id, c.name])], state.collection) + '</select>' +
      '<select id="statusFilter" aria-label="Filter status">' + opts([['', 'All statuses'], ...statuses, ['__other__','Other statuses']], state.status) +
      '</select><div class="tools filter-actions">' + button('Refresh', 'refresh', '', 'refresh') + button('Clear', 'clear', 'link') + '</div></div>' +
      '<div id="selectionBar"></div><div class="table-wrap" tabindex="0" role="region" aria-label="Scrollable tracking matrix"><table id="matrix"><thead id="matrixHead"></thead><tbody id="rows"></tbody></table></div>' +
      '<div class="table-foot"><span id="rowCount"></span><span>Scroll horizontally to view all columns</span></div>' : emptyMarkup(deleted)) + '</section>';
  if($('divisionWorksheetFilter'))$('divisionWorksheetFilter').onchange=e=>navigateWorkspace({registerKey:e.target.value,internalDirection:'',collection:'',sortColumn:''});
  if ($('search')) {
    drawRows();
    $('search').oninput = e => { state.query = e.target.value; clearTimeout(state.searchTimer);state.searchTimer=setTimeout(()=>{if($('matrix'))drawRows();},120); };
    $('collectionFilter').onchange = e => { state.collection = e.target.value; renderDocuments(); };
    $('statusFilter').onchange = e => { state.status = e.target.value; renderDocuments(); };
  }
}
function selectedRows() {
  const available = new Map(state.rows.map(r=>[r.id,r]));
  return [...state.selected].map(id=>available.get(id)).filter(Boolean);
}
function toggleSelected(id) {
  const selection=documentSelection();
  if (selection.has(id)) selection.delete(id); else selection.add(id);
  drawRows();
  document.querySelector('[data-select-row="'+id+'"]')?.focus();
}
let matrixPage=1,matrixPageKey='',sourcePage=1;const listPageSize=50;
function listPager(page,total,action){
 const pages=Math.max(1,Math.ceil(total/listPageSize));
 return '<div class="list-pager" role="navigation" aria-label="List pages"><span>'+ (total?((page-1)*listPageSize+1)+'–'+Math.min(page*listPageSize,total)+' of '+total:'0 results')+'</span><button class="btn" data-action="'+action+'" data-list-page="'+(page-1)+'" '+(page<=1?'disabled':'')+'>Previous</button><span>Page '+page+' of '+pages+'</span><button class="btn" data-action="'+action+'" data-list-page="'+(page+1)+'" '+(page>=pages?'disabled':'')+'>Next</button></div>';
}
function drawRows() {
  const columns = shownColumns();
  const fields = columns.filter(c=>c!=='No.');
  const list = filteredRows();
  const travel=state.catalog.find(t=>t.key===state.registerKey)?.travel;
  if(travel)list.sort((a,b)=>(a.travel_month||'9999').localeCompare(b.travel_month||'9999')||(state.sortColumn?compareDates(a,b):subjectOf(a).localeCompare(subjectOf(b),undefined,{numeric:true})));
  const pageKey=JSON.stringify([state.page,state.registerKey,state.registerKind,state.internalDirection,state.department,state.inboxScope,state.query,state.collection,state.status,state.year,state.date,state.sortColumn]);
  if(pageKey!==matrixPageKey){matrixPage=1;matrixPageKey=pageKey;}
  matrixPage=Math.min(Math.max(1,matrixPage),Math.max(1,Math.ceil(list.length/listPageSize)));
  const offset=(matrixPage-1)*listPageSize,pageRows=list.slice(offset,offset+listPageSize);
  let previousMonth=null;
  const deleted = state.page === 'deleted';
  const picking = isSelecting(), selection=documentSelection();
  const available = new Set((deleted?state.deleted:state.rows).map(r=>r.id));
  for (const id of selection) if (!available.has(id)) selection.delete(id);
  $('matrix').classList.toggle('selection-mode',picking);
  $('matrix').classList.toggle('deleted-matrix',deleted);
  $('matrix').setAttribute('role',picking?'grid':'table');
  if (picking) $('matrix').setAttribute('aria-multiselectable','true'); else $('matrix').removeAttribute('aria-multiselectable');
  $('matrixHead').innerHTML = '<tr><th class="row-number-cell" scope="col">No.</th>'+fields.map(c=>'<th scope="col">'+(/date|deadline|hard copy routed/i.test(c)?'<button type="button" class="date-sort" data-sort-date="'+esc(c)+'" aria-label="Sort '+esc(c)+' oldest first">'+esc(c)+' ↑</button>':esc(c))+'</th>').join('')+'<th class="action-cell" scope="col">'+(picking?'Selection':'Action')+'</th></tr>';
  $('rows').innerHTML = pageRows.map((r,localIndex) => {const index=offset+localIndex;
    const month=r.travel_month||'Unspecified month';
    const heading=travel&&month!==previousMonth?'<tr class="month-separator"><th scope="rowgroup" colspan="'+(fields.length+2)+'">'+esc(/^20\d{2}-\d{2}$/.test(month)?new Date(month+'-01T12:00:00').toLocaleDateString('en-US',{month:'long',year:'numeric'}):month)+'</th></tr>':'';
    previousMonth=month;
    return heading+'<tr class="'+(selection.has(r.id)?'selected-row':'')+'" '+(picking?'data-select-row="'+r.id+'" tabindex="0" aria-selected="'+selection.has(r.id)+'"':'')+'>'+
    '<td class="row-number-cell"><span class="row-number '+(selection.has(r.id)?'picked':'')+'">'+esc(rowNumber(r,index))+'</span></td>'+
    fields.map(column => {const actual=columnOf(r,column);return '<td'+(isMovColumn(column)?' class="mov-cell"':actual===r.mappings.subject?' class="cell-subject"':actual===r.mappings.reference?' class="ref"':'')+'>'+
      (isMovColumn(column)?movMarkup(r,actual):actual===r.mappings.status?pill(r.preserve_source?mapped(r,'status'):statusOf(r)):actual===r.mappings.assigned?esc(r.cells[actual]||'')+((r.assigned_personnel?.length||r.assigned_staff)?'<small class="assigned-person">'+esc((r.assigned_personnel||[r.assigned_staff]).map(p=>p.name).join(', '))+'</small>':''):
       actual===r.mappings.subject?'<div class="document-subject">'+newBadge(r)+( !deleted&&!picking?'<button class="subject-link" data-record="'+r.id+'">'+esc(r.cells[actual]||'')+'</button>':esc(r.cells[actual]||''))+'</div>':esc(r.cells[actual]||''))+'</td>';}).join('')+
    '<td class="action-cell">'+(picking?'<span class="row-prompt">'+(selection.has(r.id)?'Selected':'Click row to select')+'</span>':deleted?'<div class="row-actions"><button class="btn edit-button" data-restore="'+r.id+'">Restore</button>'+(state.user.role==='admin'?'<button class="btn danger" data-purge-record="'+r.id+'" title="Delete permanently">Delete</button>':'')+'</div>':
      '<div class="row-actions"><button class="btn view-button" data-record="'+r.id+'" aria-label="View '+esc(refOf(r))+'">View</button>'+(state.user.role!=='viewer'?'<button class="btn edit-button" data-edit-record="'+r.id+'" aria-label="Edit '+esc(refOf(r))+'">Edit</button>':'')+'</div>')+'</td></tr>';}).join('') ||
    '<tr><td colspan="'+(fields.length+2)+'"><div class="empty"><h2>No matching documents</h2><p>Try another search or clear the filters.</p></div></td></tr>';
  let pager=$('matrixPager');if(!pager){pager=document.createElement('div');pager.id='matrixPager';$('matrix').closest('.table-wrap').after(pager);}pager.innerHTML=listPager(matrixPage,list.length,'matrixpage');
  $('rowCount').textContent = list.length+' document'+(list.length===1?'':'s')+' · '+columns.length+' columns';
  if (deleted) { drawDeletedSelection(); return; }
  const selected = selectedRows();
  $('selectionBar').innerHTML = (picking?'<div class="selection-instructions"><span>Click a row to select. Use Enter or Space with the keyboard. Select all includes every matching document across pages.</span>'+button('Select all matching','selectshown','link')+'</div>':'')+
    (selected.length?'<div class="print-tray"><div class="tray-summary"><strong>'+selected.length+' document'+(selected.length===1?'':'s')+' selected</strong><span>Each selected document prints as one row on a shared NCSC sheet.</span></div>'+
      '<div class="tray-documents">'+selected.slice(0,3).map(r=>'<span class="document-chip" title="'+esc(subjectOf(r))+'"><span>'+esc(refOf(r))+'</span><button type="button" data-remove-selected="'+r.id+'" aria-label="Remove '+esc(subjectOf(r))+' from selection">'+icon('close')+'</button></span>').join('')+(selected.length>3?'<small>+'+(selected.length-3)+' more</small>':'')+'</div>'+
      '<div class="tools">'+button('Print selected rows','printselected','primary','print')+button('Export selected','exportselected','','download')+(editor()?button('Set register / direction','classifyrecords','','folder'):'')+(editor()?button('Delete selected','deleteselected','danger','trash'):'')+button('Clear selection','clearselection','link')+'</div></div>':
      '<p class="selection-hint">'+(picking?'Choose documents from the rows below. Your selection stays when you search or change filters.':'Use Select documents to prepare rows for printing, export'+(editor()?' or deletion.':'.'))+'</p>');
}
document.addEventListener('keydown', e => {
  const row=e.target.closest('[data-select-row]');
  if (isSelecting() && row && e.target===row && ['Enter',' '].includes(e.key)) {e.preventDefault();toggleSelected(row.dataset.selectRow);}
});

function renderImports() {
  const collections=state.collections.filter(c=>c.count>0);
  sourcePage=Math.min(Math.max(1,sourcePage),Math.max(1,Math.ceil(collections.length/listPageSize)));
  const sourceRows=collections.slice((sourcePage-1)*listPageSize,sourcePage*listPageSize);
  const available=new Set(collections.map(c=>c.id));
  for (const id of state.importSelected) if (!available.has(id)) state.importSelected.delete(id);
  $('content').innerHTML = pageHeading('Imported Files', 'Manage the worksheets and tables added to the register.',
    button('Import file', 'import', 'primary', 'upload')) + '<section class="card workspace-panel imports-panel">' +
    (collections.length ? '<div class="card-head"><div><h2>Source worksheets</h2><small>Delete a worksheet to move its active documents to Deleted Documents. Source files and history are retained.</small></div>'+button(state.importSelecting?'Done selecting':'Select files','selectimports',state.importSelecting?'primary':'','file')+'</div>'+
      (state.importSelecting?'<div class="selection-instructions"><span>Click a source card to select it.</span>'+button('Select all','selectallimports','link')+'</div>':'')+
      (state.importSelected.size?'<div class="print-tray"><div class="tray-summary"><strong>'+state.importSelected.size+' source(s) selected</strong><span>'+collections.filter(c=>state.importSelected.has(c.id)).reduce((sum,c)=>sum+c.count,0)+' active documents</span></div><div class="tools">'+button('Delete selected','deleteimports','danger','trash')+button('Clear selection','clearimports','link')+'</div></div>':'')+
      '<div class="source-list"'+(state.importSelecting?' role="group" aria-label="Select imported sources"':'')+'>'+sourceRows.map(c => '<div class="source-card '+(state.importSelected.has(c.id)?'selected-source':'')+'"'+(state.importSelecting?' data-select-import="'+c.id+'" tabindex="0" role="button" aria-pressed="'+state.importSelected.has(c.id)+'"':'')+'><div><strong>' + esc(c.name) +
      '</strong><p>' + c.count + ' records · ' + c.columns.length + ' columns · Imported ' + esc(formatDate(c.created)) +
      '</p></div><div class="tools">'+(state.importSelecting?'<span class="row-prompt">'+(state.importSelected.has(c.id)?'Selected':'Click to select')+'</span>':'<button class="btn view-button" data-source="' + c.id + '">View records</button><button class="btn" data-map="' +
      c.id + '">Worksheet settings</button><button class="btn danger" data-delete-import="'+c.id+'">Delete</button>')+'</div></div>').join('')+'</div>'+listPager(sourcePage,collections.length,'sourcepage') : '<div class="empty"><h2>No active imported sources</h2><p>Import a file to begin. Deleted Documents and their source files remain available in Settings.</p>'+button('Import file','import','primary','upload')+'</div>') + '</section>';
}
function toggleImport(id) {
  if (state.importSelected.has(id)) state.importSelected.delete(id); else state.importSelected.add(id);
  renderImports();document.querySelector('[data-select-import="'+id+'"]')?.focus();
}
document.addEventListener('keydown',e=>{
  const card=e.target.closest('[data-select-import]');
  if (card && e.target===card && ['Enter',' '].includes(e.key)) {e.preventDefault();toggleImport(card.dataset.selectImport);}
});
function deleteImportedSources(ids=[...state.importSelected]) {
  const sources=state.collections.filter(c=>ids.includes(c.id)&&c.count>0);
  if (!sources.length) return toast('Select source worksheets to delete.');
  const count=sources.reduce((sum,c)=>sum+c.count,0);
  modal('Delete selected sources?',sources.length+' source(s) · '+count+' active document(s)',
    '<ul class="confirmation-list">'+sources.slice(0,5).map(c=>'<li><strong>'+esc(c.name)+'</strong><span>'+c.count+' active document(s)</span></li>').join('')+'</ul>'+
    '<p class="notice">These documents move to Deleted Documents together. Their source files, attachments and history are kept. Restore documents there if needed.</p>',
    button('Cancel','close')+button('Move '+count+' to Deleted','confirmdeleteimports','danger','trash'),'compact');
  $('dialog').dataset.batch=JSON.stringify(sources.map(c=>({id:c.id,revision:c.revision})));
}

function drawDeletedSelection() {
  const selected=state.deleted.filter(r=>state.deletedSelected.has(r.id));
  $('selectionBar').innerHTML=(state.deletedSelecting?'<div class="selection-instructions"><span>Click rows to select. Select all includes every matching document across pages.</span>'+button('Select all matching','selectshown','link')+'</div>':'')+
    (selected.length?'<div class="print-tray"><div class="tray-summary"><strong>'+selected.length+' document(s) selected</strong><span>Restore with files and history, or permanently delete with administrator access.</span></div><div class="tools">'+button('Restore selected','restoreselected','primary','refresh')+(state.user.role==='admin'?button('Delete permanently','purgeselected','danger','trash'):'')+button('Clear selection','clearselection','link')+'</div></div>':'<p class="selection-hint">Use Select documents to restore or permanently delete multiple rows.</p>');
}
function deletedBatchDialog(purge=false) {
  const rows=state.deleted.filter(r=>state.deletedSelected.has(r.id));
  if (!rows.length) return toast('Select deleted documents first.');
  const confirmation='DELETE '+rows.length;
  modal(purge?'Delete selected documents permanently?':'Restore selected documents?',rows.length+' document(s) selected',
    '<ul class="confirmation-list">'+rows.slice(0,5).map(r=>'<li><strong>'+esc(refOf(r))+'</strong><span>'+esc(subjectOf(r))+'</span></li>').join('')+(rows.length>5?'<li>And '+(rows.length-5)+' more</li>':'')+'</ul>'+
    (purge?'<p class="error">This removes the selected documents, their owned attachments and history permanently. Shared source files are kept while another document uses them.</p><form id="deletedBatchForm" class="stack"><label>Type '+confirmation+' to confirm<input name="confirmation" required autocomplete="off" spellcheck="false" placeholder="'+confirmation+'"></label></form>':'<p class="notice">These documents return to the register and their division folders with files, assignments and history.</p><form id="deletedBatchForm"></form>'),
    button('Cancel','close')+'<button form="deletedBatchForm" class="btn '+(purge?'danger':'primary')+'">'+(purge?'Delete permanently':'Restore '+rows.length+' documents')+'</button>','compact');
  const items=rows.map(r=>({id:r.id,version:r.version}));
  $('deletedBatchForm').onsubmit=async e=>{
    e.preventDefault();e.submitter.disabled=true;
    try {
      const result=await api(purge?'/api/purge-batch':'/api/restore-batch',{items,confirmation:e.target.elements.confirmation?.value||''});
      state.deletedSelected.clear();state.deletedSelecting=false;$('dialog').close();await loadData();render();
      toast(result.count+' document(s) '+(purge?'permanently deleted.':'restored.')+(result.cleanup_pending?' Some file cleanup is pending; the host will retry.':''));
    } catch(error) {showError(error);e.submitter.disabled=false;}
  };
}

/* File import uses a separate preview and confirmation stage. */
let importPreview = null;
let importSource = null;
function mappingUI(columns, mappings, prefix) {
  return '<div class="map">' + Object.entries(mappingLabels).map(([key, label]) =>
    '<label>' + label + '<select name="' + prefix + key + '">' +
    opts([['', 'Choose a column'], ...columns], mappings[key] || '') + '</select></label>').join('') + '</div>';
}
function readMapping(form, prefix) {
  return Object.fromEntries(Object.keys(mappingLabels).map(key => [key, form.elements[prefix + key]?.value || '']));
}
function importDialog(files = null) {
  importPreview = null;
  state.importScope={kind:state.registerKind||'auto',key:state.registerKey||'',direction:['incoming','outgoing'].includes(state.internalDirection)?state.internalDirection:''};
  modal('Import a file', 'Add an existing matrix or incoming document to the register.',
    '<div class="steps"><span class="current">Choose file</span><span>Review content</span><span>Import</span></div>' +
    '<form id="uploadForm" class="stack"><div class="import-destination"><label>Destination<select name="target_kind">'+opts([['auto','Detect from workbook'],['internal','Internal'],['external','External']],state.importScope.kind)+'</select></label><label>Worksheet<select name="target_key">'+opts([['','Detect from workbook'],...state.catalog.filter(t=>t.kind===state.importScope.kind).map(t=>[t.key,t.name])],state.importScope.key)+'</select></label><label>Internal direction<select name="target_direction">'+opts([['','Needs classification'],['incoming','Incoming'],['outgoing','Outgoing']],state.importScope.direction)+'</select></label></div><div class="upload-zone file-drop">' + icon('upload') +
    '<strong>Drop a file here or choose a file</strong><p>Excel, CSV, PDF, Word, text, or a document attachment · Up to 25 MB</p>' +
    '<input name="file" type="file" aria-label="Choose file to import" required><small class="drop-selection" aria-live="polite">One source file at a time</small></div>' +
    '<details><summary>Header detection options</summary><div><label>Header row (optional)<input type="number" name="header" min="1" placeholder="Detect automatically"></label></div></details></form>',
    button('Cancel', 'close') + '<button class="btn primary" form="uploadForm">Preview file</button>','intake');
  const targetForm=$('uploadForm');
  const syncDirection=()=>{targetForm.elements.target_direction.disabled=targetForm.elements.target_kind.value!=='internal'||!['','internal-1'].includes(targetForm.elements.target_key.value);};
  targetForm.elements.target_kind.onchange=()=>{const kind=targetForm.elements.target_kind.value;targetForm.elements.target_key.innerHTML=opts([['','Detect from workbook'],...state.catalog.filter(t=>t.kind===kind).map(t=>[t.key,t.name])]);syncDirection();};
  targetForm.elements.target_key.onchange=syncDirection;syncDirection();
  if(files){$('uploadForm').elements.file.files=files;$('uploadForm').querySelector('.drop-selection').textContent=files[0].name;}
  $('uploadForm').onsubmit = async e => {
    e.preventDefault();
    e.submitter.disabled = true;
    e.submitter.textContent = 'Reading file…';
    try {
      const fd = new FormData(e.target);
      const selected=e.target.elements.file.files[0];
      if(!selected)throw Error('Choose or drop a file first.');
      if(selected.size>25*1024*1024)throw Error('Choose a file up to 25 MB.');
      fd.set('file',selected,selected.name);
      importSource = fd.get('file');
      const filename = importSource.name;
      state.importScope={kind:fd.get('target_kind'),key:fd.get('target_key'),direction:fd.get('target_direction')||''};
      importPreview = await api('/api/preview', fd);
      importPreview.filename = filename;
      previewImport();
    } catch (err) {
      showError(err); e.submitter.disabled = false; e.submitter.textContent = 'Preview file';
    }
  };
}
function importTable(dataset) {
  const fields=dataset.columns.filter(c=>!isRowNumber(c));
  const numberIndex=dataset.columns.findIndex(isRowNumber);
  return '<div class="table-wrap"><table><thead><tr><th>No.</th>'+fields.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
    dataset.rows.slice(0,10).map((row,index)=>'<tr><td>'+esc(numberIndex>=0 && row[numberIndex] ? row[numberIndex] : index+1)+'</td>'+
      fields.map(c=>'<td>'+esc(row[dataset.columns.indexOf(c)])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function previewImport() {
  const preview = importPreview;
  modal('Review imported content', preview.filename,
    '<div class="steps"><span class="done">File selected</span><span class="current">Review content</span><span>Import</span></div>' +
    preview.warnings.map(w => '<p class="notice">' + esc(w) + '</p>').join('') +
    (preview.datasets.length>1?'<div class="tools">'+button('Select all worksheets','allworksheets','link')+button('Clear worksheet selection','noworksheets','link')+'</div>':'')+
    '<form id="importReview" class="stack">' + preview.datasets.map((d, index) =>
      '<section class="section preview"><label class="check"><input type="checkbox" name="sheet' + index + '" checked>' +
      esc(d.name) + ' <span class="muted">· ' + d.rows.length + ' rows · ' + d.columns.length + ' columns</span></label>' +
      importTable(d) + '<small class="muted">Showing up to 10 preview rows. All ' + d.rows.length + ' rows will be imported.' +
      (d.header_row ? ' Header detected at row ' + d.header_row + '.' : '') + '</small>' +
      (d.header_row && !d.preserve_source ? '<label>Header row for this worksheet<input type="number" min="1" name="header' + index + '" value="' + d.header_row + '"></label>' : '') +
      (d.preserve_source?'<p class="notice preserved-preview">'+esc(d.register_key.startsWith('internal')?'Internal'+(d.internal_direction?' — '+d.internal_direction:''):'External')+' · Original worksheet columns and blank values will be retained.</p>':'<details' + (!d.mappings.subject ? ' open' : '') + '><summary>Check routing and print fields</summary><div>' +
      mappingUI(d.columns, d.mappings, 'map' + index + '_') +
      (!d.mappings.subject ? '<p class="notice" style="margin-top:12px">Choose a Subject column if the file contains one. Missing routing fields can be added later in Worksheet settings.</p>' : '') +
      '</div></details>')+'</section>').join('') + '</form>',
    button('Choose another file', 'import') + button('Re-read header rows', 'repreview') + '<button class="btn primary" id="importConfirm" data-action="confirmimport">Import selected content</button>','wide');
}
async function confirmImport(buttonEl) {
  const form = $('importReview');
  const datasets = importPreview.datasets.map((d, index) => ({
    index, mappings:d.preserve_source?d.mappings:readMapping(form, 'map' + index + '_')
  })).filter(d => form.elements['sheet' + d.index].checked);
  if (!datasets.length) throw Error('Select at least one worksheet or table.');
  buttonEl.disabled = true;
  buttonEl.textContent = 'Importing…';
  try {
    const result = await api('/api/import', {token: importPreview.token, datasets});
    $('dialog').close();
    await loadData();const imported=state.collections.find(c=>c.id===result.collections[0]);const template=state.catalog.find(t=>t.key===imported?.register_key);navigateWorkspace({registerKind:template?.kind||'external',registerKey:template?.key||'',internalDirection:importPreview.datasets.find(d=>d.register_key===template?.key)?.internal_direction||'',sortColumn:'',collection:result.collections[0],page:'documents',query:'',status:'',department:'',inboxScope:'all'});
    toast('Import complete. Open a document to review or route it.');
  } catch (err) {
    buttonEl.disabled = false; buttonEl.textContent = 'Import selected content'; throw err;
  }
}
function classifyRecords() {
  const records=selectedRows();if(!records.length)return toast('Select documents first.');
  modal('Set register / direction',records.length+' selected document(s)',
    '<form id="classifyForm" class="stack"><p>Original worksheet values and files will be retained.</p><label>Destination worksheet<select name="register_key">'+['internal','external'].map(kind=>'<optgroup label="'+kind.toUpperCase()+'">'+opts(state.catalog.filter(t=>t.kind===kind).map(t=>[t.key,t.name]),state.registerKey)+'</optgroup>').join('')+'</select></label><label>Internal correspondence direction<select name="internal_direction">'+opts([['','Needs classification'],['incoming','Incoming'],['outgoing','Outgoing']],state.internalDirection)+'</select></label></form>',button('Cancel','close')+'<button form="classifyForm" class="btn primary">Save classification</button>','compact');
  const form=$('classifyForm'),sync=()=>{form.elements.internal_direction.disabled=form.elements.register_key.value!=='internal-1';};sync();form.elements.register_key.onchange=sync;
  form.onsubmit=async e=>{e.preventDefault();e.submitter.disabled=true;try{await api('/api/classify-records',{items:records.map(r=>({id:r.id,version:r.version})),register_key:form.elements.register_key.value,internal_direction:form.elements.internal_direction.disabled?'':form.elements.internal_direction.value});state.selected.clear();$('dialog').close();await loadData();render();toast('Classification saved.');}catch(error){showError(error);e.submitter.disabled=false;}};
}
function mappingDialog(id) {
  const c = state.collections.find(item => item.id === id);
  if(c.register_key){modal('Worksheet columns',c.name,'<p class="notice">The original worksheet layout is retained in this Experiment version.</p><div class="stack">'+c.columns.map(h=>'<span>'+esc(h)+'</span>').join('')+'</div>',button('Done','close','primary'),'medium');return;}
  modal('Worksheet settings', c.name,
    '<form id="mappingForm" class="stack"><h3 class="form-section-title">Routing and print fields</h3>' +
    mappingUI(c.columns, c.mappings, 'mapping_') +
    '<label class="check"><input name="standard" type="checkbox">Add any missing standard tracking columns</label>' +
    '<label>Additional column (optional)<input name="newColumn" placeholder="e.g. Deadline"></label>' +
    '<p class="notice">Equivalent tracking columns are merged into one field. After adding columns, reopen these settings to map them to routing fields.</p></form>',
    button('Cancel', 'close') + '<button form="mappingForm" class="btn primary">Save worksheet settings</button>');
  $('mappingForm').onsubmit = async e => {
    e.preventDefault();
    const form = e.target;
    try {
      await api('/api/columns', {id, add:[...(form.elements.standard.checked ? standard : []), form.elements.newColumn.value],
        mappings:readMapping(form, 'mapping_')});
      $('dialog').close(); await loadData(); render(); toast('Worksheet settings saved.');
    } catch (err) { showError(err); }
  };
}

function fileLink(file) {
  return '<a href="/api/file/'+file.id+'" data-file-id="'+file.id+'" data-file-name="'+esc(file.name)+'">'+esc(file.name)+'</a>';
}
function isMovColumn(column) {
  return /^(movs?[12]?|repliedmovs|meansofverification[12]?)$/.test(normalize(column));
}
function compactLinkLabel(value) {
  const text=String(value||'');return text.length>42?text.slice(0,39)+'...':text;
}
function movMarkup(record,column,filesOnly=false) {
  const all = record.movs?.[column] || [];
  const entries = all.filter(entry => !filesOnly || entry.type === 'file');
  if (!entries.length) return filesOnly ? '' : '<span class="muted">—</span>';
  return '<div class="mov-items">' + entries.map(entry =>
    '<div class="mov-item">' + (entry.type === 'file' ? icon('file') : '') +
    (entry.url ? '<a href="'+esc(entry.url)+'"'+(entry.type==='link'?' class="mov-link" title="'+esc(entry.url)+'" aria-label="'+esc(entry.name)+'"':'')+' data-mov-record="'+record.id+'" data-mov-column="'+esc(column)+'" data-mov-index="'+all.indexOf(entry)+'">'+esc(entry.type==='link'?compactLinkLabel(entry.name):entry.name)+'</a>' : '<span>'+esc(entry.name)+'</span>') +
    '</div>').join('') + '</div>';
}
function attachmentSummary(record) {
  const files = record.files.filter(file => file.kind !== 'MOV');
  if (!files.length) return '';
  return '<section class="section"><h3>Document attachments</h3>' + files.map(file =>
    '<div class="file-row">'+icon('file')+fileLink(file)+'<small>'+esc(file.kind)+'</small></div>').join('')+'</section>';
}
let evidenceReturn = false;
let evidenceUrl = null;
async function viewEvidence(entry) {
  evidenceReturn = state.page==='record';
  if ($('recordForm')) captureDraft();
  if (evidenceUrl) { URL.revokeObjectURL(evidenceUrl); evidenceUrl = null; }
  const back = button(evidenceReturn ? 'Back to document' : 'Close',evidenceReturn ? 'backrecord' : 'close');
  if (entry.type === 'link') {
    const pathname=new URL(entry.url).pathname.toLowerCase();
    const embedded=/\.(pdf|png|jpe?g|gif|webp)$/.test(pathname)?'<div class="evidence-preview">'+(/\.pdf$/.test(pathname)?'<iframe title="Original supporting document" referrerpolicy="no-referrer" src="'+esc(entry.url)+'"></iframe>':'<img alt="Original supporting image" referrerpolicy="no-referrer" src="'+esc(entry.url)+'">')+'</div>':'';
    modal('View document',entry.name,
      embedded+'<div class="evidence-link">'+icon('file')+'<h3>Supporting document at its source</h3><p>Open this link to view the document or use the source service’s download option.</p><p class="source-url">'+esc(entry.url)+'</p><p class="muted">External links need internet and permission from the source service.</p></div>',
      back+'<a class="btn primary" href="'+esc(entry.url)+'" target="_blank" rel="noopener">Open link to view or download</a>');
    return;
  }
  const id = entry.url.split('/').pop();
  const footer = back+'<a class="btn primary" href="/api/file/'+id+'">'+icon('download')+'Download original file</a>';
  modal('View document',entry.name,'<div id="evidencePreview" class="evidence-loading">Preparing file preview…</div>',footer,'wide');
  const preview = $('evidencePreview');
  try {
    const item=await cachedEvidence(id);
    if(!preview.isConnected)return;
    const type=item.type;
    evidenceUrl=null;const previewUrl=item.url;
    preview.className = 'evidence-preview';
    preview.innerHTML = type.startsWith('image/') ? '<img src="'+previewUrl+'" alt="Supporting image preview">' :
      '<iframe title="Supporting file preview" src="'+previewUrl+'" '+(type.includes('text/html')?'sandbox=""':'')+'></iframe>';
  } catch(error) {
    if (preview.isConnected) { preview.className='notice'; preview.textContent=error.message+' You can download the original file below.'; }
  }
}

function cellExport(record,column,index = 0) {
  if (column === 'No.') return rowNumber(record,index);
  if (['MOV 1','MOV 2'].includes(column)) return (record.movs?.[column] || []).map(entry=>entry.name).join('\n');
  return record.cells[columnOf(record,column)] || '';
}
/* Document details */
function safeLinks(text) {
  const urls = String(text || '').match(/https?:\/\/[^\s\]]+/g) || [];
  return urls.map(url => '<a href="' + esc(url) + '" target="_blank" rel="noopener">Open linked document</a>').join(' · ');
}
function recordAssignments(record,value='') {
  if(record.assignments)return record.assignments.map(g=>({division:g.division,user_ids:[...g.user_ids]}));
  return state.departments.filter(d=>String(value).toUpperCase().split(/\s*[/,;]\s*/).some(part=>[d.code,d.name.toUpperCase(),...(d.code==='OPS'?['OPERATIONS']:[])].includes(part))).map(d=>({division:d.code,user_ids:record.assigned_user_id?[record.assigned_user_id]:[]}));
}
function personnelOptions(code,ids,historical) {
  const members=state.directory.filter(u=>u.department.toUpperCase()===code);
  for(const person of historical||[])if(ids.includes(person.id)&&!members.some(u=>u.id===person.id))members.push(person);
  return members.map(u=>'<option value="'+u.id+'" '+(ids.includes(u.id)?'selected':'')+'>'+esc(u.name+(u.archived_at||u.active===0?' (inactive)':''))+'</option>').join('');
}
function divisionOptions(groups,current) {
  const value=groups[current].division;
  return '<option value="">Choose division</option>'+state.departments.map(d=>'<option value="'+esc(d.code)+'" '+(d.code===value?'selected ':'')+(groups.some((g,i)=>i!==current&&g.division===d.code)?'disabled':'')+'>'+esc(d.code+' — '+d.name)+'</option>').join('');
}
function syncDivisionOptions(editor) {
  const selects=[...editor.querySelectorAll('[data-recipient-division]')];
  for(const field of selects)for(const option of field.options)option.disabled=Boolean(option.value&&selects.some(other=>other!==field&&other.value===option.value));
}
function recipientEditor(name,value,record) {
  const groups=recordAssignments(record,value);if(!groups.length)groups.push({division:'',user_ids:[]});
  return '<span class="recipient-editor" data-assignment-editor><input type="hidden" name="'+name+'" value="'+esc(groups.map(g=>g.division).filter(Boolean).join(' / '))+'">'+
    groups.map((g,i)=>'<span class="recipient-row"><label>Division<select data-recipient-division name="recipientDivision'+i+'" aria-label="Division '+(i+1)+'">'+divisionOptions(groups,i)+'</select></label>'+
      '<label>Personnel <span class="optional-label">(optional)</span><select multiple data-recipient-users name="recipientUsers'+i+'" aria-label="Personnel for division '+(i+1)+'" data-placeholder="Shared division assignment" '+(!g.division?'disabled':'')+'>'+personnelOptions(g.division,g.user_ids,record.assigned_personnel)+'</select></label>'+
      '<button type="button" class="btn icon recipient-remove" data-action="removerecipient" data-index="'+i+'" aria-label="Remove division '+(i+1)+'">'+icon('close')+'</button></span>').join('')+
    '<span class="recipient-help">'+button('Add division','addrecipient','link','plus')+'<small>Select several personnel, or leave blank for the division inbox.</small></span></span>';
}
function readRecipients(form,includeEmpty=false) {
  return [...form.querySelectorAll('.recipient-row')].map(row=>({division:row.querySelector('[data-recipient-division]').value,user_ids:[...row.querySelector('[data-recipient-users]').selectedOptions].map(o=>Number(o.value))})).filter(g=>includeEmpty||g.division);
}
function syncRecipientValue(editor) {
  editor.querySelector('input[type=hidden]').value=readRecipients(editor).map(g=>g.division).join(' / ');
}
function changeRecipients(removeIndex=null) {
  const isNew=Boolean($('newForm'));if(isNew)captureNewDocument();else captureDraft();
  const draft=isNew?state.newDraft:state,groups=isNew?(draft.assignments||[]):state.draftAssignments;
  if(removeIndex===null&&groups.some(g=>!g.division)){toast('Choose the division in the empty row first.');return;}
  const next=groups.map(g=>({division:g.division,user_ids:[...g.user_ids]}));
  if(removeIndex===null)next.push({division:'',user_ids:[]});else next.splice(removeIndex,1);
  if(isNew){draft.assignments=next;draft.recipientEdited=true;renderNewDocument();}else{state.draftAssignments=next;renderRecord();}
  state.dirty=true;
}
function recordStatuses(record){return state.catalog.find(t=>t.key===record.register_key)?.status_options||statuses;}
function fieldControl(column, value, index, record, writable) {
  const key = Object.keys(record.mappings).find(k => record.mappings[k] === column);
  const name = 'cell' + index;
  const subjectClass=key==='subject'?' class="subject-text"':'';
  if (!writable) return '<textarea'+subjectClass+' name="' + name + '" readonly>' + esc(value) + '</textarea>';
  if(key==='status')return choiceField(name,column,value,recordStatuses(record));
  if(record.preserve_source) {
    if(/date received|date released|hard copy routed|deadline|date submitted/i.test(column)&&(!value||/^\d{4}-\d{2}-\d{2}$/.test(value)))return '<input type="date" name="'+name+'" value="'+esc(value)+'">';
    return '<textarea'+subjectClass+' name="'+name+'" rows="1">'+esc(value)+'</textarea>';
  }
  if (key === 'assigned') return recipientEditor(name,value,record);
  if (column === 'Action Taken') {
    const choices = actions.map((a,i)=>(i+1)+' - '+a);
    const custom = Boolean(value && !choices.includes(value));
    const manual = custom && !actionTakenOptions.includes(value);
    return '<select name="'+name+'" aria-label="Action Taken" data-action-select="'+name+'">'+
      opts([['','Select an action'],...choices,['__custom__','Other / specify…']],custom?'__custom__':value)+'</select>'+
      '<div class="action-extra" data-action-extra="'+name+'" '+(!custom?'hidden':'')+'><span class="muted">Choose a progress action or enter your own.</span>'+
      '<select name="'+name+'Preset" aria-label="Other action taken" data-action-preset="'+name+'" '+(custom?'required':'')+'>'+opts([['','Select a progress action'],...actionTakenOptions,['__manual__','Enter custom text…']],manual?'__manual__':custom?value:'')+'</select>'+
      '<textarea name="'+name+'Custom" aria-label="Specify action taken" placeholder="Specify the action taken" '+(manual?'required':'hidden')+'>'+esc(manual?value:'')+'</textarea></div>';
  }
  if (['action', 'status'].includes(key)) {
    if (key==='status') value=canonicalStatus(value);
    const choices = key === 'action' ? ['', ...actions.map((a, i) => (i + 1) + ' - ' + a)] : ['', ...statuses];
    const custom=key==='status' && Boolean(value) && !choices.includes(value);
    if (value && !custom && !choices.includes(value)) choices.push(value);
    return '<select name="' + name + '" data-custom-select="' + name + '">' +
      opts([...choices.map(v => [v, v || 'Select an option']), ['__custom__', 'Other / specify…']], custom?'__custom__':value || '') +
      '</select><input name="' + name + 'Custom" '+(custom?'required':'hidden')+' value="'+esc(custom?value:'')+'" aria-label="Specify '+esc(column)+'" placeholder="'+(key==='status'?'Specify document status':'Enter the requested value')+'">';
  }
  if ((key === 'hard' || /date|deadline/i.test(column)) && (!value || /^\d{4}-\d{2}-\d{2}$/.test(value))) {
    return '<input type="date" name="' + name + '" value="' + esc(value) + '">';
  }
  return '<textarea'+subjectClass+' name="' + name + '">' + esc(value) + '</textarea>';
}
function formCell(form, index) {
  const name = 'cell'+index;
  const input = form.elements[name];
  if(input.multiple){const choices=[...input.selectedOptions].map(o=>o.value);return choices.filter(v=>v!=='__custom__').concat(choices.includes('__custom__')?[form.elements[name+'Custom'].value]:[]).filter(Boolean).join('; ');}
  if (input.value !== '__custom__') return input.value;
  const preset = form.elements[name+'Preset'];
  if (preset && preset.value !== '__manual__') return preset.value;
  return form.elements[name+'Custom'].value;
}
document.addEventListener('change', e => {
  const form = e.target.form;
  if (e.target.hasAttribute('data-recipient-division')) {
    const row=e.target.closest('.recipient-row'),staff=row.querySelector('[data-recipient-users]');
    staff.innerHTML=personnelOptions(e.target.value,[],[]);staff.disabled=!e.target.value;
    syncRecipientValue(e.target.closest('[data-assignment-editor]'));syncDivisionOptions(e.target.closest('[data-assignment-editor]'));return;
  }
  if(e.target.hasAttribute('data-recipient-users')) {syncRecipientValue(e.target.closest('[data-assignment-editor]'));return;}
  if(e.target.dataset.newMultiple){const custom=form.elements[e.target.name+'Custom'],active=[...e.target.selectedOptions].some(o=>o.value==='__custom__');custom.hidden=!active;custom.required=active;}
  if (e.target.dataset.actionSelect || e.target.dataset.actionPreset) {
    const name = e.target.dataset.actionSelect || e.target.dataset.actionPreset;
    const active = form.elements[name].value === '__custom__';
    form.querySelector('[data-action-extra="'+name+'"]').hidden = !active;
    const preset = form.elements[name+'Preset'];
    preset.required = active;
    const manual = active && preset.value === '__manual__';
    form.elements[name+'Custom'].hidden = !manual;
    form.elements[name+'Custom'].required = manual;
    return;
  }
  if (!e.target.dataset.customSelect) return;
  const custom = form.elements[e.target.name + 'Custom'];
  custom.hidden = e.target.value !== '__custom__';
  custom.required = !custom.hidden;
});

async function openRecord(id, tab = 'details', editing = false) {
  const record=await api('/api/record/' + id);
  if(state.page!=='record')state.recordReturn=workspaceRoute();
  if($('dialog').open)$('dialog').close();
  state.page='record';state.recordTab=tab;state.editing=editing;
  state.record=record;
  state.draft = {...state.record.cells};
  state.draftComment=state.record.comment_text||'';
  state.draftAssignments = recordAssignments(state.record);
  state.dirty = false;
  render();
}
function closeRecord(force=false){
  if(!force&&state.dirty&&!window.confirm('Discard unsaved changes to this document?'))return;
  state.dirty=false;state.editing=false;Object.assign(state,state.recordReturn||{page:'documents'});if(state.page==='dashboard')state.dashboardKey=null;render();
}
function fieldKind(column, mappings) {
  if (isRowNumber(column)) return 'number';
  if (['MOV 1','MOV 2'].includes(column)) return 'evidence';
  return Object.keys(mappings).find(key=>mappings[key]===column) || (/date|deadline/i.test(column)?'hard':'text');
}
function routingReceiptMarkup(record) {
  if (!record.routing_receipts?.length) return '';
  const rows=record.routing_receipts.flatMap(receipt=>receipt.scope==='division'&&receipt.members?.length?
    receipt.members.map(member=>({...receipt,recipient:'Division inbox · '+member.name,at:member.at})): [receipt]);
  return '<section class="routing-receipts"><h3>Recipient acknowledgements</h3><p>Named recipients acknowledge individually. One member acknowledges for a division inbox; additional members can acknowledge inter-division documents.</p><div class="receipt-table-wrap"><table><thead><tr><th>Division</th><th>Recipient</th><th>Acknowledgement</th><th>Date &amp; time</th></tr></thead><tbody>'+rows.map(row=>'<tr><td>'+esc(row.division)+'</td><td>'+esc(row.recipient)+'</td><td><span class="receipt-state '+(row.at?'received':'waiting')+'">'+(row.at?'Acknowledged':'Awaiting acknowledgement')+'</span></td><td>'+esc(row.at?formatDate(row.at):'—')+'</td></tr>').join('')+'</tbody></table></div></section>';
}
function renderRecord(tab = 'details') {
  const r = state.record;
  const deleted = Boolean(r.deleted_at);
  const writable = new Set(deleted || !state.editing ? [] : r.editable_columns.filter(c=>!isRowNumber(c)));
  const tabs = [['details','Details & routing'], ['files','Files & MOVs'], ['history','Activity history']];
  state.recordTab=tab;
  const subject=subjectOf(r), reference=refOf(r);
  const actionsMenu='<div class="document-actions" data-menu-label="Document actions" data-menu-style="lines">'+
    (editor()&&!deleted&&state.editing?button('Delete','delete','danger','trash'):'')+
    (!deleted&&r.can_acknowledge?button('Acknowledge document','acknowledge','primary','check'):'')+
    button('Print slip','printslip','','print')+'<a class="btn" href="/api/docx/'+r.id+'">'+icon('download')+'Download</a>'+
    (!state.editing&&!deleted&&r.editable_columns.length?button('Edit document','editrecord','primary','edit'):'')+'</div>';
  const evidenceColumns=r.columns.filter(isMovColumn);
  const assignmentColumn=r.mappings.assigned;
  const detailFields=r.columns.filter(c=>c!==assignmentColumn&&!isMovColumn(c));
  const fieldMarkup=column=>{
    const index=r.columns.indexOf(column),subjectField=column===r.mappings.subject;
    const value=isRowNumber(column)?rowNumber(r):state.draft?.[column]||'';
    const editable=writable.has(column)&&!(column===r.mappings.reference&&!r.preserve_source);
    return '<div class="registry-field '+(subjectField?'registry-subject':'')+'" data-field-kind="'+fieldKind(column,r.mappings)+'"><'+(editable?'label for="registryCell'+index+'"':'span')+' class="field-label">'+esc(isRowNumber(column)?'No.':column)+'</'+(editable?'label':'span')+'><div class="registry-control '+(subjectField?'subject-text':'')+'">'+(editable?fieldControl(column,value,index,{...r,assignments:state.draftAssignments},true)+(isMovColumn(column)?movMarkup(r,column):''):'<div class="registry-value '+(subjectField?'subject-text':'')+'">'+(subjectField?esc(value||'—'):supportingText(value||'—'))+'</div>')+'</div></div>';
  };
  const recipients=r.assignments.flatMap(g=>g.user_ids.length?g.user_ids.map(id=>({division:g.division,name:r.assigned_personnel.find(p=>p.id===id)?.name||'Former personnel'})):[{division:g.division,name:'Division inbox'}]);
  const recipientTable='<section class="registry-section"><h2>'+icon('users')+'Recipients (for action)</h2>'+(recipients.length?'<div class="receipt-table-wrap"><table class="registry-recipients"><thead><tr><th>Division</th><th>Recipient</th></tr></thead><tbody>'+recipients.map(g=>'<tr><td><strong>'+esc(g.division)+'</strong></td><td>'+esc(g.name)+'</td></tr>').join('')+'</tbody></table></div>':'<p class="muted">Awaiting division assignment.</p>')+(assignmentColumn?'<p class="registry-source-assigned"><small>Source: '+esc(r.cells[assignmentColumn]||'—')+'</small></p>':'')+'</section>';
  const pending=r.pending_assignments?.length?'<div class="notice classification-note"><strong>Needs Classification</strong><p>'+r.pending_assignments.map(g=>esc(g.division+' — '+g.name)).join('<br>')+'</p>'+ (state.editing&&writable.has(assignmentColumn)?'<label class="check"><input type="checkbox" name="resolvePending">Replace pending routes with the selected recipients on save</label>':'')+'<small>Exact division matching preserves named recipients. Private assignments remain pending until their original personnel are active in the matching division.</small></div>':'';
  const evidenceRows=evidenceColumns.map(column=>'<div class="registry-evidence-row"><strong>'+esc(column)+'</strong>'+movMarkup(r,column)+'</div>').join('');
  const represented=new Set(evidenceColumns.flatMap(c=>(r.movs[c]||[]).filter(e=>e.type==='file').map(e=>e.url.split('/').pop())));
  const fileRows=r.files.filter(f=>!represented.has(f.id)).map(f=>'<div class="registry-evidence-row">'+icon('file')+fileLink(f)+'<small>'+esc(f.kind==='MOV'?'MOV '+f.slot:f.kind)+'</small></div>').join('');
  const evidence='<section class="registry-section"><h2>'+icon('file')+'Supporting files &amp; MOVs</h2>'+evidenceRows+fileRows+(!fileRows&&!evidenceRows?'<p class="muted">No supporting files.</p>':'')+
    (!deleted&&r.editable_columns.length?'<button type="button" class="btn link" data-tab="files">'+icon('plus')+'Add files</button>':'')+'</section>';
  let assignedEditor=recipientTable;
  if(state.editing&&assignmentColumn&&writable.has(assignmentColumn)){
    const index=r.columns.indexOf(assignmentColumn);
    assignedEditor='<section class="registry-section registry-assignment"><h2>Assigned recipients</h2>'+recipientEditor('cell'+index,state.draft[assignmentColumn],{...r,assignments:state.draftAssignments})+
      '<label class="registry-source-field">Original '+esc(assignmentColumn)+'<textarea name="sourceAssigned" rows="1">'+esc(state.draft[assignmentColumn]||'')+'</textarea></label><small class="muted">Source wording is retained unless you change the recipients or this field.</small></section>';
  }
  const fields='<form id="recordForm"><div class="registry-grid"><div class="registry-information"><section class="registry-section"><h2>Document information</h2>'+detailFields.map(fieldMarkup).join('')+'</section>'+commentField(state.draftComment,state.editing&&!deleted&&r.editable_columns.length,canonicalStatus(state.draft?.[r.mappings.status]))+
    (state.editing?'<section class="registry-section"><h2>Links &amp; evidence</h2>'+evidenceColumns.map(fieldMarkup).join('')+fileRows+'<button type="button" class="btn link" data-tab="files">'+icon('plus')+'Add files</button></section>':'')+'</div><div class="registry-routing">'+assignedEditor+pending+(!state.editing?evidence:'')+routingReceiptMarkup(r)+'</div></div></form>';
  const files='<div class="registry-files">'+evidence+(!deleted&&r.editable_columns.length?'<section class="registry-section"><h2>Add supporting files</h2><form id="attachForm" class="grid"><label class="file-drop attachment-drop full"><strong>Drop files here or choose files</strong><small>Up to 25 MB per file</small><input name="file" type="file" required multiple><span class="drop-selection" aria-live="polite"></span></label><label>Attachment type<select name="kind"><option>MOV</option><option>Document</option></select></label><label>MOV column<select name="slot"><option value="1">MOV 1</option><option value="2">MOV 2</option></select></label><div class="full"><button class="btn primary">Upload attachments</button></div></form></section>':'')+'</div>';
  const history='<ol class="timeline">'+r.events.slice().reverse().map(e=>'<li><strong>'+esc(e.message)+'</strong><small>'+esc(e.actor)+' · '+esc(formatDate(e.at))+'</small></li>').join('')+'</ol>';
  $('content').innerHTML='<div class="registry-breadcrumb"><button class="page-back" data-action="closerecord" aria-label="Back to register">'+icon('back')+'</button><span>Registry</span><span>›</span><span>'+esc(r.preserve_source?r.worksheet_name:'Document Register')+'</span><span>›</span><strong>'+(state.editing?'Edit':'View')+' Document</strong></div>'+
    (state.editing?'<div class="registry-title"><h1>Edit Document</h1>'+actionsMenu+'</div>':'<div class="registry-banner"><div class="registry-reference"><span>'+(r.mappings.reference?'Reference no.':'Source worksheet')+'</span><strong>'+esc(r.mappings.reference?reference:r.worksheet_name||r.collection_name)+'</strong></div><div class="registry-banner-subject"><span>Subject</span><strong class="subject-text">'+esc(subject)+'</strong></div><div class="document-flags">'+newBadge(r)+(mapped(r,'status')?pill(statusOf(r)):'')+'</div></div><div class="registry-view-actions">'+actionsMenu+'</div>')+
    '<div class="registry-tabs doc-tabs" role="tablist">'+tabs.map(([key,label])=>'<button type="button" role="tab" aria-selected="'+(tab===key)+'" class="doc-tab '+(tab===key?'active':'')+'" data-tab="'+key+'">'+label+(key==='files'?' ('+r.files.length+')':'')+'</button>').join('')+'</div>'+
    '<div class="registry-body">'+(deleted?'<p class="notice">This document is in Deleted Documents. Restore it to make changes.</p>':'')+(tab==='details'?fields:tab==='files'?files:history+sourceRecordInfo(r))+'</div><div id="recordError" class="error" role="alert" hidden></div>'+
    (state.editing?'<div class="registry-footer">'+button('Cancel edit','canceledit')+'<button class="btn primary" form="recordForm" '+(tab!=='details'?'disabled':'')+'>Save changes</button></div>':'');
  $('content').dataset.editing=String(state.editing);
  $('recordForm')?.querySelectorAll('[name^="cell"]').forEach(field=>{if(/^cell\d+$/.test(field.name))field.id='registryCell'+field.name.slice(4);});
  if ($('recordForm')) $('recordForm').onsubmit = async e => {
    e.preventDefault();
    if (!state.editing || !e.submitter) return;
    e.submitter.disabled = true;
    try {
      const cells = {...r.cells, ...Object.fromEntries(r.columns.filter(column => (r.preserve_source || column !== r.mappings.reference) && writable.has(column)).map(column => [column, formCell(e.target,r.columns.indexOf(column))]))};
      const groups=readRecipients(e.target), changed=e.target.querySelector('[data-assignment-editor]')&&JSON.stringify(groups)!==JSON.stringify(recordAssignments(r));
      if(assignmentColumn&&e.target.elements.sourceAssigned&&!changed)cells[assignmentColumn]=e.target.elements.sourceAssigned.value;
      await api('/api/save', {id:r.id, version:r.version, cells, comment_text:e.target.elements.commentText?.value??state.draftComment,...((changed||e.target.elements.resolvePending?.checked)?{assignments:groups,resolve_pending:Boolean(e.target.elements.resolvePending?.checked)}:{})});
      await loadData(); render(); await openRecord(r.id);
      toast('Document updated.');
    } catch (err) { showError(err); e.submitter.disabled = false; }
  };
  if ($('attachForm')) $('attachForm').onsubmit = async e => {
    e.preventDefault();
    const form=e.target,submit=e.submitter,files=[...form.elements.file.files];
    if (state.dirty) return showError(Error('Save your document changes before uploading files.'));
    if (files.some(file=>file.size>25*1024*1024)) return showError(Error('Each file must be up to 25 MB.'));
    submit.disabled=true;form.elements.file.disabled=true;
    const kind=form.elements.kind.value,slot=form.elements.slot.value;
    let uploaded=0,version=r.version;
    try {
      for (const file of files) {
        submit.textContent='Uploading '+(uploaded+1)+' of '+files.length+'…';
        const fd=new FormData();fd.append('file',file);fd.append('kind',kind);fd.append('slot',slot);fd.append('record',r.id);fd.append('version',version);
        await api('/api/attach',fd);uploaded++;version++;
      }
      await loadData();render();await openRecord(r.id,'files');toast(uploaded+' attachment(s) uploaded.');
    } catch(error) {
      if(uploaded){await loadData();render();await openRecord(r.id,'files');}
      showError(Error((uploaded?uploaded+' file(s) uploaded. ':'')+'Upload stopped at '+(files[uploaded]?.name||'the file')+': '+error.message));
      submit.disabled=false;form.elements.file.disabled=false;submit.textContent='Upload attachments';
    }
  };
}
/* Optional local source import, reviewed before registration. */
async function newDocument(){
 [state.departments,state.directory]=await Promise.all([api('/api/departments'),api('/api/directory')]);
 state.newReturn=workspaceRoute();state.dirty=false;state.newDrafts={};state.newStep=state.registerKey?'details':'choose';
 setNewWorksheet(state.registerKey||state.catalog[0].key,false);state.page='new';render();
}
function setNewWorksheet(key,capture=true){
 if(capture)captureNewDocument();
 const item=state.catalog.find(t=>t.key===key);if(!item)throw Error('Choose a worksheet.');
 if(state.newDraft)state.newDrafts[state.newDraft.register_key]=state.newDraft;
 state.newDraft=state.newDrafts[key]||{register_key:key,template:item,columns:[...item.columns],baseColumns:[...item.columns],mappings:newMappings(item.columns),cells:{},assignments:[],direction:key==='internal-1'&&['incoming','outgoing'].includes(state.internalDirection)?state.internalDirection:'',month:new Date().getFullYear()+'-'+String(new Date().getMonth()+1).padStart(2,'0'),source:null,auto:{},sourceRow:0};
}
function newMappings(columns){return Object.fromEntries(Object.entries({hard:columns.find(c=>['datereceived','hardcopyrouted'].includes(normalize(c))),subject:columns.find(c=>normalize(c)==='subject'),reference:columns.find(c=>['referenceno','refno'].includes(normalize(c))),assigned:columns.find(c=>['assignedto','forwardedto'].includes(normalize(c))),action:columns.find(c=>normalize(c)==='requestedactions'),status:columns.find(c=>normalize(c)==='status')}).filter(([,v])=>v));}
function captureNewDocument(){
 const draft=state.newDraft,form=$('newForm');if(!draft||!form)return;
 draft.columns.forEach((c,i)=>{if(form.elements['cell'+i])draft.cells[c]=formCell(form,i);});
 if(form.elements.internalDirection)draft.direction=form.elements.internalDirection.value;
 if(form.elements.travelMonth)draft.month=form.elements.travelMonth.value;
 if(form.querySelector('[data-assignment-editor]')){const groups=readRecipients(form,true);if(!draft.recipientEdited)draft.cells[draft.mappings.assigned]=draft.originalAssigned??draft.cells[draft.mappings.assigned]??'';draft.assignments=groups;}
 draft.comment_text=form.elements.commentText?form.elements.commentText.value:draft.comment_text||'';
}
function choiceField(name,label,value,choices,multiple=false){
 const selected=multiple?String(value||'').split(/\s*;\s*/).filter(Boolean):[value];
 const options=[...new Set(choices.filter(Boolean).concat(multiple?selected.filter(v=>choices.includes(v)):[]))];
 const custom=selected.filter(v=>v&&!options.includes(v));
 return '<select name="'+name+'" '+(multiple?'multiple data-new-multiple="'+name+'"':'data-custom-select="'+name+'"')+' aria-label="'+esc(label)+'">'+(!multiple?'<option value="">Choose '+esc(label.toLowerCase())+'</option>':'')+options.map(v=>'<option value="'+esc(v)+'" '+(selected.includes(v)?'selected':'')+'>'+esc(v)+'</option>').join('')+'<option value="__custom__" '+(custom.length?'selected':'')+'>Other / Specify</option></select><input name="'+name+'Custom" aria-label="Specify '+esc(label)+'" placeholder="Specify '+esc(label.toLowerCase())+'" value="'+esc(custom.join('; '))+'" '+(custom.length?'required':'hidden')+'>';
}
function newFieldControl(column,index){
 const draft=state.newDraft,value=draft.cells[column]||'',name='cell'+index,key=normalize(column);
 if(isRowNumber(column))return '<input name="'+name+'" value="'+esc(value)+'" readonly placeholder="Automatic">';
 if(column===draft.mappings.reference)return '<input name="'+name+'" value="'+esc(value)+'" readonly placeholder="RO1-'+esc(draft.template.reference_prefix||'MEMO')+'-'+new Date().getFullYear()+'-00001…"><small>Assigned sequentially on registration. Existing source references are retained.</small>';
 if(column===draft.mappings.assigned)return recipientEditor(name,value,{assignments:draft.assignments!==undefined?draft.assignments:recordAssignments({},value)})+(value&&!draft.recipientEdited?'<small>Source entry: '+esc(value)+'. Choose recipients above to replace it.</small>':'');
 if(column===draft.mappings.action)return choiceField(name,'Requested actions',value,actions.map((v,i)=>(i+1)+' - '+v));
 if(column===draft.mappings.status)return choiceField(name,'Status',value,recordStatuses(draft));
 if(key.startsWith('actiontaken'))return choiceField(name,column,value,actionTakenOptions);
 if(key==='from'||key==='type'||key==='staff'){
  const existing=state.rows.filter(r=>r.register_key===draft.register_key).map(r=>r.cells[column]).filter(Boolean);
  const defaults=key==='from'?state.departments.flatMap(d=>[d.code,d.name]):key==='staff'?state.directory.map(p=>p.name):['Memorandum','Office Order','Letter','Travel Order'];
  return choiceField(name,column,value,[...defaults,...existing],key==='staff');
 }
 if((key.includes('date')||key==='deadline'||key==='hardcopyrouted')&&(!value||/^\d{4}-\d{2}-\d{2}$/.test(value)))return '<input name="'+name+'" aria-label="'+esc(column)+'" type="date" value="'+esc(value)+'">';
 return '<textarea name="'+name+'" rows="'+(column===draft.mappings.subject?'2':'1')+'" '+(column===draft.mappings.subject&&!draft.template.travel?'required':'')+' class="'+(column===draft.mappings.subject?'subject-text':'')+'" placeholder="'+(column===draft.mappings.subject&&draft.template.travel?'Generated on registration when blank':'')+'">'+esc(value)+'</textarea>'+(column===draft.mappings.subject&&draft.template.travel?'<small>Monthly sequence resets automatically. Final number is assigned on registration.</small>':'');
}
function closeNewDocument(){if(state.dirty&&!window.confirm('Discard unsaved changes to this document?'))return;state.dirty=false;Object.assign(state,state.newReturn||{page:'dashboard'});state.newDraft=null;render();}
function renderNewDocument(){
 const d=state.newDraft,step=state.newStep||'details',item=d.template;
 if(d.originalAssigned===undefined)d.originalAssigned=d.cells[d.mappings.assigned]||'';
 const routing=c=>c===d.mappings.action||c===d.mappings.assigned||c===d.mappings.status||['datereleased','type'].includes(normalize(c));
 const field=c=>'<div class="guided-field" data-source-field="'+esc(c)+'" data-field-kind="'+fieldKind(c,d.mappings)+'"><label for="newCell'+d.columns.indexOf(c)+'">'+esc(c)+'</label><div>'+newFieldControl(c,d.columns.indexOf(c))+'</div></div>';
 const controls='<div class="guided-selectors"><label>Register<select id="guidedKind">'+opts(['internal','external'].map(k=>[k,k==='internal'?'Internal':'External']),item.kind)+'</select></label><label>Worksheet<select id="guidedWorksheet">'+opts(state.catalog.filter(t=>t.kind===item.kind).map(t=>[t.key,t.name]),d.register_key)+'</select></label>'+(item.travel?'<label>Month<input name="travelMonth" type="month" value="'+esc(d.month)+'" required></label>':d.register_key==='internal-1'?'<label>Direction<select name="internalDirection" required>'+opts([['','Choose direction'],['incoming','Incoming'],['outgoing','Outgoing']],d.direction)+'</select></label>':'')+'</div>';
 const source=d.source;
 const sourcePanel='<div class="guided-source file-drop"><input id="newSourceFile" type="file" aria-label="Import email or document source" hidden><small>Or drop a source file here · Up to 25 MB</small>'+(source?'<div><strong>'+esc(source.info.filename)+'</strong>'+button('Remove source','removesource','link')+'</div>'+source.warnings.map(w=>'<p class="notice">'+esc(w)+'</p>').join('')+(source.candidates.length>1?'<label>Source row<select id="sourceRow">'+opts(source.candidates.map((c,i)=>[String(i),c.label]),String(d.sourceRow))+'</select></label>':'')+sourceDetails(source.info):'')+'</div>';
 const review='<div class="guided-review">'+d.columns.map((c,i)=>'<div><strong>'+esc(c)+'</strong><span class="'+(c===d.mappings.subject?'subject-text':'')+'">'+esc(c===d.mappings.assigned&&d.recipientEdited?(d.assignments||[]).filter(g=>g.division).map(g=>g.division+' — '+(g.user_ids.length?g.user_ids.map(id=>state.directory.find(p=>p.id===id)?.name||'Personnel '+id).join(', '):'Division inbox')).join('; '):d.cells[c]||(isRowNumber(c)?'Automatic':item.travel&&c===d.mappings.subject?'TRAVEL ORDER NO. '+d.month+'-… (assigned on registration)':'—'))+'</span></div>').join('')+(d.comment_text?'<div><strong>Comments / recommendations</strong><span>'+esc(d.comment_text)+'</span></div>':'')+'</div>';
 $('content').innerHTML='<section class="guided-new"><header class="guided-heading"><h1>New Document</h1><div class="guided-steps" aria-label="Document registration steps">'+[['choose','Choose worksheet'],['details','Enter details'],['review','Review']].map(([key,label],i)=>'<span '+(step===key?'aria-current="step"':'')+'><b>'+(i+1)+'</b>'+label+'</span>').join('')+'</div><div class="guided-import">'+button(source?'Replace source file':'Import email or file','sourcefile','','upload')+'</div></header><div class="guided-body">'+(step==='review'?'<p class="notice">'+esc(item.kind==='internal'?'Internal':'External')+' · '+esc(item.name)+(d.direction?' · '+esc(d.direction):'')+' · Review entries before registration.</p>'+review:'<form id="newForm">'+controls+'<p class="guided-notice">'+icon('info')+'Fields follow the selected worksheet.</p>'+(step==='choose'?'<p class="guided-choice-help">Choose the register and original worksheet above, then continue.</p>':'<div class="guided-fields"><div>'+d.columns.filter(c=>!routing(c)).map(field).join('')+'</div><div>'+d.columns.filter(routing).map(field).join('')+'</div></div>'+commentField(d.comment_text||'',true,canonicalStatus(d.cells[d.mappings.status])))+'</form>')+sourcePanel+'</div><div id="newError" class="error" role="alert" hidden></div><footer class="guided-footer">'+button(step==='choose'?'Cancel':'Back',step==='choose'?'closenew':'newback','','back')+(step==='review'?button('Register document','registernew','primary','check'):'<button class="btn primary" form="newForm">'+(step==='choose'?'Continue':'Review document')+icon('chevron')+'</button>')+'</footer></section>';
 $('newForm')?.querySelectorAll('[name^=cell]').forEach(el=>{if(/^cell\d+$/.test(el.name))el.id='newCell'+el.name.slice(4);});
 if($('guidedKind'))$('guidedKind').onchange=e=>{setNewWorksheet(state.catalog.find(t=>t.kind===e.target.value).key);state.newStep='choose';renderNewDocument();};
 if($('guidedWorksheet'))$('guidedWorksheet').onchange=e=>{setNewWorksheet(e.target.value);state.newStep='choose';renderNewDocument();};
 if($('newForm'))$('newForm').onsubmit=e=>{e.preventDefault();captureNewDocument();state.newStep=step==='choose'?'details':'review';renderNewDocument();};
 $('newSourceFile').onchange=async e=>{
  const file=e.target.files[0];if(!file)return;captureNewDocument();const control=document.querySelector('[data-action=sourcefile]');control.disabled=true;
  try{if(file.size>25*1024*1024)throw Error('Choose a file up to 25 MB.');const fd=new FormData();fd.append('file',file);const result=await api('/api/document-draft',fd);if(state.newDraft!==d||state.page!=='new')return;d.source=result;applySourceRow(0);state.dirty=true;state.newStep='details';renderNewDocument();toast('Review the imported details before registration.');}catch(error){showError(error);control.disabled=false;}
 };
 if($('sourceRow'))$('sourceRow').onchange=e=>{captureNewDocument();applySourceRow(Number(e.target.value));state.dirty=true;renderNewDocument();};
}
async function registerNewDocument(target){
 const d=state.newDraft;if(!d||d.saving)return;d.saving=true;target.disabled=true;
 try{const payload={register_key:d.register_key,internal_direction:d.direction||'',travel_month:d.month,cells:d.cells,comment_text:d.comment_text||'',source_token:d.source?.token,source_row:d.sourceRow};
  const assigned=d.mappings.assigned,raw=d.cells[assigned]||'',groups=(d.assignments||[]).filter(g=>g.division);
  // Preserve original imported wording unless the user explicitly chose structured recipients.
  if(d.recipientEdited)payload.assignments=groups;
  const result=await api('/api/new',payload);state.dirty=false;await loadData();Object.assign(state,state.newReturn||{page:'dashboard'});state.registerKind=d.template.kind;state.registerKey=d.register_key;state.internalDirection=d.direction||'';state.page='documents';state.collection=result.collection;state.newDraft=null;render();await openRecord(result.id);toast('Document registered.');
 }catch(error){d.saving=false;target.disabled=false;showError(error);}
}
function sourceDetails(info) {
  return '<div class="source-meta">'+[['From',info.sender],['To',info.to],['Sent',info.sent],['Original reference',info.source_reference]].filter(([,v])=>v).map(([k,v])=>'<div><span>'+k+'</span><strong>'+esc(v)+'</strong></div>').join('')+'</div>'+
    (info.body?'<details class="source-message"><summary>'+ (info.type==='Email'?'Read email message':'Read extracted text')+'</summary><pre>'+esc(info.body)+'</pre></details>':'');
}
function sourceRecordInfo(record) {
  if (!record.source) return '';
  const source=record.source;
  return '<section class="section source-record"><h3>'+icon(source.type==='Email'?'file':'upload')+'Source '+(source.type==='Email'?'email':'file')+'</h3><p class="source-filename">'+esc(source.filename)+
    (source.sheet && source.sheet!==source.filename?' · '+esc(source.sheet):'')+(source.row?' · Row '+esc(source.row):'')+'</p>'+sourceDetails(source)+'</section>';
}
function applySourceRow(index) {
  const draft=state.newDraft,candidate=draft.source.candidates[index];
  const sourceCells=candidate.cells,mapped={};
  const aliases={assigned:'Assigned to',reference:'Ref. No.',hard:'Hard Copy Routed',action:'Requested Actions'};
  for(const column of draft.baseColumns){
    const original=Object.keys(sourceCells).find(h=>normalize(h)===normalize(column));
    const role=Object.keys(draft.mappings).find(key=>draft.mappings[key]===column);
    const source=original||aliases[role];
    if(source!==undefined&&sourceCells[source]!==undefined)mapped[column]=sourceCells[source];
  }
  // Switching source rows must not overwrite the user's reviewed manual edits.
  for(const column of draft.baseColumns){
    if(column in mapped){if(!draft.cells[column]||draft.cells[column]===draft.auto[column])draft.cells[column]=mapped[column];}
    else if(column in draft.auto&&draft.cells[column]===draft.auto[column])delete draft.cells[column];
  }
  draft.auto=mapped;draft.sourceRow=index;draft.columns=[...draft.baseColumns];
  if(!draft.recipientEdited){draft.originalAssigned=draft.cells[draft.mappings.assigned]||'';draft.assignments=undefined;}
}

function deleteDocument() {
  const r = state.record;
  modal('Move document to Deleted?', refOf(r), '<p class="help"><strong>' + esc(subjectOf(r)) +
    '</strong></p><p class="notice">You can restore this document later. Its attachments and activity history will be kept.</p>',
    button('Cancel', 'backrecord') + button('Move to Deleted', 'confirmdelete', 'danger', 'trash'),'compact');
}
async function restoreDocument(id) {
  const r = state.deleted.find(item => item.id === id);
  await api('/api/restore', {id:r.id, version:r.version});
  await loadData(); render(); toast('Document restored to the register.');
}
function deleteSelectedDocuments() {
  const records = selectedRows();
  if (!records.length) { toast('Select documents to delete.'); return; }
  modal('Move selected documents to Deleted?', records.length + ' document(s) selected',
    '<ul class="confirmation-list">' + records.slice(0, 5).map(r=>'<li><strong>'+esc(refOf(r))+'</strong><span>'+esc(subjectOf(r))+'</span></li>').join('') +
    (records.length > 5 ? '<li>And '+(records.length-5)+' more selected documents</li>' : '') + '</ul>' +
    '<p class="notice">All selected documents will leave the active register. Their files and history stay available in Deleted Documents, where you can restore them.</p>',
    button('Cancel', 'close') + button('Move '+records.length+' to Deleted', 'confirmbatchdelete', 'danger', 'trash'), 'compact');
  // Freeze the reviewable selection and versions while this confirmation is open.
  $('dialog').dataset.batch = JSON.stringify(records.map(r=>({id:r.id,version:r.version})));
}
function purgeDocument(id) {
  const r = state.deleted.find(item=>item.id===id);
  if (!r) throw Error('Refresh Deleted Documents and try again.');
  modal('Delete document permanently?', refOf(r),
    '<p class="help"><strong>'+esc(subjectOf(r))+'</strong></p>' +
    '<p class="error">This removes the document, its own attachments and its activity history. It cannot be restored. Shared source workbooks remain while other documents use them. A minimal administrator deletion log is retained.</p>' +
    '<form id="purgeForm" class="stack"><label>Type '+esc(refOf(r))+' to confirm<input name="confirmation" required autocomplete="off" spellcheck="false" placeholder="Reference number"></label></form>',
    button('Cancel', 'close') + '<button form="purgeForm" class="btn danger">Delete permanently</button>', 'compact');
  $('purgeForm').onsubmit = async e => {
    e.preventDefault(); e.submitter.disabled = true;
    try {
      const result = await api('/api/purge', {id:r.id,version:r.version,confirmation:e.target.elements.confirmation.value});
      $('dialog').close(); await loadData(); render();
      toast(result.cleanup_pending ? 'Document deleted. Some file cleanup is pending; restart the host to retry.' : 'Document permanently deleted.');
    } catch(err) { showError(err); e.submitter.disabled = false; }
  };
}

function captureDraft() {
  const form = $('recordForm');
  if (!form || !state.record) return;
  state.draft = {...state.record.cells};
  for (let index=0; index<state.record.columns.length; index++) {
    if (form.elements['cell'+index]) state.draft[state.record.columns[index]] = formCell(form,index);
  }
  if(form.querySelector('[data-assignment-editor]'))state.draftAssignments=readRecipients(form,true);
  if(form.elements.sourceAssigned)state.draft[state.record.mappings.assigned]=form.elements.sourceAssigned.value;
  if (form.elements.commentText) state.draftComment=form.elements.commentText.value;
  state.dirty = state.draftComment!==(state.record.comment_text||'') || state.record.columns.some(column => state.draft[column] !== (state.record.cells[column] || '')) || JSON.stringify(state.draftAssignments.filter(g=>g.division))!==JSON.stringify(recordAssignments(state.record));
}
document.addEventListener('change',e=>{if(e.target.closest('#newForm')&&e.target.matches('[data-recipient-division],[data-recipient-users]'))state.newDraft.recipientEdited=true;},true);
document.addEventListener('input', e => {
  if (e.target.closest('#newForm')) {captureNewDocument();state.dirty=true;}
  if (e.target.closest('#recordForm')) captureDraft();
  updateCommentVisibility();
});
document.addEventListener('change', e => {
  if (e.target.closest('#newForm')) {captureNewDocument();state.dirty=true;}
  if (e.target.closest('#recordForm')) captureDraft();
  updateCommentVisibility();
});
$('dialog').addEventListener('cancel', e => {
  if (state.dirty && !window.confirm('Discard unsaved changes to this document?')) e.preventDefault();
  else state.dirty = false;
});

/* Print output */
function printHTML(content, landscape = false) {
  $('print').innerHTML = content;
  let style = $('pageStyle');
  if (!style) { style = document.createElement('style'); style.id = 'pageStyle'; document.head.append(style); }
  style.textContent = '@page{size:A4 ' + (landscape ? 'landscape' : 'portrait') + ';margin:12mm}';
  window.print();
}
const agency = () => '<div class="agency"><img src="/assets/logo.jpg" alt="">National Commission of Senior Citizens · Regional Office I</div>';
function printSlips(ids,mode = 'combined') {
  if (!ids.length) { toast('Select documents to print.'); return; }
  if (ids.length > 100) { toast('Print up to 100 routing slips in one batch.'); return; }
  window.open('/printing?ids='+encodeURIComponent(ids.join(','))+'&mode='+mode, '_blank', 'noopener');
}
function printSlip() {printSlips([state.record.id],'combined');}
function printMatrix(rows = filteredRows()) {
  if (!rows.length) { toast('There are no documents to print.'); return; }
  // A normal form opens a print tab synchronously, without encoding full records
  // in the URL. The server rechecks access and reads authoritative saved values.
  const form = document.createElement('form');
  form.method = 'POST'; form.action = '/matrix-print'; form.target = '_blank'; form.rel = 'noopener'; form.hidden = true;
  const columns = shownColumns().filter(column=>column==='No.' || rows.some(r=>r.columns.includes(column)));
  for (const [name,value] of Object.entries({ids:JSON.stringify(rows.map(r=>r.id)),columns:JSON.stringify(columns),csrf:state.csrf})) {
    const input = document.createElement('input'); input.type='hidden'; input.name=name; input.value=value; form.append(input);
  }
  document.body.append(form); form.submit(); form.remove();
}
function exportDialog(selectedOnly = false) {
  const selected = selectedRows();
  const visible = filteredRows();
  if (!visible.length && !selected.length) { toast('There are no documents to export.'); return; }
  const scopes = [...(selected.length ? [['selected','Selected documents ('+selected.length+')']] : []),...(visible.length?[['filtered','Current filtered documents ('+visible.length+')']]:[])];
  modal('Export documents', 'Download an NCSC-branded tracking report.',
    '<form id="exportForm" class="stack"><label>Documents'+
    '<select name="scope">'+opts(scopes,(selectedOnly || !visible.length) && selected.length?'selected':'filtered')+'</select></label>'+
    '<label>File format<select name="format"><option value="xlsx">Excel workbook (.xlsx)</option><option value="pdf">PDF document (.pdf)</option><option value="docx">Word document (.docx)</option></select></label>'+
    '<label id="exportPaper" hidden>Page layout<select name="paper"><option value="compact">Fit short lists to content</option><option value="a4">A4 landscape</option></select></label>'+
    '<p class="notice">NCSC seal and header included. Additional fields stay in the report.</p>'+
    '<p class="muted">PDF export uses Microsoft Word or LibreOffice installed on the host.</p></form>',
    button('Cancel','close')+'<button class="btn primary" form="exportForm">Download export</button>','compact');
  $('exportForm').elements.format.onchange = e => { $('exportPaper').hidden = e.target.value === 'xlsx'; };
  $('exportForm').onsubmit = async e => {
    e.preventDefault(); const submit=e.submitter; submit.disabled=true; submit.textContent='Preparing export…';
    try {
      const rows = e.target.elements.scope.value==='selected'?selected:visible;
      const format = e.target.elements.format.value;
      const response = await fetch('/api/export',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':state.csrf},body:JSON.stringify({ids:rows.map(r=>r.id),format,paper:e.target.elements.paper.value})});
      if (!response.ok) throw Error((await response.json()).error || 'Export failed.');
      const disposition = response.headers.get('Content-Disposition') || '';
      const match = disposition.match(/filename\*=UTF-8''([^;]+)/);
      const name = match?decodeURIComponent(match[1]):'NCSC-Tracking-Matrix.'+format;
      const url=URL.createObjectURL(await response.blob());
      const link=document.createElement('a');link.href=url;link.download=name;link.click();
      setTimeout(()=>URL.revokeObjectURL(url),60000);
      $('dialog').close();toast('NCSC report exported.');
    } catch(error) { showError(error); submit.disabled=false; submit.textContent='Download export'; }
  };
}


/* Account directory: Personnel, Divisions and Archive share one compact register. */
let accounts = [];
let accountScope = 'current', accountTab = 'personnel', accountArchive = 'personnel';
let accountDepartment = '', accountQuery = '', accountRole = '', accountStatus = '', accountPage = 1;
const accountPageSize = 10;
const accountRoleName = role => ({admin:'Administrator',records:'Records officer',staff:'Staff',viewer:'Read only'}[role]||role);
const accountInitials = name => String(name||'').trim().split(/\s+/).filter(Boolean).slice(0,2).map(word=>[...word][0]).join('').toLocaleUpperCase()||'?';
const archivedAccountView = () => accountTab==='archive';
const divisionAccountView = () => accountTab==='divisions'||(archivedAccountView()&&accountArchive==='divisions');
async function renderAccounts() {
  const [personnel,divisions]=await Promise.all([api('/api/users'),api('/api/divisions')]);
  if(state.page!=='accounts')return;
  accounts=personnel;state.divisions=divisions;renderAccountDesk();
}
function renderAccountDesk(){
  const archived=archivedAccountView(),divisionView=divisionAccountView();
  accountScope=archived?'archived':'current';
  const current=accounts.filter(u=>!u.archived_at).length,activeDivisions=(state.divisions||[]).filter(d=>!d.archived_at).length;
  const codes=[...new Set([...state.departments.map(d=>d.code),...accounts.map(u=>u.department)])];
  if(accountDepartment&&!codes.includes(accountDepartment))accountDepartment='';
  $('content').innerHTML='<section class="account-desk" aria-labelledby="accountDeskTitle">'+
    '<div class="account-breadcrumb"><button type="button" data-action="settings">Settings</button><span>/</span><span>Account Management</span></div>'+
    '<header class="account-heading"><div class="account-heading-copy"><div class="account-title-line"><h1 id="accountDeskTitle">Account Management</h1><span class="account-totals">'+current+' '+(current===1?'personnel account':'personnel')+' · '+activeDivisions+' '+(activeDivisions===1?'division':'divisions')+'</span></div><p>Manage personnel accounts and divisions.</p></div><div class="account-heading-actions">'+button('Add division','adddepartment','account-add-division','folderplus')+button('Add personnel','addaccount','primary account-add-personnel','plus')+'</div></header>'+
    '<div class="account-tabs" role="tablist" aria-label="Account Management sections">'+[['personnel','Personnel','user'],['divisions','Divisions','layers'],['archive','Archive','archive']].map(([key,label,symbol])=>'<button type="button" role="tab" id="accountTab-'+key+'" data-account-tab="'+key+'" aria-selected="'+(accountTab===key)+'" aria-controls="accountRegister" tabindex="'+(accountTab===key?'0':'-1')+'">'+icon(symbol)+label+'</button>').join('')+'</div>'+
    (archived?'<div class="account-archive-tabs" role="group" aria-label="Archived items">'+[['personnel','Personnel',accounts.filter(u=>u.archived_at).length],['divisions','Divisions',(state.divisions||[]).filter(d=>d.archived_at).length]].map(([key,label,count])=>'<button type="button" data-account-archive="'+key+'" aria-pressed="'+(accountArchive===key)+'">'+label+' <span>'+count+'</span></button>').join('')+'</div>':'')+
    '<div class="account-filters" role="search" aria-label="Filter '+(divisionView?'divisions':'personnel')+'"><label class="account-search">'+icon('search')+'<input id="accountSearch" type="search" aria-label="Search '+(divisionView?'divisions':'accounts')+'" placeholder="'+(divisionView?'Search division code or name':'Search name or username')+'" value="'+esc(accountQuery)+'"></label>'+
    (!divisionView?'<label class="account-filter"><span>Division:</span><select id="accountDepartmentFilter" aria-label="Filter accounts by division">'+opts([['','All divisions'],...codes.map(code=>[code,code])],accountDepartment)+'</select></label><label class="account-filter"><span>Access:</span><select id="accountRoleFilter" aria-label="Filter accounts by access">'+opts([['','All roles'],...['admin','records','staff','viewer'].map(role=>[role,accountRoleName(role)])],accountRole)+'</select></label><label class="account-filter"><span>Status:</span><select id="accountStatusFilter" aria-label="Filter accounts by status" '+(archived?'disabled':'')+'>'+opts(archived?[['','Archived']]:[['','All statuses'],['active','Active'],['disabled','Disabled']],accountStatus)+'</select></label>':'<span class="account-division-context">'+(archived?'Archived divisions':'Active divisions')+'</span>')+'</div>'+
    '<div id="accountRegister" class="account-register" role="tabpanel" aria-labelledby="accountTab-'+accountTab+'" tabindex="0"><div class="account-table-scroll" id="accountTableScroll"><table class="account-directory-table"><caption class="visually-hidden">'+(archived?'Archived ':'Current ')+(divisionView?'divisions':'personnel accounts')+'</caption><thead><tr>'+ (divisionView?'<th scope="col">Division</th><th scope="col">Personnel</th><th scope="col">Status</th>':'<th scope="col">Personnel</th><th scope="col">Division</th><th scope="col">Access</th><th scope="col">Status</th>')+'<th scope="col" class="account-action-column">Actions</th></tr></thead><tbody id="accountRows"></tbody></table></div></div>'+
    '<footer class="account-directory-footer"><p>'+icon('info')+(archived?'Archived items retain their document history. Restore items here, or delete permanently after confirmation.':'Manage archived accounts and divisions in <button type="button" data-account-tab="archive" class="account-archive-link">Archive.</button>')+'</p><nav id="accountPagination" aria-label="Account directory pagination"></nav></footer></section>';
  $('accountSearch').oninput=e=>{accountQuery=e.target.value;accountPage=1;drawAccountGroups();};
  for(const [id,key]of [['accountDepartmentFilter','division'],['accountRoleFilter','role'],['accountStatusFilter','status']]){
    const field=$(id);if(field)field.onchange=e=>{if(key==='division')accountDepartment=e.target.value;else if(key==='role')accountRole=e.target.value;else accountStatus=e.target.value;accountPage=1;drawAccountGroups();};
  }
  drawAccountGroups();
}
function accountRows(rows,archived){
  return rows.map(u=>'<tr><td><div class="account-person"><span class="account-initials" aria-hidden="true">'+esc(accountInitials(u.name))+'</span><div><strong>'+esc(u.name)+'</strong><small>'+esc(u.username)+(u.account_type==='department'?' · Shared division account':'')+'</small></div></div></td><td>'+esc(u.department)+'</td><td>'+esc(accountRoleName(u.role))+'</td><td><span class="account-state '+(archived?'archived':u.active?'active':'disabled')+'">'+(archived?'Archived':u.active?'Active':'Disabled')+'</span>'+(archived?'<small class="account-archived-date">'+esc(formatDate(u.archived_at))+'</small>':'')+'</td><td class="account-action-column"><div class="account-actions" data-menu-label="Account actions: '+esc(u.name)+'">'+
    (archived?'<button class="btn view-button" data-restore-account="'+u.id+'">Restore account</button>'+(u.account_type==='individual'?'<button class="btn danger" data-purge-account="'+u.id+'">Delete permanently</button>':''):
      '<button class="btn view-button" data-edit-account="'+u.id+'">Edit</button><button class="btn" data-recovery="'+u.id+'">Recovery code</button>'+(u.id!==state.user.id?'<button class="btn danger" data-archive-account="'+u.id+'">Archive</button>':''))+'</div></td></tr>').join('');
}
function accountDivisionRows(rows,archived){
  return rows.map(d=>'<tr><td><div class="account-person"><span class="account-initials division-initials" aria-hidden="true">'+icon('folder')+'</span><div><strong>'+esc(d.code)+'</strong><small>'+esc(d.name)+'</small></div></div></td><td>'+accounts.filter(u=>u.department===d.code&&!u.archived_at).length+'</td><td><span class="account-state '+(archived?'archived':'active')+'">'+(archived?'Archived':'Active')+'</span>'+(archived?'<small class="account-archived-date">'+esc(formatDate(d.archived_at))+'</small>':'')+'</td><td class="account-action-column"><div class="division-actions" data-menu-label="'+esc(d.code)+' division actions">'+(archived?'<button class="btn" data-division-action="restore" data-division-code="'+esc(d.code)+'">'+icon('refresh')+'Restore division</button><button class="btn danger" data-division-action="purge" data-division-code="'+esc(d.code)+'">'+icon('trash')+'Delete permanently</button>':'<button class="btn" data-add-account-department="'+esc(d.code)+'">'+icon('plus')+'Add personnel</button><button class="btn danger" data-division-action="archive" data-division-code="'+esc(d.code)+'" '+(d.code===state.user.department?'disabled':'')+'>'+icon('archive')+'Archive division</button>')+'</div></td></tr>').join('');
}
function drawAccountGroups(){
  if(!$('accountRows'))return;
  const archived=archivedAccountView(),divisionView=divisionAccountView(),query=accountQuery.trim().toLocaleLowerCase();
  const divisionOrder=[...new Set(['ORD','OPS','AFS',...state.departments.map(d=>d.code)])];
  const rank=code=>{const index=divisionOrder.indexOf(code);return index<0?999:index;};
  const rows=divisionView?(state.divisions||[]).filter(d=>Boolean(d.archived_at)===archived&&(!query||[d.code,d.name].some(v=>v.toLocaleLowerCase().includes(query)))):
    accounts.filter(u=>Boolean(u.archived_at)===archived&&(!accountDepartment||u.department===accountDepartment)&&(!accountRole||u.role===accountRole)&&(archived||!accountStatus||(accountStatus==='active'?Boolean(u.active):!u.active))&&(!query||[u.name,u.username,u.department].some(v=>v.toLocaleLowerCase().includes(query)))).sort((a,b)=>rank(a.department)-rank(b.department)||a.name.localeCompare(b.name,undefined,{sensitivity:'base'})||a.id-b.id);
  const pages=Math.max(1,Math.ceil(rows.length/accountPageSize));accountPage=Math.max(1,Math.min(pages,accountPage));
  const shown=rows.slice((accountPage-1)*accountPageSize,accountPage*accountPageSize);
  $('accountRows').innerHTML=(divisionView?accountDivisionRows(shown,archived):accountRows(shown,archived))||'<tr><td colspan="'+(divisionView?4:5)+'" class="account-empty">'+(query||accountDepartment||accountRole||accountStatus?'No matching '+(divisionView?'divisions':'accounts')+'. Adjust your filters.':'No '+(archived?'archived ':'')+(divisionView?'divisions':'personnel accounts')+' to display.')+'</td></tr>';
  $('accountTableScroll').scrollTop=0;
  const indices=[...new Set([1,accountPage-1,accountPage,accountPage+1,pages].filter(n=>n>=1&&n<=pages))].sort((a,b)=>a-b);
  $('accountPagination').innerHTML='<span class="account-result-count" aria-live="polite">'+(rows.length?((accountPage-1)*accountPageSize+1)+'–'+Math.min(accountPage*accountPageSize,rows.length)+' of '+rows.length:'0 results')+'</span><button type="button" data-account-page="'+(accountPage-1)+'" aria-label="Previous page" '+(accountPage===1?'disabled':'')+'>'+icon('back')+'</button>'+indices.map((n,i)=>(i&&n-indices[i-1]>1?'<span aria-hidden="true">…</span>':'')+'<button type="button" data-account-page="'+n+'" aria-label="Page '+n+'" '+(accountPage===n?'aria-current="page"':'')+'>'+n+'</button>').join('')+'<button type="button" data-account-page="'+(accountPage+1)+'" aria-label="Next page" '+(accountPage===pages?'disabled':'')+'>'+icon('chevron')+'</button>';
}
function changeAccountSection(tab,archive=accountArchive){
  accountTab=tab;accountArchive=archive;accountScope=tab==='archive'?'archived':'current';accountQuery='';accountDepartment='';accountRole='';accountStatus='';accountPage=1;renderAccountDesk();
}
document.addEventListener('keydown',e=>{
  const tab=e.target.closest('.account-tabs [role=tab]');if(!tab||!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
  e.preventDefault();const keys=['personnel','divisions','archive'],index=keys.indexOf(accountTab);const next=e.key==='Home'?0:e.key==='End'?2:(index+(e.key==='ArrowRight'?1:2))%3;changeAccountSection(keys[next]);$('accountTab-'+keys[next]).focus();
});
function archiveAccount(id) {
  const account = accounts.find(u=>u.id===Number(id));
  modal('Archive personnel account?', account.username,
    '<p class="help"><strong>'+esc(account.name)+'</strong> · '+esc(account.department)+'</p>' +
    '<p class="notice">This account will lose access and its active sessions will end. Its document activity and assignments will remain identifiable. You can restore the account from Archived accounts later.</p>' +
    '<form id="archiveAccountForm"></form>',button('Cancel','close')+'<button form="archiveAccountForm" class="btn danger">Archive account</button>','compact');
  $('archiveAccountForm').onsubmit = async e=> {
    e.preventDefault();e.submitter.disabled=true;
    try {
      await api('/api/account-archive',{id:account.id});
      $('dialog').close();await renderAccounts();toast('Account archived. Access has been removed.');
    } catch(err) {showError(err);e.submitter.disabled=false;}
  };
}
async function restoreAccount(id) {
  await api('/api/account-restore',{id:Number(id)});
  accountTab='personnel';accountScope='current';accountPage=1;await loadData();await renderAccounts();toast('Account restored as disabled. Choose Edit to review and enable access.');
}
async function addAccount(department = accountDepartment || state.user.department) {
  state.departments=await api('/api/departments');
  modal('Add personnel account', 'Create a personal login and assign its division and access.',
    '<form id="accountForm" class="grid"><label>Username<input name="username" required placeholder="e.g. maria.santos"></label>' +
    '<label>Full name<input name="name" required placeholder="Full name"></label>' +
    '<label>Division<select name="department" required>'+opts(state.departments.map(d=>[d.code,d.code+' — '+d.name]),department)+'</select></label>' +
    '<label>Access<select name="role">' + opts([['staff','Division personnel'], ['records','Records officer'], ['viewer','Division reviewer (read only)'], ['admin','Administrator']]) + '</select></label>' +
    passwordInput('password', 'Initial password', 'new-password') + '<p class="account-field-help">Use at least 8 characters. A generated recovery code will appear after account creation.</p></form>',
    button('Cancel', 'close') + '<button form="accountForm" class="btn primary">Create personnel account</button>','account');
  $('accountForm').onsubmit = async e => {
    e.preventDefault();
    try {
      const body = Object.fromEntries(new FormData(e.target));
      const result = await api('/api/users', body);
      accountTab='personnel';accountScope='current';accountDepartment=body.department;accountQuery='';accountRole='';accountStatus='';accountPage=1;
      await loadData();await renderAccounts(); recoveryCodes({[body.username.toUpperCase()]:result.recovery_code});
    } catch (err) { showError(err); }
  };
}
function addDepartment() {
  modal('Add new division','The new division becomes available in personnel accounts and document assignments.',
    '<form id="departmentForm" class="stack"><label>Division code<input name="code" required minlength="2" maxlength="20" pattern="[A-Za-z][A-Za-z0-9_-]{1,19}" placeholder="e.g. ICT"></label><label>Division name<input name="name" required minlength="2" maxlength="120" placeholder="Official division name"></label></form>',
    button('Cancel','close')+'<button form="departmentForm" class="btn primary">Add division</button>','compact');
  $('departmentForm').onsubmit=async e=>{
    e.preventDefault();e.submitter.disabled=true;
    try {
      const result=await api('/api/departments',Object.fromEntries(new FormData(e.target)));
      accountTab='divisions';accountScope='current';accountPage=1;accountQuery='';accountDepartment='';await loadData();await renderAccounts();$('dialog').close();toast('Division added. It is now available for staff and document assignments.');
    } catch(error) {showError(error);e.submitter.disabled=false;}
  };
}
function purgeAccount(id) {
  const u=accounts.find(u=>u.id===Number(id));
  modal('Permanently delete personnel account?',u.username,
    '<p class="error">This permanently removes the archived login and profile. It cannot be restored. Document history is retained. Personal documents stay restricted until an authorized officer reassigns them.</p><form id="purgeAccountForm" class="stack"><label>Type '+esc(u.username)+' to confirm<input name="confirmation" required autocomplete="off" spellcheck="false"></label></form>',
    button('Cancel','close')+'<button form="purgeAccountForm" class="btn danger">Delete permanently</button>','compact');
  $('purgeAccountForm').onsubmit=async e=>{
    e.preventDefault();e.submitter.disabled=true;
    try {
      await api('/api/account-purge',{id:u.id,confirmation:e.target.elements.confirmation.value});
      await loadData();await renderAccounts();$('dialog').close();toast('Staff login and profile permanently deleted. Document history retained.');
    } catch(error) {showError(error);e.submitter.disabled=false;}
  };
}
function editAccount(id) {
  const account = accounts.find(u => u.id === Number(id));
  modal('Edit personnel account', account.username,
    '<form id="editAccountForm" class="grid"><label>Username<input name="username" required value="' + esc(account.username) +
    '"></label><label>Full name<input name="name" required value="' + esc(account.name) +
    '"></label><label>Division<select name="department" required>'+opts(state.departments.map(d=>[d.code,d.code+' — '+d.name]),account.department)+
    '</select></label><label>Access<select name="role">' +
    opts([['admin','ORD administration'], ['records','Records administration'], ['staff','Assigned documents'], ['viewer','Read only']], account.role) +
    '</select></label><label>Account status<select name="active">' +
    opts([['1','Active'], ['0','Disabled']], account.active ? '1' : '0') +
    '</select></label><label>Account type<select name="account_type">' +
    opts([['individual','Individual staff'], ['department','Shared division (legacy)']], account.account_type) +
    '</select></label></form>', button('Cancel', 'close') + '<button form="editAccountForm" class="btn primary">Save account</button>','medium');
  $('editAccountForm').onsubmit = async e => {
    e.preventDefault();
    try {
      await api('/api/account-update', {id:account.id, ...Object.fromEntries(new FormData(e.target)), active:e.target.elements.active.value === '1'});
      $('dialog').close(); await start(); toast('Staff account updated.');
    } catch (err) { showError(err); }
  };
}
function requestRecovery(id) {
  const account = accounts.find(u => u.id === Number(id));
  modal('Replace recovery code?', account.username,
    '<p class="notice">A new code will replace the current recovery code for ' + esc(account.username) +
    '. Save the new code and give it directly to the account owner.</p>',
    button('Cancel', 'close') + '<button class="btn primary" data-confirm-recovery="' + id + '">Generate new code</button>','compact');
}
function changePassword() {
  modal('Change your password', state.user.username,
    '<form id="passwordForm" class="stack">' + passwordInput('current', 'Current password') +
    '<label>Generated recovery code<input class="recovery-input" name="code" required autocomplete="off" spellcheck="false" autocapitalize="characters" aria-describedby="passwordCodeHelp" placeholder="XXXXXX-XXXXXX-XXXXXX-XXXXXX"></label>'+
    '<p id="passwordCodeHelp" class="muted">Use the code saved when your account was created. If lost, request a replacement from the administrator.</p>'+
    passwordInput('password', 'New password', 'new-password') + passwordInput('confirmation', 'Confirm new password', 'new-password') + '</form>',
    button('Cancel', 'close') + '<button form="passwordForm" class="btn primary">Save password</button>','compact');
  $('passwordForm').onsubmit = async e => {
    e.preventDefault();e.submitter.disabled=true;
    try {
      const body=Object.fromEntries(new FormData(e.target));
      if (body.password!==body.confirmation) throw Error('The new password and confirmation do not match.');
      const result=await api('/api/password', body);
      recoveryCodes({[state.user.username]:result.recovery_code});
      toast('Password updated. Save your replacement recovery code; the previous code has expired.');
    } catch (err) { showError(err);e.submitter.disabled=false; }
  };
}
function guide() {
  modal('User Guide', 'The daily document workflow',
    '<div class="help"><ol><li><strong>ORD logs in and imports a file.</strong> Choose the existing Excel matrix or incoming document. Check the preview and confirm the import.</li>' +
    '<li><strong>Start from an email or file.</strong> New document &gt; Import email or file fills available details from a saved EML/MSG, PDF, Word document, Excel/CSV or another source. Review the subject and routing before registering. Emails retain their message and attachments; Excel/CSV lets you choose one source row.</li>' +
    '<li><strong>Review and route.</strong> In Document Register, choose View to read a record or Edit to update it. Check its subject and reference number, add each division, select one or more personnel or leave personnel blank for its shared inbox, choose the requested action, then save. Expand Divisions to view each division’s documents.</li>' +
    '<li><strong>The division acts.</strong> Staff see My Assignments, Division Inbox and Inter-Division Routing separately. Inter-Division Routing contains only accessible documents assigned to multiple divisions. Personal assignments are visible only to the selected personnel, administrators, ORD and records officers. Use Acknowledge document to remove New. One member acknowledges for the shared division inbox; personal assignments require each assigned account. Additional members can acknowledge inter-division documents individually; administrators, ORD and records officers can review the named receipts in View document. Opening a document does not acknowledge it. Record Action Taken and attach MOVs as needed.</li>' +
    '<li><strong>Dashboard and accounts.</strong> Division Summary opens each division’s documents. Choose a year or Date on the dashboard or register to filter counts and documents. Date uses Hard Copy Routed, or the registration date when blank. Use the three-dot menus for document, worksheet, account and list actions. The six cards filter saved statuses. For Comment reveals a comments/recommendations field; saved comments and their authors remain in history. Signatures remain on paper; the officer updates the status after signing. Account Management groups current and archived accounts by division, with search and division filtering.</li><li><strong>Change password.</strong> In Settings, enter your current password, generated recovery code, new password and confirmation. Save the replacement code displayed after success. If you lost your code, request a replacement from the administrator. Other sessions for your account will end.</li>' +
    '<li><strong>Update and print.</strong> Print slip offers Ready to print using saved details, or Edit slip for print-only changes. Select calendar dates and enter an hour/minute with AM or PM; blank times use the printing time, including on reprint. Action Taken uses the nine NCSC actions or Other / Specify and appears in Notes / Remarks / Actions. Office/name cells use routing codes. Every page retains all eleven template rows and the action legend for handwriting. Shared slips show their immutable Reference No. values in DRN. Add routing rows if needed; none of these print-only changes update saved records. Use Select documents to prepare a shared slip from multiple documents. The host needs the bundled converter or Microsoft Word/LibreOffice.</li>' +
    '<li><strong>Delete and restore.</strong> Records officers can move individual or selected documents to Deleted Documents. Restore returns them with their files and history. Use Select documents and Select all shown in Deleted Documents to restore a batch. Only administrators can delete permanently; a confirmation is required. Imported Files also supports Select files and Select all; deleting a source moves its active rows to Deleted Documents.</li>' +
    '<li><strong>Retire staff access.</strong> Administrators can Archive an account in Account Management. Restore from Archived accounts, then Edit to enable it. Administrators can permanently delete archived individual logins after confirmation; history and private assignments remain protected.</li>' +
    '<li><strong>Print a readable matrix.</strong> Print matrix opens the print dialog in A4 landscape. Routing and follow-up fields use separate sections with the same reference numbers. Extra imported columns continue in further sections. Table entries consistently use Arial 10 pt.</li></ol>' +
    '<p class="notice">Readable PDFs can produce tables or page text. Scanned pages require manual encoding. Review the preview for every new file layout.</p>' +
    '<p style="margin-top:15px">Tracking columns stay in the same order for every worksheet. Additional imported fields follow them. New reference numbers are automatic. Drag files into the import, source or attachment area. Files &amp; MOVs accepts multiple supporting files and lets you choose MOV 1 or MOV 2. Printed remarks come from Action Taken.</p></div>',
    button('Got it', 'close', 'primary'));
}
function downloadText(name, text) {
  const url = URL.createObjectURL(new Blob([text], {type:'text/plain;charset=utf-8'}));
  const link = document.createElement('a'); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

/* Interaction dispatch */
document.addEventListener('click', async e => {
  const row=e.target.closest('[data-select-row]');
  if (isSelecting() && row && !e.target.closest('a,button,input,select,textarea')) {toggleSelected(row.dataset.selectRow);return;}
  const source=e.target.closest('[data-select-import]');
  if (state.importSelecting && source && !e.target.closest('a,button,input,select,textarea')) {toggleImport(source.dataset.selectImport);return;}
  const attachment = e.target.closest('a[data-file-id],a[data-mov-record]');
  if (attachment) {
    e.preventDefault();
    try {
      if (attachment.dataset.fileId) await viewEvidence({name:attachment.dataset.fileName,url:attachment.href,type:'file'});
      else {
        const record = [...state.rows,...state.deleted].find(r=>r.id===attachment.dataset.movRecord) || (state.record?.id===attachment.dataset.movRecord?state.record:null);
        if(!record)throw Error('Refresh this list and open the supporting link again.');
        const entry = record.movs[attachment.dataset.movColumn][Number(attachment.dataset.movIndex)];
        await viewEvidence(entry);
      }
    } catch(error) { toast(error.message); }
    return;
  }
  const target = e.target.closest('button');
  if (!target) return;
  try {
    if(target.dataset.dashboardTab){state.dashboardTab=target.dataset.dashboardTab;renderDashboard();document.querySelector('[data-dashboard-tab="'+state.dashboardTab+'"]')?.focus();return;}
    if(target.dataset.dashboardDetail)return await dashboardDetail(target.dataset.dashboardDetail,Number(target.dataset.dashboardPage||1));
    if(target.hasAttribute('data-sort-date')){state.sortColumn=target.dataset.sortDate;drawRows();return;}
    if(target.hasAttribute('data-division-kind')){navigateWorkspace({page:'documents',department:target.dataset.division,registerKind:target.dataset.divisionKind,registerKey:'',internalDirection:'',collection:'',sortColumn:'',query:'',status:'',inboxScope:'all'});return;}
    if(target.dataset.registerKey){const item=state.catalog.find(t=>t.key===target.dataset.registerKey);navigateWorkspace({page:'documents',registerKind:item.kind,registerKey:item.key,internalDirection:target.dataset.direction||'',sortColumn:'',collection:'',department:target.dataset.division||'',inboxScope:'all',query:'',status:''});return;}
    if(target.dataset.toggleRegister){state[target.dataset.toggleRegister+'Open']=!state[target.dataset.toggleRegister+'Open'];render();return;}
    if(target.dataset.action==='chooseregister'){const key=$('newRegisterKey').value;const item=state.catalog.find(t=>t.key===key);state.registerKey=key;state.registerKind=item.kind;state.internalDirection='';state.sortColumn='';state.collection='';return newDocument();}
    if (target.dataset.removeSelected) {documentSelection().delete(target.dataset.removeSelected);drawRows();return;}
    if (target.dataset.department) {
      navigateWorkspace({inboxScope:state.user.role==='staff'?'department':'all',registerKind:'',registerKey:'',internalDirection:'',sortColumn:'',department:target.dataset.department,departmentsOpen:true,page:'documents',query:'',status:'',collection:''});return;
    }
    if (target.dataset.deleteImport) return deleteImportedSources([target.dataset.deleteImport]);
    if (target.dataset.inboxScope) {
      navigateWorkspace({registerKind:'',registerKey:'',internalDirection:'',sortColumn:'',inboxScope:target.dataset.inboxScope,department:'',page:'documents',collection:'',status:'',query:''});return;
    }
    if (target.dataset.reveal) {
      const input = target.closest('form').elements[target.dataset.reveal];
      input.type = input.type === 'password' ? 'text' : 'password';
      target.setAttribute('aria-label', (input.type === 'password' ? 'Show' : 'Hide') + ' password');
      target.setAttribute('aria-pressed', String(input.type === 'text'));
      target.innerHTML = icon(input.type === 'password' ? 'eye' : 'eyeoff');
      return;
    }
    if (target.dataset.page) {
      navigateWorkspace({registerKind:'',registerKey:'',internalDirection:'',sortColumn:'',inboxScope:'all',page:target.dataset.page,settingsOpen:['accounts','deleted'].includes(target.dataset.page)||state.settingsOpen,query:'',status:'',collection:'',department:''});return;
    }
    if (target.hasAttribute('data-status')) {
      navigateWorkspace({department:state.page==='documents'?state.department:'',inboxScope:state.page==='documents'?state.inboxScope:'all',status:target.dataset.status,page:'documents',collection:''});return;
    }
    if (target.dataset.record) return await openRecord(target.dataset.record);
    if (target.dataset.editRecord) return await openRecord(target.dataset.editRecord, 'details', true);
    if (target.dataset.restore) return await restoreDocument(target.dataset.restore);
    if (target.dataset.purgeRecord) return purgeDocument(target.dataset.purgeRecord);
    if (target.dataset.tab) {
      if ($('recordForm')) captureDraft();
      return renderRecord(target.dataset.tab);
    }
    if (target.dataset.source) {
      navigateWorkspace({registerKind:'',registerKey:'',internalDirection:'',sortColumn:'',collection:target.dataset.source,page:'documents',query:'',status:'',department:'',inboxScope:'all'});return;
    }
    if (target.dataset.map) return mappingDialog(target.dataset.map);
    if(target.dataset.accountTab){changeAccountSection(target.dataset.accountTab);if(target.matches('[role=tab]'))$('accountTab-'+accountTab).focus();return;}
    if(target.dataset.accountArchive){changeAccountSection('archive',target.dataset.accountArchive);return;}
    if(target.dataset.accountPage){accountPage=Number(target.dataset.accountPage);drawAccountGroups();document.querySelector('#accountPagination [aria-current=page]')?.focus();return;}
    if(target.dataset.divisionAction)return divisionLifecycle(target.dataset.divisionAction,target.dataset.divisionCode);
    if (target.dataset.editAccount) return editAccount(target.dataset.editAccount);
    if (target.dataset.purgeAccount) return purgeAccount(target.dataset.purgeAccount);
    if (target.dataset.addAccountDepartment) return addAccount(target.dataset.addAccountDepartment);
    if (target.dataset.accountScope) {changeAccountSection(target.dataset.accountScope==='archived'?'archive':'personnel');return;}
    if (target.dataset.archiveAccount) return archiveAccount(target.dataset.archiveAccount);
    if (target.dataset.restoreAccount) return await restoreAccount(target.dataset.restoreAccount);
    if (target.dataset.recovery) return requestRecovery(target.dataset.recovery);
    if (target.dataset.confirmRecovery) {
      const account = accounts.find(u => u.id === Number(target.dataset.confirmRecovery));
      const result = await api('/api/account-recovery', {id:account.id});
      return recoveryCodes({[account.username]:result.recovery_code});
    }
    switch (target.dataset.action) {
      case 'matrixpage': matrixPage=Number(target.dataset.listPage);drawRows();$('matrix').closest('.table-wrap').scrollTop=0;break;
      case 'sourcepage': sourcePage=Number(target.dataset.listPage);renderImports();break;
      case 'pageback': backWorkspace();break;
      case 'departments':
        state.departmentsOpen=!state.departmentsOpen;$('departmentsMenu').hidden=!state.departmentsOpen;target.setAttribute('aria-expanded',state.departmentsOpen);break;
      case 'settings':
        state.settingsOpen = !state.settingsOpen;
        $('settingsMenu').hidden = !state.settingsOpen;
        target.setAttribute('aria-expanded',state.settingsOpen);
        break;
      case 'close':
        if (!state.dirty || window.confirm('Discard unsaved changes to this document?')) {
          state.dirty = false; $('dialog').close();
        }
        break;
      case 'classifyrecords': classifyRecords();break;
      case 'logout': requestLogout();break;
      case 'confirmlogout':
        target.disabled=true;
        try {
          await api('/api/logout', {});clearEvidenceCache();state.record=null;state.dirty=false; state.selected.clear(); state.selecting=false; state.collection = ''; state.page = 'dashboard'; state.settingsOpen = false;
          state.department='';state.departmentsOpen=false;state.deletedSelected.clear();state.importSelected.clear();state.deletedSelecting=false;state.importSelecting=false;
          state.registerKind='';state.registerKey='';state.internalDirection='';state.sortColumn='';state.inboxScope='all';state.year='';state.date='';state.navigation=[];
          accountScope='current';accountTab='personnel';accountArchive='personnel';accountDepartment='';accountQuery='';accountRole='';accountStatus='';accountPage=1;
          $('dialog').close(); await start();
        } finally { target.disabled=false; }
        break;
      case 'forgot': forgotPassword(); break;
      case 'downloadcodes': {
        const codes = JSON.parse($('dialog').dataset.codes);
        downloadText('NCSC-RO1-Recovery-Codes.txt', 'NCSC RO1 account recovery codes\nKeep these codes secure.\n\n' +
          Object.entries(codes).map(([name, code]) => name + '\n' + code).join('\n\n'));
        break;
      }
      case 'register': navigateWorkspace({registerKind:'',registerKey:'',internalDirection:'',sortColumn:'',page:'documents',department:'',collection:'',query:'',status:'',inboxScope:'all'});break;
      case 'selectimports': state.importSelecting=!state.importSelecting;renderImports();break;
      case 'selectallimports': state.collections.filter(c=>c.count>0).forEach(c=>state.importSelected.add(c.id));renderImports();break;
      case 'clearimports': state.importSelected.clear();renderImports();break;
      case 'deleteimports': deleteImportedSources();break;
      case 'confirmdeleteimports': {
        target.disabled=true;
        try {
          const result=await api('/api/archive-collections',{items:JSON.parse($('dialog').dataset.batch)});
          state.importSelected.clear();state.importSelecting=false;$('dialog').close();await loadData();render();toast(result.count+' document(s) moved to Deleted Documents.');
        } catch(error) {target.disabled=false;throw error;}
        break;
      }
      case 'restoreselected': deletedBatchDialog();break;
      case 'purgeselected': deletedBatchDialog(true);break;
      case 'allworksheets': case 'noworksheets':
        $('importReview').querySelectorAll('input[type=checkbox]').forEach(input=>input.checked=target.dataset.action==='allworksheets');break;
      case 'import': importDialog(); break;
      case 'repreview': {
        const form = $('importReview');
        const overrides = Object.fromEntries(importPreview.datasets.filter(d => d.header_row).map(d => {
          const index = importPreview.datasets.indexOf(d);
          return [d.name, Number(form.elements['header' + index]?.value||d.header_row)];
        }));
        const fd = new FormData(); fd.append('file', importSource);Object.entries({target_kind:state.importScope?.kind||'auto',target_key:state.importScope?.key||'',target_direction:state.importScope?.direction||''}).forEach(([k,v])=>fd.append(k,v));
        fd.append('header', importSource.name.toLowerCase().endsWith('.xlsx') ? JSON.stringify(overrides) :
          String(Object.values(overrides)[0] || ''));
        target.disabled = true;
        try {
          const result = await api('/api/preview', fd);
          importPreview = {...result, filename:importSource.name};
          previewImport();
        } finally { target.disabled = false; }
        break;
      }
      case 'confirmimport': await confirmImport(target); break;
      case 'new': await newDocument(); break;
      case 'closenew': closeNewDocument();break;
      case 'newback': captureNewDocument();state.newStep=state.newStep==='review'?'details':'choose';renderNewDocument();break;
      case 'registernew': await registerNewDocument(target);break;
      case 'sourcefile': $('newSourceFile').click(); break;
      case 'removesource':
        captureNewDocument();state.newDraft.source=null;state.newDraft.auto={};state.newDraft.columns=[...state.newDraft.baseColumns];state.dirty=true;renderNewDocument();toast('Source removed. Review the remaining details.');break;
      case 'addrecipient': changeRecipients();break;
      case 'removerecipient': changeRecipients(Number(target.dataset.index));break;
      case 'editrecord': state.editing = true; renderRecord(); break;
      case 'canceledit':
        if (!state.dirty || window.confirm('Discard unsaved changes to this document?')) {
          state.editing = false; state.draft = {...state.record.cells};state.draftComment=state.record.comment_text||'';state.draftAssignments=recordAssignments(state.record); state.dirty = false; renderRecord();
        }
        break;
      case 'acknowledge': {
        const r = state.record;
        if (state.dirty) { toast('Save your changes before acknowledging receipt.'); break; }
        await api('/api/acknowledge', {id:r.id, version:r.version});
        await loadData(); render(); await openRecord(r.id); toast('Document acknowledged.');
        break;
      }
      case 'delete': deleteDocument(); break;
      case 'deleteselected': deleteSelectedDocuments(); break;
      case 'confirmbatchdelete': {
        target.disabled=true;
        try {
          const result=await api('/api/archive-batch',{items:JSON.parse($('dialog').dataset.batch)});
          state.selected.clear();state.selecting=false;$('dialog').close();await loadData();render();
          toast(result.count+' document(s) moved to Deleted Documents.');
        } catch(err) {target.disabled=false;throw err;}
        break;
      }
      case 'closerecord': closeRecord(); break;
      case 'backrecord': $('dialog').close();renderRecord(state.recordTab||'details'); break;
      case 'confirmdelete':
        await api('/api/archive', {id:state.record.id, version:state.record.version});
        $('dialog').close(); await loadData(); closeRecord(true); toast('Document moved to Deleted.'); break;
      case 'password': changePassword(); break;
      case 'addaccount': await addAccount(); break;
      case 'adddepartment': addDepartment(); break;
      case 'guide': guide(); break;
      case 'clear': state.collection = ''; state.query = ''; state.status = ''; state.year='';state.date=''; render(); break;
      case 'retryworkspace': render();break;
      case 'refresh': if(state.page==='dashboard'){state.dashboardKey=null;render();}else{await loadData();render();toast('Register refreshed.');} break;
      case 'printselected': printSlips(selectedRows().map(r=>r.id)); break;
      case 'selectmode': if(state.page==='deleted')state.deletedSelecting=!state.deletedSelecting;else state.selecting=!state.selecting; renderDocuments(); break;
      case 'selectshown': for (const row of filteredRows()) documentSelection().add(row.id); drawRows(); break;
      case 'exportselected': exportDialog(true); break;
      case 'clearselection': documentSelection().clear(); drawRows(); break;
      case 'printslip':
        if (state.dirty) toast('Save your changes before printing the routing slip.');
        else await printSlip();
        break;
      case 'printmatrix': printMatrix(); break;
      case 'export': exportDialog(); break;
    }
  } catch (err) { showError(err); }
});
function divisionLifecycle(action,code){
  const division=state.divisions.find(d=>d.code===code);if(!division)return;
  const title={archive:'Archive division',restore:'Restore division',purge:'Permanently delete division'}[action];
  modal(title,division.code+' — '+division.name,'<form id="divisionLifecycleForm" class="stack"><p>'+({archive:'Affected assignments will move to Needs Classification. This division’s accounts will be archived and signed out. Documents and original source values will be retained.',restore:'Restore the division and the accounts archived with it to their previous access settings. Exact matching will restore eligible assignments; private routes keep their original personnel.',purge:'Remove this archived division from the directory. Documents stay in Needs Classification and personnel accounts stay archived. This division entry cannot be restored.'}[action])+'</p>'+(action==='purge'?'<label>Type '+esc(code)+' to confirm<input name="confirmation" autocomplete="off" required></label>':'')+'</form>',button('Cancel','close')+'<button class="btn '+(action==='restore'?'primary':'danger')+'" form="divisionLifecycleForm">'+title+'</button>','compact');
  $('divisionLifecycleForm').onsubmit=async e=>{e.preventDefault();e.submitter.disabled=true;try{await api('/api/division-'+action,{code,version:division.version,confirmation:e.target.elements.confirmation?.value||''});$('dialog').close();await loadData();await renderAccounts();toast(title+' completed.');}catch(error){showError(error);e.submitter.disabled=false;}};
}
function evidenceEntry(link){
  if(link.dataset.fileId)return {type:'file',name:link.dataset.fileName,url:'/api/file/'+link.dataset.fileId};
  if(link.dataset.movRecord){const record=[...state.rows,...state.deleted].find(r=>r.id===link.dataset.movRecord)||(state.record?.id===link.dataset.movRecord?state.record:null);return record?.movs?.[link.dataset.movColumn]?.[Number(link.dataset.movIndex)];}
  if(link.dataset.externalEvidence)return {type:'link',name:link.textContent,url:link.href};
}
function supportingText(value){
  return String(value).split(/(https?:\/\/[^\s<>]+)/g).map(part=>/^https?:\/\//.test(part)?'<a data-external-evidence="true" href="'+esc(part)+'">'+esc(compactLinkLabel(part))+'</a>':esc(part)).join('');
}
// A bounded cache reuses the authenticated original/PDF preview between hover and view.
const evidenceCache=new Map();
function clearEvidenceCache(){hideEvidenceHover();for(const pending of evidenceCache.values())pending.then(item=>URL.revokeObjectURL(item.url)).catch(()=>{});evidenceCache.clear();}
async function cachedEvidence(id){
  if(evidenceCache.has(id))return evidenceCache.get(id);
  const pending=(async()=>{const response=await fetch('/api/file-preview/'+encodeURIComponent(id));if(!response.ok)throw Error((await response.json()).error||'Preview unavailable.');return {type:response.headers.get('Content-Type')||'',url:URL.createObjectURL(await response.blob())};})();
  evidenceCache.set(id,pending);
  try{const result=await pending;while(evidenceCache.size>8){const first=evidenceCache.keys().next().value;if(first===id)break;const removed=evidenceCache.get(first);evidenceCache.delete(first);removed.then(item=>URL.revokeObjectURL(item.url)).catch(()=>{});}return result;}
  catch(error){evidenceCache.delete(id);throw error;}
}
let hoverTimer,hoverAnchor,hoverCard;
function hideEvidenceHover(){clearTimeout(hoverTimer);hoverAnchor?.removeAttribute('aria-describedby');hoverAnchor=null;hoverCard?.remove();hoverCard=null;}
function showEvidenceHover(anchor){
  hideEvidenceHover();const entry=evidenceEntry(anchor);if(!entry)return;
  hoverAnchor=anchor;
  hoverTimer=setTimeout(async()=>{
    if(hoverAnchor!==anchor||!anchor.isConnected)return;
    const card=document.createElement('div');hoverCard=card;card.id='evidenceHover';card.className='evidence-hover';card.setAttribute('role','tooltip');
    card.innerHTML='<strong>'+icon('eye')+'Preview</strong><span>'+esc(compactLinkLabel(entry.name))+'</span><div class="hover-preview-body">'+(entry.type==='link'?'<p>Document at '+esc((()=>{try{return new URL(entry.url).hostname;}catch{return 'the original source';}})())+'</p><small>Click to view. Source permissions may apply.</small>':'<p>Preparing preview…</p>')+'</div><small>Click to view document</small>';
    (anchor.closest('dialog')||document.body).append(card);anchor.setAttribute('aria-describedby',card.id);
    const rect=anchor.getBoundingClientRect();card.style.left=Math.max(12,Math.min(rect.left,innerWidth-332))+'px';card.style.top=Math.max(12,Math.min(rect.bottom+8,innerHeight-288))+'px';
    if(entry.type==='file')try{const preview=await cachedEvidence(entry.url.split('/').pop());if(hoverCard!==card)return;const body=card.querySelector('.hover-preview-body');body.innerHTML=preview.type.startsWith('image/')?'<img alt="File preview" src="'+preview.url+'">':'<iframe tabindex="-1" title="File preview" src="'+preview.url+'#toolbar=0" '+(preview.type.includes('text/html')?'sandbox=""':'')+'></iframe>';}catch(error){if(hoverCard===card)card.querySelector('.hover-preview-body').textContent='Click to view or download the original file.';}
  },300);
}
const evidenceSelector='a[data-file-id],a[data-mov-record],a[data-external-evidence]';
document.addEventListener('pointerover',e=>{const anchor=e.target.closest(evidenceSelector);if(anchor&&anchor!==hoverAnchor)showEvidenceHover(anchor);});
document.addEventListener('pointerout',e=>{if(hoverAnchor&&e.target.closest(evidenceSelector)===hoverAnchor&&!hoverAnchor.contains(e.relatedTarget))hideEvidenceHover();});
document.addEventListener('focusin',e=>{const anchor=e.target.closest(evidenceSelector);if(anchor)showEvidenceHover(anchor);});
document.addEventListener('focusout',e=>{if(e.target.closest(evidenceSelector))hideEvidenceHover();});
document.addEventListener('keydown',e=>{if(e.key==='Escape')hideEvidenceHover();});
document.addEventListener('scroll',hideEvidenceHover,true);
document.addEventListener('click',async e=>{hideEvidenceHover();const anchor=e.target.closest('a[data-external-evidence]');if(anchor){e.preventDefault();try{await viewEvidence(evidenceEntry(anchor));}catch(error){showError(error);}}});

start();
