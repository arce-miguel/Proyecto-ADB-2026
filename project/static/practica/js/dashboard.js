(function(){
  var r=document.documentElement,b=document.getElementById('tema');
  function set(t){
    if(t==='light'){r.setAttribute('data-theme','light')}else{r.removeAttribute('data-theme')}
    b.querySelector('span').textContent=t==='light'?'Claro':'Oscuro';
    b.setAttribute('aria-pressed',t==='light'?'true':'false');
    try{localStorage.setItem('tema2',t)}catch(e){}
  }
  var s='dark';
  try{s=localStorage.getItem('tema2')||'dark'}catch(e){}
  set(s);
  b.addEventListener('click',function(){set(r.getAttribute('data-theme')==='light'?'dark':'light')});
})();
var $=function(i){return document.getElementById(i)};
var I=[];
var M=['Control de acceso','Configuración','Bases de datos','Consultas optimizadas','Respaldo y recuperación','Alertas','Recomendaciones','Desempeño','Errores severos','Análisis de trazas','Advertencias y predicciones','Planeación de capacidad','Clasificación de datos'];
var QD={'server':'Estado y recursos de cada instancia','security':'Usuarios, roles y bitácora','soon:Puerta de enlace':'Conexiones y puertos','soon:Documentos':'Informes y exportaciones'};
var LB={ok:'Excelente',warn:'Atención',bad:'Crítico'};
var cur=null,vw='home',rec=[];
function hl(s){var fr=100-s.res.disk,f=[['Alertas activas ('+s.alerts.length+')',Math.min(30,s.alerts.length*10)],['Uso de CPU ('+s.res.cpu+' %)',s.res.cpu>80?15:s.res.cpu>60?5:0],['Espacio libre ('+fr+' %)',fr<10?25:fr<20?12:0],['Errores recientes ('+s.errors.length+')',Math.min(15,s.errors.length*3)]];var p=f.reduce(function(a,x){return a+x[1]},0);return{n:100-p,f:f}}
function lv(n){return n>=85?'ok':n>=65?'warn':'bad'}
function dc(s){var l=lv(hl(s).n);return !s.mon?'off':l==='ok'?'':l}
function byId(v){return I.filter(function(s){return s.id===v})[0]}
function lab(k){var p=k.split(':'),v=p.slice(1).join(':');return p[0]==='inst'?'Servidor · '+byId(v).name:p[0]==='soon'?v:p[0]==='dbs'?'Bases de datos':p[0]==='cap'?'Planeación de capacidad':p[0]==='queries'?'Consultas optimizadas':p[0]==='backup'?'Respaldo y recuperación':p[0]==='alerts'?'Alertas':p[0]==='errors'?'Errores severos':p[0]==='trace'?'Análisis de trazas':p[0]==='security'?'Control de acceso':p[0]==='config'?'Configuración':p[0]==='recs'?'Recomendaciones':p[0]==='perf'?'Desempeño':p[0]==='classify'?'Clasificación de datos':p[0]==='warn'?'Advertencias y predicciones':'Inicio'}
function bars(id,o){$(id).innerHTML=[['CPU','cpu','g'],['RAM','ram','b'],['Disco','disk','y']].map(function(r){return `<div class='res'><label>${r[0]}</label><div class='track'><i class='${r[2]}' style='width:${o[r[1]]}%'></i></div><em>${o[r[1]]}%</em></div>`}).join('')}
function lst(id,a,e){$(id).innerHTML=a.length?a.map(function(x){return '<li>'+esc(x)+'</li>'}).join(''):`<li class='empty'>${e}</li>`}
function tc(t){return t==='Producción'?'t-prod':t==='Crítico'?'t-crit':t==='Datos confidenciales'?'t-conf':''}
function tags(){
  var el=$('tags');el.innerHTML='';
  cur.tags.forEach(function(t,i){
    var s=document.createElement('span');s.className='tag '+tc(t);s.textContent=t;
    var b=document.createElement('button');b.type='button';b.textContent='×';b.setAttribute('aria-label','Quitar etiqueta '+t);
    b.onclick=function(){cur.tags.splice(i,1);persist();tags()};s.appendChild(b);el.appendChild(s);
  });
  var a=document.createElement('button');a.type='button';a.className='tag add';a.textContent='+ Agregar etiqueta';
  a.onclick=function(){
    var n=document.createElement('input'),d=0;n.className='taginp';n.placeholder='Nueva etiqueta';n.setAttribute('list','tag-sug');n.setAttribute('aria-label','Nueva etiqueta');
    function end(ok){if(d)return;d=1;var v=n.value.trim();if(ok&&v&&cur.tags.indexOf(v)<0){cur.tags.push(v);persist()}tags()}
    n.onkeydown=function(e){if(e.key==='Enter')end(true);if(e.key==='Escape')end(false)};n.onblur=function(){end(true)};
    el.replaceChild(n,a);n.focus();
  };
  el.appendChild(a);
}
function favs(){$('favs').innerHTML=I.map(function(s){return `<a href='#' data-go='inst:${s.id}'${vw==='server'&&cur.id===s.id?` class='on'`:''}><span class='dot ${dc(s)}'></span>${esc(s.name)}</a>`}).join('')}
function fill(){
  var s=cur,h=hl(s),l=lv(h.n);
  $('s-name').textContent=s.alias;
  document.querySelectorAll('[data-f]').forEach(function(e){var k=e.getAttribute('data-f');e.textContent=k==='mon'?(s.mon?'Activo':'En pausa'):(k==='hb'&&!s.mon)?'Monitoreo en pausa':s[k]});
  $('g-n').textContent=h.n;$('g-arc').setAttribute('stroke-dasharray',h.n+' 100');$('g-l').textContent=LB[l];$('g-svg').setAttribute('aria-label','Health score '+h.n);
  $('g-calc').innerHTML=h.f.map(function(x){return `<div class='row'><span>${x[0]}</span><b>${x[1]?'−'+x[1]:'0'}</b></div>`}).join('')+'<small>Puntaje = 100 menos las penalizaciones por alertas, CPU, espacio libre y errores.</small>';
  var m=$('mon');m.classList.toggle('paused',!s.mon);m.setAttribute('aria-pressed',s.mon?'true':'false');$('mon-t').textContent=s.mon?'Monitoreo activo':'Monitoreo en pausa';
  bars('res-s',s.res);bars('res-p',s.pg);
  $('al-n').textContent=s.alerts.length;$('er-n').textContent=s.errors.length;
  lst('al-l',s.alerts,'Sin alertas activas');lst('er-l',s.errors,'Sin errores en las últimas 24 h');
  tags();favs();cpuv();spacev();
}
function home(){
  $('inst-list').innerHTML=I.map(function(s){var n=hl(s).n;return `<button class='irow' data-go='inst:${s.id}'><span class='dot ${dc(s)}'></span><span class='i-n'><b>${esc(s.name)}</b><small>${esc(s.alias)} · ${s.engine} ${s.version}${s.mon?'':' · en pausa'}</small></span><span class='badge ${lv(n)}'>${n}</span></button>`}).join('');
  $('recents').innerHTML=rec.map(function(k){return `<button class='irow' data-go='${k}'><span class='i-n'><b>${esc(lab(k))}</b><small>${k.indexOf('inst:')===0?'Servidores':'Módulo'}</small></span></button>`}).join('');
  if(!I.length)$('inst-list').innerHTML="<p class='sel-info'>Aún no hay servidores enrolados. Usa «Enrolar servidor».</p>";
  servers();
}
function servers(){
  $('sv-count').textContent=I.length+(I.length===1?' instancia enrolada':' instancias enroladas');
  if(!I.length){$('sv-body').innerHTML="<tr><td colspan='7' class='sel-info' style='padding:18px'>Sin servidores enrolados todavía.</td></tr>";return}
  $('sv-body').innerHTML=I.map(function(s){var n=hl(s).n;return `<tr data-go='inst:${s.id}'><td><div class='cell'><span class='dot ${dc(s)}'></span><div class='i-n'><a href='#' data-go='inst:${s.id}'><b>${esc(s.name)}</b></a><small>${esc(s.alias)} · ${s.plat}</small></div></div></td><td>${s.engine} ${s.version}</td><td>${s.ed}</td><td>${s.dbs}</td><td><span class='badge ${lv(n)}'>${n}</span></td><td>${s.chk}</td><td>${s.mon?'Activo':'En pausa'}</td></tr>`}).join('');
}
var dsel=0,RL={ok:'Riesgo bajo',warn:'Riesgo medio',bad:'Riesgo alto'};
function sg(v,a,b){return v<=a?'ok':v<=b?'warn':'bad'}
function wr(a,b){var o={ok:0,warn:1,bad:2};return o[a]>=o[b]?a:b}
function dcl(x){return x==='ok'?'':x}
function sync(){document.querySelectorAll('.isel').forEach(function(s){s.innerHTML=I.map(function(i){return `<option value='${i.id}'${i.id===cur.id?' selected':''}>${esc(i.name)} · ${esc(i.alias)}</option>`}).join('')})}
function info(){
  var d=cur.dbl[dsel];if(!d)return;
  $('db-sel').innerHTML='Base seleccionada: <b>'+esc(d.n)+'</b> · '+esc(cur.name);
  var ro=d.sys||d.snap||!d.on;
  document.querySelectorAll('[data-op]').forEach(function(b){
    var o=b.dataset.op;
    if(o==='drop_snapshot'){b.hidden=!d.snap;b.disabled=false;return}
    b.disabled=o==='exclude'?false:ro;
    b.title=b.disabled?(d.sys?'No disponible para bases del sistema':d.snap?'No disponible para snapshots':'La base debe estar en línea'):'';
  });
  $('op-excl').textContent=d.ex?'Incluir en el monitoreo':'Excluir del monitoreo';
}
function dbv(){
  var L=cur.dbl;if(dsel>=L.length)dsel=0;
  $('db-body').innerHTML=L.map(function(d,i){
    var q=d.on?sg(d.io,20,30):'',tg=(d.sys?`<span class='xb'>Sistema</span>`:'')+(d.snap?`<span class='xb'>Snapshot</span>`:'')+(d.ex?`<span class='xb'>Excluida</span>`:'');
    return `<tr class='${i===dsel?'on':''} ${d.ex?'ex':''}'><td><label><input type='radio' name='dbsel' value='${i}'${i===dsel?' checked':''}><b>${esc(d.n)}</b>${tg}</label></td><td>${d.m}</td><td><span class='cell'><span class='dot ${d.on?'':'off'}'></span>${d.on?'En línea':'Fuera de línea'}</span></td><td>${d.gb} GB</td><td>${d.on?d.mem+' GB':'—'}</td><td>${d.on?d.cpu+' %':'—'}</td><td>${d.on?`<span class='cell'><span class='dot ${dcl(q)}'></span>${d.io} ms</span>`:'—'}</td></tr>`}).join('');
  info();
}
var OPM={copy:'Copia de “@” en cola. Se creará @_copia en la misma instancia (simulado).',snap:'Snapshot de “@” generado correctamente (simulado).',move:'Movimiento de archivos de datos/log de “@” programado (simulado).'};
$('db-body').addEventListener('click',function(e){var tr=e.target.closest('tr');if(tr&&!e.target.closest('label'))tr.querySelector('input').click()});
$('db-body').addEventListener('change',function(e){dsel=+e.target.value;document.querySelectorAll('#db-body tr').forEach(function(r,i){r.classList.toggle('on',i===dsel)});info();$('db-note').hidden=true});
function opmsg(t,err){var n=$('db-note');n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function callOp(body){
  document.querySelectorAll('[data-op]').forEach(function(b){b.disabled=true});
  opmsg('Ejecutando la operación en el servidor…');
  return api('POST','/api/instancias/'+cur.id+'/operaciones/',body)
    .then(function(j){replaceInst(j.instancia);dbv();opsv();opmsg(j.mensaje)})
    .catch(function(e){info();opmsg(e.message,true)});
}
document.querySelectorAll('[data-op]').forEach(function(b){b.addEventListener('click',function(){
  var d=cur.dbl[dsel],op=b.dataset.op;
  if(op==='move'){MF.elements.confirm.value='';$('m-confirm').textContent='';$('move-note').hidden=true;$('move-info').textContent='Base de datos: '+d.n;MD.showModal();return}
  if(op==='exclude'){callOp({op:d.ex?'include':'exclude',db:d.n});return}
  if(op==='drop_snapshot'&&!window.confirm('¿Eliminar la snapshot «'+d.n+'»?'))return;
  callOp({op:op,db:d.n});
})});
function capv(){
  var c=cur.cap,f=function(x){return Math.round(x*10)/10};
  var R=[['Procesador','núcleos',c.cores,cur.res.cpu,c.lat[0],10],['Memoria','GB',c.mem,cur.res.ram,c.lat[1],2],['Almacenamiento','GB',c.disk,cur.res.disk,c.lat[2],20,c.disk_used]];
  $('cap-cards').innerHTML=R.map(function(r){
    var u=r[1],used=r[6]!=null?r[6]:r[2]*r[3]/100,ideal=Math.ceil(used/.7),ru=sg(r[3],70,85),rl=sg(r[4],r[5],r[5]*1.5),rk=wr(ru,rl),bc={ok:'g',warn:'y',bad:'r'}[rk];
    var reco=ideal>r[2]?`Ampliar a ${ideal} ${u} (+${ideal-r[2]}) para mantener el uso por debajo de 70 %.`:'Capacidad adecuada: el uso se mantiene dentro del límite recomendado.';
    return `<article class='card'><h2>${r[0]}</h2><div class='body'><div class='sem'><span class='dot ${dcl(rk)}'></span>${RL[rk]}</div><div class='track mk' style='margin:14px 0 4px'><i class='${bc}' style='width:${Math.min(100,r[3])}%'></i><u style='left:70%'></u></div><small class='sel-info'>Uso ${r[3]} % · la marca indica el límite recomendado (70 %)</small><div class='row'><span>Total</span><b>${r[2]} ${u}</b></div><div class='row'><span>Disponible</span><b>${f(r[2]-used)} ${u}</b></div><div class='row'><span>Utilizado</span><b>${f(used)} ${u}</b></div><div class='row'><span>Ideal a tener</span><b>${ideal} ${u}</b></div><div class='row'><span>Latencia (ideal ≤ ${r[5]} ms)</span><b><span class='cell' style='justify-content:flex-end'><span class='dot ${dcl(rl)}'></span>${r[4]} ms</span></b></div>${r[0]==='Almacenamiento'?volhtml():''}<div class='reco'>${reco}</div></div></article>`}).join('');
}
function projv(){
  if(cur.hs.length<3){$('pj').innerHTML='';$('pj-k').innerHTML="<p class='sel-info'>Aún no hay histórico suficiente: se necesitan lecturas de al menos 3 meses.</p>";return}
  var h=cur.hs,n=h.length,tot=cur.cap.disk,mx=0,my=0,sxx=0,sxy=0,i,P=6;
  for(i=0;i<n;i++){mx+=i;my+=h[i]}mx/=n;my/=n;
  for(i=0;i<n;i++){sxx+=(i-mx)*(i-mx);sxy+=(i-mx)*(h[i]-my)}
  var b=sxy/sxx,cu=h[n-1],mo=b>0?(tot-cu)/b:Infinity,end=cu+b*P,ym=Math.max(tot,end)*1.1,W=640,H=250,L=48,B=28,T=12,Rr=16,N=n+P;
  function X(k){return L+k*(W-L-Rr)/(N-1)}function Y(v){return T+(H-T-B)*(1-v/ym)}
  var NM=['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
  function lb(k){var d=new Date(),m=d.getMonth()+k-(n-1);return NM[((m%12)+12)%12]+' '+String(d.getFullYear()+Math.floor(m/12)).slice(2)}
  var g='',t;
  for(t=0;t<=4;t++){var v=ym*t/4;g+=`<line x1='${L}' x2='${W-Rr}' y1='${Y(v)}' y2='${Y(v)}' stroke='var(--line)'/><text x='${L-8}' y='${Y(v)+4}' text-anchor='end' font-size='11' fill='var(--muted)'>${Math.round(v)}</text>`}
  for(i=0;i<N;i+=3)g+=`<text x='${X(i)}' y='${H-8}' text-anchor='middle' font-size='11' fill='var(--muted)'>${lb(i)}</text>`;
  g+=`<line x1='${L}' x2='${W-Rr}' y1='${Y(tot)}' y2='${Y(tot)}' stroke='var(--bad)' stroke-dasharray='6 4'/><text x='${W-Rr}' y='${Y(tot)-6}' text-anchor='end' font-size='11' fill='var(--bad)'>Capacidad ${tot} GB</text>`;
  g+=`<polyline points='${h.map(function(y,k){return X(k)+','+Y(y)}).join(' ')}' fill='none' stroke='var(--accent)' stroke-width='3' stroke-linejoin='round'/><polyline points='${X(n-1)+','+Y(cu)+' '+X(N-1)+','+Y(end)}' fill='none' stroke='#f7b955' stroke-width='3' stroke-dasharray='7 5'/><circle cx='${X(n-1)}' cy='${Y(cu)}' r='5' fill='var(--accent)'/>`;
  $('pj').innerHTML=g;
  var rk=mo>12?'ok':mo>=6?'warn':'bad',when=isFinite(mo)?'~'+Math.max(0,Math.round(mo))+' meses ('+lb(n-1+Math.round(mo))+')':'Sin crecimiento';
  $('pj-k').innerHTML=`<div><b>${Math.round(b*10)/10} GB/mes</b><span class='k'>Crecimiento medio</span></div><div><b>${cu} de ${tot} GB</b><span class='k'>Uso actual</span></div><div><b>${Math.round(end)} GB</b><span class='k'>Proyección a 6 meses</span></div><div><b><span class='sem'><span class='dot ${dcl(rk)}'></span>${when}</span></b><span class='k'>Saturación estimada</span></div>`;
}
function unit3(t){sync();if(t==='dbs'){dbv();opsv()}else if(t==='cap'){capv();projv()}else if(t==='queries')qv();else if(t==='backup')bkv();else if(t==='alerts')alv();else if(t==='errors')erv(true);else if(t==='trace')trv();else if(t==='security')secv();else if(t==='config')cfv();else if(t==='recs')rcv();else if(t==='perf')pfv();else if(t==='classify')clv();else if(t==='warn')wnv()}
document.querySelectorAll('.isel').forEach(function(s){s.addEventListener('change',function(){cur=byId(s.value);dsel=0;$('db-note').hidden=true;unit3(vw);fill()})});
function go(k){
  var p=k.split(':'),t=p[0],v=p.slice(1).join(':');
  if(t==='server'){if(!I.length)return go('home');return go('inst:'+(cur||I[0]).id)}
  var view=t==='inst'?'server':t;
  ['home','server','dbs','cap','queries','backup','alerts','errors','trace','security','config','recs','perf','classify','warn','soon'].forEach(function(x){$('v-'+x).hidden=x!==view});
  vw=view;
  if(t==='inst'){cur=byId(v);fill()}
  if(t==='soon')$('soon-t').textContent=v;
  if(UV[t]){if(t!=='security'){if(!I.length)return go('home');if(!cur)cur=I[0]}document.querySelector('.mods').open=true;unit3(t)}
  if(t==='home')home();else rec=[k].concat(rec.filter(function(x){return x!==k})).slice(0,5);
  favs();
  document.querySelectorAll('aside nav a').forEach(function(a){var g=a.getAttribute('data-go');a.classList.toggle('on',g===k||(g==='server'&&t==='inst'))});
  window.scrollTo(0,0);
}
var MK={'Bases de datos':'dbs','Planeación de capacidad':'cap','Consultas optimizadas':'queries','Respaldo y recuperación':'backup','Alertas':'alerts','Errores severos':'errors','Análisis de trazas':'trace','Control de acceso':'security','Configuración':'config','Recomendaciones':'recs','Desempeño':'perf','Clasificación de datos':'classify','Advertencias y predicciones':'warn'};
$('mods').innerHTML=M.map(function(m){return `<a href='#' data-go='${MK[m]||'soon:'+m}'>${m}</a>`}).join('');
$('quick').innerHTML=Object.keys(QD).map(function(k){var a=document.querySelector(`aside nav a[data-go='${k}']`);return `<button class='qc' data-go='${k}'>${a.querySelector('svg').outerHTML}<b>${a.textContent.trim()}</b><small>${QD[k]}</small></button>`}).join('');
$('mon').onclick=function(){cur.mon=!cur.mon;persist();fill()};
document.addEventListener('click',function(e){var a=e.target.closest('[data-go]');if(a){e.preventDefault();go(a.getAttribute('data-go'))}});
/* ===== Integración con Django ===== */
var CSRF=(document.querySelector('meta[name="csrf-token"]')||{}).content||'';
function api(method,url,body){
  return fetch(url,{method:method,credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRFToken':CSRF},body:body?JSON.stringify(body):undefined})
    .then(function(r){return r.json().catch(function(){return{}}).then(function(j){if(!r.ok)throw new Error(j.error||('Error del servidor ('+r.status+')'));return j})});
}
function persist(){if(cur)api('POST','/api/instancias/'+cur.id+'/actualizar/',{tags:cur.tags,mon:cur.mon}).catch(function(){})}
function load(){return api('GET','/api/instancias/').then(function(j){I=j.instancias;cur=I[0]||null;rec=[]})}
function replaceInst(n){var k=-1;I.forEach(function(s,i){if(s.id===n.id)k=i});if(k<0)I.push(n);else I[k]=n;cur=n}

$('refresh').onclick=function(){
  var b=this,t=b.querySelector('span'),n=$('rf-note');
  n.hidden=true;b.disabled=true;t.textContent='Actualizando…';
  api('POST','/api/instancias/'+cur.id+'/refrescar/')
    .then(function(j){replaceInst(j.instancia);fill()})
    .catch(function(e){n.textContent='No se pudo actualizar: '+e.message;n.hidden=false})
    .then(function(){b.disabled=false;t.textContent='Actualizar datos'});
};

var ED=$('enroll-dlg'),EF=$('enroll-form');
var RQ={alias:'Alias requerido',host:'Dirección del servidor requerida',port:'Puerto requerido',username:'Usuario requerido',password:'Contraseña requerida'};
function eclear(){Object.keys(RQ).forEach(function(k){$('e-'+k).textContent='';EF.elements[k].setAttribute('aria-invalid','false')});$('enroll-note').hidden=true}
$('enroll').onclick=function(){EF.reset();eclear();ED.showModal();EF.elements.alias.focus()};
$('enroll-cancel').onclick=function(){ED.close()};
EF.addEventListener('submit',function(e){
  e.preventDefault();eclear();
  var f=EF.elements,bad=null,p=parseInt(f.port.value,10);
  Object.keys(RQ).forEach(function(k){
    var v=f[k].value.trim(),m=null;
    if(!v)m=RQ[k];else if(k==='port'&&(!/^\d+$/.test(v)||p<1||p>65535))m='Puerto no válido (1 a 65535)';
    if(m){$('e-'+k).textContent=m;f[k].setAttribute('aria-invalid','true');if(!bad)bad=f[k]}
  });
  if(bad){bad.focus();return}
  var btn=$('enroll-go');btn.disabled=true;btn.textContent='Probando conexión…';
  api('POST','/api/instancias/enrolar/',{alias:f.alias.value.trim(),host:f.host.value.trim(),port:p,platform:f.platform.value,access_mode:f.access_mode.value,auth_type:f.auth_type.value,username:f.username.value.trim(),password:f.password.value,encrypt:f.encrypt.checked,trust_cert:f.trust_cert.checked,os_user:f.os_user.value.trim(),os_password:f.os_password.value})
    .then(function(j){ED.close();replaceInst(j.instancia);go('inst:'+j.instancia.id)})
    .catch(function(er){var n=$('enroll-note');n.textContent=er.message;n.hidden=false})
    .then(function(){btn.disabled=false;btn.textContent='Probar y enrolar'});
});

function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function volhtml(){return (cur.cap.vols||[]).map(function(v){var q=sg(v.pct,70,85);return `<div class='row'><span>${esc(v.m)}</span><b><span class='cell' style='justify-content:flex-end'><span class='dot ${dcl(q)}'></span>${v.free} GB libres de ${v.total} GB (${v.pct} %)</span></b></div>`}).join('')}
function opsv(){
  var L=cur.ops||[];
  $('op-body').innerHTML=L.length?L.map(function(o){
    var c=o.st==='ok'?'ok':o.st==='error'?'bad':'warn',t=o.st==='ok'?'Correcta':o.st==='error'?'Con error':'En curso';
    return `<tr><td>${esc(o.when)}</td><td>${esc(o.k)}</td><td>${esc(o.db)}</td><td><span class='badge ${c}'>${t}</span></td><td class='opd'>${esc(o.d)}</td></tr>`}).join(''):"<tr><td colspan='5' class='sel-info' style='padding:18px'>Aún no hay operaciones.</td></tr>";
}
var MD=$('move-dlg'),MF=$('move-form');
$('move-cancel').onclick=function(){MD.close()};
MF.addEventListener('submit',function(e){
  e.preventDefault();
  var f=MF.elements,d=cur.dbl[dsel];
  if(f.confirm.value.trim()!==d.n){$('m-confirm').textContent='Escribe exactamente: '+d.n;f.confirm.focus();return}
  $('m-confirm').textContent='';$('move-note').hidden=true;
  var b=$('move-go');b.disabled=true;b.textContent='Moviendo…';
  api('POST','/api/instancias/'+cur.id+'/operaciones/',{op:'move',db:d.n,data_dir:f.data_dir.value.trim(),log_dir:f.log_dir.value.trim(),confirm:f.confirm.value.trim()})
    .then(function(j){MD.close();replaceInst(j.instancia);dbv();opsv();opmsg(j.mensaje)})
    .catch(function(er){var n=$('move-note');n.textContent=er.message;n.hidden=false})
    .then(function(){b.disabled=false;b.textContent='Mover archivos'});
});

var UV={dbs:1,cap:1,queries:1,backup:1,alerts:1,errors:1,trace:1,security:1,config:1,recs:1,perf:1,classify:1,warn:1};

/* ===== Unidad 4: consultas optimizadas ===== */
var QR=[];
function qnote(t,err){var n=$('q-note');n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function qr(){
  var f=($('q-filter').value||'').toLowerCase();
  var L=QR.filter(function(x){return !f||(x.obj+' '+x.db+' '+x.rec+' '+x.kind).toLowerCase().indexOf(f)>-1});
  $('q-count').textContent=L.length+' de '+QR.length;
  $('q-body').innerHTML=L.length?L.map(function(x){
    var c=x.pct>=50?'bad':x.pct>=25?'warn':'ok';
    return `<tr><td>${x.id}</td><td><b>${esc(x.obj)}</b><br><small class='sel-info'>${esc(x.kind)}</small></td><td>${esc(x.db)}</td><td><span class='badge ${c}'>${x.pct} %</span></td><td>${esc(x.when)}</td><td class='opd'>${esc(x.rec)}</td></tr>`}).join('')
    :"<tr><td colspan='6' class='sel-info' style='padding:18px'>Sin resultados. Presiona «Analizar ahora» para revisar la instancia.</td></tr>";
}
function qv(){
  $('q-note').hidden=true;
  api('GET','/api/instancias/'+cur.id+'/consultas/').then(function(j){QR=j.consultas;qr()}).catch(function(e){QR=[];qr();qnote(e.message,true)});
}
$('q-filter').addEventListener('input',qr);
$('q-run').onclick=function(){
  var b=this;b.disabled=true;b.textContent='Analizando…';$('q-note').hidden=true;
  api('POST','/api/instancias/'+cur.id+'/consultas/analizar/')
    .then(function(j){QR=j.consultas;qr();qnote('Análisis terminado: '+j.total+(j.total===1?' hallazgo.':' hallazgos.'))})
    .catch(function(e){qnote(e.message,true)})
    .then(function(){b.disabled=false;b.textContent='Analizar ahora'});
};

/* ===== Unidad 5: respaldo y recuperación ===== */
var BK={tab:'activas',d:{activas:[],historial:[],insight:null},t:null},RSID=null;
function bknote(t,err){var n=$('bk-note');n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function elapsed(ms){var s=Math.max(0,Math.round((Date.now()-ms)/1000));return Math.floor(s/60)+':'+('0'+(s%60)).slice(-2)+' min'}
function bkload(light){
  clearTimeout(BK.t);
  return api('GET','/api/instancias/'+cur.id+'/respaldos/'+(light?'?ligero=1':''))
    .then(function(j){
      BK.d.activas=j.activas;BK.d.historial=j.historial;if(j.insight)BK.d.insight=j.insight;bkr();
      if(j.activas.length)BK.t=setTimeout(function(){if(vw==='backup')bkload(true)},3000);
    }).catch(function(e){bknote(e.message,true)});
}
function bkv(){$('bk-note').hidden=true;BK.d.insight=null;bkr();bkload(false)}
function bkr(){
  var D=BK.d,h='';
  $('bk-n').textContent=D.activas.length||'';
  document.querySelectorAll('.tab').forEach(function(b){var on=b.dataset.tab===BK.tab;b.classList.toggle('on',on);b.setAttribute('aria-selected',on?'true':'false')});
  if(BK.tab==='activas'){
    h=D.activas.length?`<table class='tbl'><thead><tr><th>Operación</th><th>Base de datos</th><th>Solicitó</th><th>Inicio</th><th>Transcurrido</th><th>Estado</th></tr></thead><tbody>`+D.activas.map(function(o){
      return `<tr><td>${esc(o.kl)} ${esc(o.bk)}</td><td>${esc(o.db)}</td><td>${esc(o.by)}</td><td>${esc(o.when)}</td><td>${elapsed(o.start)}</td><td><span class='badge warn'>En curso</span></td></tr>`}).join('')+`</tbody></table>`
      :`<p class='sel-info' style='padding:18px'>No hay operaciones activas.</p>`;
  }else if(BK.tab==='historial'){
    h=D.historial.length?`<table class='tbl'><thead><tr><th>Fecha</th><th>Operación</th><th>Base de datos</th><th>Solicitó</th><th>Estado</th><th>Tamaño</th><th>Ubicación del archivo</th><th>Detalle</th><th></th></tr></thead><tbody>`+D.historial.map(function(o){
      return `<tr><td>${esc(o.when)}</td><td>${esc(o.kl)} ${esc(o.bk)}</td><td>${esc(o.db)}</td><td>${esc(o.by)}</td><td><span class='badge ${o.st==='ok'?'ok':'bad'}'>${o.st==='ok'?'Correcta':'Con error'}</span></td><td>${o.size!=null?o.size+' MB':'—'}</td><td class='opd'>${esc(o.path||'—')}${o.cleaned?" <span class='xb'>Eliminado</span>":''}</td><td class='opd'>${esc(o.d)}</td><td>${o.can_restore?`<button class='rowbtn' type='button' data-restore='${o.id}'>Restaurar</button>`:''}</td></tr>`}).join('')+`</tbody></table>`
      :`<p class='sel-info' style='padding:18px'>Aún no hay operaciones en el historial.</p>`;
  }else{
    var n=D.insight;
    if(!n){h=`<p class='sel-info' style='padding:18px'>Cargando indicadores…</p>`}
    else{
      h=`<div class='body'><div class='kpis'><div><b>${n.ok}</b><span class='k'>Respaldos correctos (30 días)</span></div><div><b>${n.err}</b><span class='k'>Respaldos con error (30 días)</span></div><div><b>${n.size_gb} GB</b><span class='k'>Ocupado por respaldos registrados</span></div><div><b><span class='sem'><span class='dot ${n.sin?'warn':''}'></span>${n.sin}</span></b><span class='k'>Bases sin respaldo reciente (7 días)</span></div></div>${n.conectado?'':"<p class='note srv-err' style='margin-top:0'>No se pudo leer el historial de msdb; los datos por base pueden estar incompletos.</p>"}</div>`
       +`<table class='tbl'><thead><tr><th>Base de datos</th><th>Modelo de recuperación</th><th>Último completo</th><th>Último diferencial</th><th>Último log</th><th>Estado</th></tr></thead><tbody>`+n.bases.map(function(b){
        var t=b.st==='ok'?'Al día':b.st==='warn'?'Atrasado':'Sin respaldo';
        return `<tr><td><b>${esc(b.n)}</b></td><td>${esc(b.rm)}</td><td>${esc(b.full)}</td><td>${esc(b.diff)}</td><td>${esc(b.log)}</td><td><span class='sem'><span class='dot ${dcl(b.st)}'></span>${t}</span></td></tr>`}).join('')+`</tbody></table>`;
    }
  }
  $('bk-panel').innerHTML=h;
}
document.querySelectorAll('.tab').forEach(function(b){b.onclick=function(){BK.tab=b.dataset.tab;bkr()}});

var BD=$('bk-dlg'),BF=$('bk-form'),RSD=$('rs-dlg'),RSF=$('rs-form'),CLD=$('cl-dlg'),CLF=$('cl-form');
function bkopts(){
  var f=BF.elements,t=f.type.value;
  f.copy_only.disabled=t==='diff';if(t==='diff')f.copy_only.checked=false;
  f.truncate.disabled=t!=='log';
  $('bk-remote').hidden=f.dest.value!=='remote';
}
BF.elements.type.addEventListener('change',bkopts);BF.elements.dest.addEventListener('change',bkopts);
$('bk-new').onclick=function(){
  BF.reset();
  BF.elements.db.innerHTML=cur.dbl.filter(function(d){return d.on&&!d.snap&&d.n!=='tempdb'}).map(function(d){return `<option value='${esc(d.n)}'>${esc(d.n)}</option>`}).join('');
  bkopts();$('bk-dnote').hidden=true;BD.showModal();
};
$('bk-cancel').onclick=function(){BD.close()};
function bkpost(path,body,dlg,noteId,btn,txt0,txt1,msg){
  btn.disabled=true;btn.textContent=txt1;$(noteId).hidden=true;
  api('POST','/api/instancias/'+cur.id+'/respaldos/'+path+'/',body)
    .then(function(){dlg.close();BK.tab='activas';bknote(msg);bkload(false)})
    .catch(function(e){var n=$(noteId);n.textContent=e.message;n.hidden=false})
    .then(function(){btn.disabled=false;btn.textContent=txt0});
}
BF.addEventListener('submit',function(e){
  e.preventDefault();var f=BF.elements;
  bkpost('nuevo',{db:f.db.value,type:f.type.value,dest:f.dest.value,remote_path:f.remote_path.value.trim(),compression:f.compression.checked,truncate:f.truncate.checked,copy_only:f.copy_only.checked,encrypt:f.encrypt.checked},BD,'bk-dnote',$('bk-go'),'Iniciar respaldo','Iniciando…','Respaldo iniciado. Puedes seguirlo en la pestaña Activas.');
});

$('bk-panel').addEventListener('click',function(e){
  var b=e.target.closest('[data-restore]');if(!b)return;
  var o=BK.d.historial.filter(function(x){return String(x.id)===b.dataset.restore})[0];if(!o)return;
  RSID=o.id;RSF.reset();RSF.elements.new_name.value=o.db+'_restaurada';RSF.elements.new_name.disabled=false;
  $('rs-conf').hidden=true;$('rs-note').hidden=true;$('rs-info').textContent='Respaldo: '+o.path+' (base original: '+o.db+')';RSD.showModal();
});
RSF.elements.overwrite.addEventListener('change',function(){var on=this.checked;$('rs-conf').hidden=!on;RSF.elements.new_name.disabled=on});
$('rs-cancel').onclick=function(){RSD.close()};
RSF.addEventListener('submit',function(e){
  e.preventDefault();var f=RSF.elements;
  bkpost('restaurar',{op_id:RSID,new_name:f.new_name.value.trim(),overwrite:f.overwrite.checked,confirm:f.confirm.value.trim()},RSD,'rs-note',$('rs-go'),'Restaurar','Restaurando…','Restauración iniciada. Puedes seguirla en la pestaña Activas.');
});

$('bk-clean').onclick=function(){CLF.reset();$('cl-note').hidden=true;CLD.showModal()};
$('cl-cancel').onclick=function(){CLD.close()};
CLF.addEventListener('submit',function(e){
  e.preventDefault();var f=CLF.elements,d=f.days.value.trim();
  if(!/^\d+$/.test(d)){var n=$('cl-note');n.textContent='Indica un número de días (0 o más).';n.hidden=false;return}
  bkpost('limpiar',{days:parseInt(d,10),delete_files:f.delete_files.checked},CLD,'cl-note',$('cl-go'),'Limpiar','Limpiando…','Limpieza iniciada. El resultado quedará en el historial.');
});

/* ===== Unidad 6: alertas ===== */
var AL=[];
function alr(){
  var all=$('al-filter').value==='all',L=AL.filter(function(a){return all||!a.resolved});
  $('al-count').textContent=L.length+(all?' en total':(L.length===1?' activa':' activas'));
  $('al-body').innerHTML=L.length?L.map(function(a){
    return `<tr><td><span class='badge ${a.level==='crit'?'bad':'warn'}'>${a.level==='crit'?'Crítica':'Advertencia'}</span></td><td class='opd'>${esc(a.msg)}${!a.read?" <span class='xb'>Nueva</span>":''}</td><td>${esc(a.when)}</td><td>${a.resolved?'Resuelta · '+esc(a.rwhen):'Activa'}</td></tr>`}).join('')
    :"<tr><td colspan='4' class='sel-info' style='padding:18px'>No hay alertas.</td></tr>";
}
function alv(){
  api('GET','/api/instancias/'+cur.id+'/alertas/').then(function(j){AL=j.alertas;alr()}).catch(function(){AL=[];alr()});
  api('POST','/api/notificaciones/leer/',{instancia:cur.id}).then(ntload).catch(function(){});
}
$('al-filter').addEventListener('change',alr);

/* ===== Unidad 6: errores severos ===== */
var ER=[];
function enote(t,err){var n=$('er-note');n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function erl(){
  var f=($('er-filter').value||'').toLowerCase(),sv=+$('er-sev').value;
  var L=ER.filter(function(x){return (!sv||(sv===17?x.sev>=17:(x.sev>=11&&x.sev<17)))&&(!f||(x.src+' '+x.no+' '+x.msg).toLowerCase().indexOf(f)>-1)});
  $('er-count').textContent=L.length+' de '+ER.length;
  $('er-body').innerHTML=L.length?L.map(function(x){
    var c=x.sev>=17?'bad':x.sev>=14?'warn':'ok';
    return `<tr><td>${esc(x.src)}</td><td>${x.no}</td><td><span class='badge ${c}'>${x.sev}</span></td><td>${esc(x.when)}</td><td class='opd'>${esc(x.msg)}</td></tr>`}).join('')
    :"<tr><td colspan='5' class='sel-info' style='padding:18px'>Sin errores con ese filtro.</td></tr>";
}
function erv(sync){
  var b=$('er-sync');b.disabled=true;b.textContent='Leyendo el log…';$('er-note').hidden=true;
  api('GET','/api/instancias/'+cur.id+'/errores/'+(sync?(sync==='forzar'?'?sync=forzar':'?sync=1'):''))
    .then(function(j){ER=j.errores;erl();if(j.aviso)enote(j.aviso,true);else if(j.sync)enote('Última lectura del log: '+j.sync)})
    .catch(function(e){ER=[];erl();enote(e.message,true)})
    .then(function(){b.disabled=false;b.textContent='Actualizar'});
}
$('er-filter').addEventListener('input',erl);$('er-sev').addEventListener('change',erl);
$('er-sync').onclick=function(){erv('forzar')};

/* ===== Unidad 6: análisis de trazas ===== */
var TR={estado:null,ev:[]};
function tnote(t,err){var n=$('tr-note');n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function trr(){
  var s=TR.estado||{},st=s.error?'sin conexión':s.running?'en ejecución':s.exists?'detenida':'no creada',c=s.running?'':s.exists?'warn':'off';
  $('tr-state').innerHTML=`<span class='dot ${c}'></span>Sesión de captura: ${st}`;
  $('tr-start').disabled=!!s.running||!!s.error;$('tr-stop').disabled=!s.running;$('tr-drop').disabled=!s.exists;$('tr-read').disabled=!s.running;
  var m={};
  TR.ev.forEach(function(e){e.objs.forEach(function(o){var k=e.db+'|'+o;if(!m[k])m[k]={o:o,db:e.db,n:0,t:{}};m[k].n++;m[k].t[e.kind]=1})});
  var O=Object.keys(m).map(function(k){return m[k]}).sort(function(a,b){return b.n-a.n}).slice(0,10);
  $('tr-obj').innerHTML=O.length?O.map(function(x){return `<tr><td><button class='rowbtn' type='button' data-obj='${esc(x.o)}'>${esc(x.o)}</button></td><td>${esc(x.db)}</td><td>${x.n}</td><td>${esc(Object.keys(x.t).join(', '))}</td></tr>`}).join(''):"<tr><td colspan='4' class='sel-info' style='padding:18px'>Aún no hay objetos correlacionados con eventos.</td></tr>";
  var f=($('tr-filter').value||'').toLowerCase(),k=$('tr-kind').value;
  var L=TR.ev.filter(function(e){return (!k||e.kind===k)&&(!f||(e.db+' '+e.objs.join(' ')+' '+e.user+' '+e.app+' '+e.sum+' '+e.det).toLowerCase().indexOf(f)>-1)});
  $('tr-count').textContent=L.length+' de '+TR.ev.length;
  $('tr-body').innerHTML=L.length?L.map(function(e){
    var c=e.kind==='Consulta lenta'?'warn':'bad';
    return `<tr><td>${esc(e.when)}</td><td><span class='badge ${c}'>${esc(e.kind)}</span></td><td>${esc(e.db||'—')}</td><td>${e.objs.length?e.objs.map(function(o){return `<span class='xb'>${esc(o)}</span>`}).join(' '):'—'}</td><td>${esc(e.user||'—')}<br><small class='sel-info'>${esc(e.app)}</small></td><td class='opd'>${esc(e.sum)}<br><small class='sel-info'>${esc(e.det.slice(0,200))}</small></td></tr>`}).join('')
    :"<tr><td colspan='6' class='sel-info' style='padding:18px'>Sin eventos. Inicia la captura, genera actividad y presiona «Leer eventos».</td></tr>";
}
function trv(){
  api('GET','/api/instancias/'+cur.id+'/trazas/').then(function(j){TR.estado=j.estado;TR.ev=j.eventos;trr();if(j.aviso)tnote(j.aviso,true)}).catch(function(e){TR.estado={error:true};TR.ev=[];trr();tnote(e.message,true)});
}
function tract(accion){
  $('tr-note').hidden=true;
  ['tr-start','tr-stop','tr-read','tr-drop'].forEach(function(i){$(i).disabled=true});
  api('POST','/api/instancias/'+cur.id+'/trazas/accion/',{accion:accion})
    .then(function(j){tnote(j.mensaje)})
    .catch(function(e){tnote(e.message,true)})
    .then(trv);
}
$('tr-start').onclick=function(){tract('iniciar')};$('tr-stop').onclick=function(){tract('detener')};
$('tr-read').onclick=function(){tract('leer')};
$('tr-drop').onclick=function(){if(window.confirm('¿Eliminar la sesión de captura del servidor? Los eventos ya guardados se conservan.'))tract('eliminar')};
$('tr-filter').addEventListener('input',trr);$('tr-kind').addEventListener('change',trr);
$('tr-obj').addEventListener('click',function(e){var b=e.target.closest('[data-obj]');if(!b)return;$('tr-filter').value=b.dataset.obj;trr()});

/* ===== Gráficas del Overview ===== */
function cpuv(){
  var id=cur.id;
  api('GET','/api/instancias/'+id+'/cpu/?h='+$('cpu-range').value)
    .then(function(j){if(cur&&cur.id===id)cpud(j.puntos,+$('cpu-range').value)})
    .catch(function(){cpud([],2)});
}
function cpud(P,h){
  var W=640,H=220,L=40,R=14,T=12,B=26,svg=$('cpu-chart'),g='',v,i;
  for(v=0;v<=100;v+=25){var y=T+(H-T-B)*(1-v/100);g+=`<line x1='${L}' x2='${W-R}' y1='${y}' y2='${y}' stroke='var(--line)'/><text x='${L-8}' y='${y+4}' text-anchor='end' font-size='11' fill='var(--muted)'>${v}%</text>`}
  if(P.length<2){
    svg.innerHTML=g+`<text x='${W/2}' y='${H/2}' text-anchor='middle' font-size='13' fill='var(--muted)'>Aún no hay suficientes lecturas. Ejecuta collect_all o actualiza los datos.</text>`;
    $('cpu-info').textContent='';return;
  }
  var t0=P[0].t,t1=P[P.length-1].t;
  function X(t){return L+(t-t0)*(W-L-R)/Math.max(1,t1-t0)}
  function Y(p){return T+(H-T-B)*(1-p/100)}
  function line(k,col){return `<polyline points='${P.map(function(p){return X(p.t)+','+Y(p[k])}).join(' ')}' fill='none' stroke='${col}' stroke-width='2.5' stroke-linejoin='round'/>`}
  for(i=0;i<5;i++){
    var t=t0+(t1-t0)*i/4,d=new Date(t),hh=('0'+d.getHours()).slice(-2),mm=('0'+d.getMinutes()).slice(-2);
    g+=`<text x='${X(t)}' y='${H-8}' text-anchor='middle' font-size='11' fill='var(--muted)'>${h>24?d.getDate()+'/'+(d.getMonth()+1)+' '+hh+'h':hh+':'+mm}</text>`;
  }
  svg.innerHTML=g+line('sys','var(--accent)')+line('sql','#f7b955');
  var avg=Math.round(P.reduce(function(a,p){return a+p.sys},0)/P.length);
  $('cpu-info').innerHTML=`<span style='color:var(--accent)'>●</span> Servidor &nbsp; <span style='color:#f7b955'>●</span> SQL Server &nbsp; · promedio del servidor: ${avg} %`;
}
$('cpu-range').addEventListener('change',function(){if(cur)cpuv()});

function spacev(){
  var s=cur.space||{data:0,log:0,dbs:[]},tot=s.data+s.log,C=2*Math.PI*52,dp=tot?s.data/tot:0;
  var donut=`<svg viewBox='0 0 140 140' width='150' height='150' role='img' aria-label='Datos ${s.data} GB, log ${s.log} GB'><circle cx='70' cy='70' r='52' fill='none' stroke='#f7b955' stroke-width='18'/><circle cx='70' cy='70' r='52' fill='none' stroke='var(--accent)' stroke-width='18' stroke-dasharray='${C*dp} ${C}' transform='rotate(-90 70 70)'/><text x='70' y='68' text-anchor='middle' font-size='18' font-weight='700' fill='var(--text)'>${Math.round(tot*10)/10}</text><text x='70' y='86' text-anchor='middle' font-size='11' fill='var(--muted)'>GB asignados</text></svg>`;
  var mx=Math.max.apply(null,s.dbs.map(function(d){return d.d+d.l}).concat([0.001]));
  $('space-box').innerHTML=`<div style='display:flex;gap:18px;align-items:center;flex-wrap:wrap'>${donut}<div style='flex:1;min-width:150px'><div class='row'><span><span style='color:var(--accent)'>●</span> Datos</span><b>${s.data} GB (${Math.round(dp*100)} %)</b></div><div class='row'><span><span style='color:#f7b955'>●</span> Log</span><b>${s.log} GB (${tot?Math.round((1-dp)*100):0} %)</b></div></div></div>`
    +s.dbs.map(function(d){return `<div style='margin-top:12px'><div class='row' style='padding:2px 0;border:0'><span>${esc(d.n)}</span><b>${d.d} + ${d.l} GB</b></div><div class='sb'><i style='width:${d.d*100/mx}%;background:var(--accent)'></i><i style='width:${d.l*100/mx}%;background:#f7b955'></i></div></div>`}).join('');
}

/* ===== Notificaciones (campana) ===== */
var NT=[];
function ntr(){
  $('nt-list').innerHTML=NT.length?NT.map(function(a){
    return `<button class='irow' type='button' data-nt='${a.iid}'><span class='dot ${a.level==='crit'?'bad':'warn'}'></span><span class='i-n'><b>${esc(a.inst)}${!a.read?" <span class='xb'>Nueva</span>":''}</b><small>${esc(a.msg)} · ${esc(a.when)}${a.resolved?' · resuelta':''}</small></span></button>`}).join('')
    :"<p class='sel-info' style='padding:18px'>No hay notificaciones.</p>";
}
function ntload(){
  return api('GET','/api/notificaciones/').then(function(j){
    NT=j.items;var n=$('bell-n');n.textContent=j.no_leidas>99?'99+':j.no_leidas;n.hidden=!j.no_leidas;
    if($('nt-dlg').open)ntr();
  }).catch(function(){});
}
$('bell').onclick=function(){ntr();$('nt-dlg').showModal()};
$('nt-close').onclick=function(){$('nt-dlg').close()};
$('nt-read').onclick=function(){api('POST','/api/notificaciones/leer/',{}).then(ntload).catch(function(){})};
$('nt-list').addEventListener('click',function(e){
  var b=e.target.closest('[data-nt]');if(!b)return;
  var s=byId(b.dataset.nt);if(s)cur=s;
  $('nt-dlg').close();if(cur)go('alerts');
});
ntload();setInterval(ntload,30000);

/* ===== Unidad 6: control de acceso ===== */
var SEC={d:null,tab:'users'},EDIT=null;
function snote(t,err){var n=$('sec-note');n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function secv(){$('sec-note').hidden=true;secload();if(SEC.tab==='log')logload()}
function secload(){return api('GET','/api/usuarios/').then(function(j){SEC.d=j;secr()}).catch(function(e){snote(e.message,true)})}
function secr(){
  var D=SEC.d;if(!D)return;
  var r=D.resumen,tot=r.roles.admin+r.roles.user,C=2*Math.PI*52,ap=tot?r.roles.admin/tot:0;
  var donut=`<svg viewBox='0 0 140 140' width='140' height='140' role='img' aria-label='${r.roles.admin} administradores, ${r.roles.user} usuarios'><circle cx='70' cy='70' r='52' fill='none' stroke='#4fd0e8' stroke-width='18'/><circle cx='70' cy='70' r='52' fill='none' stroke='var(--accent)' stroke-width='18' stroke-dasharray='${C*ap} ${C}' transform='rotate(-90 70 70)'/><text x='70' y='76' text-anchor='middle' font-size='24' font-weight='700' fill='var(--text)'>${tot}</text></svg>`;
  var t=Math.max(1,r.total),w=function(n){return n*100/t};
  $('sec-kpis').innerHTML=
   `<article class='card'><h2>Credenciales registradas</h2><div class='body'><b class='big'>${r.total}</b><div class='row'><span>Activas</span><b>${r.activos}</b></div><div class='row'><span>Deshabilitadas</span><b>${r.deshabilitados}</b></div><div class='row'><span>Expiradas</span><b>${r.expirados}</b></div><div class='row'><span>Por expirar (14 días)</span><b>${r.por_expirar}</b></div></div></article>`
  +`<article class='card'><h2>Distribución de roles</h2><div class='body' style='display:flex;gap:16px;align-items:center;flex-wrap:wrap'>${donut}<div style='flex:1;min-width:140px'><div class='row'><span><span style='color:var(--accent)'>●</span> Administradores</span><b>${r.roles.admin}</b></div><div class='row'><span><span style='color:#4fd0e8'>●</span> Usuarios</span><b>${r.roles.user}</b></div></div></div></article>`
  +`<article class='card'><h2>Estado de las cuentas</h2><div class='body'><div class='sb' style='height:16px;margin-bottom:14px'><i style='width:${w(r.activos)}%;background:#7ccb5a'></i><i style='width:${w(r.deshabilitados)}%;background:var(--muted)'></i><i style='width:${w(r.expirados)}%;background:#e0455a'></i></div><div class='row'><span><span style='color:#7ccb5a'>●</span> Activas</span><b>${r.activos}</b></div><div class='row'><span><span style='color:var(--muted)'>●</span> Deshabilitadas</span><b>${r.deshabilitados}</b></div><div class='row'><span><span style='color:#e0455a'>●</span> Expiradas</span><b>${r.expirados}</b></div></div></article>`;
  var f=($('us-filter').value||'').toLowerCase();
  var L=D.usuarios.filter(function(u){return !f||(u.username+' '+u.full_name+' '+u.email).toLowerCase().indexOf(f)>-1});
  $('us-count').textContent=L.length+' de '+D.usuarios.length;
  var names={};D.instancias.forEach(function(i){names[i.id]=i.alias});
  $('us-body').innerHTML=L.length?L.map(function(u){
    var st=!u.active?['off','Deshabilitado']:u.expired?['bad','Expirado']:['','Activo'];
    var ins=u.role==='admin'?'Todas':(u.instances.length?u.instances.length+': '+u.instances.map(function(i){return names[i]||i}).join(', '):'Ninguna');
    return `<tr><td><b>${esc(u.full_name||'—')}</b>${u.is_me?" <span class='xb'>Tú</span>":''}</td><td>${esc(u.username)}</td><td>${esc(u.email)}</td><td><span class='badge ${u.role==='admin'?'adm':'usr'}'>${u.role==='admin'?'Administrador':'Usuario'}</span></td><td><span class='sem'><span class='dot ${st[0]}'></span>${st[1]}</span></td><td>${esc(u.expires||'—')}</td><td>${esc(u.last_login)}</td><td class='opd'>${esc(ins)}</td><td><button class='rowbtn' type='button' data-ued='${u.id}'>Editar</button><button class='rowbtn' type='button' data-utg='${u.id}'${u.is_me?' disabled':''}>${u.active?'Deshabilitar':'Habilitar'}</button><button class='rowbtn' type='button' data-ures='${u.id}'>Restablecer contraseña</button><button class='rowbtn' type='button' data-udel='${u.id}'${u.is_me?' disabled':''}>Eliminar</button></td></tr>`}).join('')
    :"<tr><td colspan='9' class='sel-info' style='padding:18px'>Sin usuarios.</td></tr>";
}
$('us-filter').addEventListener('input',secr);
document.querySelectorAll('.stab').forEach(function(b){b.onclick=function(){
  SEC.tab=b.dataset.stab;
  document.querySelectorAll('.stab').forEach(function(x){var on=x===b;x.classList.toggle('on',on);x.setAttribute('aria-selected',on?'true':'false')});
  $('sec-users').hidden=SEC.tab!=='users';$('sec-log').hidden=SEC.tab!=='log';
  if(SEC.tab==='log')logload();
}});

var USD=$('us-dlg'),USF=$('us-form'),TPD=$('tp-dlg');
function instchk(){
  var admin=USF.elements.role.value==='admin';
  document.querySelectorAll('#u-inst input').forEach(function(c){c.disabled=admin});
  $('u-inst-hint').textContent=admin?'Los administradores acceden a todas las instancias.':'Marca las instancias que este usuario podrá consultar.';
}
USF.elements.role.addEventListener('change',instchk);
function useropen(u){
  EDIT=u||null;USF.reset();$('us-note').hidden=true;
  $('us-title').textContent=u?'Editar usuario':'Nuevo usuario';
  $('u-pass-box').hidden=!!u;
  var f=USF.elements;
  if(u){f.full_name.value=u.full_name;f.username.value=u.username;f.email.value=u.email;f.role.value=u.role;f.expires.value=u.expires;f.active.checked=u.active}
  var ins=SEC.d.instancias,sel=u?u.instances:[];
  $('u-inst').innerHTML=ins.length?ins.map(function(i){return `<label class='chk'><input type='checkbox' value='${i.id}'${sel.indexOf(i.id)>-1?' checked':''}> ${esc(i.alias)} <small class='sel-info'>(${esc(i.owner)})</small></label>`}).join(''):"<p class='sel-info'>Aún no hay instancias enroladas.</p>";
  instchk();USD.showModal();
}
function tempshow(info,pw){$('tp-info').textContent=info;$('tp-pass').textContent=pw;TPD.showModal()}
$('us-new').onclick=function(){useropen(null)};
$('us-cancel').onclick=function(){USD.close()};
USF.addEventListener('submit',function(e){
  e.preventDefault();var f=USF.elements,b=$('us-go'),ids=[];
  document.querySelectorAll('#u-inst input').forEach(function(c){if(c.checked)ids.push(+c.value)});
  b.disabled=true;b.textContent='Guardando…';$('us-note').hidden=true;
  api('POST','/api/usuarios/guardar/',{id:EDIT?EDIT.id:null,full_name:f.full_name.value.trim(),username:f.username.value.trim(),email:f.email.value.trim(),role:f.role.value,expires:f.expires.value,active:f.active.checked,password:f.password.value,instances:ids})
    .then(function(j){USD.close();secload();if(j.password)tempshow('Usuario «'+f.username.value.trim()+'» creado. Contraseña temporal:',j.password);else snote('Usuario guardado.')})
    .catch(function(er){var n=$('us-note');n.textContent=er.message;n.hidden=false})
    .then(function(){b.disabled=false;b.textContent='Guardar'});
});
$('tp-close').onclick=function(){TPD.close()};
$('tp-copy').onclick=function(){var t=$('tp-pass').textContent;if(navigator.clipboard)navigator.clipboard.writeText(t).then(function(){$('tp-copy').textContent='Copiada'}).catch(function(){})};
$('us-body').addEventListener('click',function(e){
  var b=e.target.closest('button');if(!b)return;
  var id=+(b.dataset.ued||b.dataset.utg||b.dataset.ures||b.dataset.udel);
  var u=SEC.d.usuarios.filter(function(x){return x.id===id})[0];if(!u)return;
  if(b.dataset.ued)return useropen(u);
  if(b.dataset.utg)return api('POST','/api/usuarios/'+id+'/habilitar/',{active:!u.active}).then(secload).then(function(){snote('Usuario «'+u.username+'» '+(u.active?'deshabilitado.':'habilitado.'))}).catch(function(er){snote(er.message,true)});
  if(b.dataset.ures){if(!window.confirm('¿Restablecer la contraseña de «'+u.username+'»? Se generará una contraseña temporal.'))return;
    return api('POST','/api/usuarios/'+id+'/restablecer/').then(function(j){tempshow('Nueva contraseña temporal de «'+u.username+'»:',j.password)}).catch(function(er){snote(er.message,true)})}
  if(b.dataset.udel){if(!window.confirm('¿Dar de baja a «'+u.username+'»? Los servidores que enroló pasarán a tu cuenta.'))return;
    return api('POST','/api/usuarios/'+id+'/eliminar/').then(secload).then(function(){snote('Usuario «'+u.username+'» eliminado.')}).catch(function(er){snote(er.message,true)})}
});

/* bitácora de actividad */
function logload(){
  var q=encodeURIComponent($('lg-filter').value||''),k=$('lg-kind').value;
  return api('GET','/api/bitacora/?kind='+k+'&q='+q).then(function(j){
    var L=j.registros;$('lg-count').textContent=L.length+(L.length===300?' (últimos 300)':' registros');
    $('lg-body').innerHTML=L.length?L.map(function(a){
      var c=a.kind==='critica'?'bad':a.kind==='config'?'warn':a.kind==='usuarios'?'adm':'ok';
      return `<tr><td>${esc(a.when)}</td><td>${esc(a.user)}</td><td><span class='badge ${c}'>${esc(a.kl)}</span></td><td class='opd'>${esc(a.action)}</td><td>${esc(a.inst)}</td><td>${esc(a.ip)}</td></tr>`}).join('')
      :"<tr><td colspan='6' class='sel-info' style='padding:18px'>Sin registros.</td></tr>";
  }).catch(function(e){snote(e.message,true)});
}
var lgT;
$('lg-filter').addEventListener('input',function(){clearTimeout(lgT);lgT=setTimeout(logload,300)});
$('lg-kind').addEventListener('change',logload);
$('lg-refresh').onclick=logload;

/* cambio de contraseña propio (obligatorio si la contraseña es temporal) */
var PWD=$('pw-dlg'),PWF=$('pw-form'),FORCE=document.body.dataset.mustChange==='1';
function openpw(force){PWF.reset();$('pw-note').hidden=true;$('pw-force').hidden=!force;$('pw-cancel').hidden=!!force;PWD.showModal()}
$('pw-btn').onclick=function(){openpw(FORCE)};
$('pw-cancel').onclick=function(){PWD.close()};
PWD.addEventListener('cancel',function(e){if(FORCE)e.preventDefault()});
PWF.addEventListener('submit',function(e){
  e.preventDefault();var f=PWF.elements,b=$('pw-go');
  b.disabled=true;b.textContent='Guardando…';$('pw-note').hidden=true;
  api('POST','/api/cuenta/contrasena/',{current:f.current.value,new:f.new.value,confirm:f.confirm.value})
    .then(function(){FORCE=false;PWD.close();window.alert('Contraseña actualizada.')})
    .catch(function(er){var n=$('pw-note');n.textContent=er.message;n.hidden=false})
    .then(function(){b.disabled=false;b.textContent='Guardar contraseña'});
});
if(FORCE)openpw(true);

/* ===== Bloque 5: configuración ===== */
var CF=$('cf-form'),TH=$('th-form');
function fnote(id,t,err){var n=$(id);n.textContent=t;n.classList.toggle('srv-err',!!err);n.hidden=false}
function cfv(){
  ['cf-note','th-note','dl-note'].forEach(function(i){$(i).hidden=true});$('dl-conf').value='';
  var c=cur.conn;if(!c)return;
  var f=CF.elements,t=TH.elements,k=cur.cfg;
  f.alias.value=cur.alias;f.host.value=c.host;f.port.value=c.port;f.platform.value=c.platform;f.username.value=c.username;f.password.value='';
  f.encrypt.checked=c.encrypt;f.trust_cert.checked=c.trust;f.os_user.value=c.os_user||'';f.os_password.value='';f.sin_probar.checked=false;
  t.disk_warn.value=k.disk_warn;t.disk_crit.value=k.disk_crit;t.cpu_crit.value=k.cpu_crit;t.mem_crit.value=k.mem_crit;t.backup_days.value=k.backup_days;
}
CF.addEventListener('submit',function(e){
  e.preventDefault();var f=CF.elements,b=$('cf-go');
  if(!f.alias.value.trim()||!f.host.value.trim()||!f.username.value.trim()){fnote('cf-note','Alias, dirección y usuario son obligatorios.',true);return}
  if(!/^\d+$/.test(f.port.value.trim())){fnote('cf-note','Puerto no válido (1 a 65535).',true);return}
  b.disabled=true;b.textContent=f.sin_probar.checked?'Guardando…':'Probando conexión…';$('cf-note').hidden=true;
  api('POST','/api/instancias/'+cur.id+'/editar/',{alias:f.alias.value.trim(),host:f.host.value.trim(),port:parseInt(f.port.value,10),platform:f.platform.value,username:f.username.value.trim(),password:f.password.value,encrypt:f.encrypt.checked,trust_cert:f.trust_cert.checked,os_user:f.os_user.value.trim(),os_password:f.os_password.value,sin_probar:f.sin_probar.checked})
    .then(function(j){replaceInst(j.instancia);fill();cfv();fnote('cf-note',f.sin_probar.checked?'Cambios guardados sin probar la conexión.':'Conexión verificada y cambios guardados.')})
    .catch(function(er){fnote('cf-note',er.message,true)})
    .then(function(){b.disabled=false;b.textContent='Guardar cambios'});
});
TH.addEventListener('submit',function(e){
  e.preventDefault();var t=TH.elements;
  api('POST','/api/instancias/'+cur.id+'/umbrales/',{disk_warn:t.disk_warn.value.trim(),disk_crit:t.disk_crit.value.trim(),cpu_crit:t.cpu_crit.value.trim(),mem_crit:t.mem_crit.value.trim(),backup_days:t.backup_days.value.trim()})
    .then(function(j){replaceInst(j.instancia);cfv();fnote('th-note','Umbrales guardados. Se aplican en la siguiente lectura del servidor.')})
    .catch(function(er){fnote('th-note',er.message,true)});
});
$('th-reset').onclick=function(){
  api('POST','/api/instancias/'+cur.id+'/umbrales/',{reset:true})
    .then(function(j){replaceInst(j.instancia);cfv();fnote('th-note','Umbrales restablecidos a los valores de fábrica.')})
    .catch(function(er){fnote('th-note',er.message,true)});
};
$('dl-go').onclick=function(){
  if($('dl-conf').value.trim()!==cur.alias){fnote('dl-note','Escribe exactamente el alias del servidor: '+cur.alias,true);return}
  var id=cur.id;
  api('POST','/api/instancias/'+id+'/eliminar/',{confirm:cur.alias})
    .then(function(){I=I.filter(function(s){return s.id!==id});cur=I[0]||null;rec=rec.filter(function(k){return k!=='inst:'+id});go('home')})
    .catch(function(er){fnote('dl-note',er.message,true)});
};

/* ===== Bloque 5: recomendaciones ===== */
var RC=[];
function rcr(){
  var p=$('rc-prio').value,L=RC.filter(function(r){return !p||r.prio===p});
  $('rc-count').textContent=L.length+' de '+RC.length;
  $('rc-list').innerHTML=L.length?L.map(function(r){
    var c=r.prio==='alta'?'bad':r.prio==='media'?'warn':'ok';
    return `<div class='rec'><span class='badge ${c}' style='align-self:flex-start'>${r.prio.charAt(0).toUpperCase()+r.prio.slice(1)}</span><div class='rb'><div><b>${esc(r.title)}</b> <small>· ${esc(r.area)}</small></div><div>${esc(r.detail)}</div><small><b>Qué hacer:</b> ${esc(r.action)}</small></div>${r.go?`<button class='rowbtn' type='button' data-go='${r.go}' style='align-self:center'>Ir</button>`:''}</div>`}).join('')
    :"<p class='sel-info' style='padding:18px'>Sin recomendaciones: la instancia cumple todas las reglas.</p>";
}
function rcv(){
  api('GET','/api/instancias/'+cur.id+'/recomendaciones/').then(function(j){RC=j.recomendaciones;rcr()}).catch(function(){RC=[];rcr()});
}
$('rc-prio').addEventListener('change',rcr);$('rc-refresh').onclick=rcv;

/* ===== Bloque 5: desempeño ===== */
function pfr(j){
  var nf=function(n){return Number(n).toLocaleString('es-MX')};
  function filas(L){return L.length?L.map(function(q){return `<tr><td>${esc(q.db)}</td><td class='opd'><b>${esc(q.obj)}</b><br><small class='sel-info'>${esc(q.text)}</small></td><td>${nf(q.execs)}</td><td>${nf(q.cpu_ms)} ms</td><td>${q.avg_ms} ms</td><td>${nf(q.reads)}</td></tr>`}).join(''):"<tr><td colspan='6' class='sel-info' style='padding:18px'>Sin consultas en la caché. Ejecuta consultas sobre una base de usuario y actualiza.</td></tr>"}
  $('pf-cpu').innerHTML=filas(j.cpu);$('pf-reads').innerHTML=filas(j.reads);
  $('pf-waits').innerHTML=j.waits.length?j.waits.map(function(w){return `<tr><td><b>${esc(w.type)}</b></td><td><div style='display:flex;gap:8px;align-items:center'><div class='wbar' style='flex:1'><i style='width:${Math.min(100,w.pct)}%'></i></div>${w.pct} %</div></td><td>${nf(w.ms)} ms</td><td>${nf(w.tasks)}</td><td class='opd'>${esc(w.hint)}</td></tr>`}).join(''):"<tr><td colspan='5' class='sel-info' style='padding:18px'>Sin datos de esperas.</td></tr>";
}
function pfv(){
  var b=$('pf-refresh');b.disabled=true;b.textContent='Leyendo…';$('pf-note').hidden=true;
  api('GET','/api/instancias/'+cur.id+'/desempeno/').then(pfr)
    .catch(function(e){pfr({cpu:[],reads:[],waits:[]});fnote('pf-note',e.message,true)})
    .then(function(){b.disabled=false;b.textContent='Actualizar'});
}
$('pf-refresh').onclick=pfv;

/* ===== Bloque 5: clasificación de datos ===== */
var CL={ex:[],sug:[]};
function clr(){
  $('cl-exist').innerHTML=CL.ex.length?CL.ex.map(function(x,i){return `<tr><td>${esc(x.db)}</td><td><b>${esc(x.sch+'.'+x.tbl+'.'+x.col)}</b></td><td>${esc(x.label)}</td><td>${esc(x.info)}</td><td><span class='badge ${/CRIT|HIGH/.test(x.rank)?'bad':x.rank==='MEDIUM'?'warn':'ok'}'>${esc(x.rank)}</span></td><td><button class='rowbtn' type='button' data-cls='quitar' data-k='${i}'>Quitar</button></td></tr>`}).join(''):"<tr><td colspan='6' class='sel-info' style='padding:18px'>Aún no hay columnas clasificadas.</td></tr>";
  $('cl-sug').innerHTML=CL.sug.length?CL.sug.map(function(x,i){return `<tr><td>${esc(x.db)}</td><td><b>${esc(x.sch+'.'+x.tbl+'.'+x.col)}</b></td><td>${esc(x.typ)}</td><td>${esc(x.cat)} <small class='sel-info'>(${esc(x.info)})</small></td><td>${esc(x.label)}</td><td><span class='badge ${/CRIT|HIGH/.test(x.rank)?'bad':'warn'}'>${esc(x.rank)}</span></td><td><button class='rowbtn' type='button' data-cls='clasificar' data-k='${i}'>Clasificar</button></td></tr>`}).join(''):"<tr><td colspan='7' class='sel-info' style='padding:18px'>No hay columnas sensibles por clasificar.</td></tr>";
}
function clv(){
  var b=$('cl-refresh');b.disabled=true;b.textContent='Leyendo…';$('cl-note').hidden=true;
  api('GET','/api/instancias/'+cur.id+'/clasificacion/')
    .then(function(j){CL.ex=j.existentes;CL.sug=j.sugeridas;clr();if(j.aviso)fnote('cl-note',j.aviso,true)})
    .catch(function(e){CL={ex:[],sug:[]};clr();fnote('cl-note',e.message,true)})
    .then(function(){b.disabled=false;b.textContent='Actualizar'});
}
$('cl-refresh').onclick=clv;
function clact(e){
  var b=e.target.closest('[data-cls]');if(!b)return;
  var x=(b.dataset.cls==='quitar'?CL.ex:CL.sug)[+b.dataset.k];if(!x)return;
  if(b.dataset.cls==='quitar'&&!window.confirm('¿Quitar la clasificación de '+x.sch+'.'+x.tbl+'.'+x.col+'?'))return;
  b.disabled=true;
  api('POST','/api/instancias/'+cur.id+'/clasificacion/accion/',{accion:b.dataset.cls,db:x.db,sch:x.sch,tbl:x.tbl,col:x.col,label:x.label,info:x.info,rank:x.rank})
    .then(function(j){fnote('cl-note',j.mensaje);clv()})
    .catch(function(er){b.disabled=false;fnote('cl-note',er.message,true)});
}
$('cl-exist').addEventListener('click',clact);$('cl-sug').addEventListener('click',clact);

/* ===== Bloque 5: advertencias y predicciones ===== */
function wnv(){
  api('GET','/api/instancias/'+cur.id+'/predicciones/').then(function(j){
    $('wn-body').innerHTML=j.predicciones.map(function(p){
      var t={ok:'Normal',warn:'Atención',bad:'Riesgo'}[p.level];
      return `<tr><td><b>${esc(p.name)}</b></td><td>${esc(p.now)}</td><td>${esc(p.trend)}</td><td class='opd'>${esc(p.pred)}</td><td><span class='sem'><span class='dot ${dcl(p.level)}'></span>${t}</span></td></tr>`}).join('');
  }).catch(function(e){$('wn-body').innerHTML="<tr><td colspan='5' class='sel-info' style='padding:18px'>"+esc(e.message)+"</td></tr>"});
}

load().catch(function(){}).then(function(){if(cur)fill();go('home')});
