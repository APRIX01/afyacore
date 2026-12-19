(() => {
  const $=s=>document.querySelector(s);
  const safe=x=>String(x??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
  const nowDate=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');};
  const date=s=>s?new Intl.DateTimeFormat('en-KE',{day:'numeric',month:'short',year:'numeric'}).format(new Date(s+'T12:00:00')):'—';
  const money=n=>'KES '+Number(n||0).toLocaleString('en-KE');
  const initials=s=>(s||'?').split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase();
  let schedulingWaitlistId='',csrf='',user=null,db={patients:[],appointments:[],waitlist:[],visits:[],invoices:[],medicines:[],prescriptions:[],labs:[],care:[],referrals:[],mesh:[],facilityDirectory:[],communications:[],staff:[],claims:[],batches:[],sms:[],payments:[],totals:{}},permissions={routes:[],actions:[]},page='overview',query='',appointmentView='list',animate=true;
  const routes={overview:'Overview',patients:'Patients',appointments:'Appointments',clinical:'Clinical records',mch:'Mother & child',continuity:'Care follow-ups',referrals:'Referrals',mesh:'Continuity Mesh',communications:'Patient reminders',billing:'Billing & payments',claims:'SHA claims',pharmacy:'Pharmacy',stock:'Stock & expiry',laboratory:'Laboratory',reports:'Reports & analytics',moh:'MOH reports',staff:'Staff & access',settings:'Settings'};
  const can=x=>permissions.actions.includes(x);
  const patient=id=>db.patients.find(p=>p.id===id)||extraPatients.get(id)||{id:id||'',patient_number:'',name:'Restricted patient'};
  const badge=s=>'<span class="status '+safe(String(s||'').toLowerCase().replace(/[^a-z]+/g,'-'))+'">'+safe(s||'—')+'</span>';
  const person=(p,sub)=>'<div class="patient-cell"><span class="patient-avatar">'+safe(initials(p.name))+'</span><span><strong>'+safe(p.name)+'</strong><small>'+safe(sub||p.patient_number||'')+'</small></span></div>';

  const ICONS={
    file:'<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h4"/>',
    phone:'<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18h2"/>',
    calendar:'<rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4m8-4v4"/>',
    queue:'<circle cx="8" cy="8" r="3"/><path d="M2.5 20v-1a5.5 5.5 0 0 1 11 0v1M16 7h5m-5 4h5m-3 4h3"/>',
    chart:'<path d="M4 20V10m5.3 10V4m5.4 16v-7M20 20V7"/>',
    pill:'<rect x="3" y="8.5" width="18" height="7" rx="3.5" transform="rotate(-45 12 12)"/><path d="m9.5 9.5 5 5"/>',
    bolt:'<path d="M13 2.5 5 13.5h6l-1 8 8-11h-6z"/>',
    flask:'<path d="M9 3h6M10 3v6.5L4.6 18.6A1.6 1.6 0 0 0 6 21h12a1.6 1.6 0 0 0 1.4-2.4L14 9.5V3M7.5 15h9"/>',
    steth:'<path d="M6 3v6a4 4 0 0 0 8 0V3M10 13v2a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="11" r="2"/>',
    plus:'<path d="M12 5v14M5 12h14"/>',
    userplus:'<circle cx="10" cy="8" r="3.5"/><path d="M3.5 20v-1a6.5 6.5 0 0 1 13 0v1M19 8v6m-3-3h6"/>',
    invoice:'<path d="M6 3h9l4 4v14H6zM15 3v4h4M9 12h7m-7 4h5"/>',
    check:'<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    clock:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    alert:'<path d="M12 3.5 2.5 20h19z"/><path d="M12 10v4.5m0 2.5v.5"/>',
    info:'<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5m0-8.5v.5"/>',
    close:'<path d="m6 6 12 12M18 6 6 18"/>',
    arrow:'<path d="M5 12h13m-5-5 5 5-5 5"/>',
    search:'<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    moon:'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2m0 15v2M4.6 4.6 6 6m12 12 1.4 1.4M2.5 12h2m15 0h2M4.6 19.4 6 18M18 6l1.4-1.4"/>',
    heart:'<path d="M12 20s-7.5-4.5-7.5-10A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 7.5 3c0 5.5-7.5 10-7.5 10z"/>',
    thermo:'<path d="M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 17v-6"/>',
    lungs:'<path d="M12 4v7m0 0c-2 0-3-2-5-2-2.5 0-3.5 4-3.5 8 0 2 1 3 2.5 3 2 0 3.5-1.5 4-3.5zm0 0c2 0 3-2 5-2 2.5 0 3.5 4 3.5 8 0 2-1 3-2.5 3-2 0-3.5-1.5-4-3.5z"/>',
    drop:'<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
    scale:'<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M8.5 9a5 5 0 0 1 7 0l-2.5 3"/>',
    gauge:'<path d="M4 17a8 8 0 1 1 16 0"/><path d="m12 17 4-5"/>',
    page:'<rect x="4" y="3.5" width="16" height="17" rx="3"/><path d="M8 9h8m-8 4h8m-8 4h5"/>',
    logout:'<path d="M14 4h4.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H14M10 16l4-4-4-4m4 4H4"/>',
    shield:'<path d="M12 3l7 3v5.5c0 4.4-3 8.1-7 9.5-4-1.4-7-5.1-7-9.5V6z"/><path d="m9 12 2 2 4-4"/>',
    mesh:'<circle cx="5.5" cy="12" r="2.5"/><circle cx="18.5" cy="6" r="2.5"/><circle cx="18.5" cy="18" r="2.5"/><path d="M8 11l8-4M8 13l8 4"/>',
    loop:'<path d="M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3"/><path d="M18 3v4h-4M6 21v-4h4"/>',
    send:'<path d="M21 3 10 14M21 3l-7 18-4-7-7-4z"/>',
    message:'<path d="M4 5h16v11H8l-4 4z"/><path d="M8 9h8m-8 3h5"/>'
  };
  const ic=(name,cls='')=>'<svg class="ic '+cls+'" viewBox="0 0 24 24" aria-hidden="true">'+(ICONS[name]||'')+'</svg>';
  const pref=(k,d)=>{try{const v=localStorage.getItem('afyacore-'+k);return v===null?d:JSON.parse(v);}catch{return d;}};
  const setPref=(k,v)=>{try{localStorage.setItem('afyacore-'+k,JSON.stringify(v));}catch{}};
  const extraPatients=new Map();
  const shortName=n=>{const w=String(n||'').trim().split(/\s+/);return /^(dr|mr|mrs|ms|miss|prof|sr|nurse)\.?$/i.test(w[0])&&w[1]?w[0]+' '+w[1]:w[0];};
  function applyTheme(){const dark=pref('theme','light')==='dark';document.documentElement.dataset.theme=dark?'dark':'light';const b=document.getElementById('themeToggle');if(b){b.innerHTML=ic(dark?'sun':'moon');b.setAttribute('aria-label',dark?'Switch to light mode':'Switch to dark mode');b.title=dark?'Light mode':'Dark mode';}}
  applyTheme();
  const waitLimits=()=>{const w=pref('wait-limits',{amber:20,red:40});return {amber:Math.max(1,Number(w.amber)||20),red:Math.max(2,Number(w.red)||40)};};
  const minutesSince=iso=>iso?Math.max(0,Math.floor((Date.now()-new Date(iso).getTime())/60000)):0;
  const waitLabel=m=>m<1?'just now':m<60?m+' min':Math.floor(m/60)+' h '+(m%60)+' min';
  const waitTone=m=>{const l=waitLimits();return m>=l.red?'red':m>=l.amber?'amber':'ok';};
  // Typical adult reference ranges, used only to flag readings for review (not a diagnosis).
  const VITALS=[
    {key:'bp',short:'BP',label:'Blood pressure',unit:'mmHg',icon:'gauge'},
    {key:'pulse',short:'Pulse',label:'Pulse',unit:'bpm',icon:'heart',low:60,high:100},
    {key:'temperature_c',short:'Temp',label:'Temperature',unit:'°C',icon:'thermo',low:36.1,high:37.8},
    {key:'spo2',short:'SpO₂',label:'SpO₂',unit:'%',icon:'drop',low:95,high:100},
    {key:'resp_rate',short:'RR',label:'Resp. rate',unit:'/min',icon:'lungs',low:12,high:20},
    {key:'weight_kg',short:'Wt',label:'Weight',unit:'kg',icon:'scale'}
  ];
  const vitalValue=(v,key)=>{const d=v.vitals_data||{};if(key==='bp')return d.bp_systolic!=null?d.bp_systolic+'/'+d.bp_diastolic:null;return d[key]!=null?(key==='temperature_c'||key==='weight_kg'?Number(d[key]).toFixed(1).replace(/\.0$/,key==='temperature_c'?'.0':''):d[key]):null;};
  const vitalFlag=(v,key)=>{const d=v.vitals_data||{};if(key==='bp'){if(d.bp_systolic==null)return false;return d.bp_systolic>=140||d.bp_systolic<90||d.bp_diastolic>=90||d.bp_diastolic<60;}const spec=VITALS.find(x=>x.key===key);const n=d[key];return n!=null&&spec.low!=null&&(n<spec.low||n>spec.high);};
  const hasVitals=v=>v.vitals_data&&Object.values(v.vitals_data).some(x=>x!=null);
  function vitalChips(v){
    if(!hasVitals(v))return safe(v.vitals||'—');
    return '<span class="vital-chips">'+VITALS.map(s=>{const val=vitalValue(v,s.key);if(val==null)return '';const f=vitalFlag(v,s.key);return '<span class="vchip'+(f?' flag':'')+'" title="'+safe(s.label)+(f?' · outside typical adult range, review':'')+'">'+safe(s.short)+' <b>'+safe(val)+'</b></span>';}).join('')+'</span>';
  }
  function sparkline(values,flags){
    const pts=values.map((v,i)=>[i,v]).filter(p=>p[1]!=null);
    if(pts.length<2)return '<svg class="spark" viewBox="0 0 100 28" aria-hidden="true"></svg>';
    const ys=pts.map(p=>p[1]),min=Math.min(...ys),max=Math.max(...ys),span=max-min||1,n=values.length-1||1;
    const xy=pts.map(([i,v])=>[(i/n*96+2).toFixed(1),(24-(v-min)/span*20).toFixed(1)]);
    const last=xy[xy.length-1];
    return '<svg class="spark" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points="'+xy.map(p=>p.join(',')).join(' ')+'"/><circle cx="'+last[0]+'" cy="'+last[1]+'" r="2.4" class="'+(flags?'flag':'')+'"/></svg>';
  }
  function skeleton(){
    const block=(h,w='100%')=>'<div class="sk" style="height:'+h+'px;width:'+w+'"></div>';
    return '<div class="skeleton-page" aria-busy="true" aria-label="Loading workspace">'+block(120)+'<div class="sk-row">'+block(104)+block(104)+block(104)+block(104)+'</div><div class="sk-cols">'+block(300)+block(300)+'</div></div>';
  }
  function countUp(){
    if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    document.querySelectorAll('[data-count]').forEach(el=>{
      const target=Number(el.dataset.count),fmt=el.dataset.format,start=performance.now(),dur=750;
      if(!target)return;
      const show=n=>el.textContent=fmt==='money'?money(Math.round(n)):String(Math.round(n));
      const step=t=>{const k=Math.min(1,(t-start)/dur),e=1-Math.pow(1-k,3);show(target*e);if(k<1)requestAnimationFrame(step);};
      show(0);requestAnimationFrame(step);
    });
  }
  async function api(path,method='GET',data,idem){
    const headers={Accept:'application/json'};
    if(data!==undefined){headers['Content-Type']='application/json';}
    if(method!=='GET'&&path!=='/api/login')headers['X-CSRF-Token']=csrf;
    if(path==='/api/login'||path==='/api/login/mfa'||path.startsWith('/api/password/'))headers['X-CSRF-Token']=csrf;
    if(idem)headers['X-Idempotency-Key']=idem;
    let res;try{res=await fetch(path,{method,headers,body:data===undefined?undefined:JSON.stringify(data),credentials:'same-origin',cache:'no-store'});}catch(e){if(!offline.unreachable){offline.unreachable=true;drawOfflineIndicator();}throw Object.assign(new Error('You appear to be offline. Check the connection and try again.'),{offline:true});}
    if(offline.unreachable){offline.unreachable=false;drawOfflineIndicator();}
    let payload={};try{payload=await res.json();}catch{}
    if(!res.ok){if(res.status===401&&!path.startsWith('/api/login')&&!path.startsWith('/api/password/')){user=null;db={patients:[],appointments:[],visits:[],invoices:[],medicines:[],prescriptions:[],labs:[],staff:[]};renderLogin('Your session expired. Please sign in again.');}throw Object.assign(new Error(payload.error||'The request could not be completed.'),{status:res.status});}
    return payload;
  }
  async function refresh(){
    let result;
    try{result=await api('/api/bootstrap');offline.usingCache=false;IDB.setCache('bootstrap',result).catch(()=>{});}
    catch(e){if(!e.offline)throw e;const cached=await IDB.getCache('bootstrap').catch(()=>null);if(!cached||!user||cached.user.id!==user.id)throw e;result=cached;offline.usingCache=true;}
    db=result;user=result.user;permissions=result.permissions;render();drawOfflineIndicator();
    if(offline.usingCache)return;
    if(page==='moh'&&!moh.data&&!moh.loading)loadMoh();
    if(page==='mch')loadMch();
    if(page==='stock')api('/api/stock/movements').then(r=>{stockMovements=r.items;if(page==='stock')render();}).catch(()=>{});
    if(permissions.routes.includes('reports'))api('/api/quality').then(q=>{db.quality=q;if(page==='reports')render();}).catch(()=>{});
  }
  async function loadMore(name,button){
    const current=db[name]||[],total=db.totals?.[name]||0;
    if(current.length>=total)return;
    button.disabled=true;
    try{const result=await api('/api/datasets/'+encodeURIComponent(name)+'?offset='+current.length+'&limit=100');db[name]=current.concat(result.items||[]);db.totals[name]=result.total;render();}
    catch(e){toast(e.message);button.disabled=false;}
  }
  function moreButton(name){const loaded=(db[name]||[]).length,total=db.totals?.[name]||0;return loaded<total?'<div style="padding:12px 16px;text-align:center"><button class="button small" data-action="load-more" data-dataset="'+name+'">Load more ('+loaded+' of '+total+')</button></div>':'';}
  function toast(msg){const el=document.createElement('div');el.className='toast';el.textContent=msg;$('#toastRegion').append(el);setTimeout(()=>el.remove(),3300);}
  function err(el,msg){let note=el.querySelector('.form-error');if(!note){note=document.createElement('div');note.className='form-error';el.querySelector('.form-grid')?.before(note)||el.append(note);}note.textContent=msg;}
  function field(label,name,type,opts={}){
    const full=opts.full?' full':'',req=opts.required===false?'':' required',fid='field-'+safe(name);
    if(type==='select')return '<div class="form-field'+full+'"><label for="'+fid+'">'+safe(label)+'</label><select id="'+fid+'" name="'+safe(name)+'"'+req+'>'+opts.options.map(o=>'<option value="'+safe(o.value??o)+'">'+safe(o.label??o)+'</option>').join('')+'</select></div>';
    if(type==='textarea')return '<div class="form-field'+full+'"><label for="'+fid+'">'+safe(label)+'</label><textarea id="'+fid+'" name="'+safe(name)+'"'+req+' placeholder="'+safe(opts.placeholder||'')+'"></textarea>'+(opts.hint?'<span class="form-hint">'+safe(opts.hint)+'</span>':'')+'</div>';
    return '<div class="form-field'+full+'"><label for="'+fid+'">'+safe(label)+'</label><input id="'+fid+'" name="'+safe(name)+'" type="'+type+'"'+req+' placeholder="'+safe(opts.placeholder||'')+'" '+(opts.min!==undefined?'min="'+opts.min+'"':'')+' '+(opts.maxlength?'maxlength="'+opts.maxlength+'"':'')+(opts.step?' step="'+opts.step+'"':'')+'></div>';
  }
  function patientSelect(){
    return db.patients.map(p=>({value:p.id,label:(p.patient_number||'')+' · '+p.name}));
  }
  function heading(title,desc,action,label){
    return '<div class="page-heading"><div class="heading-copy"><div class="eyebrow">'+safe(routes[page]||'Workspace')+'</div><h1>'+title+'</h1><p>'+desc+'</p></div><div class="heading-actions"><img class="heading-mark" src="assets/afyacore-mark.svg" alt="" />'+(action?'<button class="button primary" data-action="'+action+'"><span class="plus">＋</span>'+label+'</button>':'')+'</div></div>';
  }
  function panel(title,sub,link){
    return '<div class="panel-head"><div><div class="panel-title">'+title+'</div><div class="panel-subtitle">'+(sub||'')+'</div></div>'+(link?'<button class="link-button" data-page="'+link+'">View all →</button>':'')+'</div>';
  }
  function table(heads,rows){
    return '<div class="table-wrap"><table class="data-table"><thead><tr>'+heads.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+(rows||'<tr><td colspan="'+heads.length+'"><div class="empty-state"><strong>No records yet</strong>Add the first record to get started.</div></td></tr>')+'</tbody></table></div>';
  }
  function searchBox(){return '<div class="toolbar" style="padding:0 15px"><label class="search-field"><span>⌕</span><input id="listSearch" value="'+safe(query)+'" placeholder="Search records" /></label></div>';}
  function profiles(){
    return db.patients.filter(p=>(p.name+' '+p.patient_number+' '+p.phone).toLowerCase().includes(query.toLowerCase()));
  }
  function caution(){
    if(user&&pref('notice-'+user.id,false))return '';
    return '<div class="notice-line" role="note">'+ic('shield')+'<span><b>Clinical use reminder.</b> Confirm workflows, privacy controls and clinical decisions with qualified staff and approved facility procedures.</span><button class="notice-dismiss" data-action="notice-dismiss" aria-label="Dismiss reminder">'+ic('close')+'</button></div>';
  }
  function demoBanner(){return db.demoContentEnabled?'<div class="demo-mode-banner" role="status"><strong>DEMO CONTENT ENABLED</strong><span>Fictional records are labeled DEMO. Do not use them for care, billing, dispensing, or contact.</span></div>':'';}
  function metric(label,val,icon,tone,foot,fmt){
    const num=typeof val==='number';
    return '<div class="metric-card"><div class="metric-top"><span>'+label+'</span><span class="metric-icon '+tone+'">'+icon+'</span></div><div class="metric-value"'+(num?' data-count="'+val+'"'+(fmt?' data-format="'+fmt+'"':''):'')+'>'+(num&&fmt==='money'?money(val):safe(val))+'</div><div class="metric-foot">'+foot+'</div></div>';
  }
  function apptState(a){
    if(a.status==='Completed')return {key:'done',label:'Seen'};
    if(a.status==='Checked in')return {key:'waiting',label:'Waiting'};
    if(a.status==='No-show')return {key:'missed',label:'No-show'};
    if(a.status==='Cancelled')return {key:'missed',label:'Cancelled'};
    const [h,m]=a.time.split(':').map(Number),t=new Date();t.setHours(h,m,0,0);
    return Date.now()-t.getTime()>15*60000?{key:'late',label:'Not arrived'}:{key:'upcoming',label:'Upcoming'};
  }
  function myDay(todays){
    if(!can('appointments.read'))return '';
    const mins=a=>{const [h,m]=a.time.split(':').map(Number);return h*60+m;};
    const now=new Date(),nowMin=now.getHours()*60+now.getMinutes();
    const startH=Math.min(8,...todays.map(a=>Math.floor(mins(a)/60))),endH=Math.max(18,...todays.map(a=>Math.ceil((mins(a)+1)/60)));
    const span=(endH-startH)*60,pos=m=>Math.min(100,Math.max(0,(m-startH*60)/span*100));
    const ticks=Array.from({length:endH-startH+1},(_,i)=>startH+i).filter((h,i,arr)=>arr.length<=12||i%2===0).map(h=>'<span style="left:'+pos(h*60)+'%">'+String(h).padStart(2,'0')+':00</span>').join('');
    const dots=todays.map(a=>{const s=apptState(a);return '<button class="tl-dot '+s.key+'" style="left:'+pos(mins(a))+'%" data-action="patient-view" data-id="'+a.patientId+'" title="'+safe(a.time+' · '+patient(a.patientId).name+' · '+s.label)+'"><span class="sr-only">'+safe(a.time+' '+patient(a.patientId).name+' '+s.label)+'</span></button>';}).join('');
    const nowMark=nowMin>=startH*60&&nowMin<=endH*60?'<i class="tl-now" style="left:'+pos(nowMin)+'%"><b>Now</b></i>':'';
    const counts={waiting:0,done:0,upcoming:0,late:0,missed:0};todays.forEach(a=>counts[apptState(a).key]++);
    const rows=todays.map(a=>{const s=apptState(a),p=patient(a.patientId);return '<div class="day-row '+s.key+'"><time>'+safe(a.time)+'</time><span class="day-rail"></span><button class="day-person" data-action="patient-view" data-id="'+a.patientId+'"><span class="patient-avatar">'+safe(initials(p.name))+'</span><span><strong>'+safe(p.name)+'</strong><small>'+safe(a.type)+' · '+safe(a.clinician)+'</small></span></button><span class="state-pill '+s.key+'">'+s.label+'</span></div>';}).join('');
    const queue=todays.filter(a=>a.status==='Checked in').sort(queueSort);
    const since=a=>a.checked_in_at||new Date(a.date+'T'+a.time+':00').toISOString();
    const qrows=queue.map((a,i)=>{const p=patient(a.patientId),m=minutesSince(since(a));return '<div class="q-row'+(a.called_at?' called':'')+'"><span class="q-pos">'+(a.queue_number&&a.queue_date===nowDate()?'#'+a.queue_number:(i+1))+'</span><button class="day-person" data-action="patient-view" data-id="'+a.patientId+'"><span class="patient-avatar">'+safe(initials(p.name))+'</span><span><strong>'+safe(p.name)+'</strong><small>'+triageTag(a)+safe(a.type)+' · booked '+safe(a.time)+(a.called_at?' · called to '+safe(a.room):'')+'</small></span></button><span class="wait-chip '+waitTone(m)+'" data-since="'+safe(since(a))+'">'+ic('clock')+'<span>'+waitLabel(m)+'</span></span><span class="q-actions">'+(can('queue.call')&&a.queue_number?'<button class="button small" data-action="queue-call" data-id="'+a.id+'">'+(a.called_at?'Recall':'Call')+'</button>':'')+(can('clinical.write')?'<button class="button primary small" data-action="queue-encounter" data-id="'+a.id+'">Start encounter</button>':'')+(can('appointments.write')?'<button class="button small" data-action="complete" data-id="'+a.id+'">Complete</button>':'')+'</span></div>';}).join('');
    const l=waitLimits();
    return '<section class="myday"><div class="panel myday-timeline">'+panel(ic('calendar','panel-ic blue')+'My day',todays.length+' visits today · '+counts.done+' seen · '+counts.waiting+' waiting · '+(counts.upcoming+counts.late)+' still to come','appointments')+
      '<div class="tl"><div class="tl-track">'+dots+nowMark+'</div><div class="tl-ticks">'+ticks+'</div><div class="tl-legend"><span class="upcoming">Upcoming</span><span class="waiting">Waiting</span><span class="done">Seen</span><span class="late">Not arrived</span><span class="missed">Missed</span></div></div>'+
      '<div class="day-list">'+(rows||'<div class="appointment-empty"><img src="assets/appointment-empty.svg" alt=""/><strong>No appointments today</strong><span>Your team’s schedule is clear.</span>'+(can('appointments.write')?'<button class="button primary small" data-action="add-appointment">Book an appointment</button>':'')+'</div>')+'</div></div>'+
      '<div class="panel myday-queue">'+panel(ic('queue','panel-ic teal')+'Waiting now',queue.length?queue.length+' checked in · amber at '+l.amber+' min, red at '+l.red+' min':'Nobody is waiting')+'<div class="q-list">'+(qrows||'<div class="queue-clear">'+ic('check')+'<strong>The queue is clear.</strong></div>')+'</div></div></section>';
  }
  function resultsInbox(){
    if(!can('labs.review'))return '';
    const pending=db.labs.filter(l=>l.status==='Validated'&&!l.reviewed_at);
    const groups=[...new Set(pending.map(l=>l.patientId))].map(pid=>({p:patient(pid),labs:pending.filter(l=>l.patientId===pid)}));
    const body=groups.map(g=>'<div class="inbox-group"><button class="day-person" data-action="patient-view" data-id="'+g.p.id+'"><span class="patient-avatar">'+safe(initials(g.p.name))+'</span><span><strong>'+safe(g.p.name)+'</strong><small>'+g.labs.length+' result'+(g.labs.length>1?'s':'')+' to review</small></span></button>'+g.labs.map(l=>'<div class="inbox-item'+(l.priority==='Urgent'?' urgent':'')+'"><div><strong>'+safe(l.test)+(l.priority==='Urgent'?' <span class="state-pill late">Urgent</span>':'')+'</strong><p>'+safe(l.result)+'</p><small>Validated '+(l.validated_at?new Intl.DateTimeFormat('en-KE',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}).format(new Date(l.validated_at)):date(l.requested))+'</small></div><button class="button small" data-action="lab-review" data-id="'+l.id+'">'+ic('check')+'Mark reviewed</button></div>').join('')+'</div>').join('');
    return '<section class="panel inbox">'+panel(ic('flask','panel-ic violet')+'Results inbox',pending.length?pending.length+' validated result'+(pending.length>1?'s':'')+' waiting for clinician review':'Everything has been reviewed','laboratory')+'<div class="inbox-body">'+(body||'<div class="queue-clear">'+ic('check')+'<strong>No results waiting for review.</strong></div>')+'</div></section>';
  }
  function continuityPulse(){
    const showCare=permissions.routes.includes('continuity'),showMesh=permissions.routes.includes('mesh'),showReview=can('labs.review');
    if(!showCare&&!showMesh&&!showReview)return '';
    const overdue=(db.care||[]).filter(c=>c.status==='Active'&&c.due<nowDate()).length;
    const awaiting=(db.mesh||[]).filter(h=>!h.inbound&&h.status==='Sent').length;
    const incoming=(db.mesh||[]).filter(h=>h.inbound&&h.status==='Sent').length;
    const review=db.labs.filter(l=>l.status==='Validated'&&!l.reviewed_at).length;
    const card=(pg,kicker,n,label,icon)=>'<button class="pulse-card" data-page="'+pg+'"><span class="pulse-kicker">'+ic(icon)+kicker+'</span><strong data-count="'+n+'">'+n+'</strong><small>'+label+'</small></button>';
    return '<section class="mesh-pulse"><div class="mesh-pulse-head"><div><div class="eyebrow">CONTINUITY PULSE</div><h2>Keep care moving</h2><p>Work that needs a next step across today’s care journey.</p></div>'+(showMesh?'<button class="button small" data-page="mesh">Open Continuity Mesh →</button>':'')+'</div><div class="pulse-grid">'+
      (showCare?card('continuity','CARE FOLLOW-UPS',overdue,'Overdue actions','loop'):'')+
      (showMesh?card('mesh','INCOMING HAND-OFFS',incoming,'Waiting for your acknowledgement','mesh')+card('mesh','SENT HAND-OFFS',awaiting,'Awaiting receiving-facility response','send'):'')+
      (showReview?card('laboratory','RESULT REVIEW',review,'Validated results to close','flask'):'')+
      '</div></section>';
  }
  function activityChart(){
    const a=db.activity||{},series=a.encounters||a.appointments;
    if(!series)return '';
    const label=a.encounters?'clinical encounters':'appointments',total=series.reduce((s,n)=>s+n,0),max=Math.max(1,...series);
    const cols=a.days.map((d,i)=>'<div class="chart-col'+(i===6?' today':'')+'"><b>'+series[i]+'</b><div class="chart-bar" style="height:'+Math.max(4,series[i]/max*100)+'%"></div><span>'+(i===6?'Today':new Intl.DateTimeFormat('en-KE',{weekday:'short'}).format(new Date(d+'T12:00:00')))+'</span></div>').join('');
    return '<section class="panel dashboard-panel activity-panel">'+panel(ic('chart','panel-ic blue')+'Last 7 days','Daily '+label+' at this facility','reports')+'<div class="chart-wrap"><div class="chart-summary"><strong data-count="'+total+'">'+total+'</strong><span>'+label+' this week</span></div><div class="chart real">'+cols+'</div></div></section>';
  }
  function dashboard(){
    const todays=db.appointments.filter(a=>a.date===nowDate()&&a.status!=='Cancelled').sort((a,b)=>a.time.localeCompare(b.time));
    const waiting=todays.filter(a=>a.status==='Checked in').length;
    const paid=db.invoices.filter(i=>i.status==='Paid').reduce((s,i)=>s+i.amount,0);
    const due=db.invoices.filter(i=>i.status==='Pending').reduce((s,i)=>s+i.amount,0);
    const low=db.medicines.filter(m=>m.stock<=m.reorder);
    const pendingLabs=db.labs.filter(l=>l.status!=='Validated'&&l.status!=='Cancelled');
    const validatedLabs=db.labs.filter(l=>l.status==='Validated');
    const toReview=can('labs.review')?validatedLabs.filter(l=>!l.reviewed_at).length:0;
    const urgent=db.labs.filter(l=>l.priority==='Urgent'&&l.status!=='Validated'&&l.status!=='Cancelled').length;
    const allergic=db.patients.filter(p=>p.allergies&&p.allergies.toLowerCase()!=='none').length;
    const dlabel=new Intl.DateTimeFormat('en-KE',{weekday:'long',day:'numeric',month:'long'}).format(new Date());
    const h=new Date().getHours(),greet=h<12?'Good morning':h<17?'Good afternoon':'Good evening';
    const chips=[];
    if(can('appointments.read'))chips.push('<span class="hero-chip">'+ic('queue')+'<b>'+waiting+'</b> waiting</span>','<span class="hero-chip">'+ic('calendar')+'<b>'+todays.length+'</b> visits today</span>');
    if(toReview)chips.push('<span class="hero-chip">'+ic('flask')+'<b>'+toReview+'</b> results to review</span>');
    if(urgent&&can('labs.read'))chips.push('<span class="hero-chip warn">'+ic('alert')+'<b>'+urgent+'</b> urgent labs open</span>');
    const alerts=can('clinical.read')&&allergic?'<section class="clinical-alert-strip" aria-label="Clinical alerts">'+ic('alert')+'<strong>Needs attention</strong><span>Allergies are recorded for '+allergic+' patient'+(allergic>1?'s':'')+'. They are pinned on each patient’s panel.</span></section>':'';
    const lowItems=low.length?low.slice(0,4).map(m=>'<div class="watch-item"><span class="watch-icon">'+ic('pill')+'</span><div><strong>'+safe(m.name)+'</strong><small>'+m.stock+' '+safe(m.unit)+' left · reorder at '+m.reorder+'</small></div>'+badge('Low stock')+'</div>').join(''):'<div class="empty-state compact-empty">No items are at reorder level.</div>';
    const quick=[[can('patients.create'),'add-patient','userplus','teal','Register patient','Create a patient profile'],[can('appointments.write'),'add-appointment','calendar','blue','Book appointment','Add to schedule'],[can('clinical.write'),'add-visit','steth','amber','Start encounter','Write a clinical note'],[can('labs.request'),'add-lab','flask','violet','Request a test','Send to the laboratory'],[can('billing.write'),'add-invoice','invoice','violet','Create invoice','Record a facility charge']].filter(q=>q[0]).slice(0,4);
    const quickHtml=quick.length?'<section class="panel quick-panel">'+panel(ic('bolt','panel-ic amber')+'Quick actions','Or press <kbd>Ctrl</kbd> <kbd>K</kbd> to search and act from anywhere')+'<div class="quick-actions">'+quick.map(q=>'<button class="quick-action" data-action="'+q[1]+'"><span class="quick-icon tone-'+q[3]+'">'+ic(q[2])+'</span><span><strong>'+q[4]+'</strong><small>'+q[5]+'</small></span>'+ic('arrow','qa-arrow')+'</button>').join('')+'</div></section>':'';
    const continuity=can('appointments.read')?'':'<section class="continuity-panel"><div class="continuity-heading"><div><span class="continuity-kicker">CARE COORDINATION</span><h2>Keep care moving</h2><p>Stay on top of the next steps across the facility.</p></div></div><div class="continuity-grid"><div class="continuity-card"><span class="continuity-icon blue">'+ic('flask')+'</span><div><small>RESULTS TO VALIDATE</small><strong data-count="'+pendingLabs.length+'">'+pendingLabs.length+'</strong><span>Open laboratory requests</span></div></div><div class="continuity-card"><span class="continuity-icon green">'+ic('check')+'</span><div><small>RESULTS VALIDATED</small><strong data-count="'+validatedLabs.length+'">'+validatedLabs.length+'</strong><span>Validated lab results</span></div></div></div></section>';
    const svg=(p)=>'<svg viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
    const chart=activityChart();
    const pharmacy=can('pharmacy.read')?'<section class="panel dashboard-panel pharmacy-panel">'+panel(ic('pill','panel-ic teal')+'Pharmacy watch','Stock at reorder level','pharmacy')+'<div class="watch-list">'+lowItems+'</div></section>':'';
    return caution()+
      '<section class="day-hero"><div class="day-hero-glow" aria-hidden="true"></div><div><div class="day-hero-kicker">'+safe(dlabel)+' · '+safe(db.facility.name)+'</div><h1>'+greet+', <em>'+safe(shortName(user.name))+'.</em></h1><p>'+(can('appointments.read')?(waiting?waiting+' patient'+(waiting>1?'s are':' is')+' waiting for care right now.':'No one is waiting right now.'):'Here is your facility workspace at a glance.')+'</p></div><div class="hero-chips">'+chips.join('')+'</div></section>'+
      alerts+(pref('onboarding-'+user.id,false)||localStorage.getItem('afycore-onboarding-'+user.id)?'':'<section class="onboarding-card" aria-labelledby="onboardingTitle"><div><span class="eyebrow">GETTING STARTED</span><h2 id="onboardingTitle">Your workspace, ready for care</h2><p>Your view is tailored to your '+safe(user.role)+'. Patient access is private and audited.</p></div><div class="onboarding-actions">'+(can('patients.create')?'<button class="button small" data-action="add-patient">Register a patient</button>':'')+(can('appointments.write')?'<button class="button small" data-action="add-appointment">Plan an appointment</button>':'')+'<button class="button small" data-action="onboarding-dismiss">Dismiss</button></div></section>')+
      '<div class="metrics-grid dashboard-metrics">'+metric('Patient profiles',db.totals?.patients??db.patients.length,svg('<circle cx="9" cy="8" r="3"/><path d="M3 20v-1a6 6 0 0 1 12 0v1M17 8a3 3 0 0 1 0 6m1 2a5 5 0 0 1 3 4"/>'),'teal','Records available to your role')+metric('Appointments today',todays.length,svg('<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 4h3m3 0h3"/>'),'blue',waiting+' checked in')+(can('billing.read')?metric('Paid invoices',paid,svg('<path d="M5 3h11l3 3v15H5zM16 3v4h3M8 11h8m-8 4h8"/>'),'purple','Loaded invoice records','money'):metric(can('labs.review')?'Results to review':'Open lab requests',can('labs.review')?toReview:pendingLabs.length,svg('<path d="M8 3h8M10 3v7l-6 9a1 1 0 0 0 1 2h14a1 1 0 0 0 1-2l-6-9V3m-9 12h12"/>'),'purple',can('labs.review')?'Validated, not yet reviewed':'Awaiting completion'))+(can('billing.read')?metric('Open invoices',due,svg('<path d="M5 3h11l3 3v15H5zM16 3v4h3M8 12h8m-8 4h5"/>'),'amber','Awaiting payment','money'):metric('Low-stock items',low.length,svg('<path d="m12 3 8 9-8 9-8-9zM8 12h8"/>'),'amber','At or below reorder level'))+'</div>'+
      myDay(todays)+resultsInbox()+continuityPulse()+operationsTiles()+
      (chart||pharmacy?'<div class="content-grid dashboard-row'+(chart&&pharmacy?'':' single')+'">'+chart+pharmacy+'</div>':'')+
      quickHtml+continuity;
  }
  function patientsPage(){
    const ps=profiles();
    const rows=ps.map(p=>'<tr><td>'+person(p,p.patient_number+' · '+p.sex)+'</td><td>'+safe(p.phone||'—')+'</td><td>'+safe(p.email||'—')+'</td><td>'+date(p.created)+'</td><td><button class="text-action" data-action="patient-view" data-id="'+p.id+'">View</button>'+(can('clinical.write')?'<button class="text-action muted-action" data-action="patient-visit" data-id="'+p.id+'">New visit</button>':'')+'</td></tr>').join('');
    return heading('Patient directory','Search patient identities, review care journeys and open permitted record details.',can('patients.create')?'add-patient':'', 'Register patient')+caution()+'<div class="detail-cards"><div class="info-card"><span>Profiles visible</span><strong>'+db.patients.length+'</strong><small>Access is role-scoped</small></div><div class="info-card"><span>Clinical encounters</span><strong>'+db.visits.length+'</strong><small>Available to your role</small></div><div class="info-card"><span>Today’s appointments</span><strong>'+db.appointments.filter(a=>a.date===nowDate()).length+'</strong><small>Scheduled for today</small></div></div><section class="panel table-panel">'+panel('Patients',ps.length+' profiles in current result')+searchBox()+table(['PATIENT','PHONE','EMAIL','REGISTERED','ACTIONS'],rows)+moreButton('patients')+'</section>';
  }
  function appointmentsPage(){
    const list=db.appointments.filter(a=>(patient(a.patientId).name+' '+a.clinician+' '+a.type).toLowerCase().includes(query.toLowerCase())).sort((a,b)=>(a.date+a.time).localeCompare(b.date+b.time));
    const rows=list.map(a=>'<tr><td>'+person(patient(a.patientId),a.type)+(a.reminder_requested?'<small class="reminder-chip">Reminder requested</small>':'')+'</td><td>'+date(a.date)+' · '+safe(a.time)+'</td><td>'+safe(a.clinician)+'</td><td>'+badge(a.status)+queueTag(a)+triageTag(a)+'</td><td>'+(a.status==='Scheduled'&&can('appointments.write')?'<button class="text-action" data-action="checkin" data-id="'+a.id+'">Check in</button>'+(a.date<nowDate()?'<button class="text-action muted-action" data-action="no-show" data-id="'+a.id+'">No-show</button>':''):a.status==='Checked in'&&can('appointments.write')?'<button class="text-action" data-action="complete" data-id="'+a.id+'">Complete</button>':'—')+'</td></tr>').join('');
    const waitRows=(db.waitlist||[]).filter(w=>w.status==='Waiting').map(w=>'<tr><td>'+person(patient(w.patientId),w.type)+'</td><td>'+(w.preferred_date?date(w.preferred_date):'Flexible')+'</td><td>'+badge(w.status)+'</td><td>'+(can('appointments.waitlist')?'<button class="text-action" data-action="waitlist-scheduled" data-id="'+w.id+'">Book appointment</button> <button class="text-action muted-action" data-action="waitlist-cancel" data-id="'+w.id+'">Remove</button>':'—')+'</td></tr>').join('');
    const calendar=Array.from(new Set(list.map(a=>a.date))).sort().map(day=>'<section class="calendar-day"><h3>'+date(day)+'</h3>'+list.filter(a=>a.date===day).map(a=>'<div class="calendar-event"><time>'+safe(a.time)+'</time>'+person(patient(a.patientId),a.type)+badge(a.status)+'</div>').join('')+'</section>').join('')||'<div class="empty-state">No appointments in this view.</div>';
    const toggle='<div class="view-toggle" role="group" aria-label="Appointment display"><button class="'+(appointmentView==='list'?'active':'')+'" data-action="appointment-view" data-view="list">List</button><button class="'+(appointmentView==='calendar'?'active':'')+'" data-action="appointment-view" data-view="calendar">Calendar</button></div>';
    return heading('Appointments','Coordinate schedules, reminders, waitlists and patient flow.',can('appointments.write')?'add-appointment':'','Book appointment')+caution()+'<div class="detail-cards"><div class="info-card"><span>Today</span><strong>'+db.appointments.filter(a=>a.date===nowDate()).length+'</strong><small>Scheduled visits</small></div><div class="info-card"><span>Checked in</span><strong>'+db.appointments.filter(a=>a.status==='Checked in').length+'</strong><small>Waiting in queue</small></div><div class="info-card"><span>Missed visits</span><strong>'+db.appointments.filter(a=>a.status==='No-show').length+'</strong><small>Recorded no-shows</small></div></div><section class="panel table-panel">'+panel('Appointment schedule',list.length+' appointments')+toggle+searchBox()+(appointmentView==='calendar'?'<div class="calendar-grid">'+calendar+'</div>':table(['PATIENT / VISIT','DATE / TIME','CLINICIAN','STATUS','ACTIONS'],rows))+moreButton('appointments')+'</section>'+(can('appointments.waitlist')?'<section class="panel table-panel waitlist-panel">'+panel('Appointment waitlist',(db.waitlist||[]).filter(w=>w.status==='Waiting').length+' waiting')+'<div class="waitlist-actions"><p>Keep patients visible when their preferred appointment slot is full.</p><button class="button small" data-action="add-waitlist">Add to waitlist</button></div>'+table(['PATIENT / VISIT','PREFERRED DATE','STATUS','ACTIONS'],waitRows)+moreButton('waitlist')+'</section>':'');
  }
  function clinicalPage(){
    const list=db.visits.filter(v=>(patient(v.patientId).name+' '+v.diagnosis+' '+v.id).toLowerCase().includes(query.toLowerCase())).sort((a,b)=>b.date.localeCompare(a.date));
    const rows=list.map(v=>'<tr><td><strong>'+safe(v.id.slice(0,8))+'</strong><small class="subtle" style="display:block;margin-top:4px">'+date(v.date)+'</small></td><td>'+person(patient(v.patientId))+'</td><td>'+safe(v.diagnosis)+((v.subjective||v.objective||v.assessment||v.plan)?' <span class="inline-tag">SOAP</span>':'')+'</td><td>'+safe(v.clinician)+'</td><td>'+vitalChips(v)+'</td><td><button class="text-action" data-action="visit-view" data-id="'+v.id+'">Review note</button></td></tr>').join('');
    return heading('Clinical records','Review encounter notes and care plans for permitted patients.',can('clinical.write')?'add-visit':'','Start encounter')+caution()+'<div class="notice-panel"><span class="notice-icon">✚</span><div><strong>Clinical workspace</strong><p>Clinical information is sensitive. Use professional judgment and approved facility procedures.</p>'+(can('prescriptions.create')?'<button class="button small soft" data-action="add-prescription" style="margin-top:9px">Create prescription</button>':'')+'</div></div><section class="panel table-panel">'+panel('Encounter history',list.length+' encounters loaded')+searchBox()+table(['ENCOUNTER','PATIENT','DIAGNOSIS','CLINICIAN','VITALS','ACTIONS'],rows)+moreButton('visits')+'</section>';
  }
  function billingPage(){
    const list=db.invoices.filter(i=>(patient(i.patientId).name+' '+i.id+' '+i.description).toLowerCase().includes(query.toLowerCase()));
    const paid=list.filter(i=>i.status==='Paid').reduce((s,i)=>s+i.amount,0),due=list.filter(i=>i.status==='Pending').reduce((s,i)=>s+i.amount,0);
    const rows=list.map(i=>'<tr><td><strong>'+safe(i.id.slice(0,8))+'</strong></td><td>'+person(patient(i.patientId),i.description)+'</td><td>'+date(i.date)+'</td><td><strong>'+money(i.amount)+'</strong></td><td>'+badge(invoiceStatus(i))+(i.amountPaid&&i.status==='Pending'?'<small class="subtle" style="display:block">Balance '+money(i.balance)+'</small>':'')+'</td><td>'+safe(i.method)+'</td><td>'+(i.status==='Pending'?(can('mpesa.request')?'<button class="text-action mpesa-action" data-action="mpesa-pay" data-id="'+i.id+'">'+ic('phone')+'Pay with M-Pesa</button> ':'')+'<button class="text-action muted-action" data-action="invoice-pay" data-id="'+i.id+'">Record payment</button>'+(i.amountPaid?' <button class="text-action" data-action="receipt" data-id="'+i.id+'">Receipt</button>':''):'<button class="text-action" data-action="receipt" data-id="'+i.id+'">Print receipt</button>')+'</td></tr>').join('');
    return heading('Billing & payments','Create invoices and record payments in facility accounts.',can('billing.write')?'add-invoice':'','Create invoice')+caution()+(integ().mpesa==='stub'?testBanner('M-Pesa','No payment prompts are sent to phones. An administrator can simulate the customer completing the payment.'):'')+'<div class="detail-cards"><div class="info-card"><span>Paid · current result</span><strong>'+money(paid)+'</strong><small>Loaded invoices only</small></div><div class="info-card"><span>Outstanding</span><strong>'+money(due)+'</strong><small>Pending invoices</small></div><div class="info-card"><span>Invoices</span><strong>'+list.length+'</strong><small>Loaded invoice records</small></div></div><section class="panel table-panel">'+panel('Invoices',list.length+' records')+searchBox()+table(['INVOICE','PATIENT / SERVICE','DATE','AMOUNT','STATUS','METHOD','ACTIONS'],rows)+moreButton('invoices')+'</section>'+mpesaPanel();
  }
  function pharmacyPage(){
    const list=db.medicines.filter(m=>(m.name+' '+m.category).toLowerCase().includes(query.toLowerCase()));
    const rx=db.prescriptions.filter(p=>(patient(p.patientId).name+' '+p.medicine+' '+p.dosage).toLowerCase().includes(query.toLowerCase()));
    const rxRows=rx.map(p=>'<tr><td>'+person(patient(p.patientId),p.id.slice(0,8))+'</td><td><strong>'+safe(p.medicine)+'</strong><small class="subtle" style="display:block;margin-top:4px">'+safe(p.dosage)+' · '+safe(p.frequency)+' · '+safe(p.duration)+'</small>'+(p.safetyWarning?'<small class="safety-warning'+(p.safetyReviewed?' reviewed':'')+'">'+ic(p.safetyReviewed?'check':'alert')+safe(p.safetyReviewed?'Safety review recorded':p.safetyWarning)+'</small>':'')+'</td><td>'+p.quantity+'</td><td>'+safe(p.prescriber)+'</td><td>'+badge(p.status)+'</td><td>'+(p.status==='Ordered'&&p.safetyWarning&&!p.safetyReviewed&&can('prescriptions.safety_review')?'<button class="text-action" data-action="safety-review" data-id="'+p.id+'">Safety review</button>':p.status==='Ordered'&&p.safetyWarning&&!p.safetyReviewed?'Awaiting safety review':p.status==='Ordered'&&can('prescriptions.dispense')?'<button class="text-action" data-action="dispense-prescription" data-id="'+p.id+'">Record dispense</button>':'—')+'</td></tr>').join('');
    const rows=list.map(m=>'<tr><td><strong>'+safe(m.name)+'</strong><small class="subtle" style="display:block;margin-top:4px">'+safe(m.id.slice(0,8))+'</small></td><td>'+safe(m.category)+'</td><td><strong>'+m.stock+'</strong> '+safe(m.unit)+'</td><td>'+m.reorder+' '+safe(m.unit)+'</td><td>'+date(m.expiry)+'</td><td>'+badge(m.expiry&&m.expiry<nowDate()?'Expired':m.stock<=m.reorder?'Low stock':m.expiry&&m.expiry<=new Date(Date.now()+30*86400000).toISOString().slice(0,10)?'Expiring soon':'In stock')+'</td><td>'+(can('pharmacy.adjust')?'<button class="text-action muted-action" data-action="adjust-stock" data-id="'+m.id+'">Adjust stock</button>':'—')+'</td></tr>').join('');
    return heading('Pharmacy','Manage stock, expiry dates and reorder needs. Dispense only against an active prescription.',can('pharmacy.write')?'add-medicine':'','Add medicine')+caution()+'<div class="detail-cards"><div class="info-card"><span>Medicine items</span><strong>'+db.medicines.length+'</strong><small>In catalogue</small></div><div class="info-card"><span>Low stock</span><strong>'+db.medicines.filter(m=>m.stock<=m.reorder).length+'</strong><small>At reorder level</small></div><div class="info-card"><span>Near expiry</span><strong>'+db.medicines.filter(m=>m.expiry&&m.expiry<=new Date(Date.now()+60*86400000).toISOString().slice(0,10)).length+'</strong><small>Within 60 days</small></div></div><section class="panel table-panel">'+panel('Prescription queue',rx.length+' visible orders')+table(['PATIENT','MEDICINE / DIRECTIONS','QTY','PRESCRIBER','STATUS','ACTIONS'],rxRows)+moreButton('prescriptions')+'</section><section class="panel table-panel" style="margin-top:14px">'+panel('Medicine stock',list.length+' items')+searchBox()+table(['MEDICINE','CATEGORY','ON HAND','REORDER AT','EXPIRY','STATUS','ACTIONS'],rows)+moreButton('medicines')+'</section>';
  }
  function laboratoryPage(){
    const list=db.labs.filter(l=>(patient(l.patientId).name+' '+l.test+' '+l.id).toLowerCase().includes(query.toLowerCase()));
    const rows=list.map(l=>'<tr><td><strong>'+safe(l.id.slice(0,8))+'</strong></td><td>'+person(patient(l.patientId),l.test)+'</td><td>'+date(l.requested)+'</td><td>'+badge(l.priority)+'</td><td>'+badge(l.status)+'</td><td>'+safe(l.result||'Awaiting result')+(l.reviewed_at?' <span class="state-pill done">Reviewed</span>':'')+(l.reviewNote?'<small class="subtle" style="display:block;margin-top:4px">Review note: '+safe(l.reviewNote)+'</small>':'')+'</td><td>'+(can('labs.result')?'<button class="text-action" data-action="lab-result" data-id="'+l.id+'">'+(l.status==='Validated'?'Update result':'Enter result')+'</button>':'')+(l.status==='Validated'&&!l.reviewed_at&&can('labs.review')?'<button class="text-action" data-action="lab-review" data-note="1" data-id="'+l.id+'">Review &amp; close loop</button>':'')+(!can('labs.result')&&!(l.status==='Validated'&&!l.reviewed_at&&can('labs.review'))?'—':'')+'</td></tr>').join('');
    return heading('Laboratory','Track test requests and capture validated results.',can('labs.request')?'add-lab':'','New test request')+caution()+'<div class="detail-cards"><div class="info-card"><span>Open requests</span><strong>'+db.labs.filter(l=>l.status!=='Validated').length+'</strong><small>Awaiting completion</small></div><div class="info-card"><span>Urgent</span><strong>'+db.labs.filter(l=>l.priority==='Urgent'&&l.status!=='Validated').length+'</strong><small>Still open</small></div><div class="info-card"><span>Validated</span><strong>'+db.labs.filter(l=>l.status==='Validated').length+'</strong><small>Results recorded</small></div></div><section class="panel table-panel">'+panel('Lab requests',list.length+' requests')+searchBox()+table(['REQUEST','PATIENT / TEST','REQUESTED','PRIORITY','STATUS','RESULT','ACTIONS'],rows)+moreButton('labs')+'</section>';
  }
  const programLabel={maternal:'Maternal care',hypertension:'Hypertension',diabetes:'Diabetes',preventive:'Preventive care',other:'Other'};
  function continuityPage(){
    const list=db.care.filter(c=>(c.patientName+' '+c.label+' '+(programLabel[c.program]||c.program)).toLowerCase().includes(query.toLowerCase()));
    const overdue=db.care.filter(c=>c.status==='Active'&&c.due<nowDate()).length,active=db.care.filter(c=>c.status==='Active').length,done=db.care.filter(c=>c.status==='Completed').length;
    const rows=list.map(c=>'<tr><td>'+person(patient(c.patientId).id?patient(c.patientId):{name:c.patientName,patient_number:c.patientNumber},programLabel[c.program]||c.program)+'</td><td>'+safe(c.label)+(c.notes?'<small class="subtle" style="display:block;margin-top:4px">'+safe(c.notes)+'</small>':'')+'</td><td>'+date(c.due)+'</td><td>'+badge(c.status==='Active'&&c.due<nowDate()?'Overdue':c.status)+'</td><td>'+(c.status==='Active'&&can('continuity.write')?'<button class="text-action" data-action="care-complete" data-id="'+c.id+'">Mark complete</button>':'—')+'</td></tr>').join('');
    return heading('Care follow-ups','Track preventive and chronic care actions with due dates.',can('continuity.write')?'add-care':'','Add follow-up')+caution()+'<div class="detail-cards"><div class="info-card"><span>Active</span><strong>'+active+'</strong><small>Open follow-up actions</small></div><div class="info-card"><span>Overdue</span><strong>'+overdue+'</strong><small>Past their due date</small></div><div class="info-card"><span>Completed</span><strong>'+done+'</strong><small>Closed care loops</small></div></div><section class="panel table-panel">'+panel('Care gap list',list.length+' follow-ups')+searchBox()+table(['PATIENT','ACTION','DUE DATE','STATUS','ACTIONS'],rows)+moreButton('care')+'</section>';
  }
  function referralsPage(){
    const list=db.referrals.filter(r=>(r.patientName+' '+r.destination+' '+r.reason).toLowerCase().includes(query.toLowerCase()));
    const rows=list.map(r=>'<tr><td>'+person(patient(r.patientId).id?patient(r.patientId):{name:r.patientName,patient_number:r.patientNumber},r.priority)+'</td><td>'+safe(r.destination)+(r.destinationFacilityId?' <span class="inline-tag">Connected</span>':'')+'</td><td>'+safe(r.reason)+'</td><td>'+badge(r.status)+'</td><td>'+(r.status==='Draft'&&can('referrals.write')?'<button class="text-action" data-action="referral-status" data-status="Sent" data-id="'+r.id+'">Send referral</button>':r.status==='Sent'&&!r.destinationFacilityId&&can('referrals.write')?'<button class="text-action" data-action="referral-status" data-status="Acknowledged" data-id="'+r.id+'">Record external acknowledgement</button>':r.status==='Acknowledged'&&!r.destinationFacilityId&&can('referrals.write')?'<button class="text-action" data-action="referral-status" data-status="Completed" data-id="'+r.id+'">Close external referral</button>':r.destinationFacilityId?'Tracked in Continuity Mesh':'—')+'</td></tr>').join('');
    return heading('Referrals','Create a referral, record patient consent, and send it to a connected facility.',can('referrals.write')?'add-referral':'','New referral')+caution()+'<div class="detail-cards"><div class="info-card"><span>Drafts</span><strong>'+db.referrals.filter(r=>r.status==='Draft').length+'</strong><small>Not yet sent</small></div><div class="info-card"><span>In progress</span><strong>'+db.referrals.filter(r=>r.status==='Sent'||r.status==='Acknowledged').length+'</strong><small>Sent or acknowledged</small></div><div class="info-card"><span>Completed</span><strong>'+db.referrals.filter(r=>r.status==='Completed').length+'</strong><small>Closed referrals</small></div></div><section class="panel table-panel">'+panel('Referral tracker',list.length+' referrals')+searchBox()+table(['PATIENT','DESTINATION','REASON','STATUS','NEXT STEP'],rows)+moreButton('referrals')+'</section>';
  }
  function meshPage(){
    const incoming=db.mesh.filter(h=>h.inbound),outgoing=db.mesh.filter(h=>!h.inbound);
    const row=h=>'<tr><td><strong>'+safe(h.patientName)+'</strong><small class="subtle" style="display:block;margin-top:3px">'+safe(h.inbound?h.source:h.destination)+' · '+safe(h.priority)+'</small></td><td>'+safe(h.reason)+'</td><td>'+date(h.created.slice(0,10))+'</td><td>'+badge(h.status)+'</td><td>'+(h.inbound?'<button class="text-action" data-action="handoff-view" data-id="'+h.id+'">Open summary</button>'+(can('referrals.write')&&h.status==='Sent'?'<button class="text-action" data-action="handoff-status" data-status="Acknowledged" data-id="'+h.id+'">Acknowledge</button>':can('referrals.write')&&h.status==='Acknowledged'?'<button class="text-action" data-action="handoff-status" data-status="Completed" data-id="'+h.id+'">Complete hand-off</button>':''):'Sent by this facility')+'</td></tr>';
    return heading('Continuity Mesh','Consent-based facility hand-offs with a shared care summary and a response trail.',can('referrals.write')?'add-referral':'','Start a referral')+caution()+
      '<div class="mesh-intro"><div class="mesh-symbol" aria-hidden="true">'+ic('mesh')+'</div><div><strong>Care follows the patient</strong><p>Incoming teams can review the consented summary, acknowledge receipt, and close the hand-off. Every response is recorded. Hand-offs are available to facilities in this AFYACORE deployment.</p></div>'+(can('facilities.partner.write')?'<button class="button small" data-action="add-partner">Register a facility</button>':'')+'</div>'+
      (can('facilities.partner.write')&&db.facilityDirectory.length===0?'<div class="notice-panel"><span class="notice-icon">ⓘ</span><div><strong>No partner facilities yet</strong><p>Register a receiving facility to enable in-network digital hand-offs.</p></div></div>':'')+
      '<section class="panel table-panel">'+panel(ic('arrow','panel-ic teal')+'Incoming hand-offs',incoming.length+' referrals sent to this facility')+table(['PATIENT','REFERRAL REASON','RECEIVED','STATUS','ACTIONS'],incoming.map(row).join(''))+'</section><section class="panel table-panel" style="margin-top:14px">'+panel(ic('send','panel-ic blue')+'Sent by this facility',outgoing.length+' shared referrals')+table(['PATIENT','REFERRAL REASON','SENT','STATUS','ACTIONS'],outgoing.map(row).join(''))+'</section><p class="mesh-footnote">Only referrals with current, recorded patient consent appear in the receiving facility inbox. The inbox is available to facilities in this AFYACORE deployment.</p>';
  }
  function handoffSummaryMarkup(bundle){const resources=(bundle?.entry||[]).map(e=>e.resource||{}),patientResource=resources.find(r=>r.resourceType==='Patient')||{},allergies=resources.filter(r=>r.resourceType==='AllergyIntolerance'),meds=resources.filter(r=>r.resourceType==='MedicationRequest'),labs=resources.filter(r=>r.resourceType==='Observation'),visits=resources.filter(r=>r.resourceType==='Encounter');const patientName=[...(patientResource.name?.[0]?.given||[]),patientResource.name?.[0]?.family||''].filter(Boolean).join(' ')||'Patient';const list=(items,render,empty)=>items.length?items.map(render).join(''):'<div class="mesh-empty">'+empty+'</div>';return '<div class="handoff-patient"><strong>'+safe(patientName)+'</strong><span>'+safe(patientResource.gender||'Gender not recorded')+(patientResource.birthDate?' · Born '+safe(patientResource.birthDate):'')+'</span></div><div class="handoff-section"><h3>Allergies &amp; sensitivities</h3>'+list(allergies,a=>'<div class="handoff-item"><strong>'+safe(a.code?.text||'Recorded allergy')+'</strong><small>Verify against the source record</small></div>','No allergy information was included.')+'</div><div class="handoff-section"><h3>Medication orders</h3>'+list(meds,m=>'<div class="handoff-item"><strong>'+safe(m.medicationCodeableConcept?.text||'Medicine')+'</strong><small>'+safe(m.status||'Status unknown')+' · '+safe(m.dosageInstruction?.[0]?.text||'Directions not recorded')+'</small></div>','No medication orders were included.')+'</div><div class="handoff-section"><h3>Recent results</h3>'+list(labs,l=>'<div class="handoff-item"><strong>'+safe(l.code?.text||'Observation')+'</strong><small>'+safe(l.valueString||'No result value included')+' · '+safe((l.effectiveDateTime||'').slice(0,10))+'</small></div>','No results were included.')+'</div><div class="handoff-section"><h3>Recent encounters</h3>'+list(visits,v=>'<div class="handoff-item"><strong>'+safe(v.reasonCode?.[0]?.text||'Clinical encounter')+'</strong><small>'+safe((v.period?.start||'').slice(0,10))+' · '+safe(v.participant?.[0]?.individual?.display||'Care team')+'</small></div>','No encounter summaries were included.')+'</div>';}
  function communicationsPage(){
    const list=db.communications.filter(m=>(m.patientName+' '+m.message+' '+m.channel).toLowerCase().includes(query.toLowerCase()));
    const rows=list.map(m=>'<tr><td>'+person(patient(m.patientId).id?patient(m.patientId):{name:m.patientName},m.channel)+'</td><td>'+safe(m.destination)+'</td><td>'+safe(m.message)+'</td><td>'+badge(m.status)+'</td><td>'+date(m.scheduled.slice(0,10))+'</td><td>'+(m.status==='Queued'&&m.channel==='SMS'&&can('sms.send')?'<button class="text-action" data-action="sms-send" data-id="'+m.id+'">Send SMS</button>':'—')+'</td></tr>').join('');
    return heading('Patient reminders','Consent-checked SMS reminders using approved, non-clinical wording.',can('communications.write')?'add-message':'','Queue reminder')+caution()+(integ().sms==='stub'?testBanner('SMS','Messages are written to the send log as “not sent, test mode”. No SMS leaves the system.'):'')+'<div class="notice-panel"><span class="notice-icon">ⓘ</span><div><strong>Consent and content rules</strong><p>Only patients with recorded reminder consent and a phone number can receive messages. Templates never include diagnoses or results, and free-text reminders that appear to contain them are blocked.</p>'+(can('sms.send')?'<div class="share-actions"><button class="button small" data-action="sms-template">Send template SMS</button><button class="button small primary" data-action="sms-run-due">Send due reminders</button></div><span class="form-hint">Due reminders: tomorrow’s appointments, missed visits in the last 7 days, follow-ups and immunisations due in the next 3 days, and results validated in the last 3 days. Each is sent once.</span>':'')+'</div></div><section class="panel table-panel">'+panel(ic('message','panel-ic teal')+'Reminder queue',list.length+' items')+searchBox()+table(['PATIENT','DESTINATION','MESSAGE','STATUS','CREATED','ACTIONS'],rows)+moreButton('communications')+'</section>'+smsOutboxPanel();
  }
  function reportsPage(){
    const paid=db.invoices.filter(i=>i.status==='Paid').reduce((s,i)=>s+i.amount,0);
    const days=Array.from({length:7},(_,i)=>{const d=new Date();d.setDate(d.getDate()-6+i);return d.toISOString().slice(0,10);});
    const max=Math.max(1,...days.map(day=>db.appointments.filter(a=>a.date===day).length));
    const bars=days.map(day=>{const count=db.appointments.filter(a=>a.date===day).length;return '<div class="bar-group"><i style="height:'+Math.max(8,count/max*84)+'%"></i><span>'+new Intl.DateTimeFormat('en-KE',{weekday:'short'}).format(new Date(day+'T12:00:00'))+'</span><small>'+count+'</small></div>';}).join('');
    const q=db.quality;
    const quality=q?'<div class="report-stat-row quality-row"><div class="report-stat"><span>No-show rate · 30 days</span><strong>'+Number(q.noShowRate||0)+'%</strong><small>'+Number(q.noShows||0)+' of '+Number(q.appointments||0)+' appointments</small></div><div class="report-stat"><span>Average lab turnaround</span><strong>'+Number(q.averageLabHours||0)+' h</strong><small>Validated in last 30 days</small></div><div class="report-stat"><span>Overdue follow-ups</span><strong>'+Number(q.overdueCareGaps||0)+'</strong><small>Active care actions past due</small></div></div><section class="panel" style="margin-bottom:14px">'+panel('Work queue indicators','Current facility counts')+'<div style="padding:2px 17px 15px">'+[['Lab results awaiting review',q.unreviewedLabs],['Low-stock medicines',q.lowStock],['Reminders queued',q.queuedMessages]].map(x=>'<div class="setting-row"><div><strong>'+x[0]+'</strong><small>Current records</small></div><b>'+Number(x[1]||0)+'</b></div>').join('')+'</div></section>':'';
    return heading('Reports & analytics','Operational measures and recent activity from records visible to your account.')+caution()+quality+'<div class="report-stat-row"><div class="report-stat"><span>Patient records loaded</span><strong>'+db.patients.length+'</strong></div><div class="report-stat"><span>Paid invoices loaded</span><strong>'+money(paid)+'</strong></div><div class="report-stat"><span>Appointments loaded</span><strong>'+db.appointments.length+'</strong></div></div><div class="report-grid"><section class="panel">'+panel('Appointments','Scheduled visits over the last 7 days · loaded records')+'<div class="bar-chart">'+bars+'</div></section><section class="panel">'+panel('Service overview','Current loaded records')+'<div style="padding:2px 17px 15px">'+[['Patients',db.patients.length],['Encounters',db.visits.length],['Lab requests',db.labs.length],['Invoices',db.invoices.length]].map(x=>'<div class="setting-row"><div><strong>'+x[0]+'</strong><small>Visible to your role</small></div><b>'+x[1]+'</b></div>').join('')+'</div></section></div><div class="notice-panel" style="margin-top:14px"><span class="notice-icon">ⓘ</span><div><strong>Reporting note</strong><p>Activity charts use the records currently loaded for this account and may not include the full facility history.</p></div></div>';
  }
  function staffPage(){
    const list=db.staff.filter(s=>(s.name+' '+s.role+' '+s.department).toLowerCase().includes(query.toLowerCase()));
    const rows=list.map(s=>'<tr><td>'+person(s,s.id.slice(0,8))+'</td><td>'+safe(s.role)+'</td><td>'+safe(s.department)+'</td><td>'+safe(s.email)+'</td><td>'+badge(s.status)+'</td><td>'+(s.mfa?'On':'Off')+'</td><td>'+(s.id!==user.id?'<button class="text-action" data-action="staff-toggle" data-id="'+s.id+'">'+(s.status==='Active'?'Deactivate':'Activate')+'</button> · <button class="text-action" data-action="staff-password-reset" data-id="'+s.id+'">Reset password</button>'+(s.mfa?' · <button class="text-action" data-action="staff-mfa-reset" data-id="'+s.id+'">Reset two-step</button>':''):'Current user')+'</td></tr>').join('');
    return heading('Staff & access','Manage facility accounts and assigned roles.','add-staff','Add team member')+caution()+'<div class="notice-panel"><span class="notice-icon">♙</span><div><strong>Role-scoped access</strong><p>Permissions are enforced by the server. New team accounts must change their temporary password at first sign-in.</p></div></div><section class="panel table-panel">'+panel('Facility team',list.length+' accounts')+searchBox()+table(['TEAM MEMBER','ROLE','DEPARTMENT','EMAIL','STATUS','TWO-STEP','ACTIONS'],rows)+moreButton('staff')+'<div style="padding:12px 16px;border-top:1px solid #eef2f4"><button class="button small" data-action="audit-view">View audit trail</button></div></section>';
  }
  function settingsPage(){
    return heading('Account & settings','Manage your sign-in security and facility workspace.')+caution()+'<div class="settings-grid"><nav class="settings-nav" aria-label="Settings sections"><button class="'+(settingsTab==='account'?'active':'')+'" data-action="settings-tab" data-tab="account">Account</button>'+(can('integrations.manage')?'<button class="'+(settingsTab==='integrations'?'active':'')+'" data-action="settings-tab" data-tab="integrations">Integrations</button>':'')+'</nav>'+(settingsTab==='integrations'&&can('integrations.manage')?integrationsPanel():'<section class="panel settings-section"><h3>'+safe(user.name)+'</h3><p>'+safe(user.email)+' · '+safe(user.role)+'</p><div class="setting-row"><div><strong>Change password</strong><small>Use a unique password with at least 14 characters.</small></div><button class="button small" data-action="change-password">Change password</button></div>'+securitySettings()+'<div class="setting-row"><div><strong>Sign out</strong><small>End this browser session.</small></div><button class="button small" data-action="logout">Sign out</button></div><div class="muted-line"></div><h3>Preferences</h3><p>Saved on this device for your account.</p><div class="setting-row"><div><strong>Appearance</strong><small>Dark mode is easier on the eyes during night shifts.</small></div><button class="button small" data-action="theme-toggle">'+(pref('theme','light')==='dark'?'Use light mode':'Use dark mode')+'</button></div><div class="setting-row"><div><strong>Queue wait limits</strong><small>Wait times turn amber and then red after these many minutes.</small></div><form class="wait-form" id="waitForm"><label>Amber <input type="number" name="amber" min="1" max="600" value="'+waitLimits().amber+'"></label><label>Red <input type="number" name="red" min="2" max="600" value="'+waitLimits().red+'"></label><button class="button small primary" type="submit">Save</button></form></div><div class="setting-row"><div><strong>Clinical use reminder</strong><small>Show the reminder banner again on every page.</small></div><button class="button small" data-action="notice-show">Show reminder</button></div><div class="muted-line"></div><h3>Facility</h3><p>'+safe(db.facility.name)+' · Code '+safe(db.facility.code)+'</p>'+(can('queue.display.manage')?'<div class="muted-line"></div><h3>Integrations</h3><p>M-Pesa '+safe(integrationLabel(integ().mpesa).toLowerCase())+' · SMS '+safe(integrationLabel(integ().sms).toLowerCase())+'.'+(can('integrations.manage')?' <button class="link-button" data-action="settings-tab" data-tab="integrations">Manage keys</button>':'')+'</p>'+'<div class="setting-row"><div><strong>Waiting-room display</strong><small>'+(db.queueDisplayConfigured?'A display link is active. Creating a new link turns off the old one.':'Create a link to open on the waiting-room screen. It shows queue numbers only, never names.')+'</small></div><button class="button small" data-action="queue-token">'+(db.queueDisplayConfigured?'Replace display link':'Create display link')+'</button></div>':'')+'</section>')+'</div>';
  }
  // ---------- Integration keys (facility admin) ----------
  let settingsTab='account';
  let integSet={data:null,loading:false,error:'',msg:{},replacing:{}};
  async function loadIntegrationSettings(){integSet.loading=true;integSet.error='';try{integSet.data=await api('/api/integrations/settings');}catch(e){integSet.error=e.message;}integSet.loading=false;if(page==='settings')render();}
  const SOURCE_LABEL={app:'Saved in AFYACORE',env:'From server .env',default:'Default','':'Not set'};
  const modeLabel=m=>({stub:'Test mode',sandbox:'Sandbox',production:'Live',africastalking:'Live'}[m]||m);
  const sectionMode=(d,section)=>section==='sms'&&d.status.sms==='africastalking'&&((d.fields.AT_USERNAME||{}).value==='sandbox')?'Sandbox':modeLabel(d.status[section]);
  function integField(name,label,opts={}){
    const f=(integSet.data&&integSet.data.fields[name])||{};const id='if_'+name;
    const src='<span class="src-tag '+safe(f.source||'none')+'">'+safe(SOURCE_LABEL[f.source||''])+'</span>';
    if(f.secret){
      const has=f.set&&!f.unreadable,replacing=integSet.replacing[name]||!has;
      const saved=f.unreadable?'<span class="secret-saved warn">Saved value can’t be read with the current server key. Enter it again.</span>':has?'<span class="secret-saved">'+ic('shield')+'Saved · ends in '+safe(f.hint||'••••')+'</span>':'';
      return '<div class="form-field'+(opts.full?' full':'')+'"><label for="'+id+'">'+label+' '+src+'</label>'+saved+(replacing?'<input id="'+id+'" name="'+name+'" type="password" autocomplete="new-password" spellcheck="false" placeholder="'+(has?'Paste a new value to replace it':'Paste the '+safe(label.toLowerCase()))+'">':'')+'<div class="secret-actions">'+(has&&!integSet.replacing[name]?'<button type="button" class="text-action" data-action="integ-replace" data-name="'+name+'">Replace</button>':'')+(f.source==='app'?'<button type="button" class="text-action muted-action" data-action="integ-clear" data-name="'+name+'">Clear saved value</button>':'')+'</div></div>';
    }
    let input;
    if(opts.options)input='<select id="'+id+'" name="'+name+'">'+opts.options.map(o=>'<option value="'+o[0]+'"'+((f.value||opts.options[0][0])===o[0]?' selected':'')+'>'+o[1]+'</option>').join('')+'</select>';
    else input='<input id="'+id+'" name="'+name+'" type="'+(opts.type||'text')+'" value="'+safe(f.source==='default'?'':(f.value||''))+'" placeholder="'+safe(opts.placeholder||'')+'"'+(opts.inputmode?' inputmode="'+opts.inputmode+'"':'')+' spellcheck="false">';
    return '<div class="form-field'+(opts.full?' full':'')+'"><label for="'+id+'">'+label+' '+src+'</label>'+input+(opts.hint?'<span class="form-hint">'+opts.hint+'</span>':'')+(f.source==='app'&&!opts.options?'<div class="secret-actions"><button type="button" class="text-action muted-action" data-action="integ-clear" data-name="'+name+'">Clear saved value</button></div>':'')+'</div>';
  }
  function integMsg(section){const m=integSet.msg[section];if(!m)return '';return '<div class="integ-msg '+(m.ok?'ok':'bad')+'" role="status">'+ic(m.ok?'check':'alert')+'<span>'+safe(m.text)+(m.extra?'<br>'+safe(m.extra):'')+'</span></div>';}
  function integrationsPanel(){
    if(!integSet.data&&!integSet.loading&&!integSet.error)loadIntegrationSettings();
    const head='<section class="panel settings-section integrations-panel"><h3>Integrations</h3><p>Keys saved here override the server’s .env file for this facility and take effect immediately. Secret keys are encrypted before they are stored and are never shown again.</p>';
    if(integSet.error)return head+'<div class="form-error">'+safe(integSet.error)+'</div></section>';
    if(!integSet.data)return head+'<div class="drawer-empty">Loading integration settings…</div></section>';
    const d=integSet.data,st=d.status;
    const cb=location.origin+'/api/mpesa/callback',cbHttps=location.protocol==='https:'&&!/^(localhost|127\.0\.0\.1)$/.test(location.hostname);
    const enc=d.encryptionReady?'<div class="integ-note">'+ic('shield')+'<span>Secrets are encrypted with AES-256-GCM using a key '+safe(d.keySource)+'. '+(d.keySource.startsWith('derived')?'Changing AFYA_SECRET_KEY later means saved keys must be entered again.':'')+'</span></div>':'<div class="integ-note bad">'+ic('alert')+'<span><b>Secret keys can’t be saved yet.</b> Set AFYA_SECRETS_KEY in the server’s .env file (see .env.example for the command that generates one), then restart the app.</span></div>';
    const mpesa='<form class="integ-card" id="integ-mpesa" data-section="mpesa" autocomplete="off"><header><div><h4>'+ic('phone')+'M-Pesa · Safaricom Daraja</h4><small>STK push payment prompts on invoices.</small></div><span class="mode-pill '+safe(st.mpesa)+'">'+modeLabel(st.mpesa)+'</span></header><div class="form-grid">'+
      integField('MPESA_ENV','Environment',{options:[['sandbox','Sandbox (testing)'],['production','Production (live money)']]})+
      integField('MPESA_SHORTCODE','Shortcode',{placeholder:'e.g. 174379',inputmode:'numeric',hint:'Paybill or till number registered for Lipa na M-Pesa Online.'})+
      integField('MPESA_CONSUMER_KEY','Consumer key')+integField('MPESA_CONSUMER_SECRET','Consumer secret')+
      integField('MPESA_PASSKEY','Passkey',{full:true})+
      integField('MPESA_CALLBACK_URL','Callback URL',{full:true,type:'url',placeholder:cb,hint:'Daraja needs a public https:// address it can reach. AFYACORE adds a secret path segment automatically, so enter only the base, e.g. '+safe(cb)+'.'+(cbHttps?'':' This browser is on a local address, so replace it with your public domain.')})+
      '</div>'+(cbHttps&&!(d.fields.MPESA_CALLBACK_URL||{}).value?'<button type="button" class="text-action" data-action="integ-suggest-callback">Use '+safe(cb)+'</button>':'')+integMsg('mpesa')+
      '<div class="integ-actions"><button type="button" class="button small" data-action="integ-test" data-section="mpesa">Test connection</button><button type="submit" class="button small primary">Save M-Pesa settings</button></div><p class="form-hint">Leave a key blank to keep the saved one. Test connection requests a Daraja access token; it does not move money.</p></form>';
    const sms='<form class="integ-card" id="integ-sms" data-section="sms" autocomplete="off"><header><div><h4>'+ic('send')+'SMS · Africa’s Talking</h4><small>Reminders and recall messages.</small></div><span class="mode-pill '+safe(sectionMode(d,'sms')==='Sandbox'?'sandbox':st.sms)+'">'+sectionMode(d,'sms')+'</span></header><div class="form-grid">'+
      integField('SMS_PROVIDER','Provider',{options:[['stub','Test mode (nothing is sent)'],['africastalking','Africa’s Talking']]})+
      integField('AT_USERNAME','Username',{placeholder:'sandbox',hint:'Use “sandbox” with a sandbox API key.'})+
      integField('AT_API_KEY','API key')+
      integField('AT_SENDER_ID','Sender ID (optional)',{placeholder:'Leave empty for the shared short code',hint:'Only an approved sender ID will work.'})+
      '<div class="form-field full"><label for="integTestPhone">Send a test SMS to (optional)</label><input id="integTestPhone" name="test_phone" type="tel" placeholder="2547XXXXXXXX" inputmode="tel"><span class="form-hint">Used only by Test connection. The message contains no patient information.</span></div>'+
      '</div>'+integMsg('sms')+'<div class="integ-actions"><button type="button" class="button small" data-action="integ-test" data-section="sms">Test connection</button><button type="submit" class="button small primary">Save SMS settings</button></div><p class="form-hint">Leave the API key blank to keep the saved one.</p></form>';
    return head+enc+mpesa+sms+'<div class="setting-row"><div><strong>SHA eligibility checks</strong><small>No SHA connection is available. Staff record the result of their own verification.</small></div>'+badge('Manual verification')+'</div></section>';
  }
  async function saveIntegrations(form){
    const section=form.dataset.section,values={};
    for(const el of form.querySelectorAll('[name]')){if(el.name==='test_phone')continue;const f=integSet.data.fields[el.name]||{},v=el.value.trim();if(!f.secret&&v===(f.value||''))continue;values[el.name]=v;}
    const btn=form.querySelector('[type=submit]');btn.disabled=true;
    try{const r=await api('/api/integrations/settings','PATCH',{section,values});integSet.data=r;integSet.replacing={};integSet.msg[section]={ok:true,text:r.changed.length?'Saved. '+r.changed.length+' setting'+(r.changed.length>1?'s':'')+' updated. Now in '+sectionMode(r,section).toLowerCase()+(sectionMode(r,section)==='Test mode'?'.':' mode.'):'Nothing changed.'};db.integrations=r.status;}
    catch(e){integSet.msg[section]={ok:false,text:e.message};}
    btn.disabled=false;render();
  }
  // ---------- Kenya operations: queue, M-Pesa, SHA claims, SMS, stock, MOH, MCH ----------
  const TRIAGE_RANK={Emergency:0,Urgent:1,Routine:2};
  const triageTag=a=>a.triage_level?'<span class="triage-tag '+safe(a.triage_level.toLowerCase())+'">'+safe(a.triage_level)+'</span>':'';
  const queueTag=a=>a.queue_number&&a.queue_date===nowDate()?'<span class="queue-no" title="Queue number">#'+safe(a.queue_number)+'</span>':'';
  const queueSort=(a,b)=>(TRIAGE_RANK[a.triage_level]??2)-(TRIAGE_RANK[b.triage_level]??2)||(a.checked_in_at||a.date+'T'+a.time).localeCompare(b.checked_in_at||b.date+'T'+b.time);
  const integ=()=>db.integrations||{mpesa:'stub',sms:'stub',shaEligibility:'manual'};
  const testBanner=(what,text)=>'<div class="test-mode-banner" role="note">'+ic('info')+'<span><b>'+what+' · test mode.</b> '+text+'</span></div>';
  const invoiceStatus=i=>i.status==='Pending'&&i.amountPaid>0?'Part-paid':i.status;
  const download=(name,mime,content)=>{const blob=new Blob([content],{type:mime});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);};
  const csvCell=v=>{let t=String(v??'');if(/^[=+\-@]/.test(t))t="'"+t;return '"'+t.replace(/"/g,'""')+'"';};
  const in90=()=>{const d=new Date();d.setDate(d.getDate()+90);return d.toISOString().slice(0,10);};
  function stockAlerts(){
    const today=nowDate(),soon=in90(),b=db.batches||[];
    return {expired:b.filter(x=>x.expiry&&x.expiry<today),expiring:b.filter(x=>x.expiry&&x.expiry>=today&&x.expiry<=soon),low:db.medicines.filter(m=>m.stock<=m.reorder)};
  }
  function operationsTiles(){
    const tiles=[];
    const tile=(pg,kicker,n,label,icon,tone)=>'<button class="pulse-card ops-card '+(n?tone:'')+'" data-page="'+pg+'"><span class="pulse-kicker">'+ic(icon)+kicker+'</span><strong data-count="'+n+'">'+n+'</strong><small>'+label+'</small></button>';
    if(permissions.routes.includes('stock')){const s=stockAlerts();tiles.push(tile('stock','EXPIRED STOCK',s.expired.length,'Batches past expiry · remove from shelves','alert','danger'),tile('stock','EXPIRING ≤ 90 DAYS',s.expiring.length,'Batches to use first or return','clock','warn'),tile('stock','LOW STOCK',s.low.length,'Items at or below threshold','pill','warn'));}
    if(permissions.routes.includes('claims')){const c=db.claims||[];tiles.push(tile('claims','SHA CLAIMS',c.filter(x=>x.status==='Submitted').length,'Submitted · awaiting decision','file',''),tile('claims','REJECTED CLAIMS',c.filter(x=>x.status==='Rejected').length,'Need correction and resubmission','alert','danger'));}
    if(!tiles.length)return '';
    return '<section class="mesh-pulse ops-pulse"><div class="mesh-pulse-head"><div><div class="eyebrow">OPERATIONS ALERTS</div><h2>Stock and claims</h2><p>Items that need action today.</p></div></div><div class="pulse-grid">'+tiles.join('')+'</div></section>';
  }
  // --- SHA claims ---
  let claimFilter={status:'All',from:'',to:''};
  function claimsPage(){
    const all=db.claims||[];
    const list=all.filter(c=>(claimFilter.status==='All'||c.status===claimFilter.status)&&(!claimFilter.from||c.created>=claimFilter.from)&&(!claimFilter.to||c.created<=claimFilter.to)&&(c.patientName+' '+c.claimNumber+' '+c.icd10+' '+c.diagnosis).toLowerCase().includes(query.toLowerCase()));
    const sum=(arr,k)=>arr.reduce((s,c)=>s+(Number(c[k])||0),0);
    const by=s=>list.filter(c=>c.status===s);
    const actions=c=>{const b=(st,label,cls='')=>'<button class="text-action '+cls+'" data-action="claim-status" data-status="'+st+'" data-id="'+c.id+'">'+label+'</button>';const out=[];if(can('claims.write')){if(c.status==='Draft')out.push(b('Submitted','Mark submitted'));if(c.status==='Submitted')out.push(b('Approved','Approved'),b('Rejected','Rejected','muted-action'));if(c.status==='Approved')out.push(b('Paid','Record payment'));if(c.status==='Rejected')out.push(b('Draft','Reopen as draft'));}out.push('<button class="text-action muted-action" data-action="claim-export" data-format="json" data-id="'+c.id+'">JSON</button><button class="text-action muted-action" data-action="claim-export" data-format="csv" data-id="'+c.id+'">CSV</button>');return out.join(' ');};
    const rows=list.map(c=>'<tr><td><strong>'+safe(c.claimNumber)+'</strong><small class="subtle" style="display:block;margin-top:4px">'+date(c.created)+'</small></td><td>'+person({name:c.patientName},c.patientNumber+(c.memberNumber?' · SHA '+c.memberNumber:' · no SHA number'))+'</td><td><span class="code-chip">'+safe(c.icd10)+'</span> '+safe(c.diagnosis)+'<small class="subtle" style="display:block;margin-top:4px">'+c.services.map(s=>safe(s.description)).join(' · ')+'</small></td><td><strong>'+money(c.amount)+'</strong>'+(c.paidAmount!=null?'<small class="subtle" style="display:block">Paid '+money(c.paidAmount)+'</small>':'')+'</td><td>'+badge(c.status)+(c.rejectionReason?'<small class="safety-warning">'+safe(c.rejectionReason)+'</small>':'')+'</td><td>'+actions(c)+'</td></tr>').join('');
    const opt=(v,cur)=>'<option'+(v===cur?' selected':'')+'>'+v+'</option>';
    const filters='<form class="claim-filters" id="claimFilters"><label>Status <select name="status">'+['All','Draft','Submitted','Approved','Rejected','Paid'].map(s=>opt(s,claimFilter.status)).join('')+'</select></label><label>From <input type="date" name="from" value="'+safe(claimFilter.from)+'"></label><label>To <input type="date" name="to" value="'+safe(claimFilter.to)+'"></label><button class="button small" type="submit">Apply</button></form>';
    return heading('SHA claims','Prepare claims from visits and track each one from draft to payment.',can('claims.write')?'claim-new':'','New claim')+caution()+
      '<div class="notice-panel"><span class="notice-icon">ⓘ</span><div><strong>Claims workspace</strong><p>Claims are prepared here and submitted through your facility’s SHA channel. Eligibility checks are recorded manually because no SHA connection is configured. AFYACORE is not an SHA-certified system.</p></div></div>'+
      '<div class="detail-cards claim-totals"><div class="info-card"><span>Claimed · filtered</span><strong>'+money(sum(list,'amount'))+'</strong><small>'+list.length+' claims</small></div><div class="info-card"><span>Awaiting decision</span><strong>'+money(sum(by('Submitted'),'amount'))+'</strong><small>'+by('Submitted').length+' submitted</small></div><div class="info-card"><span>Approved, unpaid</span><strong>'+money(sum(by('Approved'),'amount'))+'</strong><small>'+by('Approved').length+' approved</small></div><div class="info-card"><span>Paid</span><strong>'+money(sum(by('Paid'),'paidAmount'))+'</strong><small>'+by('Rejected').length+' rejected</small></div></div>'+
      '<section class="panel table-panel">'+panel(ic('file','panel-ic violet')+'Claims',list.length+' of '+all.length+' claims')+filters+searchBox()+table(['CLAIM','PATIENT','DIAGNOSIS / SERVICES','AMOUNT','STATUS','ACTIONS'],rows)+moreButton('claims')+'</section>';
  }
  // --- Stock & expiry ---
  let stockMovements=null;
  function stockPage(){
    const s=stockAlerts(),today=nowDate(),soon=in90();
    const list=(db.batches||[]).filter(b=>(b.medicine+' '+b.batch).toLowerCase().includes(query.toLowerCase()));
    const state=b=>!b.expiry?'No expiry recorded':b.expiry<today?'Expired':b.expiry<=soon?'Expiring soon':'In date';
    const rows=list.map(b=>'<tr><td><strong>'+safe(b.medicine)+'</strong><small class="subtle" style="display:block;margin-top:4px">Received '+date(b.received)+'</small></td><td><span class="code-chip">'+safe(b.batch)+'</span></td><td>'+date(b.expiry)+'</td><td><strong>'+b.quantity+'</strong> '+safe(b.unit)+'</td><td>'+(b.unitCost?money(b.unitCost):'—')+'</td><td>'+badge(state(b))+'</td><td>'+(can('pharmacy.adjust')?'<button class="text-action muted-action" data-action="batch-remove" data-id="'+b.medicineId+'" data-batch="'+b.id+'">Remove</button>':'—')+'</td></tr>').join('');
    const medRows=db.medicines.map(m=>'<tr><td><strong>'+safe(m.name)+'</strong></td><td><strong>'+m.stock+'</strong> '+safe(m.unit)+'</td><td>'+m.reorder+'</td><td>'+date(m.expiry)+'</td><td>'+badge(m.stock<=m.reorder?'Low stock':'In stock')+'</td><td>'+(can('pharmacy.write')?'<button class="text-action" data-action="batch-receive" data-id="'+m.id+'">Receive batch</button> <button class="text-action muted-action" data-action="reorder-edit" data-id="'+m.id+'">Threshold</button>':'')+(can('pharmacy.adjust')?' <button class="text-action muted-action" data-action="adjust-stock" data-id="'+m.id+'">Adjust</button>':'')+'</td></tr>').join('');
    const moves=stockMovements?stockMovements.map(x=>'<div class="setting-row"><div><strong>'+safe(x.medicine)+(x.batch?' · '+safe(x.batch):'')+'</strong><small>'+new Date(x.when).toLocaleString('en-KE')+' · '+safe(x.reason)+'</small></div><b class="'+(x.delta<0?'neg':'pos')+'">'+(x.delta>0?'+':'')+x.delta+'</b></div>').join('')||'<div class="drawer-empty">No stock movements yet.</div>':'<div class="drawer-empty">Loading movements…</div>';
    return heading('Stock & expiry','Batches are dispensed first-expiring-first-out. Expired batches are never dispensed.',can('pharmacy.write')?'add-medicine':'','Add item')+caution()+
      '<div class="detail-cards"><div class="info-card alert-danger"><span>Expired batches</span><strong>'+s.expired.length+'</strong><small>Quarantine and remove</small></div><div class="info-card alert-warn"><span>Expiring within 90 days</span><strong>'+s.expiring.length+'</strong><small>Use first or return</small></div><div class="info-card"><span>Low-stock items</span><strong>'+s.low.length+'</strong><small>At or below threshold</small></div></div>'+
      '<section class="panel table-panel">'+panel(ic('pill','panel-ic teal')+'Items and thresholds',db.medicines.length+' items')+table(['ITEM','ON HAND','THRESHOLD','NEXT EXPIRY','STATUS','ACTIONS'],medRows)+moreButton('medicines')+'</section>'+
      '<section class="panel table-panel" style="margin-top:14px">'+panel(ic('clock','panel-ic amber')+'Batches · FEFO order',list.length+' batches with stock')+searchBox()+table(['ITEM','BATCH','EXPIRY','QUANTITY','UNIT COST','STATUS','ACTIONS'],rows)+moreButton('batches')+'</section>'+
      '<section class="panel" style="margin-top:14px">'+panel('Recent stock movements','Last 100 receipts, dispenses and adjustments')+'<div style="padding:2px 17px 15px">'+moves+'</div></section>';
  }
  // --- MOH reports ---
  let moh={year:new Date().getFullYear(),month:new Date().getMonth()+1,data:null,loading:false,error:''};
  async function loadMoh(){moh.loading=true;moh.error='';if(page==='moh')render();try{moh.data=await api('/api/moh?year='+moh.year+'&month='+moh.month);}catch(e){moh.error=e.message;moh.data=null;}moh.loading=false;if(page==='moh')render();}
  function mohCsv(kind){
    const d=moh.data;if(!d)return;const p=d.period,tag=p.year+'-'+String(p.month).padStart(2,'0');let rows;
    if(kind==='705A')rows=[['Diagnosis','Male','Female','Other','Total'],...d.moh705A.rows.map(r=>[r.diagnosis,r.male,r.female,r.other,r.total]),['TOTAL','','','',d.moh705A.total]];
    else if(kind==='705B')rows=[['Diagnosis','Age 5-59','Age 60+','Total'],...d.moh705B.rows.map(r=>[r.diagnosis,r.age5to59,r.age60plus,r.total]),['TOTAL','','',d.moh705B.total]];
    else rows=[['Indicator','Count'],...Object.entries(MOH717_LABELS).map(([k,l])=>[l,d.moh717[k]??0])];
    download('MOH'+kind+'_'+tag+'.csv','text/csv',rows.map(r=>r.map(csvCell).join(',')).join('\r\n')+'\r\n');
  }
  const MOH717_LABELS={visits:'Outpatient visits (all)',under5New:'Under 5 · new visits',under5Revisit:'Under 5 · revisits',over5New:'5 years and over · new visits',over5Revisit:'5 years and over · revisits',ageNotRecorded:'Visits without date of birth',labTestsRequested:'Laboratory tests requested',labTestsValidated:'Laboratory tests validated',prescriptionsWritten:'Prescriptions written',prescriptionsDispensed:'Prescriptions dispensed',ancContacts:'ANC contacts',immunisationsGiven:'Immunisation doses given',growthMeasurements:'Growth monitoring measurements'};
  function mohPage(){
    const months=['January','February','March','April','May','June','July','August','September','October','November','December'];
    const years=Array.from({length:6},(_,i)=>new Date().getFullYear()-i);
    const picker='<form class="moh-picker no-print" id="mohPicker"><label>Month <select name="month">'+months.map((m,i)=>'<option value="'+(i+1)+'"'+(i+1===moh.month?' selected':'')+'>'+m+'</option>').join('')+'</select></label><label>Year <select name="year">'+years.map(y=>'<option'+(y===moh.year?' selected':'')+'>'+y+'</option>').join('')+'</select></label><button class="button small primary" type="submit">Generate</button>'+(moh.data?'<button class="button small" type="button" data-action="moh-print">Print view</button>':'')+'</form>';
    const d=moh.data;
    let body='';
    if(moh.loading)body='<div class="drawer-empty">Generating report…</div>';
    else if(moh.error)body='<div class="form-error">'+safe(moh.error)+'</div>';
    else if(d){
      const csv=k=>'<button class="button small no-print" data-action="moh-csv" data-kind="'+k+'">Download CSV</button>';
      const a=d.moh705A.rows.map(r=>'<tr><td>'+safe(r.diagnosis)+'</td><td>'+r.male+'</td><td>'+r.female+'</td><td>'+r.other+'</td><td><strong>'+r.total+'</strong></td></tr>').join('');
      const b=d.moh705B.rows.map(r=>'<tr><td>'+safe(r.diagnosis)+'</td><td>'+r.age5to59+'</td><td>'+r.age60plus+'</td><td><strong>'+r.total+'</strong></td></tr>').join('');
      const w=Object.entries(MOH717_LABELS).map(([k,l])=>'<tr><td>'+l+'</td><td><strong>'+Number(d.moh717[k]||0)+'</strong></td></tr>').join('');
      body='<div class="print-only print-title"><h1>'+safe(db.facility.name)+' · '+months[d.period.month-1]+' '+d.period.year+'</h1><p>'+safe(d.note)+'</p></div>'+
        '<section class="panel table-panel moh-section">'+panel(ic('chart','panel-ic teal')+'MOH 705A style · Outpatient morbidity, under 5 years',d.moh705A.total+' diagnoses recorded')+'<div class="moh-actions">'+csv('705A')+'</div>'+table(['DIAGNOSIS','MALE','FEMALE','OTHER','TOTAL'],a)+'</section>'+
        '<section class="panel table-panel moh-section">'+panel(ic('chart','panel-ic blue')+'MOH 705B style · Outpatient morbidity, 5 years and over',d.moh705B.total+' diagnoses recorded')+'<div class="moh-actions">'+csv('705B')+'</div>'+table(['DIAGNOSIS','AGE 5–59','AGE 60+','TOTAL'],b)+'</section>'+
        '<section class="panel table-panel moh-section">'+panel(ic('chart','panel-ic violet')+'MOH 717 style · Service workload',months[d.period.month-1]+' '+d.period.year)+'<div class="moh-actions">'+csv('717')+'</div>'+table(['INDICATOR','COUNT'],w)+'</section>'+
        (d.ageNotRecorded?'<div class="notice-panel"><span class="notice-icon">!</span><div><strong>'+d.ageNotRecorded+' visit'+(d.ageNotRecorded>1?'s':'')+' left out of 705A/705B</strong><p>These patients have no date of birth recorded, so their age group is unknown.</p></div></div>':'');
    }
    return heading('MOH reports','Monthly outpatient morbidity and workload summaries computed from facility records.')+caution()+
      '<div class="notice-panel no-print"><span class="notice-icon">ⓘ</span><div><strong>For entry into KHIS</strong><p>These summaries follow the MOH 705A, 705B and 717 layouts and are computed from AFYACORE records. Check them against your registers before entering them into KHIS. Diagnoses are grouped by the text clinicians recorded.</p></div></div>'+
      '<section class="panel no-print" style="margin-bottom:14px">'+panel('Reporting period','Choose a month and generate')+'<div style="padding:4px 17px 16px">'+picker+'</div></section>'+body;
  }
  // --- Maternal & child health ---
  let mch={data:null,error:''};
  async function loadMch(){try{mch.data=await api('/api/mch/overview');mch.error='';}catch(e){mch.error=e.message;}if(page==='mch')render();}
  function mchPage(){
    const d=mch.data;
    const ancRows=d?d.anc.map(a=>'<tr><td>'+person({name:a.patientName},a.patientNumber)+'</td><td>'+a.gestationWeeks+' wk</td><td>'+date(a.edd)+'</td><td>'+a.contactsDone+' of 8</td><td>'+(a.next?'Contact '+a.next.contact+' · '+date(a.next.due)+' '+badge(a.next.status):'All contacts done')+'</td><td><button class="text-action" data-action="mch-open" data-id="'+a.patientId+'">Open</button></td></tr>').join(''):'';
    const childRows=d?d.children.map(c=>'<tr><td>'+person({name:c.patientName},c.patientNumber+' · '+c.sex)+'</td><td>'+date(c.dob)+'</td><td>'+c.given+' given</td><td>'+(c.overdue?'<span class="status overdue">'+c.overdue+' overdue</span> ':'')+(c.due?'<span class="status due">'+c.due+' due</span>':'')+(!c.overdue&&!c.due?'—':'')+'</td><td>'+(c.next?safe(c.next.label)+' · '+date(c.next.due):'Schedule complete')+'</td><td><button class="text-action" data-action="mch-open" data-id="'+c.patientId+'">Open</button></td></tr>').join(''):'';
    return heading('Mother & child health','Antenatal contacts, growth monitoring and routine immunisations.')+caution()+
      (mch.error?'<div class="form-error">'+safe(mch.error)+'</div>':'')+
      '<div class="detail-cards"><div class="info-card"><span>Active pregnancies</span><strong>'+(d?d.anc.length:'…')+'</strong><small>With an ANC profile</small></div><div class="info-card alert-warn"><span>ANC contacts overdue</span><strong>'+(d?d.anc.reduce((s,a)=>s+a.overdue,0):'…')+'</strong><small>WHO 8-contact model</small></div><div class="info-card alert-danger"><span>Children with overdue doses</span><strong>'+(d?d.children.filter(c=>c.overdue).length:'…')+'</strong><small>Under 5 years</small></div></div>'+
      '<section class="panel table-panel">'+panel(ic('heart','panel-ic violet')+'Antenatal care','Open a patient to record a contact. To start a profile, open the patient and choose Mother &amp; child.')+table(['MOTHER','GESTATION','EDD','CONTACTS','NEXT CONTACT','ACTIONS'],ancRows)+'</section>'+
      '<section class="panel table-panel" style="margin-top:14px">'+panel(ic('shield','panel-ic teal')+'Child immunisations · under 5',d?d.children.length+' children':'Loading…')+table(['CHILD','DATE OF BIRTH','DOSES','STATUS','NEXT DOSE','ACTIONS'],childRows)+'</section>'+
      '<p class="form-hint" style="margin-top:12px">'+safe(d?d.scheduleNote:'')+'</p>';
  }
  // Approximate WHO weight-for-age reference points (kg) by month for screening display only.
  const WFA={Male:{m:[0,6,12,24,36,48,60],median:[3.3,7.9,9.6,12.2,14.3,16.3,18.3],sd2:[2.5,6.4,7.7,9.7,11.3,12.7,14.1],sd3:[2.1,5.7,6.9,8.6,10.0,11.2,12.4]},Female:{m:[0,6,12,24,36,48,60],median:[3.2,7.3,8.9,11.5,13.9,16.1,18.2],sd2:[2.4,5.7,7.0,9.0,10.8,12.3,13.7],sd3:[2.0,5.1,6.3,8.1,9.6,10.9,12.1]}};
  function growthChart(m){
    const ref=WFA[m.sex]||WFA.Female,W=520,H=240,pad=34,maxM=60,maxKg=24;
    const x=mo=>pad+(Math.min(maxM,Math.max(0,mo))/maxM)*(W-pad-10),y=kg=>H-pad-(Math.min(maxKg,Math.max(0,kg))/maxKg)*(H-pad-10);
    const line=(arr,cls)=>'<polyline class="'+cls+'" points="'+ref.m.map((mo,i)=>x(mo)+','+y(arr[i])).join(' ')+'"/>';
    const dob=m.dob?new Date(m.dob+'T12:00:00'):null,ageM=g=>dob?(new Date(g.date+'T12:00:00')-dob)/(30.4375*864e5):null;
    const pts=m.growth.map(g=>({...g,ageMonths:ageM(g)})).filter(g=>g.weight!=null&&g.ageMonths!=null&&g.ageMonths>=0&&g.ageMonths<=60);
    const grid=[0,12,24,36,48,60].map(mo=>'<line class="grid" x1="'+x(mo)+'" y1="'+y(0)+'" x2="'+x(mo)+'" y2="'+y(maxKg)+'"/><text x="'+x(mo)+'" y="'+(H-pad+16)+'" text-anchor="middle">'+mo+'m</text>').join('')+[0,6,12,18,24].map(kg=>'<line class="grid" x1="'+x(0)+'" y1="'+y(kg)+'" x2="'+x(maxM)+'" y2="'+y(kg)+'"/><text x="'+(pad-6)+'" y="'+(y(kg)+4)+'" text-anchor="end">'+kg+'</text>').join('');
    const child=pts.length?'<polyline class="child" points="'+pts.map(g=>x(g.ageMonths)+','+y(g.weight)).join(' ')+'"/>'+pts.map(g=>'<circle class="child-pt" cx="'+x(g.ageMonths)+'" cy="'+y(g.weight)+'" r="4"><title>'+safe(g.date+' · '+g.weight+' kg')+'</title></circle>').join(''):'';
    return '<figure class="growth-chart"><svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Weight-for-age chart">'+grid+line(ref.sd3,'ref sd3')+line(ref.sd2,'ref sd2')+line(ref.median,'ref median')+child+'</svg><figcaption><span class="lg median">Median</span><span class="lg sd2">−2 SD</span><span class="lg sd3">−3 SD</span><span class="lg child">This child</span><br>Reference lines are approximate WHO weight-for-age values for screening display only. Use the official growth chart for clinical decisions.</figcaption></figure>';
  }
  let mchPatientId='';
  async function openMch(pid){
    mchPatientId=pid;
    let m;try{m=await api('/api/mch/patients/'+pid);}catch(e){toast(e.message);return;}mchCurrent=m;
    const p=patient(pid),w=can('mch.write');
    const anc=m.anc&&m.anc.status==='Active'?'<div class="mch-anc"><div class="setting-row"><div><strong>EDD '+date(m.anc.edd)+'</strong><small>LMP '+date(m.anc.lmp)+' · '+m.anc.gestationWeeks+' weeks · G'+m.anc.gravida+' P'+m.anc.parity+'</small></div>'+(w?'<span><button class="button small" data-action="anc-edit" data-id="'+pid+'">Edit</button> <button class="button small" data-action="anc-close" data-id="'+m.anc.id+'">Mark delivered</button></span>':'')+'</div><div class="schedule-grid">'+m.anc.schedule.map(s=>'<div class="schedule-item '+s.status.toLowerCase()+'"><span>Contact '+s.contact+' · '+s.weeks+' wk</span><strong>'+date(s.status==='Done'?s.visitDate:s.due)+'</strong>'+badge(s.status)+(w&&s.status!=='Done'?'<button class="text-action" data-action="anc-contact" data-id="'+m.anc.id+'" data-n="'+s.contact+'">Record visit</button>':'')+'</div>').join('')+'</div></div>':(w?'<div class="drawer-empty">No active ANC profile. <button class="button small" data-action="anc-edit" data-id="'+pid+'">Start ANC profile</button></div>':'<div class="drawer-empty">No active ANC profile.</div>');
    const isChild=m.ageMonths!=null&&m.ageMonths<60;
    const growthRows=m.growth.slice(-6).reverse().map(g=>'<div class="setting-row"><div><strong>'+date(g.date)+'</strong><small>'+[g.weight!=null?g.weight+' kg':'',g.height!=null?g.height+' cm':'',g.muac!=null?'MUAC '+g.muac+' cm':''].filter(Boolean).join(' · ')+'</small></div>'+(g.muac!=null&&g.muac<11.5&&isChild?badge('MUAC low · review'):'')+'</div>').join('');
    const imm=m.immunisations.length?'<div class="schedule-grid">'+m.immunisations.map(s=>'<div class="schedule-item '+s.status.toLowerCase()+'"><span>'+safe(s.label)+'</span><strong>'+date(s.status==='Given'?s.givenOn:s.due)+'</strong>'+badge(s.status)+(w&&s.status!=='Given'?'<button class="text-action" data-action="imm-give" data-id="'+pid+'" data-code="'+s.code+'">Record dose</button>':'')+'</div>').join('')+'</div>':'<div class="drawer-empty">Add a date of birth to see the immunisation schedule.</div>';
    $('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal mch-modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Mother &amp; child · '+safe(p.name)+'</h2><p>'+safe(p.patient_number||'')+(m.dob?' · born '+date(m.dob):'')+(m.ageMonths!=null?' · '+(m.ageMonths<24?m.ageMonths+' months':Math.floor(m.ageMonths/12)+' years'):'')+'</p></div><button class="modal-close" data-action="modal-close" aria-label="Close">×</button></header><div class="modal-body">'+
      (m.sex!=='Male'&&(m.ageMonths==null||m.ageMonths>=120)?'<section class="drawer-section"><h3>Antenatal care · WHO 8-contact schedule</h3>'+anc+'</section>':'')+
      (isChild||m.growth.length?'<section class="drawer-section"><h3>Growth monitoring</h3>'+(w?'<button class="button small" data-action="growth-add" data-id="'+pid+'">Add measurement</button>':'')+growthChart(m)+(growthRows||'<div class="drawer-empty">No measurements yet.</div>')+'</section>':'')+
      (isChild?'<section class="drawer-section"><h3>Immunisations · Kenya KEPI routine schedule</h3>'+imm+'<p class="form-hint">Confirm doses against the child health booklet and the current Ministry of Health schedule.</p></section>':'')+
      (!isChild&&(m.sex==='Male'||(m.ageMonths!=null&&m.ageMonths<120))&&!m.growth.length?'<div class="drawer-empty">Maternal and child records apply to pregnant patients and children under 5. Add a date of birth if it is missing.</div>':'')+
      '<div class="modal-actions"><button class="button" data-action="modal-close">Close</button></div></div></section></div>';
  }
  // --- Offline queue (IndexedDB) ---
  const OFFLINE_TYPES=['patient','visit','checkin'];
  const IDB={db:null,open(){if(this.db)return Promise.resolve(this.db);return new Promise((res,rej)=>{if(!('indexedDB' in window))return rej(new Error('IndexedDB unavailable'));const r=indexedDB.open('afycore-offline',1);r.onupgradeneeded=()=>{const d=r.result;if(!d.objectStoreNames.contains('queue'))d.createObjectStore('queue',{keyPath:'id'});if(!d.objectStoreNames.contains('cache'))d.createObjectStore('cache');};r.onsuccess=()=>{this.db=r.result;res(this.db);};r.onerror=()=>rej(r.error);});},
    async tx(store,mode,fn){const d=await this.open();return new Promise((res,rej)=>{const t=d.transaction(store,mode),s=t.objectStore(store);const out=fn(s);t.oncomplete=()=>res(out&&out.result!==undefined?out.result:out);t.onerror=()=>rej(t.error);});},
    put(item){return this.tx('queue','readwrite',s=>s.put(item));},
    del(id){return this.tx('queue','readwrite',s=>s.delete(id));},
    async all(){const d=await this.open();return new Promise((res,rej)=>{const r=d.transaction('queue').objectStore('queue').getAll();r.onsuccess=()=>res(r.result.sort((a,b)=>a.created-b.created));r.onerror=()=>rej(r.error);});},
    setCache(k,v){return this.tx('cache','readwrite',s=>s.put(v,k));},
    async getCache(k){const d=await this.open();return new Promise((res,rej)=>{const r=d.transaction('cache').objectStore('cache').get(k);r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error);});},
    clearCache(){return this.tx('cache','readwrite',s=>s.clear());}};
  let offline={items:[],syncing:false,usingCache:false,unreachable:false};
  const newKey=()=>crypto.randomUUID?crypto.randomUUID():'10000000-1000-4000-8000-100000000000'.replace(/[018]/g,c=>(c^crypto.getRandomValues(new Uint8Array(1))[0]&15>>c/4).toString(16));
  async function refreshOfflineState(){try{offline.items=await IDB.all();}catch{offline.items=[];}drawOfflineIndicator();}
  function drawOfflineIndicator(){
    let el=$('#offlineIndicator');
    if(!el){const bar=document.querySelector('.topbar');if(!bar)return;el=document.createElement('button');el.id='offlineIndicator';el.type='button';el.className='offline-indicator';el.dataset.action='offline-view';bar.append(el);}
    const waiting=offline.items.filter(i=>!i.error).length,failed=offline.items.filter(i=>i.error).length,off=!navigator.onLine||offline.usingCache||offline.unreachable;
    el.hidden=!off&&!waiting&&!failed;
    el.className='offline-indicator'+(failed?' failed':off?' off':' syncing');
    el.innerHTML='<i aria-hidden="true"></i><span>'+(off?'Offline':'Online')+(waiting?' · '+waiting+' waiting to sync':'')+(failed?' · '+failed+' need attention':'')+(offline.syncing?' · syncing…':'')+'</span>';
    el.setAttribute('aria-label',el.textContent);
  }
  async function queueOffline(type,path,method,body,label){
    const item={id:newKey(),type,path,method,body,label,created:Date.now(),error:''};
    await IDB.put(item);await refreshOfflineState();
    toast('Saved offline. It will sync when the connection returns.');
  }
  async function syncOffline(){
    if(offline.syncing||!navigator.onLine||!user)return;
    const items=(await IDB.all().catch(()=>[])).filter(i=>!i.error);if(!items.length){await refreshOfflineState();return;}
    offline.syncing=true;drawOfflineIndicator();let done=0;
    try{
      const session=await api('/api/session');csrf=session.csrfToken;if(!session.user){offline.syncing=false;drawOfflineIndicator();return;}
      for(const item of items){
        try{await api(item.path,item.method,item.body,item.id);await IDB.del(item.id);done++;}
        catch(e){if(e.offline||e.status===401)break;item.error=e.message;await IDB.put(item);}
      }
    }catch{}
    offline.syncing=false;await refreshOfflineState();
    if(done){toast(done+' offline record'+(done>1?'s':'')+' synced.');offline.usingCache=false;try{await refresh();}catch{}}
  }
  function showOfflineQueue(){
    const rows=offline.items.map(i=>'<div class="setting-row"><div><strong>'+safe(i.label)+'</strong><small>'+new Date(i.created).toLocaleString('en-KE')+(i.error?' · <span class="neg">'+safe(i.error)+'</span>':' · waiting to sync')+'</small></div><button class="button small" data-action="offline-discard" data-id="'+i.id+'">Discard</button></div>').join('')||'<div class="drawer-empty">Nothing is waiting to sync.</div>';
    $('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Offline records</h2><p>'+(navigator.onLine?'You are online.':'You are offline. Records sync automatically when the connection returns.')+'</p></div><button class="modal-close" data-action="modal-close" aria-label="Close">×</button></header><div class="modal-body">'+rows+'<p class="form-hint">Records sync in the order they were saved. Items that the server refused are kept here so you can fix and re-enter them.</p><div class="modal-actions"><button class="button" data-action="modal-close">Close</button>'+(navigator.onLine?'<button class="button primary" data-action="offline-retry">Sync now</button>':'')+'</div></div></section></div>';
  }
  window.addEventListener('online',()=>{drawOfflineIndicator();syncOffline();});
  window.addEventListener('offline',drawOfflineIndicator);
  setInterval(()=>{if(offline.items.length)syncOffline();},30000);
  let formCtx={},mchCurrent=null;
  const KEPI_OPTIONS=[['BCG','BCG'],['OPV0','OPV birth dose'],['OPV1','OPV 1'],['PENTA1','Pentavalent 1'],['PCV1','PCV 1'],['ROTA1','Rotavirus 1'],['OPV2','OPV 2'],['PENTA2','Pentavalent 2'],['PCV2','PCV 2'],['ROTA2','Rotavirus 2'],['OPV3','OPV 3'],['PENTA3','Pentavalent 3'],['PCV3','PCV 3'],['IPV','IPV'],['MR1','Measles-Rubella 1'],['MR2','Measles-Rubella 2']].map(([value,label])=>({value,label}));
  const integrationLabel=v=>({stub:'Test mode · not connected',sandbox:'Daraja sandbox',production:'Live',africastalking:'Africa’s Talking',manual:'Manual verification'}[v]||v);
  function mpesaPanel(){
    const list=(db.payments||[]);if(!list.length&&!can('mpesa.request'))return '';
    const inv=id=>db.invoices.find(i=>i.id===id)||{};
    const rows=list.map(p=>'<tr><td>'+new Date(p.created).toLocaleString('en-KE')+'</td><td>'+person(patient(inv(p.invoiceId).patientId),'Invoice '+p.invoiceId.slice(0,8))+'</td><td>'+safe(p.phone)+'</td><td><strong>'+money(p.amount)+'</strong>'+(p.paid&&p.paid!==p.amount?'<small class="subtle" style="display:block">Paid '+money(p.paid)+'</small>':'')+'</td><td>'+badge(p.status)+(p.mode==='stub'?' <span class="inline-tag">TEST</span>':'')+'</td><td>'+safe(p.receipt||'—')+'</td><td>'+(p.status==='Pending'&&p.mode==='stub'&&can('mpesa.simulate')?'<button class="text-action" data-action="mpesa-simulate" data-outcome="success" data-id="'+p.id+'">Simulate payment</button> <button class="text-action muted-action" data-action="mpesa-simulate" data-outcome="cancelled" data-id="'+p.id+'">Simulate cancel</button>':p.status==='Pending'?'Waiting for customer':'—')+'</td></tr>').join('');
    return '<section class="panel table-panel" style="margin-top:14px">'+panel(ic('phone','panel-ic green')+'M-Pesa payment requests',list.length+' requests loaded')+table(['REQUESTED','PATIENT / INVOICE','PHONE','AMOUNT','STATUS','RECEIPT','ACTIONS'],rows)+moreButton('payments')+'</section>';
  }
  function smsOutboxPanel(){
    const list=(db.sms||[]).filter(s=>(s.patientName+' '+s.body+' '+s.templateLabel).toLowerCase().includes(query.toLowerCase()));
    const rows=list.map(s=>'<tr><td>'+person({name:s.patientName},s.destination)+'</td><td>'+safe(s.templateLabel)+'</td><td>'+safe(s.body)+'</td><td>'+badge(s.status==='Test-only'?'Not sent · test mode':s.status)+(s.error?'<small class="safety-warning">'+safe(s.error)+'</small>':'')+'</td><td>'+new Date(s.created).toLocaleString('en-KE')+'</td></tr>').join('');
    return '<section class="panel table-panel" style="margin-top:14px">'+panel(ic('send','panel-ic blue')+'SMS send log',list.length+' messages')+table(['PATIENT','TEMPLATE','MESSAGE','STATUS','WHEN'],rows)+moreButton('sms')+'</section>';
  }
  function render(){
    document.body.classList.remove('auth-only');
    $('#currentSection').textContent=routes[page]||'Overview';
    $('#patientCount').textContent=db.patients.length;
    const views={overview:dashboard,patients:patientsPage,appointments:appointmentsPage,clinical:clinicalPage,continuity:continuityPage,referrals:referralsPage,mesh:meshPage,communications:communicationsPage,billing:billingPage,claims:claimsPage,stock:stockPage,moh:mohPage,mch:mchPage,pharmacy:pharmacyPage,laboratory:laboratoryPage,reports:reportsPage,staff:staffPage,settings:settingsPage};
    $('#workspace').innerHTML=demoBanner()+(views[page]||dashboard)();
    $('#facilityName').textContent=db.facility.name;
    const fc=$('#facilityContext');if(fc)fc.textContent=db.facility.name;
    document.querySelectorAll('.nav-item[data-page]').forEach(n=>{const allowed=permissions.routes.includes(n.dataset.page);n.hidden=!allowed;n.classList.toggle('active',n.dataset.page===page);if(n.dataset.page===page)n.setAttribute('aria-current','page');else n.removeAttribute('aria-current');});
    document.querySelectorAll('[data-nav-group-label]').forEach(label=>{label.hidden=!Array.from(document.querySelectorAll('.nav-item[data-nav-group="'+label.dataset.navGroupLabel+'"][data-page]')).some(n=>!n.hidden);});
    const hc=$('#handoffCount');if(hc){const waiting=(db.mesh||[]).filter(h=>h.inbound&&h.status==='Sent').length;hc.textContent=waiting;hc.hidden=waiting===0;}
    const ms=$('#meshSupport');if(ms)ms.hidden=!permissions.routes.includes('mesh');
    $('#sidebarUser').innerHTML='<div class="user-avatar">'+safe(initials(user.name))+'</div><div><strong>'+safe(user.name)+'</strong><small>'+safe(user.role)+'</small></div><button class="more-button" data-action="logout" aria-label="Sign out">↗</button>';
    $('#topUserName').textContent=user.name.split(' ')[0];
    $('#topUserAvatar').textContent=initials(user.name);
    if(animate){animate=false;countUp();}
    const wf=$('#waitForm');if(wf)wf.onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(wf));const amber=Number(d.amber),red=Number(d.red);if(!(amber>0&&red>amber)){toast('Red must be higher than amber.');return;}setPref('wait-limits',{amber,red});toast('Wait limits saved.');};
    const cf=$('#claimFilters');if(cf)cf.onsubmit=e=>{e.preventDefault();claimFilter=Object.fromEntries(new FormData(cf));render();};
    document.querySelectorAll('form.integ-card').forEach(f=>f.onsubmit=e=>{e.preventDefault();saveIntegrations(f);});
    const mp=$('#mohPicker');if(mp)mp.onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(mp));moh.year=Number(d.year);moh.month=Number(d.month);loadMoh();};
    drawOfflineIndicator();
    const s=$('#listSearch');
    if(s)s.oninput=()=>{const pos=s.selectionStart;query=s.value;render();$('#listSearch').focus();$('#listSearch').setSelectionRange(pos,pos);};
  }
  function renderLogin(message=''){
    document.body.classList.add('auth-only');
    $('#workspace').innerHTML='<div class="auth-layout"><section class="auth-story"><div class="auth-story-brand"><img src="assets/afyacore-mark.svg" alt=""/><span><strong>AFYACORE</strong><small>Health. Hope. Community.</small></span></div><div class="auth-story-copy"><div class="auth-overline"><i></i> HEALTHCARE WORKSPACE</div><h2>Connected care.<br/><span>Stronger communities.</span></h2><p>Manage patients, appointments and records in one secure healthcare workspace.</p></div><ul class="auth-features"><li><span class="auth-feature-icon">♧</span><div><strong>Patient management</strong><small>Register, track and manage patient information.</small></div></li><li><span class="auth-feature-icon">▦</span><div><strong>Appointments</strong><small>Schedule visits and keep daily care moving.</small></div></li><li><span class="auth-feature-icon">✓</span><div><strong>Secure &amp; accountable</strong><small>Role-based access with recorded activity.</small></div></li></ul><div class="auth-story-art" aria-hidden="true"><img src="assets/dashboard-healthcare.svg" alt=""/></div><div class="auth-trust"><span class="auth-trust-mark">⌑</span><div><strong>Trusted by healthcare teams</strong><small>Reliable tools for better coordinated care.</small></div><div class="auth-trust-icons"><i>✚</i><i>♡</i><i>▤</i></div></div><div class="auth-story-footer">LEVEL 2–6 <b>·</b> PRIVATE <b>·</b> FACILITY ACCESS</div></section><section class="auth-stage"><section class="auth-card"><img src="assets/AFYACORE-logo.webp" alt="AFYACORE — The Core of Connected Healthcare"/><div class="eyebrow">FACILITY PORTAL</div><h1>Welcome back</h1><p>Sign in to your AFYACORE facility workspace.</p>'+(message?'<div class="form-error" role="alert">'+safe(message)+'</div>':'')+'<form id="loginForm"><div class="form-grid">'+field('Facility code','facility_code','text',{placeholder:'Provided by your administrator',full:true})+field('Work email','email','email',{placeholder:'you@facility.org',full:true})+field('Password','password','password',{placeholder:'Enter your password',full:true})+'</div><button class="button primary auth-submit" type="submit"><span>Sign in</span><b aria-hidden="true">→</b></button></form><div class="auth-forgot">Forgot your password? <a href="#" id="forgotLink">Reset it by email</a></div><div class="auth-secure-note"><span class="auth-secure-icon">✓</span><div><strong>Secure staff access</strong><small>Authorized healthcare staff only. Activity is recorded to protect patient information.</small></div></div></section><div class="auth-legal">© 2026 AFYACORE <b>·</b> The Core of Connected Healthcare</div></section></div>';
    $('#loginForm').onsubmit=async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget));const button=e.currentTarget.querySelector('button[type=submit]');button.disabled=true;try{await preToken();const result=await api('/api/login','POST',data);if(result.mfa_required){renderMfaChallenge(result.challenge);return;}csrf=result.csrfToken;user=result.user;await afterSignIn();}catch(ex){renderLogin(ex.message);} };
    $('#forgotLink').onclick=e=>{e.preventDefault();renderForgot();};
  }
  function renderPasswordChange(force=false,message=''){
    document.body.classList.add('auth-only');
    $('#workspace').innerHTML='<section class="auth-card"><img src="assets/AFYACORE-logo.webp" alt="AFYACORE"/><div class="eyebrow">ACCOUNT SECURITY</div><h1>'+(force?'Set a new password':'Change password')+'</h1><p>'+(force?'Your temporary password must be replaced before using the facility workspace.':'Use a unique password of at least 14 characters.')+'</p>'+(message?'<div class="form-error">'+safe(message)+'</div>':'')+'<form id="passwordForm"><div class="form-grid">'+field('Current password','current_password','password',{full:true})+field('New password','new_password','password',{full:true,placeholder:'At least 14 characters'})+field('Confirm new password','confirm_password','password',{full:true})+'</div><button class="button primary auth-submit" type="submit">Save password</button>'+(force?'':'<button class="button auth-cancel" type="button" data-action="password-cancel">Cancel</button>')+'</form></section>';
    $('#passwordForm').onsubmit=async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget));if(data.new_password!==data.confirm_password){renderPasswordChange(force,'The new passwords do not match.');return;}try{await api('/api/me/password','POST',{current_password:data.current_password,new_password:data.new_password});const session=await api('/api/session');csrf=session.csrfToken;user=session.user;if(user.must_change_password)throw new Error('The new password was not accepted.');await afterSignIn();toast('Password updated.');}catch(ex){renderPasswordChange(force,ex.message);} };
  }
  // ---------- Two-step sign-in and password reset ----------
  // The sign-in page's CSRF token: fetched fresh so it survives sign-out and expired sessions.
  async function preToken(){const s=await api('/api/session');csrf=s.csrfToken;return s;}
  async function afterSignIn(){
    if(user.must_change_password){renderPasswordChange(true);return;}
    if(user.must_setup_mfa){renderMfaSetup(true);return;}
    $('#workspace').innerHTML=skeleton();await refresh();refreshOfflineState().then(syncOffline);
  }
  function authCard(eyebrow,title,intro,message,inner){
    document.body.classList.add('auth-only');
    $('#workspace').innerHTML='<section class="auth-card"><img src="assets/AFYACORE-logo.webp" alt="AFYACORE"/><div class="eyebrow">'+eyebrow+'</div><h1>'+title+'</h1><p>'+intro+'</p>'+(message?'<div class="form-error" role="alert">'+safe(message)+'</div>':'')+inner+'</section>';
  }
  function renderMfaChallenge(challenge,message=''){
    authCard('TWO-STEP SIGN-IN','Enter your code','Open your authenticator app and type the 6-digit code for AFYACORE. Lost your phone? Use one of your recovery codes.',message,
      '<form id="mfaForm"><div class="form-grid"><div class="form-field full"><label for="field-code">Code</label><input id="field-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="11" required placeholder="123456" autofocus></div></div><button class="button primary auth-submit" type="submit"><span>Verify</span><b aria-hidden="true">→</b></button><button class="button auth-cancel" type="button" id="mfaBack">Back to sign-in</button></form>');
    $('#mfaBack').onclick=()=>renderLogin();
    $('#mfaForm').onsubmit=async e=>{e.preventDefault();const code=new FormData(e.currentTarget).get('code');e.currentTarget.querySelector('button[type=submit]').disabled=true;
      try{const result=await api('/api/login/mfa','POST',{challenge,code});csrf=result.csrfToken;user=result.user;await afterSignIn();}
      catch(ex){if(ex.status===400)renderMfaChallenge(challenge,ex.message);else renderLogin(ex.message);}};
  }
  async function renderMfaSetup(force=false,message=''){
    let setup;
    try{setup=await api('/api/me/mfa/setup','POST',{});}
    catch(ex){if(force){renderLogin(ex.message);}else{toast(ex.message);}return;}
    const draw=msg=>{authCard('ACCOUNT SECURITY','Turn on two-step sign-in',(force?'Your facility requires a second step when you sign in. ':'')+'Scan the code with an authenticator app such as Google Authenticator or Microsoft Authenticator, then type the 6-digit code it shows.',msg,
      '<div class="mfa-setup">'+(setup.qr?'<img class="mfa-qr" src="'+safe(setup.qr)+'" alt="QR code for your authenticator app" width="220" height="220">':'')+'<div class="credential-panel"><span>Can’t scan? Enter this key</span><strong>'+safe(setup.secret)+'</strong></div></div><form id="mfaSetupForm"><div class="form-grid"><div class="form-field full"><label for="field-code">6-digit code</label><input id="field-code" name="code" inputmode="numeric" autocomplete="one-time-code" maxlength="7" required placeholder="123456"></div></div><button class="button primary auth-submit" type="submit">Turn on</button>'+(force?'<button class="button auth-cancel" type="button" data-action="logout">Sign out</button>':'<button class="button auth-cancel" type="button" data-action="password-cancel">Cancel</button>')+'</form>');
      $('#mfaSetupForm').onsubmit=async e=>{e.preventDefault();const code=new FormData(e.currentTarget).get('code');
        try{const result=await api('/api/me/mfa/enable','POST',{code});user.mfa_enabled=true;user.must_setup_mfa=false;renderRecoveryCodes(result.recoveryCodes,true);}
        catch(ex){draw(ex.message);}};};
    draw(message);
  }
  function renderRecoveryCodes(codes,fresh){
    authCard('ACCOUNT SECURITY',fresh?'Two-step sign-in is on':'New recovery codes','Save these recovery codes somewhere safe, away from your phone. Each one signs you in once if you lose your phone. They are shown only now.'+(fresh?'':' Your old codes no longer work.'),'',
      '<div class="credential-panel mfa-codes">'+codes.map(c=>'<span>'+safe(c)+'</span>').join('')+'</div><button class="button primary auth-submit" type="button" id="codesDone">I have saved these codes</button>');
    $('#codesDone').onclick=async()=>{settingsTab='account';await afterSignIn();if(!fresh||page==='settings')navigate('settings');};
  }
  function renderForgot(message='',done=''){
    authCard('PASSWORD RESET','Forgot your password?','Enter your facility code and work email. If the account exists, we email a link that works for 30 minutes.',message,
      (done?'<div class="notice-panel"><span class="notice-icon">✓</span><div><strong>Check your email</strong><p>'+safe(done)+'</p></div></div><button class="button auth-cancel" type="button" id="forgotBack">Back to sign-in</button>':'<form id="forgotForm"><div class="form-grid">'+field('Facility code','facility_code','text',{full:true})+field('Work email','email','email',{full:true})+'</div><button class="button primary auth-submit" type="submit">Email me a reset link</button><button class="button auth-cancel" type="button" id="forgotBack">Back to sign-in</button></form>')+'<p class="form-hint">No email? Your facility administrator can also reset your password from Staff &amp; access.</p>');
    $('#forgotBack').onclick=()=>renderLogin();
    const form=$('#forgotForm');
    if(form)form.onsubmit=async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget));
      try{await preToken();const result=await api('/api/password/forgot','POST',data);renderForgot('',result.message);}catch(ex){renderForgot(ex.message);}};
  }
  function renderReset(token,message=''){
    authCard('PASSWORD RESET','Choose a new password','Use a unique password of at least 14 characters with letters and numbers.',message,
      '<form id="resetForm"><div class="form-grid">'+field('New password','new_password','password',{full:true,placeholder:'At least 14 characters'})+field('Confirm new password','confirm_password','password',{full:true})+'</div><button class="button primary auth-submit" type="submit">Save password</button></form>');
    $('#resetForm').onsubmit=async e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget));
      if(data.new_password!==data.confirm_password){renderReset(token,'The new passwords do not match.');return;}
      try{await preToken();await api('/api/password/reset','POST',{token,new_password:data.new_password});history.replaceState(null,'',location.pathname);renderLogin();toast('Password saved. Sign in with your new password.');}
      catch(ex){renderReset(token,ex.message);}};
  }
  function passwordPrompt(title,sub,button,onSubmit){
    $('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>'+safe(title)+'</h2><p>'+safe(sub)+'</p></div></header><div class="modal-body"><form id="pwPrompt"><div class="form-grid">'+field('Current password','current_password','password',{full:true})+'</div><div class="modal-actions"><button class="button" type="button" data-action="modal-close">Cancel</button><button class="button primary" type="submit">'+safe(button)+'</button></div></form></div></section></div>';
    $('#pwPrompt').onsubmit=async e=>{e.preventDefault();try{await onSubmit(new FormData(e.currentTarget).get('current_password'));}catch(ex){err($('#pwPrompt'),ex.message);}};
  }
  async function printReceipt(id){
    let r;try{r=await api('/api/invoices/'+id+'/receipt');}catch(ex){toast(ex.message);return;}
    const when=v=>new Date(v).toLocaleString('en-KE',{dateStyle:'medium',timeStyle:'short'});
    const line=(k,v)=>'<div class="rc-line"><span>'+safe(k)+'</span><b>'+v+'</b></div>';
    let root=$('#printRoot');if(!root){root=document.createElement('div');root.id='printRoot';document.body.append(root);}
    root.innerHTML='<article class="receipt"><header><img src="assets/afyacore-mark.svg" alt=""><div><h1>'+safe(r.facility.name)+'</h1><small>Facility code '+safe(r.facility.code)+'</small></div></header><h2>Payment receipt</h2>'
      +line('Receipt no.',safe(r.receiptNumber))+line('Date paid',safe(when(r.paidAt)))+line('Patient',safe(r.patient.name)+' · '+safe(r.patient.number))
      +'<div class="rc-item"><span>'+safe(r.description)+'</span><b>'+money(r.amount)+'</b></div>'
      +line('Amount paid',money(r.paid))+(r.balance?line('Balance due',money(r.balance)):'')+line('Paid by',safe(r.method||'—'))
      +(r.mpesaReceipts.length?line('M-Pesa ref.',safe(r.mpesaReceipts.join(', '))):'')
      +'<footer>Served by '+safe(r.issuedBy)+' · printed '+safe(when(r.printedAt))+'<br>This is a payment receipt, not a KRA eTIMS tax invoice.</footer></article>';
    document.body.classList.add('printing-receipt');
    const done=()=>{document.body.classList.remove('printing-receipt');window.removeEventListener('afterprint',done);};
    window.addEventListener('afterprint',done);window.print();
  }
  function confirmStaffReset(kind,id){
    const person=db.staff.find(x=>x.id===id);if(!person)return;
    const pw=kind==='password';
    $('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>'+(pw?'Reset password':'Reset two-step sign-in')+'</h2><p>'+safe(person.name)+' · '+safe(person.email)+'</p></div></header><div class="modal-body"><p>'+(pw?'This signs them out everywhere and gives them a temporary password, which they must change at their next sign-in.':'Use this when they lost their phone. It signs them out everywhere and turns off two-step sign-in, so they can set it up again with a new phone.')+'</p><div class="modal-actions"><button class="button" data-action="modal-close">Cancel</button><button class="button primary" id="confirmReset">'+(pw?'Reset password':'Reset two-step sign-in')+'</button></div></div></section></div>';
    $('#confirmReset').onclick=async()=>{try{const result=await api('/api/users/'+id+'/'+(pw?'password-reset':'mfa-reset'),'POST',{});await refresh();
      if(pw){$('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Temporary password ready</h2><p>Share it with '+safe(person.name)+' in person or another secure way.</p></div></header><div class="modal-body"><div class="credential-panel"><span>Temporary password · shown once</span><strong>'+safe(result.temporary_password)+'</strong></div><p class="form-hint">They must change it at their next sign-in.</p><div class="modal-actions"><button class="button primary" data-action="modal-close">Done</button></div></div></section></div>';}
      else{closeModal();toast('Two-step sign-in reset for '+person.name+'.');}}
      catch(ex){closeModal();toast(ex.message);}};
  }
  function securitySettings(){
    const required=!!(db.facility&&db.facility.mfaRequired);
    let html='<div class="muted-line"></div><h3>Two-step sign-in</h3><p>'+(user.mfa_enabled?'On. You enter a code from your authenticator app after your password.':'Off. Add a code from your phone to protect patient records if your password leaks.')+'</p>';
    html+=user.mfa_enabled
      ?'<div class="setting-row"><div><strong>Recovery codes</strong><small>Make a new set if you lost them or used most of them.</small></div><button class="button small" data-action="mfa-codes">New recovery codes</button></div>'+(required?'':'<div class="setting-row"><div><strong>Turn off two-step sign-in</strong><small>Not recommended for accounts that open patient records.</small></div><button class="button small" data-action="mfa-disable">Turn off</button></div>')
      :'<div class="setting-row"><div><strong>Set up two-step sign-in</strong><small>Takes about a minute with Google Authenticator or Microsoft Authenticator.</small></div><button class="button small primary" data-action="mfa-setup">Set up</button></div>';
    if(can('settings.write'))html+='<div class="setting-row"><div><strong>Require it for all staff</strong><small>'+(required?'On. Staff without it must set it up at their next sign-in.':'Kenya’s 2025 digital health rules expect multi-factor sign-in for every account.')+'</small></div><button class="button small'+(required?'':' primary')+'" data-action="mfa-policy">'+(required?'Stop requiring':'Require for all staff')+'</button></div>';
    return html;
  }
  window.addEventListener('hashchange',()=>{const m=location.hash.match(/^#reset=([\w-]{20,120})$/);if(m&&!user)renderReset(m[1]);});
  async function initialize(){
    if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
    try{const session=await api('/api/session');csrf=session.csrfToken;user=session.user;const reset=location.hash.match(/^#reset=([\w-]{20,120})$/);if(reset&&!user){renderReset(reset[1]);return;}if(!user){renderLogin();return;}await afterSignIn();}
    catch(e){if(e.offline){const cached=await IDB.getCache('bootstrap').catch(()=>null);if(cached){db=cached;user=cached.user;permissions=cached.permissions;offline.usingCache=true;render();refreshOfflineState();return;}}renderLogin('The application could not connect to its server. '+e.message);}
  }
  function closeModal(){const d=$('#modalRoot .drawer');if(d&&!matchMedia('(prefers-reduced-motion: reduce)').matches){d.classList.remove('open');$('#modalRoot .drawer-backdrop')?.classList.add('closing');setTimeout(()=>{if($('#modalRoot .drawer')===d)$('#modalRoot').innerHTML='';},220);return;}$('#modalRoot').innerHTML='';}
  function vitalsFields(){
    const num=(label,name,min,max,step,ph)=>'<div class="form-field vital-field"><label for="field-'+name+'">'+label+'</label><input id="field-'+name+'" name="'+name+'" type="number" inputmode="decimal" min="'+min+'" max="'+max+'" step="'+step+'" placeholder="'+ph+'"></div>';
    return '<fieldset class="form-field full vitals-set"><legend>Vitals <small>optional · readings outside typical adult ranges are flagged for review</small></legend><div class="vitals-grid"><div class="form-field vital-field bp-field"><label for="field-bp_systolic">Blood pressure <small>mmHg</small></label><span class="bp-pair"><input id="field-bp_systolic" name="bp_systolic" type="number" min="40" max="300" step="1" placeholder="120" aria-label="Systolic"><b>/</b><input name="bp_diastolic" type="number" min="20" max="200" step="1" placeholder="80" aria-label="Diastolic"></span></div>'+num('Pulse <small>bpm</small>','pulse',20,250,1,'72')+num('Temp <small>°C</small>','temperature_c',25,45,0.1,'36.8')+num('SpO₂ <small>%</small>','spo2',50,100,1,'98')+num('Resp. rate <small>/min</small>','resp_rate',4,80,1,'16')+num('Weight <small>kg</small>','weight_kg',0.3,400,0.1,'70')+'</div><div class="vitals-flags" id="vitalsFlags" aria-live="polite"></div></fieldset>';
  }
  function watchVitals(form){
    const out=form.querySelector('#vitalsFlags');if(!out)return;
    const keys=['bp_systolic','bp_diastolic','pulse','temperature_c','spo2','resp_rate','weight_kg'];
    const check=()=>{const d=Object.fromEntries(new FormData(form)),vd={};keys.forEach(k=>vd[k]=d[k]===''||d[k]==null?null:Number(d[k]));const v={vitals_data:vd};const hit=VITALS.filter(x=>vitalValue(v,x.key)!=null&&vitalFlag(v,x.key));form.querySelectorAll('.vital-field').forEach(f=>f.classList.remove('flag'));hit.forEach(x=>form.querySelector('[name='+(x.key==='bp'?'bp_systolic':x.key)+']')?.closest('.vital-field')?.classList.add('flag'));out.innerHTML=hit.length?ic('alert')+'<span>'+safe(hit.map(x=>x.label).join(', '))+' outside the typical adult range. Please double-check and review.</span>':'';};
    form.addEventListener('input',e=>{if(e.target.closest('.vitals-set'))check();});
  }

  function openForm(type,id=''){
    let title='',sub='',body='',button='Save';
    const people=patientSelect();
    const patientField=field('Patient','patient_id','select',{options:people,full:true});
    if(type==='patient'){title='Register patient';sub='Enter facility-approved patient identity details.';body=field('First name','first_name','text',{placeholder:'First name'})+field('Last name','last_name','text',{placeholder:'Last name'})+field('Date of birth','date_of_birth','date',{required:false})+field('Sex','sex','select',{options:['Female','Male','Prefer not to say']})+field('Phone','phone','tel',{placeholder:'+254 7XX XXX XXX',required:false})+field('Email','email','email',{required:false})+field('Blood group','blood_group','select',{required:false,options:['','A+','A−','B+','B−','AB+','AB−','O+','O−']})+field('Allergies','allergies','text',{required:false,full:true})+field('Next of kin','next_of_kin','text',{required:false,full:true})+field('Consent status','consent_status','select',{options:['Not recorded','Recorded']})+field('Patient reminders','communication_consent','select',{options:[{value:'false',label:'No consent'},{value:'true',label:'Consent recorded'}],full:true})+field('SHA member number','sha_member_number','text',{required:false,full:true,placeholder:'Optional · eligibility is verified manually',maxlength:40});button='Create patient';}
    if(type==='appointment'){title='Book appointment';sub='Add a visit to this facility schedule.';body=patientField+field('Date','date','date')+field('Time','time','time')+field('Clinician','clinician','text',{placeholder:'Clinician name'})+field('Visit type','visit_type','select',{options:['Consultation','Follow-up','Review','Triage','Preventive visit']})+field('Appointment note','note','text',{required:false,full:true})+'<div class="form-field full"><label class="check-label"><input type="checkbox" name="reminder_requested" value="true" /> Request an appointment reminder</label><span class="form-hint">Records the reminder request for staff follow-up; it does not send an SMS.</span></div>';button='Book appointment';}
    if(type==='visit'){title='Start clinical encounter';sub='Document a clinician-authored encounter.';body=patientField+field('Clinician','clinician','text',{placeholder:'Clinician name'})+field('Encounter date','date','date')+field('Diagnosis / reason','diagnosis','text',{full:true})+vitalsFields()+field('Other observations','vitals','text',{required:false,placeholder:'Optional free-text observations'})+field('Follow-up','follow_up','text',{required:false})+'<fieldset class="form-field full soap-set"><legend>SOAP note <small>structured, clinician-authored · fill the sections you need</small></legend><div class="form-grid">'+field('Subjective','subjective','textarea',{full:true,required:false,placeholder:'Patient history and symptoms'})+field('Objective','objective','textarea',{full:true,required:false,placeholder:'Examination findings'})+field('Assessment','assessment','textarea',{full:true,required:false,placeholder:'Clinician assessment'})+field('Plan','plan','textarea',{full:true,required:false,placeholder:'Care plan and follow-up actions'})+'</div></fieldset>'+field('Clinical note','notes','textarea',{full:true,required:false,placeholder:'Enter care-team documentation',hint:'Enter a note or at least one SOAP section. Do not use this software as a substitute for clinical judgment.'});button='Save encounter';}
    if(type==='invoice'){title='Create invoice';sub='Record a facility charge against a patient.';body=patientField+field('Service description','description','text',{full:true})+field('Amount (KES)','amount','number',{min:1})+field('Status','status','select',{options:['Pending']})+field('Payment method','method','select',{options:['M-Pesa','Cash','Card','Insurance'],required:false});button='Create invoice';}
    if(type==='medicine'){title='Add medicine';sub='Create a stock catalogue entry.';body=field('Medicine name','name','text',{full:true})+field('Category','category','text',{required:false})+field('Opening stock','stock','number',{min:0})+field('Reorder level','reorder','number',{min:0})+field('Unit','unit','select',{options:['tablets','capsules','bottles','sachets','vials','packs']})+field('Expiry date','expiry','date',{required:false})+field('Opening batch number','batch_number','text',{required:false,placeholder:'OPENING',maxlength:60});button='Add to stock';}
    if(type==='lab'){title='New laboratory request';sub='Create a diagnostic request for a patient.';body=patientField+field('Test','test','text',{full:true})+field('Priority','priority','select',{options:['Routine','Urgent']});button='Create request';}
    if(type==='prescription'){title='Create prescription';sub='Clinician-authored medication order for pharmacist review.';body=patientField+field('Medicine','medicine_id','select',{options:db.medicines.map(m=>({value:m.id,label:m.name+' · '+m.stock+' '+m.unit})),full:true})+field('Quantity','quantity','number',{min:1})+field('Dosage','dosage','text',{placeholder:'As prescribed'})+field('Frequency','frequency','text',{placeholder:'As prescribed'})+field('Duration','duration','text',{placeholder:'As prescribed',full:true});button='Create prescription';}
    if(type==='staff'){title='Add team member';sub='Create a user and issue a temporary password securely.';body=field('Full name','name','text',{full:true})+field('Email','email','email',{full:true})+field('Role','role','select',{options:[{value:'facility_admin',label:'Facility administrator'},{value:'receptionist',label:'Receptionist'},{value:'clinician',label:'Clinician'},{value:'nurse',label:'Nurse / triage officer'},{value:'laboratory',label:'Laboratory staff'},{value:'pharmacist',label:'Pharmacist'},{value:'cashier',label:'Cashier / accounts'},{value:'procurement',label:'Store / procurement'}]})+field('Department','department','text',{required:false})+field('Temporary password','temporary_password','password',{full:true,placeholder:'At least 14 characters'});button='Create account';}
    if(type==='waitlist'){title='Add to appointment waitlist';sub='Track a patient who is waiting for an appointment slot.';body=patientField+field('Preferred date','preferred_date','date',{required:false})+field('Visit type','visit_type','select',{options:['Consultation','Follow-up','Review','Triage']})+field('Note','note','text',{full:true,required:false});button='Add to waitlist';}
    if(type==='stock'){title='Adjust stock';sub='Record an auditable stock movement.';body=field('Movement','direction','select',{options:[{value:'add',label:'Receive stock'},{value:'remove',label:'Remove stock'}]})+field('Quantity','quantity','number',{min:1})+field('Reason','reason','text',{full:true})+field('Batch number (when receiving)','batch_number','text',{required:false,maxlength:60})+field('Expiry (when receiving)','expiry','date',{required:false})+'<div class="form-field full"><span class="form-hint">Removals take stock from the first-expiring batch. To remove from a specific batch, use Stock &amp; expiry.</span></div>';button='Save movement';}
    if(type==='lab-result'){const l=db.labs.find(x=>x.id===id);title='Record laboratory result';sub=l.test+' · '+patient(l.patientId).name;body=field('Result','result','textarea',{full:true,placeholder:'Enter reviewed result'})+field('Status','status','select',{options:['Processing','Validated']});button='Save result';}
    if(type==='care'){title='Add care follow-up';sub='Create a dated continuity-of-care action.';body=patientField+field('Programme','program_key','select',{options:Object.entries(programLabel).map(([value,label])=>({value,label}))})+field('Due date','next_due','date')+field('Action','label','text',{full:true,placeholder:'For example, blood pressure review'})+field('Notes','notes','textarea',{full:true,required:false});button='Add follow-up';}
    if(type==='referral'){title='Create referral';sub='Share a care summary only after patient consent is recorded.';body=patientField+field('Connected facility','destination_facility_id','select',{required:false,full:true,options:[{value:'',label:'External / not connected'},...(db.facilityDirectory||[]).map(f=>({value:f.id,label:f.name+' · '+f.code}))]})+field('Other destination','destination','text',{required:false,full:true,placeholder:'Enter a facility or specialist name'})+'<div class="form-field full"><span class="form-hint">Choose a connected facility for a tracked digital hand-off. External referrals stay in the local tracker.</span></div>'+field('Priority','priority','select',{options:['Routine','Urgent']})+field('Reason and context','reason','textarea',{full:true});button='Save draft';}
    if(type==='partner'){title='Register partner facility';sub='Create a receiving-facility workspace and its first administrator.';body=field('Facility code','code','text',{full:true,placeholder:'For example, KISUMU-01',maxlength:40})+field('Facility name','name','text',{full:true,maxlength:180})+field('Administrator name','admin_name','text',{full:true,maxlength:180})+field('Administrator email','email','email',{full:true})+'<div class="form-field full"><span class="form-hint">A temporary password will appear once after creation. Share it with the administrator through a secure channel.</span></div>';button='Create partner workspace';}
    if(type==='message'){title='Queue patient reminder';sub='A message will remain queued until a provider is connected.';body=patientField+field('Channel','channel','select',{options:['SMS','WhatsApp']})+field('Message','message','textarea',{full:true,placeholder:'Use approved, non-sensitive reminder wording.'});button='Queue reminder';}
    if(type==='consent'){const p=patient(id);title='Record sharing consent';sub=p.name+' · consent is valid for the number of days you choose';body=field('Purpose','purpose','select',{options:[{value:'care_passport',label:'Care passport export'},{value:'referral',label:'Referral hand-off'}]})+field('Consent method','method','select',{options:['Written','Verbal','Guardian']})+field('Consent record reference','evidence_reference','text',{full:true,placeholder:'Form number or register entry',maxlength:120})+field('Valid for (days)','expires_in_days','number',{min:1});button='Record consent';}
    if(type==='consent-revoke'){const p=patient(id);title='Revoke sharing consent';sub=p.name;body=field('Purpose','purpose','select',{options:[{value:'referral',label:'Referral hand-off'},{value:'care_passport',label:'Care passport export'}],full:true})+field('Reason or reference','evidence_reference','text',{full:true,required:false,maxlength:120});button='Revoke consent';}
    if(type==='safety-review'){const r=db.prescriptions.find(x=>x.id===id)||{};title='Pharmacist safety review';sub=(r.medicine||'')+' · '+patient(r.patientId).name;body='<div class="form-field full"><span class="form-hint">'+safe(r.safetyWarning||'')+'</span></div>'+field('Safety review note','note','textarea',{full:true,placeholder:'Record what you checked and the outcome'});button='Record review';}
    if(type==='lab-review'){const l=db.labs.find(x=>x.id===id)||{};title='Review result';sub=(l.test||'')+' · '+patient(l.patientId).name;body='<div class="form-field full"><span class="form-hint">Result: '+safe(l.result||'')+'</span></div>'+field('Review note','note','textarea',{full:true,required:false,placeholder:'Optional: action taken or follow-up arranged'});button='Mark reviewed';}
    if(type==='checkin'){const a=db.appointments.find(x=>x.id===id)||{};title='Check in patient';sub=patient(a.patientId).name+' · a queue number is issued for today';body=field('Triage level','triage_level','select',{options:['Routine','Urgent','Emergency'],full:true})+'<div class="form-field full"><span class="form-hint">Emergency and urgent patients are placed ahead of routine patients. The waiting-room display shows only the queue number.</span></div>';button='Check in';}
    if(type==='call'){const a=db.appointments.find(x=>x.id===id)||{};title='Call patient';sub='Queue #'+(a.queue_number||'')+' · shown on the waiting-room display without a name';body=field('Room or desk','room','text',{full:true,placeholder:'For example, Room 2',maxlength:40});button='Call patient';}
    if(type==='mpesa'){const i=db.invoices.find(x=>x.id===id)||{};title='Pay with M-Pesa';sub=patient(i.patientId).name+' · balance '+money(i.balance??i.amount);body=field('Phone number','phone','tel',{full:true,placeholder:'2547XXXXXXXX'})+field('Amount (KES)','amount','number',{min:1,full:true})+'<div class="form-field full"><span class="form-hint">'+(integ().mpesa==='stub'?'Test mode: no prompt is sent. An administrator can simulate the payment from the M-Pesa panel below the invoices.':'The patient receives a prompt on this phone and enters their M-Pesa PIN. The invoice updates when M-Pesa confirms.')+'</span></div>';button='Send payment prompt';}
    if(type==='claim'){title='New SHA claim';sub='Prepare a claim from a recorded visit.';body=field('Visit','encounter_id','select',{full:true,options:db.visits.map(v=>({value:v.id,label:date(v.date)+' · '+patient(v.patientId).name+' · '+v.diagnosis}))})+field('ICD-10 code','icd10_code','text',{placeholder:'For example, J06.9',maxlength:10})+field('Diagnosis (optional)','diagnosis','text',{required:false,placeholder:'Defaults to the visit diagnosis'})+field('Services','services','textarea',{full:true,placeholder:'Consultation, 500\nFull blood count, 800',hint:'One service per line: the description, a comma, then the amount in KES.'});button='Save draft claim';}
    if(type==='claim-reject'){title='Record rejection';sub='You can reopen the claim as a draft, correct it and resubmit.';body=field('Rejection reason','rejection_reason','textarea',{full:true});button='Record rejection';}
    if(type==='claim-paid'){const c=(db.claims||[]).find(x=>x.id===id)||{};title='Record claim payment';sub=(c.claimNumber||'')+' · claimed '+money(c.amount);body=field('Amount paid (KES)','amount_paid','number',{min:0,full:true});button='Record payment';}
    if(type==='sha'){const p=patient(id);title='SHA membership';sub=p.name+' · eligibility is verified manually (no SHA connection is configured)';body=field('SHA member number','member_number','text',{full:true,required:false,maxlength:40})+field('Manual verification result','manual_result','select',{full:true,required:false,options:[{value:'',label:'Not verified yet'},{value:'Eligible',label:'Eligible'},{value:'Not eligible',label:'Not eligible'}]});button='Save';}
    if(type==='sms'){title='Send template SMS';sub='Approved wording only. Messages never include diagnoses or results.';body=patientField+field('Template','template','select',{full:true,options:[{value:'appointment_reminder',label:'Appointment reminder'},{value:'missed_visit',label:'Missed-visit recall'},{value:'immunisation_due',label:'Immunisation due'},{value:'results_ready',label:'Results ready'},{value:'followup_due',label:'Follow-up due'}]})+field('Date','date','date',{required:false})+field('Time','time','time',{required:false})+'<div class="form-field full"><span class="form-hint">'+(integ().sms==='stub'?'Test mode: the message is written to the send log and not sent.':'The message is sent through Africa’s Talking.')+' Only patients with reminder consent can be messaged.</span></div>';button='Send';}
    if(type==='batch'){const m=db.medicines.find(x=>x.id===id)||{};title='Receive batch';sub=(m.name||'')+' · stock is dispensed first-expiring-first-out';body=field('Batch number','batch_number','text',{maxlength:60})+field('Expiry date','expiry','date')+field('Quantity','quantity','number',{min:1})+field('Unit cost (KES)','unit_cost','number',{min:0,required:false,step:'any'});button='Receive batch';}
    if(type==='batch-remove'){title='Remove from batch';sub='Record why stock is leaving this batch.';body=field('Quantity','quantity','number',{min:1})+field('Reason','reason','select',{options:['Expired · disposed','Damaged','Returned to supplier','Stock count correction','Other'],full:true});button='Remove stock';}
    if(type==='reorder'){const m=db.medicines.find(x=>x.id===id)||{};title='Low-stock threshold';sub=(m.name||'')+' · alert when stock is at or below this level';body=field('Threshold','reorder','number',{min:0,full:true});button='Save threshold';}
    if(type==='anc'){title='ANC profile';sub=patient(id).name+' · EDD is calculated from the LMP (LMP + 280 days)';body=field('Last menstrual period (LMP)','lmp','date')+'<div class="form-field"><label>Estimated delivery date</label><output id="eddOut" class="edd-out">—</output></div>'+field('Gravida','gravida','number',{min:1})+field('Parity','parity','number',{min:0})+field('Notes','notes','textarea',{full:true,required:false});button='Save profile';}
    if(type==='anc-contact'){title='Record ANC contact';sub='Contact '+(formCtx.n||'')+' of 8';body=field('Visit date','visit_date','date',{full:true});button='Record visit';}
    if(type==='growth'){title='Add growth measurement';sub=patient(id).name;body=field('Date','measured_on','date',{full:true})+field('Weight (kg)','weight_kg','number',{required:false,step:'any',min:0.3})+field('Height / length (cm)','height_cm','number',{required:false,step:'any',min:20})+field('MUAC (cm)','muac_cm','number',{required:false,step:'any',min:5});button='Save measurement';}
    if(type==='immunisation'){title='Record immunisation';sub=patient(id).name;body=field('Vaccine','vaccine_code','select',{full:true,options:KEPI_OPTIONS})+field('Date given','given_on','date')+field('Batch / lot','batch','text',{required:false,maxlength:60});button='Record dose';}
    $('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" data-form-type="'+safe(type)+'" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>'+safe(title)+'</h2><p>'+safe(sub)+'</p></div><button class="modal-close" data-action="modal-close" aria-label="Close form">×</button></header><div class="modal-body"><form id="recordForm"><div class="form-grid">'+body+'</div><div class="modal-actions"><button type="button" class="button" data-action="modal-close">Cancel</button><button class="button primary" type="submit">'+button+'</button></div></form></div></section></div>';
    $('#recordForm').querySelectorAll('input[type=date]').forEach(x=>x.value=nowDate());
    $('#recordForm').querySelectorAll('input[type=time]').forEach(x=>x.value='09:00');
    if(['stock','batch','medicine','anc'].includes(type)){['expiry','lmp'].forEach(n=>{const f=$('#recordForm [name='+n+']');if(f)f.value='';});}
    if(type==='mpesa'){const i=db.invoices.find(x=>x.id===id)||{},p=patient(i.patientId),ph=String(p.phone||'').replace(/[\s()+-]/g,'');$('#recordForm [name=amount]').value=i.balance||i.amount||'';$('#recordForm [name=phone]').value=/^0[17]\d{8}$/.test(ph)?'254'+ph.slice(1):/^254[17]\d{8}$/.test(ph)?ph:'';}
    if(type==='sha'){const p=patient(id);$('#recordForm [name=member_number]').value=p.sha_member_number||'';$('#recordForm [name=manual_result]').value=['Eligible','Not eligible'].includes(p.sha_eligibility)?p.sha_eligibility:'';}
    if(type==='reorder'){const m=db.medicines.find(x=>x.id===id)||{};$('#recordForm [name=reorder]').value=m.reorder??0;}
    if(type==='claim-paid'){const c=(db.claims||[]).find(x=>x.id===id)||{};$('#recordForm [name=amount_paid]').value=c.amount||'';}
    if(type==='claim'&&id){const sel=$('#recordForm [name=encounter_id]');if(sel)sel.value=id;}
    if(type==='immunisation'&&formCtx.code)$('#recordForm [name=vaccine_code]').value=formCtx.code;
    if(type==='sms'){['date','time'].forEach(n=>{const f=$('#recordForm [name='+n+']');if(f)f.value='';});}
    if(type==='anc'){const f=$('#recordForm'),out=$('#eddOut'),a=mchCurrent&&mchCurrent.anc&&mchCurrent.anc.status==='Active'?mchCurrent.anc:null;if(a){f.lmp.value=a.lmp;f.gravida.value=a.gravida;f.parity.value=a.parity;f.notes.value=a.notes||'';}const upd=()=>{const v=f.lmp.value;if(!v){out.textContent='—';return;}const d=new Date(v+'T12:00:00');d.setDate(d.getDate()+280);out.textContent=new Intl.DateTimeFormat('en-KE',{day:'numeric',month:'long',year:'numeric'}).format(d);};f.lmp.addEventListener('input',upd);upd();}
    if(['visit','appointment','lab','care','referral','message','sms'].includes(type)&&id){const sel=$('#recordForm [name=patient_id]');if(sel&&!sel.querySelector('option[value="'+id+'"]')){const p=patient(id);sel.insertAdjacentHTML('afterbegin','<option value="'+safe(id)+'">'+safe((p.patient_number||'')+' · '+p.name)+'</option>');}if(sel)sel.value=id;}
    if(type==='visit'){const c=$('#recordForm [name=clinician]');if(c&&user.role_key==='clinician')c.value=user.name;watchVitals($('#recordForm'));}
    if(type==='consent'){const n=$('#recordForm [name=expires_in_days]');if(n){n.value='30';n.max='365';}}
    if(type==='care'){const d=$('#recordForm [name=next_due]');if(d){const t=new Date();t.setDate(t.getDate()+14);d.value=t.getFullYear()+'-'+String(t.getMonth()+1).padStart(2,'0')+'-'+String(t.getDate()).padStart(2,'0');}}
    if(type==='referral'){const target=$('#recordForm [name=destination_facility_id]'),other=$('#recordForm [name=destination]');const sync=()=>{other.required=!target.value;other.disabled=!!target.value;};target.addEventListener('change',sync);sync();}
    $('#recordForm').onsubmit=async e=>{e.preventDefault();if(!e.currentTarget.reportValidity())return;const d=Object.fromEntries(new FormData(e.currentTarget));if(type==='lab-result')return saveForm(type,d,id);await saveForm(type,d,id);};
  }
  async function saveForm(type,d,id){
    const routes={patient:['/api/patients','POST'],appointment:['/api/appointments','POST'],waitlist:['/api/waitlist','POST'],visit:['/api/encounters','POST'],invoice:['/api/invoices','POST'],medicine:['/api/medicines','POST'],lab:['/api/labs','POST'],prescription:['/api/prescriptions','POST'],staff:['/api/users','POST'],stock:['/api/medicines/'+id+'/adjust','POST'],'lab-result':['/api/labs/'+id+'/result','PATCH'],care:['/api/care','POST'],referral:['/api/referrals','POST'],message:['/api/communications','POST'],partner:['/api/facilities/partners','POST'],consent:['/api/patients/'+id+'/sharing-consent','POST'],'consent-revoke':['/api/patients/'+id+'/sharing-consent','POST'],'safety-review':['/api/prescriptions/'+id+'/safety-review','PATCH'],'lab-review':['/api/labs/'+id+'/review','PATCH'],checkin:['/api/appointments/'+id+'/status','PATCH'],call:['/api/appointments/'+id+'/call','POST'],mpesa:['/api/invoices/'+id+'/mpesa','POST'],claim:['/api/claims','POST'],'claim-reject':['/api/claims/'+id+'/status','PATCH'],'claim-paid':['/api/claims/'+id+'/status','PATCH'],sha:['/api/patients/'+id+'/sha','PATCH'],sms:['/api/sms/send','POST'],batch:['/api/medicines/'+id+'/batches','POST'],'batch-remove':['/api/medicines/'+id+'/adjust','POST'],reorder:['/api/medicines/'+id+'/reorder','PATCH'],anc:['/api/mch/anc','POST'],'anc-contact':['/api/mch/anc/'+id+'/contacts','POST'],growth:['/api/mch/growth','POST'],immunisation:['/api/mch/immunisations','POST']};
    const body=Object.assign({},d);
    if(type==='medicine')body.reorder=Number(d.reorder);
    if(type==='appointment')body.reminder_requested=d.reminder_requested==='true';
    if(type==='stock'){body.quantity=Number(d.quantity);}
    if(type==='invoice')body.amount=Number(d.amount);
    if(type==='patient')body.communication_consent=d.communication_consent==='true';
    if(type==='consent'){body.granted=true;body.expires_in_days=Number(d.expires_in_days||30);}
    if(type==='consent-revoke')body.granted=false;
    if(type==='stock'&&!d.expiry)delete body.expiry;
    if(type==='checkin')body.status='Checked in';
    if(type==='mpesa')body.amount=Number(d.amount);
    if(type==='claim'){const lines=String(d.services||'').split(/\r?\n/).map(l=>l.trim()).filter(Boolean);const parsed=lines.map(l=>{const i=l.lastIndexOf(',');return i<1?null:{description:l.slice(0,i).trim(),amount:Number(l.slice(i+1).replace(/[^0-9.]/g,''))};});if(!parsed.length||parsed.some(x=>!x||!x.description||!(x.amount>0)||x.amount%1)){err($('#recordForm'),'Write each service on its own line as: description, amount (whole shillings).');return;}body.services=parsed;}
    if(type==='claim-reject')body.status='Rejected';
    if(type==='claim-paid'){body.status='Paid';body.amount_paid=Number(d.amount_paid);}
    if(type==='sha'&&!d.manual_result)delete body.manual_result;
    if(type==='sms'){if(!d.date)delete body.date;if(!d.time)delete body.time;}
    if(type==='batch'){body.quantity=Number(d.quantity);body.unit_cost=d.unit_cost===''?0:Number(d.unit_cost);}
    if(type==='batch-remove'){body.direction='remove';body.quantity=Number(d.quantity);body.batch_id=formCtx.batch;}
    if(type==='reorder')body.reorder=Number(d.reorder);
    if(type==='anc'){body.patient_id=id;body.gravida=Number(d.gravida);body.parity=Number(d.parity);}
    if(type==='anc-contact')body.contact_number=Number(formCtx.n);
    if(['growth','immunisation'].includes(type))body.patient_id=id;
    if(OFFLINE_TYPES.includes(type)&&!navigator.onLine){closeModal();const label=type==='patient'?'New patient · '+d.first_name+' '+d.last_name:type==='visit'?'Encounter · '+patient(d.patient_id).name:'Check-in · '+patient((db.appointments.find(a=>a.id===id)||{}).patientId).name;await queueOffline(type,routes[type][0],routes[type][1],body,label);return;}
    const messages={consent:'Sharing consent recorded.','consent-revoke':'Sharing consent revoked.','safety-review':'Safety review recorded.','lab-review':'Result marked as reviewed.',message:'Reminder queued.',referral:'Referral saved as a draft.',care:'Follow-up added.',staff:'Account created. Share the temporary password securely.',call:'Patient called to the display.',claim:'Draft claim saved.','claim-reject':'Rejection recorded.','claim-paid':'Claim payment recorded.',sha:'SHA details saved.',batch:'Batch received.','batch-remove':'Stock removed.',reorder:'Threshold saved.',anc:'ANC profile saved.','anc-contact':'ANC contact recorded.',growth:'Measurement saved.',immunisation:'Dose recorded.'};
    try{const saved=await api(routes[type][0],routes[type][1],body);
      if(['anc','anc-contact','growth','immunisation'].includes(type)){closeModal();toast(messages[type]);await openMch(mchPatientId||id);return;}
      if(type==='checkin'){closeModal();await refresh();toast('Checked in · queue number #'+(saved.queueNumber||''));return;}
      if(type==='mpesa'){closeModal();await refresh();toast(saved.testMode?'Test mode: payment request recorded. Use “Simulate payment” to complete it.':'Payment prompt sent to '+saved.payment.phone+'.');return;}
      if(type==='sms'){closeModal();await refresh();toast(saved.status==='Test-only'?'Written to the send log · not sent (test mode).':saved.status==='Sent'?'SMS sent.':'SMS failed: '+(saved.error||'provider error'));return;}if(type==='appointment'&&schedulingWaitlistId){await api('/api/waitlist/'+schedulingWaitlistId+'/status','PATCH',{status:'Scheduled'});schedulingWaitlistId='';}closeModal();if(pendingAfterConsent&&type==='consent'){const next=pendingAfterConsent;pendingAfterConsent=null;await next();return;}await refresh();if(type==='partner'){showPartnerCredentials(saved);return;}toast(messages[type]||'Saved successfully.');}
    catch(e){if(e.offline&&OFFLINE_TYPES.includes(type)){closeModal();const label=type==='patient'?'New patient · '+d.first_name+' '+d.last_name:type==='visit'?'Encounter · '+patient(d.patient_id).name:'Check-in · '+patient((db.appointments.find(a=>a.id===id)||{}).patientId).name;await queueOffline(type,routes[type][0],routes[type][1],body,label);return;}err($('#recordForm'),e.message);}
  }
  let pendingAfterConsent=null;
  function showPartnerCredentials(result){const f=result.facility;$('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Partner facility is ready</h2><p>Share these sign-in details with its administrator using a secure channel.</p></div></header><div class="modal-body"><div class="setting-row"><div><strong>Facility</strong><small>'+safe(f.name)+'</small></div><b>'+safe(f.code)+'</b></div><div class="setting-row"><div><strong>Administrator</strong></div><b>'+safe(result.admin_email)+'</b></div><div class="credential-panel"><span>Temporary password · shown once</span><strong>'+safe(result.temporary_password)+'</strong></div><p class="form-hint">The administrator must change this password at first sign-in. Close this window after securely sharing it.</p><div class="modal-actions"><button class="button primary" data-action="modal-close">Done</button></div></div></section></div>';}
  async function openPatient(p){
    const age=p.dob?Math.floor((Date.now()-new Date(p.dob+'T12:00:00'))/31557600000):null;
    const visits=db.visits.filter(v=>v.patientId===p.id).sort((a,b)=>a.date.localeCompare(b.date));
    const withVitals=visits.filter(hasVitals).slice(-8);
    const latest=withVitals[withVitals.length-1];
    const vitalCards=withVitals.length?'<div class="vital-grid">'+VITALS.map(s=>{
      const series=withVitals.map(v=>{const d=v.vitals_data;return s.key==='bp'?d.bp_systolic:d[s.key];});
      const val=latest?vitalValue(latest,s.key):null,f=latest&&vitalFlag(latest,s.key);
      return '<div class="vital-card'+(f?' flag':'')+'"><div class="vital-top">'+ic(s.icon)+'<span>'+s.label+'</span></div><strong>'+(val==null?'—':safe(val))+'<small>'+(val==null?'':s.unit)+'</small></strong>'+sparkline(series,f)+(f?'<em>Outside typical adult range · review</em>':'<em>&nbsp;</em>')+'</div>';
    }).join('')+'</div><p class="drawer-note">Latest of '+withVitals.length+' recorded encounter'+(withVitals.length>1?'s':'')+' · '+date(latest.date)+'. Flags use typical adult ranges and are prompts for review, not a diagnosis.</p>':'<div class="drawer-empty">No structured vitals recorded yet.'+(can('clinical.write')?' They will appear here after the next encounter.':'')+'</div>';
    const allergy=p.allergies===undefined?'<div class="allergy restricted">'+ic('shield')+'<span><b>Allergies restricted</b>Your role cannot view clinical details.</span></div>':(p.allergies&&p.allergies.toLowerCase()!=='none')?'<div class="allergy has">'+ic('alert')+'<span><b>Allergies: '+safe(p.allergies)+'</b>Verify against the clinical record before prescribing.</span></div>':'<div class="allergy none">'+ic('check')+'<span><b>No allergies recorded</b>Confirm with the patient at each visit.</span></div>';
    const labs=db.labs.filter(l=>l.patientId===p.id&&l.status!=='Cancelled').sort((a,b)=>b.requested.localeCompare(a.requested));
    const openLabs=labs.filter(l=>l.status!=='Validated'||!l.reviewed_at);
    const rx=db.prescriptions.filter(r=>r.patientId===p.id&&r.status==='Ordered');
    const recent=[...visits].reverse().slice(0,4);
    const section=(title,body)=>'<section class="drawer-section"><h3>'+title+'</h3>'+body+'</section>';
    const appts=db.appointments.filter(a=>a.patientId===p.id&&a.date>=nowDate()&&a.status==='Scheduled').sort((a,b)=>(a.date+a.time).localeCompare(b.date+b.time));
    const care=(db.care||[]).filter(c=>c.patientId===p.id&&c.status==='Active').slice(0,4);
    const refs=(db.referrals||[]).filter(r=>r.patientId===p.id&&r.status!=='Completed'&&r.status!=='Cancelled').slice(0,4);
    const html='<div class="drawer-backdrop" data-action="modal-close"></div><aside class="drawer" role="dialog" aria-modal="true" aria-label="Patient '+safe(p.name)+'">'+
      '<header class="drawer-head"><span class="drawer-avatar">'+safe(initials(p.name))+'</span><div><h2>'+safe(p.name)+'</h2><p>'+safe(p.patient_number||'')+' · '+safe(p.sex||'')+(age!=null?' · '+age+' yrs':'')+(p.blood?' · '+safe(p.blood):'')+'</p></div><button class="modal-close" data-action="modal-close" aria-label="Close patient panel">'+ic('close')+'</button></header>'+
      '<div class="drawer-body">'+allergy+
      (can('clinical.read')?section('Vitals',vitalCards):'')+
      (labs.length||can('labs.read')?section('Laboratory',openLabs.length?openLabs.map(l=>'<div class="drawer-item"><div><strong>'+safe(l.test)+'</strong><small>'+date(l.requested)+' · '+safe(l.priority)+(l.result?' · '+safe(l.result):'')+'</small></div>'+(l.status==='Validated'&&can('labs.review')?'<button class="button small" data-action="lab-review" data-id="'+l.id+'" data-keep="1">Mark reviewed</button>':badge(l.status))+'</div>').join(''):'<div class="drawer-empty">No open requests or unreviewed results.</div>'):'')+
      (can('prescriptions.read')?section('Active prescriptions',rx.length?rx.map(r=>'<div class="drawer-item"><div><strong>'+safe(r.medicine)+'</strong><small>'+safe(r.dosage)+' · '+safe(r.frequency)+' · '+safe(r.duration)+'</small></div>'+badge(r.status)+'</div>').join(''):'<div class="drawer-empty">No prescriptions waiting to be dispensed.</div>'):'')+
      (can('clinical.read')?section('Recent encounters',recent.length?recent.map(v=>'<button class="drawer-item link" data-action="visit-view" data-id="'+v.id+'"><div><strong>'+safe(v.diagnosis)+'</strong><small>'+date(v.date)+' · '+safe(v.clinician)+'</small>'+(hasVitals(v)?vitalChips(v):'')+'</div>'+ic('arrow')+'</button>').join(''):'<div class="drawer-empty">No encounters available.</div>'):'')+
      (appts.length?section('Upcoming',appts.slice(0,3).map(a=>'<div class="drawer-item"><div><strong>'+safe(a.type)+'</strong><small>'+date(a.date)+' · '+safe(a.time)+' · '+safe(a.clinician)+'</small></div>'+badge(a.status)+'</div>').join('')):'')+
      (care.length?section('Care follow-ups',care.map(c=>'<div class="drawer-item"><div><strong>'+safe(c.label)+'</strong><small>'+safe(programLabel[c.program]||c.program)+' · due '+date(c.due)+'</small></div>'+badge(c.status==='Active'&&c.due<nowDate()?'Overdue':c.status)+'</div>').join('')):'')+
      (refs.length?section('Referrals',refs.map(r=>'<div class="drawer-item"><div><strong>'+safe(r.destination)+'</strong><small>'+safe(r.priority)+' · '+safe(r.reason)+'</small></div>'+badge(r.status)+'</div>').join('')):'')+
      (can('patient.share')?section('Sharing & continuity','<div class="drawer-item"><div><strong>Reminder consent</strong><small>'+(p.communication_consent?'Recorded: SMS / WhatsApp reminders allowed':'Not recorded: reminders cannot be queued')+'</small></div>'+badge(p.communication_consent?'Recorded':'Not recorded')+'</div><div class="share-actions"><button class="button small" data-action="grant-share" data-id="'+p.id+'">Record sharing consent</button><button class="button small" data-action="revoke-share" data-id="'+p.id+'">Revoke consent</button><button class="button small" data-action="passport" data-id="'+p.id+'">Export care passport</button></div>'):'')+
      (p.sha_member_number!==undefined?section('SHA membership','<div class="drawer-item"><div><strong>'+(p.sha_member_number?safe(p.sha_member_number):'No member number recorded')+'</strong><small>Eligibility: '+safe(p.sha_eligibility||'Not checked')+' · verified manually</small></div>'+(can('sha.eligibility')?'<button class="button small" data-action="sha-edit" data-id="'+p.id+'">Update</button>':badge(p.sha_eligibility||'Not checked'))+'</div>'):'')+
      '</div><footer class="drawer-actions">'+(can('mch.read')?'<button class="button" data-action="patient-mch" data-id="'+p.id+'">Mother &amp; child</button>':'')+(can('continuity.write')?'<button class="button" data-action="patient-care" data-id="'+p.id+'">Follow-up</button>':'')+(can('referrals.write')?'<button class="button" data-action="patient-refer" data-id="'+p.id+'">Refer</button>':'')+(can('appointments.write')?'<button class="button" data-action="patient-book" data-id="'+p.id+'">Book</button>':'')+(can('labs.request')?'<button class="button" data-action="patient-lab" data-id="'+p.id+'">Request test</button>':'')+(can('clinical.write')?'<button class="button primary" data-action="patient-visit" data-id="'+p.id+'">New encounter</button>':'')+'</footer></aside>';
    $('#modalRoot').innerHTML=html;
    requestAnimationFrame(()=>$('#modalRoot .drawer')?.classList.add('open'));
    $('#modalRoot .drawer .modal-close')?.focus();
  }
  // Command bar
  let paletteItems=[],paletteIndex=0,paletteTimer=0,paletteSeq=0;
  function paletteCommands(){
    const out=[];
    Object.entries(routes).forEach(([k,v])=>{if(permissions.routes.includes(k))out.push({kind:'Go to',label:v,icon:'page',run:()=>navigate(k)});});
    [[can('clinical.write'),'Start encounter','steth','add-visit'],[can('appointments.write'),'Book appointment','calendar','add-appointment'],[can('patients.create'),'Register patient','userplus','add-patient'],[can('labs.request'),'New lab request','flask','add-lab'],[can('prescriptions.create'),'Create prescription','pill','add-prescription'],[can('billing.write'),'Create invoice','invoice','add-invoice'],[can('continuity.write'),'Add care follow-up','loop','add-care'],[can('referrals.write'),'New referral','send','add-referral'],[can('communications.write'),'Queue patient reminder','message','add-message'],[can('facilities.partner.write'),'Register partner facility','mesh','add-partner'],[can('claims.write'),'New SHA claim','file','claim-new'],[can('sms.send'),'Send template SMS','send','sms-template']].forEach(c=>{if(c[0])out.push({kind:'Action',label:c[1],icon:c[2],run:()=>action(c[3],document.body)});});
    out.push({kind:'Action',label:pref('theme','light')==='dark'?'Switch to light mode':'Switch to dark mode',icon:pref('theme','light')==='dark'?'sun':'moon',run:()=>{setPref('theme',pref('theme','light')==='dark'?'light':'dark');applyTheme();}});
    out.push({kind:'Action',label:'Sign out',icon:'logout',run:()=>action('logout',document.body)});
    return out;
  }
  function openPalette(initial=''){
    if(!user)return;
    $('#paletteRoot').innerHTML='<div class="palette-backdrop" data-palette-close></div><div class="palette" role="dialog" aria-modal="true" aria-label="Search and commands"><label class="palette-input">'+ic('search')+'<input id="paletteInput" placeholder="Search patients, pages and actions…" autocomplete="off" role="combobox" aria-expanded="true" aria-controls="paletteList"/><kbd>Esc</kbd></label><div class="palette-list" id="paletteList" role="listbox"></div><div class="palette-foot"><span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span><span><kbd>Ctrl</kbd><kbd>K</kbd> toggle</span></div></div>';
    const input=$('#paletteInput');input.value=initial;input.focus();
    input.oninput=()=>updatePalette(input.value);
    input.onkeydown=e=>{
      if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();paletteIndex=(paletteIndex+(e.key==='ArrowDown'?1:-1)+paletteItems.length)%Math.max(1,paletteItems.length);drawPalette();}
      if(e.key==='Enter'){e.preventDefault();runPalette(paletteIndex);}
      if(e.key==='Escape'){e.preventDefault();closePalette();}
    };
    $('#paletteRoot').onclick=e=>{if(e.target.closest('[data-palette-close]'))return closePalette();const it=e.target.closest('[data-pi]');if(it)runPalette(Number(it.dataset.pi));};
    updatePalette(initial);
  }
  function closePalette(){$('#paletteRoot').innerHTML='';paletteItems=[];}
  function runPalette(i){const it=paletteItems[i];if(!it)return;closePalette();it.run();}
  const patientItem=p=>({kind:'Patient',label:p.name,sub:(p.patient_number||'')+(p.phone?' · '+p.phone:''),avatar:initials(p.name),run:()=>openPatient(p)});
  function updatePalette(q){
    q=q.trim().toLowerCase();paletteIndex=0;
    const cmds=paletteCommands().filter(c=>!q||c.label.toLowerCase().includes(q));
    const local=q?db.patients.filter(p=>(p.name+' '+p.patient_number+' '+(p.phone||'')).toLowerCase().includes(q)).slice(0,6):[];
    paletteItems=[...local.map(patientItem),...cmds.slice(0,q?8:10)];
    drawPalette();
    clearTimeout(paletteTimer);
    if(q.length>=2&&permissions.actions.includes('patients.read')){
      const seq=++paletteSeq;
      paletteTimer=setTimeout(async()=>{try{const r=await api('/api/search/patients?q='+encodeURIComponent(q));if(seq!==paletteSeq||!$('#paletteInput'))return;const seen=new Set(paletteItems.filter(i=>i.kind==='Patient').map(i=>i.sub));const extra=r.items.filter(p=>!db.patients.some(x=>x.id===p.id));extra.forEach(p=>extraPatients.set(p.id,p));const add=extra.map(patientItem).filter(i=>!seen.has(i.sub));if(add.length){const pts=paletteItems.filter(i=>i.kind==='Patient');paletteItems=[...pts,...add,...paletteItems.filter(i=>i.kind!=='Patient')];drawPalette();}}catch{}},180);
    }
  }
  function drawPalette(){
    const list=$('#paletteList');if(!list)return;
    let last='';
    list.innerHTML=paletteItems.length?paletteItems.map((it,i)=>{const head=it.kind!==last?'<div class="palette-group">'+(it.kind==='Go to'?'Pages':it.kind==='Action'?'Actions':'Patients')+'</div>':'';last=it.kind;return head+'<button class="palette-item'+(i===paletteIndex?' active':'')+'" role="option" aria-selected="'+(i===paletteIndex)+'" data-pi="'+i+'">'+(it.avatar?'<span class="patient-avatar">'+safe(it.avatar)+'</span>':'<span class="palette-ic">'+ic(it.icon)+'</span>')+'<span><strong>'+safe(it.label)+'</strong>'+(it.sub?'<small>'+safe(it.sub)+'</small>':'')+'</span><span class="palette-kind">'+safe(it.kind)+'</span></button>';}).join(''):'<div class="palette-empty">No matches. Try a patient name or number.</div>';
    list.querySelector('.active')?.scrollIntoView({block:'nearest'});
  }
  function tickWaits(){
    document.querySelectorAll('.wait-chip[data-since]').forEach(el=>{const m=minutesSince(el.dataset.since);el.className='wait-chip '+waitTone(m);el.querySelector('span').textContent=waitLabel(m);});
  }
  setInterval(tickWaits,30000);
  async function showAudit(){
    try{const data=await api('/api/audit');const rows=data.audit.map(a=>'<tr><td>'+new Date(a.occurred_at).toLocaleString()+'</td><td>'+safe(a.actor_id.slice(0,8))+'</td><td>'+safe(a.action)+'</td><td>'+safe(a.entity_type)+' · '+safe(a.entity_id.slice(0,8))+'</td><td>'+safe(a.request_id.slice(0,8))+'</td></tr>').join('');$('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Audit trail</h2><p>Recent access and change events for this facility.</p></div><button class="modal-close" data-action="modal-close">×</button></header><div class="modal-body"><div class="audit-integrity" id="auditIntegrity"><span>Each event is sealed with a hash of the one before it, and events cannot be edited or deleted.</span><button class="button small" data-action="audit-verify">Check integrity</button></div>'+table(['WHEN','ACTOR','ACTION','RECORD','REQUEST'],rows)+'<div class="modal-actions"><button class="button" data-action="modal-close">Close</button></div></div></section></div>';}catch(e){toast(e.message);}
  }
  async function action(name,el){
    const id=el.dataset.id;
    if(name==='load-more'){await loadMore(el.dataset.dataset,el);return;}
    if(name==='modal-close'){closeModal();return;}
    if(name==='password-cancel'){await refresh();return;}
    if(name==='logout'){IDB.clearCache().catch(()=>{});integSet={data:null,loading:false,error:'',msg:{},replacing:{}};settingsTab='account';try{await api('/api/logout','POST',{});}catch{}user=null;csrf='';renderLogin();return;}
    if(name==='change-password'){renderPasswordChange(false);return;}
    if(name==='mfa-setup'){renderMfaSetup(false);return;}
    if(name==='mfa-codes'){passwordPrompt('New recovery codes','Your old recovery codes stop working.','Make new codes',async pw=>{const r=await api('/api/me/mfa/recovery-codes','POST',{current_password:pw});closeModal();renderRecoveryCodes(r.recoveryCodes,false);});return;}
    if(name==='mfa-disable'){passwordPrompt('Turn off two-step sign-in','You will sign in with your password only.','Turn off',async pw=>{await api('/api/me/mfa/disable','POST',{current_password:pw});user.mfa_enabled=false;closeModal();render();toast('Two-step sign-in is off.');});return;}
    if(name==='mfa-policy'){const on=!(db.facility&&db.facility.mfaRequired);try{await api('/api/facility/security','PATCH',{mfa_required:on});await refresh();toast(on?'Two-step sign-in is now required for all staff.':'Two-step sign-in is no longer required.');}catch(ex){toast(ex.message);}return;}
    if(name==='receipt'){await printReceipt(id);return;}
    if(name==='audit-verify'){const box=$('#auditIntegrity');el.disabled=true;try{const r=await api('/api/audit/verify');box.classList.add(r.ok?'ok':'bad');box.querySelector('span').textContent=r.ok?'Intact: '+r.checked+' sealed events checked, none changed or missing.'+(r.legacyUnchained?' '+r.legacyUnchained+' older events from before sealing was added are not covered.':''):'Problem found: '+r.problem.issue+' Contact AFYACORE support and keep this screen.';}catch(ex){toast(ex.message);}el.disabled=false;return;}
    if(name==='staff-password-reset'){confirmStaffReset('password',id);return;}
    if(name==='staff-mfa-reset'){confirmStaffReset('mfa',id);return;}
    if(name==='add-patient')return openForm('patient');
    if(name==='add-appointment')return openForm('appointment');
    if(name==='waitlist-scheduled'){const w=(db.waitlist||[]).find(x=>x.id===id);if(w){schedulingWaitlistId=id;openForm('appointment',w.patientId);const dateField=$('#recordForm [name=date]');if(dateField&&w.preferred_date)dateField.value=w.preferred_date;}return;}
    if(name==='add-waitlist')return openForm('waitlist');
    if(name==='appointment-view'){appointmentView=el.dataset.view;render();return;}
    if(name==='add-waitlist')return openForm('waitlist');
    if(name==='appointment-view'){appointmentView=el.dataset.view;render();return;}
    if(name==='add-visit')return openForm('visit');
    if(name==='add-invoice')return openForm('invoice');
    if(name==='add-medicine')return openForm('medicine');
    if(name==='add-lab')return openForm('lab');
    if(name==='add-prescription')return openForm('prescription');
    if(name==='add-staff')return openForm('staff');
    if(name==='audit-view')return showAudit();
    if(name==='patient-view'){const p=db.patients.find(x=>x.id===id)||extraPatients.get(id);if(p)openPatient(p);else toast('This patient record is not available to your role.');return;}
    if(name==='notice-dismiss'){setPref('notice-'+user.id,true);render();return;}
    if(name==='notice-show'){setPref('notice-'+user.id,false);render();toast('Reminder restored.');return;}
    if(name==='theme-toggle'){setPref('theme',pref('theme','light')==='dark'?'light':'dark');applyTheme();if(page==='settings')render();return;}
    if(name==='queue-encounter'){const a=db.appointments.find(x=>x.id===id);if(a)openForm('visit',a.patientId);return;}
    if(name==='patient-book'){$('#modalRoot').innerHTML='';return openForm('appointment',id);}
    if(name==='patient-lab'){$('#modalRoot').innerHTML='';return openForm('lab',id);}
    if(name==='lab-review'&&el.dataset.note)return openForm('lab-review',id);
    if(name==='add-care')return openForm('care');
    if(name==='add-referral')return openForm('referral');
    if(name==='add-message')return openForm('message');
    if(name==='add-partner')return openForm('partner');
    if(name==='patient-care'){$('#modalRoot').innerHTML='';return openForm('care',id);}
    if(name==='patient-refer'){$('#modalRoot').innerHTML='';return openForm('referral',id);}
    if(name==='grant-share'){$('#modalRoot').innerHTML='';return openForm('consent',id);}
    if(name==='revoke-share'){$('#modalRoot').innerHTML='';return openForm('consent-revoke',id);}
    if(name==='safety-review')return openForm('safety-review',id);
    if(name==='passport'){el.disabled=true;try{const data=await api('/api/patients/'+id+'/passport');const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/fhir+json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='afycore-care-passport.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),1000);toast('Care passport exported.');}catch(ex){toast(ex.message);}finally{el.disabled=false;}return;}
    if(name==='handoff-view'){const h=db.mesh.find(x=>x.id===id);if(!h||!h.inbound)return;$('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal handoff-modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Shared patient summary</h2><p>'+safe(h.patientName)+' · '+safe(h.source)+' · '+safe(h.reason)+'</p></div><button class="modal-close" data-action="modal-close" aria-label="Close summary">×</button></header><div class="modal-body"><p class="form-hint">Shared with patient consent for this referral. Confirm local patient identity and review all clinical details before making care decisions.</p>'+handoffSummaryMarkup(h.summary)+'<div class="modal-actions"><button class="button" data-action="modal-close">Close</button>'+(can('referrals.write')&&h.status==='Sent'?'<button class="button primary" data-action="handoff-status" data-status="Acknowledged" data-id="'+h.id+'">Acknowledge receipt</button>':'')+'</div></div></section></div>';return;}
    if(name==='referral-status'){const referral=db.referrals.find(r=>r.id===id);const send=async()=>{try{await api('/api/referrals/'+id+'/status','PATCH',{status:el.dataset.status});await refresh();toast(el.dataset.status==='Sent'?(referral?.destinationFacilityId?'Referral sent to the receiving facility.':'Referral marked as sent.'):'Referral updated.');}catch(ex){if(el.dataset.status==='Sent'&&/consent/i.test(ex.message)&&referral){pendingAfterConsent=send;openForm('consent',referral.patientId);const pf=$('#recordForm [name=purpose]');if(pf)pf.value='referral';toast('Record the patient’s referral consent to send.');}else toast(ex.message);}};el.disabled=true;await send();el.disabled=false;return;}
    if(name==='lab-review'){const inDrawer=el.dataset.keep&&$('#modalRoot .drawer');const pid=(db.labs.find(l=>l.id===id)||{}).patientId;el.disabled=true;try{await api('/api/labs/'+id+'/review','POST',{});await refresh();toast('Result marked as reviewed.');if(inDrawer&&pid){const p=db.patients.find(x=>x.id===pid)||extraPatients.get(pid);if(p)openPatient(p);}}catch(e){toast(e.message);el.disabled=false;}return;}

    if(name==='patient-visit'){$('#modalRoot').innerHTML='';return openForm('visit',id);}
    if(name==='visit-view'){const v=db.visits.find(x=>x.id===id);if(!v)return;$('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Encounter note</h2><p>'+safe(v.id.slice(0,8))+' · '+safe(patient(v.patientId).name)+' · '+date(v.date)+'</p></div><button class="modal-close" data-action="modal-close">×</button></header><div class="modal-body"><div class="notice-panel"><span class="notice-icon">✚</span><div><strong>'+safe(v.diagnosis)+'</strong><p>'+safe(v.notes||'')+'</p></div></div>'+[['Subjective',v.subjective],['Objective',v.objective],['Assessment',v.assessment],['Plan',v.plan]].filter(s=>s[1]).map(s=>'<div class="setting-row"><div><strong>'+s[0]+'</strong><small>'+safe(s[1])+'</small></div></div>').join('')+'<div class="setting-row"><div><strong>Vitals</strong><small>'+vitalChips(v)+(hasVitals(v)&&v.vitals?'<br>'+safe(v.vitals):'')+'</small></div><span>'+safe(v.clinician)+'</span></div><div class="modal-actions"><button class="button" data-action="modal-close">Close</button></div></div></section></div>';return;}
    if(name==='settings-tab'){settingsTab=el.dataset.tab;if(settingsTab==='integrations'){integSet.msg={};loadIntegrationSettings();}render();return;}
    if(name==='integ-replace'){integSet.replacing[el.dataset.name]=true;render();const i=document.getElementById('if_'+el.dataset.name);if(i)i.focus();return;}
    if(name==='integ-suggest-callback'){const i=document.getElementById('if_MPESA_CALLBACK_URL');if(i){i.value=location.origin+'/api/mpesa/callback';i.focus();}return;}
    if(name==='integ-clear'){const n=el.dataset.name,f=integSet.data.fields[n]||{};if(!confirm('Clear the saved '+n.replace(/_/g,' ').toLowerCase()+'? '+(f.secret?'The server .env value is used if there is one; otherwise this integration returns to test mode.':'The server .env value is used if there is one.')))return;try{const r=await api('/api/integrations/settings','PATCH',{section:f.section,values:{},clear:[n]});integSet.data=r;db.integrations=r.status;integSet.msg[f.section]={ok:true,text:'Saved value cleared. Now in '+sectionMode(r,f.section).toLowerCase()+(sectionMode(r,f.section)==='Test mode'?'.':' mode.')};}catch(e){integSet.msg[f.section]={ok:false,text:e.message};}render();return;}
    if(name==='integ-test'){const section=el.dataset.section,form=document.getElementById('integ-'+section);el.disabled=true;el.textContent='Testing…';const body={section};if(section==='sms'){const ph=form.querySelector('[name=test_phone]').value.trim();if(ph)body.test_phone=ph;}
      const dirty=[...form.querySelectorAll('[name]')].some(i=>i.name!=='test_phone'&&i.type!=='select-one'&&i.value.trim()&&i.value.trim()!==((integSet.data.fields[i.name]||{}).value||''));
      try{const r=await api('/api/integrations/test','POST',body);integSet.msg[section]={ok:r.ok,text:(dirty?'Tested the saved settings (save first to test your changes). ':'')+r.message,extra:r.testSms||''};}catch(e){integSet.msg[section]={ok:false,text:e.message};}
      render();return;}
    if(name==='checkin')return openForm('checkin',id);
    if(name==='queue-call')return openForm('call',id);
    if(name==='mpesa-pay')return openForm('mpesa',id);
    if(name==='mpesa-simulate'){el.disabled=true;try{const r=await api('/api/mpesa/'+id+'/simulate','POST',{outcome:el.dataset.outcome});await refresh();toast(r.status==='Paid'?'Test payment completed · invoice '+(r.invoiceStatus||'updated').toLowerCase()+'.':'Test payment marked '+String(r.status||'').toLowerCase()+'.');}catch(e){toast(e.message);el.disabled=false;}return;}
    if(name==='claim-new')return openForm('claim',el.dataset.visit||'');
    if(name==='claim-status'){const st=el.dataset.status;if(st==='Rejected')return openForm('claim-reject',id);if(st==='Paid')return openForm('claim-paid',id);el.disabled=true;try{await api('/api/claims/'+id+'/status','PATCH',{status:st});await refresh();toast('Claim marked '+st.toLowerCase()+'.');}catch(e){toast(e.message);el.disabled=false;}return;}
    if(name==='claim-export'){try{const r=await api('/api/claims/'+id+'/export?format='+encodeURIComponent(el.dataset.format));download(r.filename,r.mime,r.content);toast('Claim exported.');}catch(e){toast(e.message);}return;}
    if(name==='sha-edit'){$('#modalRoot').innerHTML='';return openForm('sha',id);}
    if(name==='sms-template')return openForm('sms');
    if(name==='sms-send'){el.disabled=true;try{const r=await api('/api/communications/'+id+'/send','POST',{});await refresh();toast(r.status==='Test-only'?'Written to the send log · not sent (test mode).':r.status==='Sent'?'SMS sent.':'SMS failed: '+(r.error||'provider error'));}catch(e){toast(e.message);el.disabled=false;}return;}
    if(name==='sms-run-due'){el.disabled=true;try{const r=await api('/api/sms/run-due','POST',{});await refresh();toast((r.provider==='stub'?r.testOnly+' written in test mode':r.sent+' sent')+' · '+r.alreadySent+' already sent · '+r.skippedNoConsent+' skipped (no consent or phone)'+(r.failed?' · '+r.failed+' failed':''));}catch(e){toast(e.message);}el.disabled=false;return;}
    if(name==='batch-receive')return openForm('batch',id);
    if(name==='batch-remove'){formCtx.batch=el.dataset.batch;return openForm('batch-remove',id);}
    if(name==='reorder-edit')return openForm('reorder',id);
    if(name==='queue-token'){if(!confirm('Create a new waiting-room display link? Any older link stops working.'))return;try{const r=await api('/api/queue-display/token','POST',{});await refresh();const url=location.origin+r.path;$('#modalRoot').innerHTML='<div class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true"><header class="modal-head"><div><h2>Waiting-room display link</h2><p>Open this link on the waiting-room screen. It is shown only once.</p></div><button class="modal-close" data-action="modal-close" aria-label="Close">×</button></header><div class="modal-body"><div class="credential-panel"><span>Display link · shows queue numbers only</span><strong>'+safe(url)+'</strong></div><p class="form-hint">Anyone with this link can see today’s queue numbers and rooms, but never names. Create a new link to turn this one off.</p><div class="modal-actions"><button class="button" data-action="copy-text" data-text="'+safe(url)+'">Copy link</button><button class="button primary" data-action="modal-close">Done</button></div></div></section></div>';}catch(e){toast(e.message);}return;}
    if(name==='copy-text'){try{await navigator.clipboard.writeText(el.dataset.text);toast('Copied.');}catch{toast('Copy the link manually.');}return;}
    if(name==='moh-print'){window.print();return;}
    if(name==='moh-csv'){mohCsv(el.dataset.kind);return;}
    if(name==='mch-open'||name==='patient-mch'){if(name==='patient-mch')$('#modalRoot').innerHTML='';return openMch(id);}
    if(name==='anc-edit'){return openForm('anc',id);}
    if(name==='anc-close'){if(!confirm('Close this ANC profile as delivered?'))return;try{await api('/api/mch/anc/'+id+'/status','PATCH',{status:'Delivered'});toast('ANC profile closed.');await openMch(mchPatientId);}catch(e){toast(e.message);}return;}
    if(name==='anc-contact'){formCtx.n=el.dataset.n;return openForm('anc-contact',id);}
    if(name==='growth-add')return openForm('growth',id);
    if(name==='imm-give'){formCtx.code=el.dataset.code;return openForm('immunisation',id);}
    if(name==='offline-view')return showOfflineQueue();
    if(name==='offline-discard'){await IDB.del(id).catch(()=>{});await refreshOfflineState();return showOfflineQueue();}
    if(name==='offline-retry'){closeModal();await syncOffline();return;}
    let route='',method='POST',body={};
    if(name==='checkin'||name==='complete'||name==='no-show'){route='/api/appointments/'+id+'/status';method='PATCH';body={status:name==='checkin'?'Checked in':name==='no-show'?'No-show':'Completed'};}
    if(name==='waitlist-cancel'){route='/api/waitlist/'+id+'/status';method='PATCH';body={status:'Cancelled'};}
    if(name==='handoff-status'){route='/api/continuity-mesh/'+id+'/status';method='PATCH';body={status:el.dataset.status};}
    if(name==='care-complete'){route='/api/care/'+id+'/status';method='PATCH';body={status:'Completed'};}
    if(name==='invoice-pay'){route='/api/invoices/'+id+'/payment';body={method:'M-Pesa'};}
    if(name==='dispense-prescription'){route='/api/prescriptions/'+id+'/dispense';body={};}
    if(name==='adjust-stock')return openForm('stock',id);
    if(name==='lab-result')return openForm('lab-result',id);
    if(name==='staff-toggle'){const person=db.staff.find(x=>x.id===id);route='/api/users/'+id+'/status';method='PATCH';body={active:person.status!=='Active'};}
    if(name==='onboarding-dismiss'){localStorage.setItem('afycore-onboarding-'+user.id,'done');render();return;}
    if(name==='onboarding-show'){localStorage.removeItem('afycore-onboarding-'+user.id);render();return;}
    if(name==='onboarding-dismiss'){localStorage.setItem('afycore-onboarding-'+user.id,'done');render();return;}
    if(name==='onboarding-show'){localStorage.removeItem('afycore-onboarding-'+user.id);render();return;}
    if(name==='reset-demo'){toast('Demo records are not included in the production database.');return;}
    if(!route)return;
    el.disabled=true;
    try{await api(route,method,body);if(name==='handoff-status')closeModal();await refresh();toast('Updated successfully.');}
    catch(e){toast(e.message);el.disabled=false;}
  }
  async function navigate(next){
    if(!permissions.routes.includes(next))return;
    page=next;query='';$('#sidebar').classList.remove('open');$('#sidebarScrim').classList.remove('open');$('#mobileMenu').setAttribute('aria-expanded','false');
    animate=true;
    if(['overview','patients','appointments','clinical','billing','pharmacy','laboratory','staff','continuity','referrals','mesh','communications','reports','claims','stock','moh','mch'].includes(next)){
      const slow=setTimeout(()=>{$('#workspace').innerHTML=skeleton();},160);
      try{await refresh();}catch(e){toast(e.message);render();}finally{clearTimeout(slow);}
    }else render();
    window.scrollTo({top:0,behavior:'smooth'});
  }
  document.addEventListener('click',e=>{
    const act=e.target.closest('[data-action]');
    if(act){e.preventDefault();action(act.dataset.action,act);return;}
    const link=e.target.closest('[data-page]');
    if(link)navigate(link.dataset.page);
  });
  document.addEventListener('keydown',e=>{if(e.key==='Tab')document.body.classList.add('keyboard-user');if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();if($('#paletteRoot').innerHTML)closePalette();else openPalette();return;}if(e.key==='Escape'){if($('#paletteRoot').innerHTML){closePalette();return;}closeModal();$('#sidebar').classList.remove('open');$('#sidebarScrim').classList.remove('open');$('#mobileMenu').setAttribute('aria-expanded','false');}});
  function toggleMobileNav(force){const open=typeof force==='boolean'?force:!$('#sidebar').classList.contains('open');$('#sidebar').classList.toggle('open',open);$('#sidebarScrim').classList.toggle('open',open);$('#mobileMenu').setAttribute('aria-expanded',String(open));}
  $('#mobileMenu').onclick=()=>toggleMobileNav();
  $('#sidebarScrim').onclick=()=>toggleMobileNav(false);
  $('#notifications').onclick=()=>toast(db.appointments.filter(a=>a.status==='Scheduled').length+' scheduled appointments · '+db.medicines.filter(m=>m.stock<=m.reorder).length+' low-stock medicines');
  $('#globalSearch').onfocus=e=>{const v=e.currentTarget.value;e.currentTarget.value='';e.currentTarget.blur();openPalette(v);};
  $('#themeToggle').onclick=()=>action('theme-toggle',document.body);
  applyTheme();
  initialize();
})();
