/* Offline workspace controls. Native fields retain values, validation and form submission.
   Login markup, styles and controls are intentionally excluded. */
(() => {
  'use strict';
  const controls = new Set();
  const enhanced = new WeakMap();
  const menus = new WeakMap();
  const fittedTextareas = new WeakMap();
  const textareaFields = new Set();
  const textareaResize = typeof ResizeObserver==='function' ? new ResizeObserver(entries=>entries.forEach(({target})=>fitTextarea(target))) : null;
  let active = null, sequence = 0, scheduled = false;
  const icon = name => {
    const paths = {chevron:'<path d="m6 9 6 6 6-6"/>',calendar:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4M17 3v4M3 11h18"/>',
      check:'<path d="m5 12 4 4L19 6"/>',left:'<path d="m15 6-6 6 6 6"/>',right:'<path d="m9 6 6 6-6 6"/>',upload:'<path d="M12 16V3m-4 4 4-4 4 4M4 16v4h16v-4"/>',
      view:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
      edit:'<path d="m15 4 5 5M4 20l5-1L21 7l-5-5L4 14v6Z"/>',
      file:'<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/>',
      settings:'<path d="M4 7h16M4 17h16M8 4v6m8 4v6"/>',
      trash:'<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>',
      restore:'<path d="M3 10a9 9 0 1 1 2 8M3 4v6h6M12 7v5l3 2"/>',
      key:'<circle cx="8" cy="8" r="4"/><path d="m11 11 10 10m-5-5 3-3m-6 0 3-3"/>',
      archive:'<rect x="3" y="3" width="18" height="4" rx="1"/><path d="M5 7v14h14V7M9 11h6"/>',
      select:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="m8 9 2 2 6-6M8 16h8"/>',
      clear:'<path d="m6 6 12 12M6 18 18 6"/>'};
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+paths[name]+'</svg>';
  };
  function button(label, className) {
    const node=document.createElement('button');node.type='button';node.className=className;
    if(label)node.setAttribute('aria-label',label);
    return node;
  }
  function labelFor(field) {
    if(field.getAttribute('aria-label'))return field.getAttribute('aria-label');
    const label=field.labels?.[0]||field.closest('label');
    return label ? [...label.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).filter(Boolean).join(' ')||label.querySelector('.field-label')?.textContent||'Choose an option' : field.name||'Choose an option';
  }
  function text(node,value) {if(node.textContent!==value)node.textContent=value;}
  function updateValidity(control,show=false) {
    if(control.field.validity.valid){control.wrap.classList.remove('ui-control-invalid');control.trigger.removeAttribute('aria-invalid');control.error?.remove();control.error=null;}
    else if(show){
      control.wrap.classList.add('ui-control-invalid');control.trigger.setAttribute('aria-invalid','true');
      if(!control.error){control.error=document.createElement('small');control.error.className='ui-validation';control.error.setAttribute('role','alert');control.wrap.append(control.error);}
      text(control.error,control.field.validationMessage||'Choose a value for this field.');
    }
  }
  function wrapControl(field,type) {
    const wrap=document.createElement('span');wrap.className='ui-control ui-'+type;
    if(field.hasAttribute('data-assignment-department'))wrap.classList.add('ui-assignment-department');
    if(field.name==='assignedStaff')wrap.classList.add('ui-assignment-staff');
    field.before(wrap);wrap.append(field);field.classList.add('ui-native');field.tabIndex=-1;field.setAttribute('aria-hidden','true');
    const trigger=button(labelFor(field),'ui-control-trigger');
    trigger.setAttribute('aria-haspopup',type==='select'?'listbox':'dialog');trigger.setAttribute('aria-expanded','false');
    const caption=document.createElement('span');caption.className='ui-control-caption';
    const symbol=document.createElement('span');symbol.className='ui-control-symbol';symbol.innerHTML=icon(type==='select'?'chevron':'calendar');
    trigger.append(caption,symbol);wrap.append(trigger);
    const control={field,wrap,trigger,caption,type,error:null};controls.add(control);enhanced.set(field,control);
    field.addEventListener('invalid',e=>{e.preventDefault();updateValidity(control,true);trigger.focus();});
    field.addEventListener('change',()=>sync(control));field.addEventListener('input',()=>sync(control));
    return control;
  }
  function sync(control) {
    const {field,trigger,wrap,caption,type}=control;
    if(type==='file'){
      const files=[...field.files];text(caption,files.length===1?files[0].name:files.length?files.length+' files selected':'No file selected');
      wrap.classList.toggle('ui-file-selected',files.length>0);wrap.classList.toggle('ui-disabled',field.disabled);return;
    }
    if(trigger.disabled!==field.disabled)trigger.disabled=field.disabled;
    if(wrap.hidden!==field.hidden)wrap.hidden=field.hidden;
    if((field.disabled||field.hidden)&&active?.control===control)close(false);
    trigger.setAttribute('aria-required',String(field.required));trigger.setAttribute('aria-label',labelFor(field));
    text(caption,type==='select'?(field.multiple?([...field.selectedOptions].map(o=>o.label).join(', ')||field.dataset.placeholder||'Choose personnel'):(field.selectedOptions[0]?.label||'Choose an option')):dateLabel(field.value));
    wrap.classList.toggle('ui-placeholder',!field.value);updateValidity(control);
  }
  function close(restore=true) {
    if(!active)return;
    const previous=active;active=null;
    previous.control.trigger.setAttribute('aria-expanded','false');previous.control.wrap.classList.remove('ui-open');
    if(typeof previous.node.hidePopover==='function'){try{previous.node.hidePopover();}catch{/* Already closed or the browser uses the fallback. */}}
    previous.restore?.();previous.node.remove();
    if(restore&&previous.control.trigger.isConnected)previous.control.trigger.focus({preventScroll:true});
  }
  function position() {
    if(!active)return;
    const {node,control}=active,r=control.trigger.getBoundingClientRect(),vw=document.documentElement.clientWidth,vh=window.innerHeight;
    const menuWidth=control.type==='menu'?Math.max(control.accountMenu?194:120,Math.min(256,Math.max(...[...node.querySelectorAll('[role=menuitem]')].map(item=>item.textContent.trim().length),4)*6.8+58)):0;
    const width=Math.min(control.type==='date'?320:control.type==='menu'?menuWidth:Math.max(r.width,260),vw-24);
    const needed=control.type==='date'?380:control.type==='menu'?Math.max(140,Math.min(360,node.scrollHeight)):260;
    const above=r.top-16,below=vh-r.bottom-16,up=below<needed&&above>below;
    node.style.width=width+'px';node.style.left=Math.max(12,Math.min(control.type==='menu'?r.right-width:r.left,vw-width-12))+'px';
    node.style.maxHeight=Math.max(140,Math.min(control.type==='date'?400:380,up?above:below))+'px';
    node.style.top=up?'auto':(r.bottom+8)+'px';node.style.bottom=up?(vh-r.top+8)+'px':'auto';
  }
  function popup(control) {
    close(false);
    const node=document.createElement('div');node.id='ncsc-picker-'+(++sequence);node.className='ui-popover ui-'+control.type+'-popover'+(control.accountMenu?' ui-account-menu-popover':'');
    node.setAttribute('popover','manual');(control.field.closest('dialog')||document.body).append(node);
    control.trigger.setAttribute('aria-controls',node.id);control.trigger.setAttribute('aria-expanded','true');control.wrap.classList.add('ui-open');
    active={control,node};
    if(typeof node.showPopover==='function'){try{node.showPopover();}catch{node.removeAttribute('popover');}}
    else node.removeAttribute('popover');
    position();return node;
  }
  function commit(control,value) {
    const id=control.field.id;control.field.value=value;
    control.field.dispatchEvent(new Event('input',{bubbles:true}));control.field.dispatchEvent(new Event('change',{bubbles:true}));
    close(false);sync(control);
    queueMicrotask(()=>{
      if(!control.field.isConnected)refresh();
      const next=control.field.isConnected?control:enhanced.get(id&&document.getElementById(id));
      if(next?.trigger.isConnected)next.trigger.focus({preventScroll:true});
    });
  }
  function selectControl(field) {
    const control=wrapControl(field,'select');
    function open() {
      if(field.disabled)return;
      if(active?.control===control){close();return;}
      const node=popup(control),list=document.createElement('div');list.id=node.id+'-list';list.className='ui-options';list.setAttribute('role','listbox');list.setAttribute('aria-label',labelFor(field));list.tabIndex=0;
      if(field.multiple)list.setAttribute('aria-multiselectable','true');
      let visible=[],index=0,query='',search=null,typeahead='',lastTyped=0;
      if(field.multiple||field.options.length>7){
        const box=document.createElement('div');box.className='ui-picker-search';search=document.createElement('input');search.type='search';search.placeholder='Search choices…';search.setAttribute('aria-label','Search '+labelFor(field));box.append(search);node.append(box);
        search.addEventListener('input',()=>{query=search.value.toLocaleLowerCase();render();});
        search.addEventListener('keydown',e=>{if(e.key==='ArrowDown'){e.preventDefault();list.focus({preventScroll:true});highlight(0);}else if(e.key==='Enter'){e.preventDefault();if(visible[index])choose(visible[index]);}});
      }
      node.append(list);
      if(field.multiple){const done=button('Done','ui-multi-done');done.textContent='Done';done.onclick=()=>close();node.append(done);}
      function highlight(next) {
        if(!visible.length)return;
        index=Math.max(0,Math.min(next,visible.length-1));
        list.querySelectorAll('[role=option]').forEach((option,i)=>option.classList.toggle('ui-option-active',i===index));
        const option=list.querySelectorAll('[role=option]')[index];list.setAttribute('aria-activedescendant',option.id);
        if(typeof option.scrollIntoView==='function')option.scrollIntoView({block:'nearest'});
      }
      function choose(option){
        if(option.disabled)return;
        if(!field.multiple){commit(control,option.value);return;}
        const previousIndex=index;option.selected=!option.selected;
        field.dispatchEvent(new Event('input',{bubbles:true}));field.dispatchEvent(new Event('change',{bubbles:true}));
        sync(control);render();highlight(previousIndex);
      }
      function render() {
        list.replaceChildren();visible=[...field.options].filter(o=>!o.hidden&&!o.disabled&&!o.parentElement.disabled&&o.label.toLocaleLowerCase().includes(query));
        const totalMatches=visible.length;visible=visible.slice(0,150);
        if(totalMatches>150){const hint=document.createElement('p');hint.className='ui-picker-empty';hint.textContent='Showing 150 of '+totalMatches+' matches. Type to narrow choices.';list.append(hint);}
        let group='';
        visible.forEach((option,i)=>{
          const name=option.parentElement.tagName==='OPTGROUP'?option.parentElement.label:'';
          if(name&&group!==name){const heading=document.createElement('div');heading.className='ui-option-group';text(heading,name);list.append(heading);}group=name;
          const row=button('', 'ui-option');row.id=node.id+'-option-'+i;row.tabIndex=-1;row.setAttribute('role','option');row.setAttribute('aria-selected',String(option.selected));
          const label=document.createElement('span');text(label,option.label);const mark=document.createElement('span');mark.className='ui-option-check';mark.innerHTML=option.selected?icon('check'):'';row.append(label,mark);row.addEventListener('click',()=>choose(option));list.append(row);
        });
        if(!visible.length){const empty=document.createElement('p');empty.className='ui-picker-empty';empty.setAttribute('role','status');text(empty,'No matching choices');list.append(empty);list.removeAttribute('aria-activedescendant');}
        highlight(Math.max(0,visible.findIndex(o=>o.selected)));position();
      }
      list.addEventListener('keydown',e=>{
        if(['ArrowDown','ArrowUp','Home','End','Enter',' '].includes(e.key))e.preventDefault();
        if(e.key==='ArrowDown')highlight(index+1);else if(e.key==='ArrowUp')highlight(index-1);
        else if(e.key==='Home')highlight(0);else if(e.key==='End')highlight(visible.length-1);
        else if(['Enter',' '].includes(e.key)&&visible[index])choose(visible[index]);
        else if(e.key.length===1&&!e.ctrlKey&&!e.metaKey){const stamp=Date.now();typeahead=(stamp-lastTyped>650?'':typeahead)+e.key.toLocaleLowerCase();lastTyped=stamp;const match=visible.findIndex(o=>o.label.toLocaleLowerCase().startsWith(typeahead));if(match>=0)highlight(match);}
      });
      render();(search||list).focus({preventScroll:true});
    }
    control.trigger.addEventListener('click',e=>{e.preventDefault();open();});
    control.trigger.addEventListener('keydown',e=>{if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();open();}});
    sync(control);
  }
  function makeDate(year,month,day=1) {const date=new Date(0);date.setFullYear(year,month,day);date.setHours(12,0,0,0);return date;}
  function iso(date) {return String(date.getFullYear()).padStart(4,'0')+'-'+String(date.getMonth()+1).padStart(2,'0')+'-'+String(date.getDate()).padStart(2,'0');}
  function dateLabel(value) {return value?new Intl.DateTimeFormat('en-PH',{day:'numeric',month:'short',year:'numeric'}).format(new Date(value+'T12:00:00')):'Choose date';}
  function dateControl(field) {
    const control=wrapControl(field,'date');
    function open() {
      if(field.disabled)return;
      if(active?.control===control){close();return;}
      const node=popup(control);node.setAttribute('role','dialog');node.setAttribute('aria-label','Choose '+labelFor(field));
      const today=new Date(),initial=field.value?new Date(field.value+'T12:00:00'):today;
      let year=initial.getFullYear(),month=initial.getMonth(),mode='days';
      const canChoose=value=>{
        if(field.min&&value<field.min||field.max&&value>field.max)return false;
        const step=Number(field.step)||1,base=field.min||field.defaultValue||'1970-01-01';
        return field.step==='any'||Math.abs((Date.parse(value)-Date.parse(base))/86400000)%step===0;
      };
      function moveMonth(delta){const next=makeDate(year,month+delta);if(next.getFullYear()<1||next.getFullYear()>9999)return;year=next.getFullYear();month=next.getMonth();render();}
      function render(focusValue) {
        node.replaceChildren();const head=document.createElement('div');head.className='ui-calendar-head';
        const previous=button(mode==='days'?'Previous month':'Previous year','ui-calendar-arrow'),next=button(mode==='days'?'Next month':'Next year','ui-calendar-arrow');previous.innerHTML=icon('left');next.innerHTML=icon('right');
        previous.disabled=year<=1&&(mode==='months'||month===0);next.disabled=year>=9999&&(mode==='months'||month===11);
        previous.onclick=()=>{if(mode==='days')moveMonth(-1);else {year--;render();}};next.onclick=()=>{if(mode==='days')moveMonth(1);else {year++;render();}};
        head.append(previous);
        if(mode==='days'){
          const period=button('Choose month and year','ui-calendar-period');text(period,new Intl.DateTimeFormat('en-PH',{month:'long',year:'numeric'}).format(makeDate(year,month)));period.onclick=()=>{mode='months';render();};head.append(period);
        }else {
          const input=document.createElement('input');input.type='number';input.min='1';input.max='9999';input.value=year;input.className='ui-calendar-year';input.setAttribute('aria-label','Calendar year');
          input.onchange=()=>{const value=Number(input.value);if(Number.isInteger(value)&&value>=1&&value<=9999){year=value;previous.disabled=year<=1;next.disabled=year>=9999;}else input.value=year;};head.append(input);
        }
        head.append(next);node.append(head);
        if(mode==='months'){
          const months=document.createElement('div');months.className='ui-calendar-months';
          for(let m=0;m<12;m++){const item=button('', 'ui-calendar-month');text(item,new Intl.DateTimeFormat('en-PH',{month:'short'}).format(makeDate(year,m)));item.setAttribute('aria-pressed',String(m===month));item.onclick=()=>{month=m;mode='days';render();};months.append(item);}node.append(months);
        }else {
          const weekdays=document.createElement('div');weekdays.className='ui-calendar-week';weekdays.setAttribute('aria-hidden','true');for(const day of ['Su','Mo','Tu','We','Th','Fr','Sa']){const item=document.createElement('span');text(item,day);weekdays.append(item);}node.append(weekdays);
          const days=document.createElement('div');days.className='ui-calendar-days';days.setAttribute('role','group');days.setAttribute('aria-label','Days in selected month');
          const start=makeDate(year,month,1-makeDate(year,month).getDay());
          for(let i=0;i<42;i++){
            const day=makeDate(start.getFullYear(),start.getMonth(),start.getDate()+i),value=iso(day),item=button(new Intl.DateTimeFormat('en-PH',{dateStyle:'full'}).format(day),'ui-calendar-day');text(item,String(day.getDate()));item.dataset.day=value;
            item.disabled=day.getFullYear()<1||day.getFullYear()>9999||!canChoose(value);item.setAttribute('aria-pressed',String(value===field.value));
            item.classList.toggle('ui-day-outside',day.getMonth()!==month);if(value===iso(today))item.setAttribute('aria-current','date');
            item.onclick=()=>commit(control,value);
            item.addEventListener('keydown',e=>{
              const delta={ArrowRight:1,ArrowLeft:-1,ArrowDown:7,ArrowUp:-7,Home:-day.getDay(),End:6-day.getDay()}[e.key];
              if(delta!==undefined){e.preventDefault();const target=makeDate(day.getFullYear(),day.getMonth(),day.getDate()+delta);if(target.getFullYear()<1||target.getFullYear()>9999)return;year=target.getFullYear();month=target.getMonth();render(iso(target));}
              else if(['PageUp','PageDown'].includes(e.key)){e.preventDefault();moveMonth(e.key==='PageUp'?-1:1);}
            });days.append(item);
          }node.append(days);
        }
        const footer=document.createElement('div');footer.className='ui-calendar-footer';
        const clear=button('', 'ui-calendar-text'),now=button('', 'ui-calendar-text');text(clear,'Clear');text(now,'Today');clear.onclick=()=>commit(control,'');now.disabled=!canChoose(iso(today));now.onclick=()=>commit(control,iso(today));footer.append(clear,now);node.append(footer);position();
        const focus=node.querySelector('[data-day="'+(focusValue||field.value||iso(today))+'"]:not(:disabled)')||node.querySelector('.ui-calendar-day:not(:disabled)')||node.querySelector('button:not(:disabled)');
        node.querySelectorAll('.ui-calendar-day').forEach(day=>day.tabIndex=day===focus?0:-1);focus?.focus({preventScroll:true});
      }
      render();
    }
    control.trigger.addEventListener('click',e=>{e.preventDefault();open();});
    control.trigger.addEventListener('keydown',e=>{if(e.key==='ArrowDown'){e.preventDefault();open();}});sync(control);
  }
  function fileControl(field) {
    const wrap=document.createElement('span');wrap.className='ui-file-control';field.before(wrap);wrap.append(field);field.classList.add('ui-file-native');
    const choose=document.createElement('span');choose.className='ui-file-choose';choose.innerHTML=icon('upload');const label=document.createElement('span');text(label,field.multiple?'Choose files':'Choose file');choose.append(label);
    const caption=document.createElement('span');caption.className='ui-file-caption';caption.setAttribute('aria-live','polite');wrap.append(choose,caption);
    const control={field,wrap,caption,type:'file'};controls.add(control);enhanced.set(field,control);field.addEventListener('change',()=>sync(control));sync(control);
  }
  function decorateMenuItem(item) {
    const actionIcons={selectmode:'select',selectimports:'select',selectshown:'select',selectallimports:'select',
      clear:'clear',clearselection:'clear',clearimports:'clear',restoreselected:'restore'};
    const attributes={record:'view',editRecord:'edit',editAccount:'edit',restore:'restore',restoreAccount:'restore',
      purgeRecord:'trash',purgeAccount:'trash',deleteImport:'trash',archiveAccount:'archive',recovery:'key',source:'file',map:'settings'};
    const name=Object.keys(attributes).find(key=>Object.hasOwn(item.dataset,key));
    const symbol=name?attributes[name]:actionIcons[item.dataset.action]||'file';
    const leading=document.createElement('span');leading.className='ui-menu-item-icon';leading.setAttribute('aria-hidden','true');
    const existing=item.querySelector('svg');
    if(existing)leading.append(existing);else leading.innerHTML=icon(symbol);
    const label=document.createElement('span');label.className='ui-menu-item-label';label.append(...item.childNodes);
    item.replaceChildren(leading,label);
  }
  function actionMenu(group) {
    if(menus.has(group))return;
    const items=[...group.children].filter(el=>el.matches('button,a.btn[href]')&&
      !['selectmode','selectimports','adddepartment','addaccount'].includes(el.dataset.action)&&
      !(group.closest('.page-heading')&&['new','import'].includes(el.dataset.action))).sort((a,b)=>Number(a.classList.contains('danger'))-Number(b.classList.contains('danger')));
    if(!items.length||items.length<2&&!group.matches('.row-actions,.account-actions,.division-actions'))return;
    const row=group.closest('tr'),source=group.closest('.source-card'),card=group.closest('.card');
    const label=group.dataset.menuLabel || (group.matches('.row-actions')?'Document actions: '+(row.querySelector('.ref')?.textContent||row.querySelector('.document-subject')?.textContent||'record'):
      group.matches('.account-actions')?'Account actions: '+(row.querySelector('td strong')?.textContent||'account'):
      source?'Worksheet actions: '+source.querySelector('strong').textContent:
      group.closest('.page-heading')?document.querySelector('#content h1').textContent+' page actions':
      group.closest('.print-tray')?'Selected items actions':group.matches('.filter-actions')?'Filter actions':(card?.querySelector('h2')?.textContent||'List')+' actions');
    const wrap=document.createElement('span');wrap.className='ui-action-menu';
    const trigger=button(label,'ui-menu-trigger');trigger.title=label;trigger.setAttribute('aria-haspopup','menu');trigger.setAttribute('aria-expanded','false');
    trigger.innerHTML=group.dataset.menuStyle==='lines'?'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>':(group.closest('.account-desk')?'<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="19" cy="12" r="1.8"/></svg>':'<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="5" r="1.8"/><circle cx="12" cy="12" r="1.8"/><circle cx="12" cy="19" r="1.8"/></svg>');
    const panel=document.createElement('div');panel.className='ui-menu-items';panel.hidden=true;
    const control={field:wrap,wrap,trigger,type:'menu',accountMenu:Boolean(group.closest('.account-desk'))};menus.set(group,control);
    items[0].before(wrap);let destructive=false;
    items.forEach(item=>{
      if(item.classList.contains('danger')&&!destructive&&panel.children.length){const divider=document.createElement('div');divider.className='ui-menu-divider';divider.setAttribute('role','separator');panel.append(divider);}
      destructive=destructive||item.classList.contains('danger');item.classList.remove('primary','view-button','edit-button');decorateMenuItem(item);
      item.setAttribute('role','menuitem');item.tabIndex=-1;panel.append(item);
    });wrap.append(trigger,panel);
    function open(last=false) {
      if(active?.control===control){close();return;}
      const node=popup(control);node.setAttribute('role','menu');node.setAttribute('aria-label',label);panel.hidden=false;node.append(panel);
      active.restore=()=>{panel.hidden=true;wrap.append(panel);};
      const enabled=items.filter(item=>!item.disabled);let index=last?enabled.length-1:0;
      const focus=next=>{if(!enabled.length)return;index=(next+enabled.length)%enabled.length;enabled[index].focus({preventScroll:true});};
      node.addEventListener('keydown',event=>{
        if(event.key===' '&&event.target.matches('a[role=menuitem]')){event.preventDefault();event.target.click();return;}
        if(['ArrowDown','ArrowUp','Home','End'].includes(event.key)){
          event.preventDefault();focus(event.key==='Home'?0:event.key==='End'?enabled.length-1:index+(event.key==='ArrowDown'?1:-1));
        }
      });
      node.addEventListener('click',event=>{if(event.target.closest('[role=menuitem]:not(:disabled)'))close();});
      position();focus(index);
    }
    trigger.addEventListener('click',()=>open());
    trigger.addEventListener('keydown',event=>{if(['ArrowDown','ArrowUp'].includes(event.key)){event.preventDefault();open(event.key==='ArrowUp');}});
  }
  function fitTextarea(field, force=false) {
    if(!field.isConnected||field.hidden||field.closest('[hidden]'))return;
    const width=field.getBoundingClientRect().width,previous=fittedTextareas.get(field);
    if(!force&&previous&&previous.value===field.value&&Math.abs(previous.width-width)<1)return;
    if(!previous){textareaFields.add(field);field.addEventListener('input',()=>fitTextarea(field,true));textareaResize?.observe(field);}
    const css=getComputedStyle(field),minimum=parseFloat(css.minHeight)||44;
    field.style.height='0px';
    const height=field.scrollHeight+parseFloat(css.borderTopWidth||0)+parseFloat(css.borderBottomWidth||0);
    field.style.height=Math.max(minimum,Math.min(240,height))+'px';
    field.style.overflowY=height>240?'auto':'hidden';
    fittedTextareas.set(field,{width,value:field.value});
  }
  // Justify readable lines, but retain normal spacing when a short line would stretch.
  const subjects=new Set(), subjectCanvas=document.createElement('canvas');
  const subjectResize=typeof ResizeObserver==='function'?new ResizeObserver(entries=>entries.forEach(({target})=>fitSubject(target))):null;
  function fitSubject(node){
    if(!node.isConnected||node.closest('[hidden]'))return;
    const css=getComputedStyle(node),width=node.getBoundingClientRect().width-parseFloat(css.paddingLeft||0)-parseFloat(css.paddingRight||0);
    if(width<40)return;
    const ctx=subjectCanvas.getContext('2d');if(!ctx)return;
    ctx.font=css.font||[css.fontWeight,css.fontSize,css.fontFamily].join(' ');
    const space=ctx.measureText(' ').width,paragraphs=(node.value??node.textContent).split(/\n/);let excessive=false;
    for(const paragraph of paragraphs){
      let line='',words=0;
      for(const word of paragraph.trim().split(/\s+/)){
        const next=line?line+' '+word:word;
        if(line&&ctx.measureText(next).width>width){
          const remaining=width-ctx.measureText(line).width;
          if(words<2||remaining/Math.max(1,words-1)>space*.85)excessive=true;
          line=word;words=1;
        }else{line=next;words++;}
      }
    }
    node.classList.toggle('subject-ragged',excessive);
  }
  function refreshSubjects(){
    for(const node of subjects)if(!node.isConnected){subjectResize?.unobserve(node);subjects.delete(node);}
    document.querySelectorAll('#content table,#dialog table').forEach(table=>{
      const headings=[...table.querySelectorAll('thead th')];
      headings.forEach((heading,index)=>{if(/^(subject|document title)$/i.test(heading.textContent.trim()))table.querySelectorAll('tbody tr').forEach(row=>row.cells[index]?.classList.add('subject-text'));});
    });
    document.querySelectorAll('#content .subject-link,#content .subject-text,#dialog .subject-link,#dialog .subject-text,[data-field-kind=subject] textarea').forEach(node=>{
      if(node.querySelector('textarea'))node=node.querySelector('textarea');
      node.classList.add('subject-text');if(!subjects.has(node)){subjects.add(node);subjectResize?.observe(node);node.addEventListener('input',()=>fitSubject(node));}fitSubject(node);
    });
  }
  function refresh() {
    scheduled=false;
    const workspace=Boolean(document.querySelector('.workspace')||document.body.classList.contains('printing-page'));
    document.body.toggleAttribute('data-workspace',workspace);
    for(const field of textareaFields){if(!field.isConnected){textareaResize?.unobserve(field);textareaFields.delete(field);}}
    for(const control of controls){if(!control.field.isConnected){if(active?.control===control)close(false);controls.delete(control);}else sync(control);}
    if(!workspace){close(false);return;}
    if(active&&!active.control.field.isConnected)close(false);
    refreshSubjects();
    document.querySelectorAll('#content .row-actions,#content .account-actions,#content .source-card > .tools,#content .page-heading > .tools,#content .card-head > .tools,#content .print-tray > .tools,#content .filter-actions,#dialog .document-actions,#content .document-actions,#content .division-actions').forEach(actionMenu);
    document.querySelectorAll('dialog textarea,#content[data-page=record] textarea').forEach(field=>fitTextarea(field));
    document.querySelectorAll('select,input[type=date],input[type=file]:not([hidden])').forEach(field=>{
      if(enhanced.has(field)||field.closest('.login,.ui-popover'))return;
      if(field.tagName==='SELECT')selectControl(field);else if(field.type==='date')dateControl(field);else fileControl(field);
    });
  }
  const observer=new MutationObserver(records=>{
    if(records.every(r=>r.type==='attributes'&&!r.target.matches('select,option,optgroup,input')))return;
    if(!scheduled){scheduled=true;queueMicrotask(refresh);}
  });
  observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled','required','hidden','selected','value','min','max','step']});
  document.addEventListener('pointerdown',e=>{if(active&&!active.node.contains(e.target)&&!active.control.wrap.contains(e.target))close(false);},true);
  document.addEventListener('keydown',e=>{
    if(!active)return;
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close();}
    else if(e.key==='Tab'){
      if(active.control.type==='date'&&active.node.contains(e.target)){
        const stops=[...active.node.querySelectorAll('button:not(:disabled),input:not(:disabled)')].filter(node=>node.tabIndex>=0);
        if(e.shiftKey?e.target!==stops[0]:e.target!==stops.at(-1))return;
      }
      const trigger=active.control.trigger;close(false);trigger.focus({preventScroll:true});
    }
  },true);
  document.addEventListener('scroll',e=>{if(active&&!(e.target instanceof Node&&active.node.contains(e.target)))close(false);},true);
  window.addEventListener('resize',()=>close(false));window.addEventListener('beforeprint',()=>close(false));
  document.addEventListener('reset',()=>queueMicrotask(refresh));refresh();
})();
