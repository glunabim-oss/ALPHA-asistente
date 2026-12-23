'use strict';
const $=id=>document.getElementById(id);
const secret=location.hash.slice(1)||sessionStorage.getItem('alpha-key')||'';
sessionStorage.setItem('alpha-key',secret);
// Se queda donde esta (/panel): con '/' una recarga llevaba a la cara.
history.replaceState(null,'',location.pathname||'/');
let current=null, info=null, dirty=0, saved=0, writing=null, timer;
let blocked=false, record=null, lastAnswer='', voice=null, activeURL='';
let talking=null, mic=null, meter=null, talkStage='reposo', cutting=false;
// La voz de ALPHA. natural: null = sin probar, true/false = ya se sabe.
// null al hablar quiere decir «usa la del navegador»: muda nunca.
let natural=null, spoken=null;
let statusTimer;
function notice(msg='',error=false,delay=6000){
  clearTimeout(statusTimer);
  $('notice').hidden=!msg;
  $('notice').classList.toggle('error',error);
  $('notice').textContent=msg;
  if(msg && delay) statusTimer=setTimeout(()=>notice(),delay);
}
function failure(e){notice(e.message||String(e),true,0)}
async function api(route,body={}){
  let r;
  const sound=route==='audio'||route==='dictate'||route==='read';
  try{
    r=await fetch('/api/'+route,{method:'POST',headers:{'X-Alpha':secret,
      'Content-Type':sound?'application/octet-stream':'application/json'},body:sound?body:JSON.stringify(body)});
  }catch(e){throw Error('Sin conexión al servicio local. Abre INICIAR_ALPHA.cmd y usa la ventana nueva.')}
  if(!r.ok){
    const data=await r.json();
    const id=data.run_id?' · '+data.run_id.slice(0,8):'';
    const tag=data.code?' ['+data.code+id+']':'';
    const problem=Error((data.error||'La operación no se completó.')+tag);
    problem.code=data.code||'';
    throw problem;
  }
  if(route==='word'||route==='backup'||route==='letter_word')return r.blob();
  // «say» vuelve en audio cuando hay voz natural, y en JSON cuando no la hay.
  if(route==='say')return (r.headers.get('Content-Type')||'').startsWith('audio/')?r.blob():r.json();
  return r.json();
}
const textFields=['notes','source','minutes'];
function edit(){
  dirty++; $('saveState').textContent='Cambios pendientes';
  clearTimeout(timer);timer=setTimeout(()=>flush().catch(failure),750);
}
async function flush(){
  clearTimeout(timer);
  if(writing)await writing;
  if(!current || dirty===saved)return;
  const count=dirty;
  const data={id:current.id,revision:current.revision};
  textFields.forEach(k=>data[k]=$(k).value);
  writing=api('save',data).then(r=>{
    current.revision=r.revision;saved=count;
    $('saveState').textContent='Guardado en este PC';
  });
  try{await writing}finally{writing=null}
  if(dirty!==saved)await flush();
}
textFields.forEach(k=>$(k).oninput=edit);
function busy(on,msg=''){
  blocked=on;
  if(!$('projects'))return;                     // al cerrar ALPHA la pagina ya se vacio
  for (let id of ['projects','create','clear','send','query','make','model','fileBtn','clearMeeting','pull','refresh',
    'probeVoice','verifyAudit','export','mic','talk','read','toText','quit','saveNotes','noteBtn',
    'saveOwner','propose','keep','dropProposal','renameProject','removeProject','close',
    'backup'])$(id).disabled=on;
  for(let id of textFields)$(id).readOnly=on;
  $('mic').disabled=on && !record;
  // Una reunión dura una hora: ni la bloquea el trabajo de fondo ni ella bloquea esto.
  $('meetRec').disabled=on && !meeting?.live;
  // Conversar y Cerrar ALPHA siguen pulsables mientras se conversa.
  $('talk').disabled=on && !talking?.live;
  $('quit').disabled=on && !talking?.live;
  talkFace();
  $('activity').hidden=!on;
  $('activity').textContent=msg;
  if(on)notice(msg,false,0);else notice();
}
async function task(msg,fn){
  if(blocked)return;
  busy(true,msg);
  try{await flush();const note=await fn();busy(false);if(note)notice(note)}
  catch(e){busy(false);failure(e)}
}
function page(id){
  document.querySelectorAll('section').forEach(s=>s.classList.toggle('active',s.id===id));
  document.querySelectorAll('aside [data-page]').forEach(b=>{
    b.classList.toggle('on',b.dataset.page===id);
    if(b.dataset.page===id)$('crumb').textContent=b.lastChild.textContent;
  });
  if(id==='chat')$('chatlog').scrollTop=$('chatlog').scrollHeight;
}
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>page(b.dataset.page));
$('connect').onclick=()=>page('device');
function saveBlob(blob,name){
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function filename(type,ext){
  return type+'_'+current.name.replace(/[^a-zA-Z0-9_-]/g,'_')+'_'+new Date().toISOString().replace(/\D/g,'').slice(0,14)+'.'+ext;
}
function message(speaker,body,stamp,mark,looked){
  const el=document.createElement('article');
  if(speaker==='Tú')el.className='user';else lastAnswer=body;
  if(mark)el.className='acted';
  const who=document.createElement('small');
  who.textContent=speaker+'   ·   '+stamp+(mark?'   ·   '+mark:'');
  el.append(who,document.createTextNode(body));
  if(looked&&looked.length)el.append(sources(looked));
  $('thread').append(el);$('welcome').hidden=true;
  $('chatlog').scrollTop=$('chatlog').scrollHeight;
}
// ───── Qué tarda ALPHA en este PC ─────────────────────────────────────────────
// Los nombres de dentro no le dicen nada a nadie: aquí se dicen en cristiano.
const WORK={audio:'Transcribir una reunión (por tramo)',dictate:'Transcribir lo dictado',
  converse:'Responder hablando',chat:'Responder por escrito',propose:'Sacar pendientes de un acta',
  close_meeting:'Cerrar una reunión entera',diagnostic:'Mirar el equipo',
  word:'Generar el Word',backup:'Hacer la copia de seguridad',find:'Buscar en todo',
  probe:'Probar Whisper'};
let measured=null;
function seconds(ms){
  // Por debajo del segundo, «0,0 s» no dice nada: se dicen milisegundos.
  return ms<1000?ms+' ms':(ms/1000).toFixed(ms<10000?1:0).replace('.',',')+' s';
}
function times(n){return n+(n===1?' vez':' veces')}
function worthShowing(rows){
  // Las operaciones que importan, con su nombre. Las demás son apuntes locales
  // instantáneos y solo estorban... salvo que alguna tarde de verdad.
  return rows.filter(row=>WORK[row.action]||row.median_ms>=1000);
}
function timingView(rows){
  const head=document.createElement('tr');
  for(const name of ['Operación','Veces','Últimamente','Mediana de todo','9 de cada 10','La peor']){
    const cell=document.createElement('th');cell.textContent=name;head.append(cell);
  }
  const body=rows.map(row=>{
    const tr=document.createElement('tr');
    for(const value of [WORK[row.action]||row.action,times(row.runs),
                        seconds(row.recent_ms),seconds(row.median_ms),
                        seconds(row.p90_ms),seconds(row.slowest_ms)]){
      const cell=document.createElement('td');cell.textContent=value;tr.append(cell);
    }
    return tr;
  });
  $('timings').replaceChildren(...(rows.length?[head,...body]:[]));
  $('timingInfo').textContent=rows.length
    ?'«Últimamente» es la mediana de las últimas 5 veces: lo que tarda ahora. '
     +'La mediana de todo arrastra lo de antes, así que si acabas de cambiar algo, '
     +'mira la primera.'
    :'Todavía no hay nada que medir. Usa ALPHA y vuelve aquí.';
}
// Donde corre el modelo y en que se fue el tiempo de la ultima respuesta.
// Es la diferencia entre «tardo porque se cargaba» y «tarda siempre».
const PLACE={gpu:'en la gráfica',cpu:'en la memoria del PC, sin usar la gráfica',
  mixed:'repartido entre la gráfica y la memoria del PC'};
function engineView(state){
  loadGpuUse(state,state.ear);
  const row=(state.loaded||[])[0];
  const gb=n=>String(n).replace('.',',')+' GB';
  $('engineWhere').textContent=row
    ?`${row.name} está cargado ${PLACE[row.where]}`
      +(row.where==='mixed'?` (${row.gpu_share}% de ${gb(row.gb)} en la gráfica).`
        :` (${gb(row.where==='gpu'?row.gpu_gb:row.gb)}).`)
    :(state.error==='MODEL_OFFLINE'
        ?'Ollama no está abierto, así que no puedo decirte dónde corre el modelo.'
        :'Ningún modelo cargado ahora mismo. Pregúntale algo a ALPHA y vuelve a medir.');
  // En que se fue la ultima transcripción: decide si vale la pena mantener
  // vivo el proceso de voz entre frases, o si el tiempo se va en otra cosa.
  const v=state.voice||{};
  const legs=['cargar las bibliotecas','leer el audio','cargar el modelo','transcribir']
    .filter(name=>v[name]>=10).map(name=>seconds(v[name])+' en '+name);
  if(v.startup_ms>=10)legs.unshift(seconds(v.startup_ms)+' en arrancar Python');
  const KIND={prueba:'Última prueba de Whisper',dictado:'Última transcripción',
              'reunión':'Último tramo de reunión'};
  // Decir «transcripción» de una prueba de Whisper es mentir sobre de dónde
  // salen los números: una prueba no lee audio tuyo.
  const ready=v[ 'transcribir']>=0&&v.total_ms;
  const donde=v.device==='cuda'?'gráfica':'CPU';
  // Con el oído vivo no hay etapas que desglosar, y eso ES la noticia: ya no se
  // paga arrancar Python ni subir el modelo. Decirlo, en vez de no decir nada.
  $('voiceLegs').textContent=v.living&&v.total_ms
    ?`${KIND[v.kind]||'Última transcripción'} (${donde}): ${seconds(v.total_ms)}, `
      +'con el oído ya cargado.'
    :ready
      ?`${KIND[v.kind]||'Última transcripción'} (${donde}): `
        +`${seconds(v.total_ms)}, de los que ${legs.join(', ')}.`
      :'';
  const last=state.last||{};
  if(!last.total_s){$('engineLast').textContent='';return}
  const partes=[];
  if(last.load_s)partes.push(`${seconds(last.load_s*1000)} en cargar el modelo`);
  if(last.answer_s)partes.push(`${seconds(last.answer_s*1000)} en escribir`
    // Ollama cuenta en trozos de palabra, así que el número es aproximado.
    +(last.rate?` (unas ${String(last.rate).replace('.',',')} palabras por segundo)`:''));
  $('engineLast').textContent=`Última respuesta: ${seconds(last.total_s*1000)}`
    +(partes.length?', de los que '+partes.join(' y ')+'.':'.');
}
function measureText(rows,version){
  // Pensado para pegarlo tal cual en una conversación, no para una hoja de cálculo.
  const lines=['MEDICIÓN DE ALPHA '+version+'   ·   '+new Date().toLocaleString('es-ES'),''];
  for(const row of rows)lines.push(
    (WORK[row.action]||row.action)+': '+times(row.runs)
    +' · últimamente '+seconds(row.recent_ms)+' · mediana de todo '+seconds(row.median_ms)
    +' · 9 de cada 10 bajo '+seconds(row.p90_ms)+' · peor '+seconds(row.slowest_ms));
  return lines.join('\n');
}

// ───── Apuntes del proyecto ───────────────────────────────────────────────────
function entryView(rows){
  if(!$('entryList'))return;
  $('entryList').replaceChildren(...rows.map(row=>{
    const li=document.createElement('li');
    const what=document.createElement('span');
    what.textContent=row.text;
    const when=document.createElement('small');
    when.textContent=row.day;
    const out=document.createElement('button');
    out.textContent='Quitar';
    out.onclick=()=>{
      if(!confirm(`Se quitará «${row.text}».`))return;
      task('Quitando…',async()=>{
        entryView((await api('unnote',{id:current.id,which:row.id})).entries);
        return 'Apunte quitado.';
      });
    };
    li.append(what,when,out);return li;
  }));
  $('entryInfo').textContent=rows.length
    ?(rows.length===1?'Un apunte.':rows.length+' apuntes.')
    :'Todavía no has apuntado nada aquí. Dile «apunta que…», o escribe /nota.';
}

// ───── Buscar en todo ─────────────────────────────────────────────────────────
function flatten(text){
  // Igual que en el servidor: sin tildes y en minúsculas, para marcar lo encontrado
  // donde de verdad está. «vex 03» tiene que iluminar «VEX-03».
  return text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
}
function highlighted(text,words){
  // Se arma con nodos, nunca con HTML: lo encontrado es texto tuyo, no marcas.
  const out=document.createDocumentFragment();
  const flat=flatten(text), wanted=flatten(words).split(/\s+/).filter(w=>w.length>1);
  const spots=[];
  for(const word of wanted){
    let from=0,at;
    while((at=flat.indexOf(word,from))>=0){spots.push([at,at+word.length]);from=at+1}
  }
  spots.sort((a,b)=>a[0]-b[0]);
  let at=0;
  for(const [from,to] of spots){
    if(from<at)continue;                       // solapes: el primero manda
    out.append(document.createTextNode(text.slice(at,from)));
    const hit=document.createElement('mark');
    hit.textContent=text.slice(from,to);
    out.append(hit);at=to;
  }
  out.append(document.createTextNode(text.slice(at)));
  return out;
}
function findView(found,words,limit){
  $('findList').replaceChildren(...found.map(hit=>{
    const li=document.createElement('li');
    li.className='hit';
    const from=document.createElement('small');
    from.textContent=hit.project+'   ·   '+hit.where+(hit.stamp?'   ·   '+hit.stamp:'');
    const what=document.createElement('p');
    what.append(highlighted(hit.text,words));
    li.append(from,what);
    // Un pasaje de otro proyecto no sirve de nada si no puedes ir a él.
    if(hit.project!==current.name){
      const go=document.createElement('button');
      go.textContent='Ir a '+hit.project;
      go.onclick=()=>{
        const to=[...$('projects').options].find(o=>o.textContent===hit.project);
        if(to){$('projects').value=to.value;$('projects').onchange()}
      };
      li.append(go);
    }
    return li;
  }));
  $('findInfo').textContent=found.length
    ?(found.length===1?'Un pasaje.':found.length+' pasajes.')
      +(found.length>=limit?' Hay más: afina la búsqueda.':'')
    :'Nada que contenga eso.';
}

// ───── La carpeta del proyecto ───────
$('folderForm').onsubmit=e=>{
  e.preventDefault();
  task('Guardando la carpeta…',async()=>{
    const out=await api('set_folder',{id:current.id,folder:$('folderPath').value});
    folderView(out.folder);
    return out.folder?'Carpeta guardada.':'Carpeta quitada.';
  });
};
function folderView(folder){
  $('folderPath').value=folder||'';
  $('folderInfo').textContent=folder
    ?'ALPHA puede abrirla cuando se lo pidas.'
    :'Sin carpeta. ALPHA no puede abrir nada de este proyecto todavía.';
  const name=$('projectName').textContent;
  if(name)$('folderExample').textContent=name;
}

// ───── Quién ocupa la gráfica ───────
// 12 GB y tres inquilinos: el modelo que conversa (5,9 GB), el oído y la voz
// (3,5 GB). La pregunta «por qué tengo tan poca GPU» se contesta con la cuenta,
// no con una suposición.
const VOICE_GB=3.5;
function gpuUse(state,ear){
  const rows=[];
  for(const m of state?.loaded||[])
    rows.push(m.name+': '+String(m.gpu_gb).replace('.',',')+' GB'
             +(m.where==='gpu'?'':' ('+m.gpu_share+'% en la gráfica)'));
  // La voz es el segundo inquilino en tamaño y no salía en la cuenta: la
  // tarjeta parecía tener 3,5 GB ocupados por nadie.
  const v=state?.voice_engine;
  if(v?.alive)rows.push('La voz (unos 3,5 GB)'
             +(v.where==='cuda'?', en la gráfica':', en el procesador'));
  // «alive», no «where»: where recuerda dónde cargó la última vez, y un oído
  // retirado seguía apareciendo como si ocupara sitio.
  if(ear?.alive)rows.push('El oído (Whisper)'+(ear.where==='cuda'?', en la gráfica':''));
  return rows;
}
function loadGpuUse(state,ear){
  const rows=gpuUse(state,ear);
  // Una tarjeta en uso nunca está del todo libre: Windows pinta el escritorio
  // con ella y el navegador donde corre ALPHA también. Decirlo evita la
  // pregunta «¿por qué al soltarla no tengo los 12 GB?».
  $('gpuUse').textContent=rows.length?rows.join(' · ')
    :'Nada de ALPHA está cargado. Lo que siga ocupado es Windows y el navegador: '
     +'una tarjeta en uso nunca queda del todo libre.';
}
// La pregunta «por qué tengo tan poca GPU» se hace al abrir Equipo, no después
// de medir. Así que se lee al entrar, no solo al pulsar Medir.
async function loadEngine(){
  try{engineView(await api('engine',{}));}
  catch(e){$('gpuUse').textContent='Ollama no responde, así que no puedo decirte qué la ocupa.';}
}
$('freeGpu').onclick=async()=>{
  $('freeGpu').disabled=true;
  $('freeGpuState').textContent='Soltando…';
  try{
    const out=await api('release_gpu',{});
    const dicho=[];
    if(out.freed?.length)dicho.push(out.freed.join(' y '));
    if(out.ear)dicho.push('el oído');
    if(out.voice)dicho.push('la voz');
    $('freeGpuState').textContent=dicho.length
      ?'Soltado: '+dicho.join(', ')+'. Vuelven solos cuando hagan falta.'
      :(out.why||'No había nada cargado.');
    await loadEngine();
  }catch(e){$('freeGpuState').textContent=e.message;}
  finally{$('freeGpu').disabled=false;}
};

// ───── Qué voz está sonando ─────────
// Caer en la voz de Windows sin decirlo es lo peor: suena a robot y parece que
// ALPHA es así. Si la natural no está puesta, que se vea y se diga qué ejecutar.
function voiceWords(out){
  // Donde corre importa tanto como si esta: en el procesador una frase tarda
  // decenas de segundos, y eso no es «funciona», es «funciona y no se usa».
  const donde=out.where==='cuda'?' Va en la gráfica.'
            :out.where==='cpu'?' Va en el procesador, así que cada frase tarda '
                              +'bastante. Suelta la gráfica en la tarjeta de arriba '
                              +'y vuelve a hablar para que la coja.':'';
  if(out.installed&&out.alive)return 'Natural, cargada y lista.'+donde;
  if(out.installed)return 'Natural instalada; se carga en la primera frase.';
  // El motivo solo si dice algo que la frase no diga ya: «(La voz natural no
  // está instalada.)» detrás de «ejecuta ACTIVAR_VOZ_NATURAL.cmd» es ruido.
  const sobra=!out.installed&&/no est[áa] instalada/i.test(out.why||'');
  return 'Estás oyendo la voz de Windows. Para la natural, ejecuta '
       + 'ACTIVAR_VOZ_NATURAL.cmd en la carpeta de ALPHA.'
       + (out.why&&!sobra?' ('+out.why+')':'');
}
async function loadNaturalVoice(){
  try{
    const out=await api('voice_state',{});
    $('naturalVoice').textContent=voiceWords(out);
    $('naturalVoice').classList.toggle('warn',!out.installed);
  }catch(e){$('naturalVoice').textContent='';}
}
$('checkVoice').onclick=loadNaturalVoice;

// ───── La tecla que llama a ALPHA ───
// Se pregunta de vez en cuando si la pulsaste. Ese sondeo no se audita: la caja
// negra recuerda lo que ALPHA hizo, y preguntar "¿me has llamado?" no es nada.
const CALL_EVERY=1500;
let callTimer=null;
function hotkeyWords(out){
  if(!out.on)return out.why||'Apagada: hay que abrir la ventana a mano.';
  return 'Atendiendo '+out.said+'.';
}
async function loadHotkey(){
  try{
    const out=await api('hotkey',{});
    $('hotkeyCombo').value=out.want||'ctrl+alt+espacio';
    $('hotkeyOn').checked=!!out.on;
    $('hotkeyState').textContent=hotkeyWords(out);
    watchCalls(out.on);
  }catch(e){$('hotkeyState').textContent='';}
}
$('saveHotkey').onclick=async()=>{
  try{
    const out=await api('save_hotkey',{combo:$('hotkeyCombo').value,on:$('hotkeyOn').checked});
    $('hotkeyState').textContent=hotkeyWords(out);
    watchCalls(out.on);
    notice(out.on?'Ya puedes llamarla con '+out.said+'.'
                 :'ALPHA deja de atender esa tecla.');
  }catch(e){notice(e.message,true);}
};
function watchCalls(on){
  clearInterval(callTimer);
  callTimer=null;
  if(!on)return;
  callTimer=setInterval(async()=>{
    // Mientras habla o graba, no se interrumpe: ya te está atendiendo.
    if(talking?.live||meeting?.live||blocked)return;
    try{
      const out=await api('called',{});
      if(out.called)$('talk').click();
    }catch(e){}
  },CALL_EVERY);
}

// ───── Redactar ─────────────────────
// ALPHA escribe; tú mandas. No hay nada conectado con que mandarlo, y eso es a
// propósito: una carta mandada no se deshace.
let drafted=null;
function showDraft(out){
  drafted=out;
  $('letterTitle').textContent=out.title||'Borrador';
  $('letterDraft').value=out.draft||'';
  $('letterCard').hidden=!(out.draft||'').trim();
  // El mismo desplegable que lleva una respuesta del asistente: tener dos
  // maneras de enseñar lo mismo es tener dos cosas que arreglar.
  const box=$('letterLeaned');
  box.textContent='';
  const hits=out.leaned_on||[];
  if(hits.length)box.append(sources(hits));
}
// Hablando, ALPHA también redacta y dice «te lo he dejado en Redactar». Esta
// pantalla tiene que tenerlo de verdad, no estar vacía.
async function loadLastLetter(){
  try{showDraft(await api('last_letter',{}));}catch(e){}
}
$('writeLetter').onclick=async()=>{
  const about=$('letterAbout').value.trim();
  if(!about){notice('Dime qué quieres que escriba.',true);return}
  $('letterState').textContent='Redactando…';
  try{
    const out=await api('letter',{id:current.id,model:$('model').value,
      kind:$('letterKind').value,about,to:$('letterTo').value.trim()});
    showDraft(out);
    $('letterState').textContent=seconds(out.elapsed)+'.';
  }catch(e){$('letterState').textContent='';notice(e.message,true);}
};
let draftTimer=null;
$('letterDraft').oninput=()=>{
  // Lo que escribes AQUÍ es el borrador bueno. Sin esto, recargar la ventana
  // devolvía el del modelo y se perdían tus correcciones.
  clearTimeout(draftTimer);
  draftTimer=setTimeout(async()=>{
    try{await api('keep_letter',{draft:$('letterDraft').value});}catch(e){}
  },800);
};
$('copyLetter').onclick=async()=>{
  try{await navigator.clipboard.writeText($('letterDraft').value);notice('Copiado.');}
  catch(e){notice('Este navegador no deja copiar. Selecciona y copia a mano.',true);}
};
$('letterDocx').onclick=async()=>{
  try{
    // El texto es el que tienes delante, ya corregido: no el que salió del modelo.
    const blob=await api('letter_word',{id:current.id,
      kind:drafted?drafted.kind:'correo',draft:$('letterDraft').value});
    saveBlob(blob,filename(drafted?drafted.title.replace(/ /g,'_'):'Borrador','docx'));
  }catch(e){notice(e.message,true);}
};

// ───── El oído, vivo ────────────────
function earWords(out){
  if(!out.on)return 'Apagado: Whisper arranca de cero en cada frase.';
  return out.alive?'Encendido · cargado ahora en '+(out.where==='cuda'?'la gráfica':'la CPU')
                  :'Encendido · se cargará en la primera frase.';
}
async function loadLivingEar(){
  try{
    const out=await api('living_ear',{});
    $('livingEar').checked=!!out.on;
    // Solo se ofrece lo que está bajado: ofrecer lo demás dejaba elegir un
    // oído que no existe, y ALPHA se quedaba sin dictado hasta volver aquí.
    const hay=out.here||[];
    $('earSize').innerHTML=hay.map(s=>'<option value="'+s+'">'+EAR_WORDS[s]+'</option>').join('');
    if(out.size&&hay.includes(out.size))$('earSize').value=out.size;
    const faltan=Object.keys(EAR_WORDS).filter(s=>!hay.includes(s));
    $('pullEar').hidden=!faltan.length;
    $('pullEar').textContent=faltan.length?'Descargar '+EAR_WORDS[faltan[0]]:'';
    $('pullEar').dataset.size=faltan[0]||'';
    $('livingEarState').textContent=earWords(out);
  }catch(e){$('livingEarState').textContent='';}
}
const EAR_WORDS={'small':'Pequeño · 0,6 GB · entiende a medias',
                 'medium':'Mediano · 1,5 GB · bastante mejor',
                 'large-v3':'Grande · 3,1 GB · el que mejor entiende'};
const EAR_EVERY=2000;
$('pullEar').onclick=async()=>{
  const size=$('pullEar').dataset.size;
  if(!size)return;
  if(!confirm('¿Descargar el oído «'+EAR_WORDS[size]+'»? Tarda un rato.'))return;
  $('pullEar').disabled=true;
  try{
    await api('pull_ear',{size});
    $('earPullState').textContent='Descargando… puede tardar varios minutos.';
    const timer=setInterval(async()=>{
      let p; try{p=await api('ear_pull_state',{});}catch(e){return;}
      if(p.running)return;
      clearInterval(timer);
      $('pullEar').disabled=false;
      await loadLivingEar();
      $('earPullState').textContent=p.ok?'Descargado. Ya puedes elegirlo arriba.'
                                        :'No se ha podido descargar. '+(p.why||'');
    },EAR_EVERY);
  }catch(e){$('pullEar').disabled=false;notice(e.message,true);}
};
$('earSize').onchange=()=>task('Cambiando de oído…',async()=>{
  await api('save_ear_size',{size:$('earSize').value});
  await loadLivingEar();
  return 'Oído cambiado. Se carga en la siguiente frase, y la primera vez '
        +'tiene que descargarlo.';
});
$('saveLivingEar').onclick=async()=>{
  try{
    const out=await api('save_living_ear',{on:$('livingEar').checked});
    $('livingEarState').textContent=earWords(out);
    notice(out.on?'Whisper se quedará cargado entre frases.'
                 :'Whisper vuelve a arrancar en cada frase, y suelta la tarjeta ya.');
  }catch(e){notice(e.message,true);}
};

// ───── Herramientas al hablar ───────
async function loadVoiceTools(){
  try{
    const out=await api('voice_tools',{});
    $('voiceTools').checked=!!out.on;
    $('voiceToolsState').textContent=out.on?'Encendido.':'Apagado: hablando no usa herramientas.';
  }catch(e){$('voiceToolsState').textContent='';}
}
$('saveVoiceTools').onclick=async()=>{
  try{
    const out=await api('save_voice_tools',{on:$('voiceTools').checked});
    $('voiceToolsState').textContent=out.on?'Encendido.':'Apagado: hablando no usa herramientas.';
    notice(out.on?'Hablando, ALPHA ya puede encadenar herramientas.'
                 :'Hablando, ALPHA vuelve a solo conversar y a las órdenes de siempre.');
  }catch(e){notice(e.message,true);}
};

// ───── Que ALPHA vea la pantalla ────
const EYES='qwen2.5vl:7b';
function eyesState(){
  // `info.models` son los modelos de CONVERSAR, y el de vista no conversa: no
  // sale ahí nunca. Preguntarle a esa lista daba «no instalado» para siempre.
  const ready=!!info?.eyes;
  $('pullEyes').hidden=!info?.online||ready;
  $('eyesInfo').textContent=!info?'Pulsa Actualizar para comprobarlo.'
    :ready?'Instalado. Ya puedes decirle que mire la pantalla.'
    :!info.online?'Ollama no responde: ábrelo y pulsa Actualizar.'
    :'No está instalado. ALPHA todavía no puede ver.';
}
// Bajar seis gigas sin decir nada no se distingue de un cuelgue. Se pregunta
// cada segundo y medio y se enseña por dónde va.
const PULL_EVERY=1500;
function gigas(n){return (n/1073741824).toFixed(1).replace('.',',')+' GB';}
function pullWords(p){
  if(p.total>0)return p.doing+': '+gigas(p.done)+' de '+gigas(p.total)
                      +' ('+Math.floor(p.done/p.total*100)+'%)';
  return p.doing||'empezando…';
}
function downloading(model,where,done){
  const timer=setInterval(async()=>{
    let p;
    try{p=await api('pull_state',{});}catch(e){return;}
    if(p.running){$(where).textContent=pullWords(p);return;}
    clearInterval(timer);
    $(where).textContent='Descargado. Comprobando…';
    if(p.ok)notice('Descargado '+model+'.');else notice(p.why,true);
    // El motivo se escribe DESPUÉS de refrescar: refresh() repinta la tarjeta,
    // y escribirlo antes lo borraba. Era justo el fallo que esto viene a
    // arreglar: la descarga fallaba y nadie sabía por qué.
    await done(p.ok);
    if(!p.ok)$(where).textContent='No se ha podido descargar. '+p.why;
  },PULL_EVERY);
}
$('pullEyes').onclick=async()=>{
  if(!info?.online||info.eyes)return;
  if(!confirm('¿Descargar '+EYES+'? Son unos 6 GB y tarda un rato.'))return;
  $('pullEyes').disabled=true;
  try{
    await api('pull',{model:EYES});
    $('eyesInfo').textContent='empezando…';
    downloading(EYES,'eyesInfo',async ok=>{
      $('pullEyes').disabled=false;
      await refresh();
      // Descargado pero sin aparecer en Ollama: decirlo, porque «no está
      // instalado» después de bajar seis gigas no explica nada.
      // Si aun asi no aparece, decir QUE lista Ollama: «no lo lista» a secas
      // deja al usuario sin nada que mirar.
      if(ok&&!info?.eyes)
        $('eyesInfo').textContent='Se ha descargado, pero Ollama no lista '+EYES+'. '
          +(info?.others?.length?'Lo que sí lista: '+info.others.join(', ')+'.'
                                :'Pulsa Actualizar.');
    });
  }catch(e){$('pullEyes').disabled=false;notice(e.message,true);}
};

// ───── Salir a internet ─────────────
// El unico interruptor de ALPHA que cambia lo que sale de este PC, asi que se
// lee de la base y nunca se da por supuesto.
async function loadOutside(){
  try{
    const out=await api('outside',{});
    $('outsideOn').checked=!!out.allowed;
    $('outsidePlace').value=out.place||'';
    $('outsideState').textContent=out.allowed?'Encendido.':'Apagado: nada sale de este PC.';
  }catch(e){$('outsideState').textContent='';}
}
$('saveOutside').onclick=async()=>{
  const on=$('outsideOn').checked, place=$('outsidePlace').value.trim();
  try{
    const out=await api('save_outside',{allowed:on,place:place});
    $('outsidePlace').value=out.place||'';
    $('outsideState').textContent=out.allowed
      ?('Encendido'+(out.place?' · tu sitio: '+out.place:', sin sitio guardado')+'.')
      :'Apagado: nada sale de este PC.';
    notice(out.allowed?'ALPHA ya puede mirar el tiempo y Wikipedia.'
                      :'ALPHA vuelve a no salir de este PC.');
  }catch(e){notice(e.message,true);}
};

// ───── Documentos del proyecto ────────────────────────────────────────────────
const PAPER_MAX=16*1024*1024;
function size(n){
  // «0 mil caracteres» no es un tamaño: por debajo de mil se dicen tal cual.
  return n<1000?n+' caracteres'
    :(n/1000).toFixed(n<10000?1:0).replace('.',',')+' mil caracteres';
}
function paperView(rows){
  if(!$('paperList'))return;
  $('paperList').replaceChildren(...rows.map(row=>{
    const li=document.createElement('li');
    const what=document.createElement('span');
    what.textContent=row.name;
    const when=document.createElement('small');
    when.textContent=row.day+'   ·   '+size(row.size);
    const out=document.createElement('button');
    out.textContent='Quitar';
    out.onclick=()=>{
      if(!confirm(`Se quitará «${row.name}». El archivo original no se toca.`))return;
      task('Quitando…',async()=>{
        show(await api('unpaper',{id:current.id,which:row.id}));
        return 'Documento quitado.';
      });
    };
    li.append(what,when,out);return li;
  }));
  $('paperInfo').textContent=rows.length
    ?(rows.length===1?'Un documento guardado en '+current.name+'.'
      :rows.length+' documentos guardados en '+current.name+'.')
    :'';
}
async function takePapers(files){
  // Uno a uno: si el tercero falla, los dos primeros ya están dentro.
  // Lo que falla se dice SIEMPRE: un documento que se rechaza en silencio se da
  // por guardado, y se cuenta con él para responder.
  const done=[],failed=[];
  for(const file of files){
    if(file.size>PAPER_MAX){failed.push(`«${file.name}»: pesa demasiado.`);continue}
    try{
      const text=(await api('read',await file.arrayBuffer())).text;
      show(await api('paper',{id:current.id,name:file.name,text}));
      done.push(file.name);
    }catch(e){failed.push(`«${file.name}»: `+e.message)}
  }
  const good=done.length===1?`«${done[0]}» leído y guardado en ${current.name}.`
    :done.length?`${done.length} documentos leídos y guardados en ${current.name}.`:'';
  if(failed.length&&!done.length)throw Error(failed.join(' '));
  return [good,...failed].join('   ·   ');
}
function sources(looked){
  // Una respuesta apoyada en lo tuyo solo vale si puedes ver en qué se apoyó.
  const box=document.createElement('details');
  box.className='looked';
  const head=document.createElement('summary');
  head.textContent=looked.length===1?'Miré una cosa que tenías guardada'
    :'Miré '+looked.length+' cosas que tenías guardadas';
  box.append(head);
  for(const hit of looked){
    const one=document.createElement('p');
    const from=document.createElement('small');
    from.textContent=hit.project+'   ·   '+hit.where+(hit.stamp?'   ·   '+hit.stamp:'');
    one.append(from,document.createTextNode(hit.text));
    box.append(one);
  }
  return box;
}
// ───── Lo que ALPHA quiere hacer y no puede hacer solo ───────────────────────
// Lo irreversible se para y se pregunta. Aquí se enseña escrito, con lo que
// haría, y no se ejecuta hasta que le das al botón.
function permission(asks){
  const box=document.createElement('div');
  box.className='asks';
  for(const ask of asks){
    const one=document.createElement('p');
    const what=document.createElement('strong');
    what.textContent=ASK_NAMES[ask.tool]||ask.tool;
    const detail=document.createElement('small');
    detail.textContent=' '+Object.entries(ask.args||{}).map(([k,v])=>k+': '+v).join(', ');
    const yes=document.createElement('button');
    yes.className='primary';yes.textContent='Hazlo';
    const no=document.createElement('button');
    no.textContent='Déjalo';
    no.onclick=()=>{waiting=null;
      one.replaceChildren(document.createTextNode('Lo he dejado como estaba.'))};
    yes.onclick=async()=>{
      yes.disabled=no.disabled=true;
      try{
        const out=await api('confirm',{id:current.id,tool:ask.tool,
                                       args:JSON.stringify(ask.args||{})});
        // Contestada: ya no espera nada, y no debe reaparecer al redibujar.
        waiting=null;
        one.replaceChildren(document.createTextNode(out.answer||'Hecho.'));
        // Recargar el hilo borra esa línea. Lo hecho tiene que quedar a la
        // vista: aprobar algo y que no pase nada visible es lo peor de todo.
        notice(out.answer||'Hecho.');
        show(await api('open',{id:current.id}));
      }catch(e){
        yes.disabled=no.disabled=false;
        notice(e.message,true);
      }
    };
    one.append(what,detail,document.createElement('br'),yes,no);
    box.append(one);
  }
  return box;
}
const ASK_NAMES={quitar_pendiente:'Quitar un pendiente de la lista',
  borrar_proyecto:'Borrar un proyecto entero con todo lo suyo'};
// Lo que espera tu permiso, y de qué proyecto. El hilo se redibuja al cambiar
// de pantalla, así que sin esto la pregunta desaparecía y volvías pensando que
// ALPHA lo había hecho.
let waiting=null;
function askAgain(){
  if(!waiting||!current||waiting.id!==current.id)return;
  const last=$('thread').lastElementChild;
  if(last)last.append(permission(waiting.asks));
}
async function remark(){
  // Lo que ALPHA ha notado por su cuenta, si hay algo. Va DESPUES de la agenda
  // y solo si no la hubo: dos avisos al abrir son uno de mas.
  try{
    const out=await api('noticed',{});
    if(out.say)notice(out.say,false,0);
  }catch(e){/* Notar es un extra: si falla, ALPHA abre igual. */}
}
function greet(name,rows){
  // Al abrir, lo primero es lo de hoy. Si no hay nada, ALPHA no dice nada.
  if(!rows.length)return;
  const late=rows.filter(r=>r.late).length;
  const what=rows.length===1?'una cosa':rows.length+' cosas';
  notice((name?name+', t':'T')+'ienes '+what+' para hoy'
    +(late?(late===1?', y una pasada de fecha':', y '+late+' pasadas de fecha'):'')
    +'.   Las ves en Memoria.',false,0);
}
function meetingsView(rows){
  $('meetingsInfo').textContent=rows.length
    ?(rows.length===1?'Una reunión guardada en este proyecto.':rows.length+' reuniones guardadas en este proyecto.')
    :'Todavía no has guardado ninguna reunión en este proyecto.';
  $('meetingsList').replaceChildren(...rows.map(row=>{
    const li=document.createElement('li');
    const what=document.createElement('span');
    what.textContent=row.title;
    const when=document.createElement('time');
    when.textContent=row.day;
    const open=document.createElement('button');
    open.textContent='Ver';
    open.onclick=()=>task('Abriendo la reunión…',async()=>{
      const kept=(await api('meeting',{id:current.id,which:row.id})).meeting;
      page('meeting');
      $('source').value=kept.source;$('minutes').value=kept.minutes;edit();
      proposalView([]);openMeeting=kept.id;openMeetingTitle=kept.title;
      return `«${kept.title}», de ${kept.day}. Si la cambias, «Guardar» la actualiza.`;
    });
    const docx=document.createElement('button');
    docx.textContent='Word';
    docx.onclick=()=>task('Preparando Word…',async()=>{
      saveBlob(await api('word',{id:current.id,which:row.id}),filename('Acta','docx'));
    });
    const out=document.createElement('button');
    out.textContent='Quitar';
    out.onclick=()=>{
      if(!confirm(`Se borrará «${row.title}», con su acta y su transcripción. No se puede deshacer.`))return;
      task('Quitando la reunión…',async()=>{
        const left=await api('discard',{id:current.id,which:row.id});
        if(openMeeting===row.id){openMeeting=0;openMeetingTitle=''}
        show(left);return 'Reunión borrada.';
      });
    };
    li.append(what,when,open,docx,out);
    return li;
  }));
}
function pendingView(rows){
  if(!$('pendingList'))return;
  $('pendingList').replaceChildren(...rows.map(row=>{
    const li=document.createElement('li');
    const what=document.createElement('span');
    what.textContent=row.text+(row.when?'   ·   '+row.when:'');
    if(row.late)li.className='late';
    const fix=document.createElement('button');
    fix.textContent='Cambiar';
    fix.onclick=()=>{
      // Se escribe entero, con la fecha en palabras: la lee la misma regla que al dictarlo.
      const said=prompt('¿Qué queda por hacer? Puedes poner la fecha: «llamar a Hidrotec el viernes».',
        row.text);
      if(said===null||!said.trim())return;
      task('Cambiando…',async()=>{
        pendingView((await api('fix',{id:current.id,which:row.id,said})).pending);
        return 'Cambiado.';
      });
    };
    const drop=document.createElement('button');
    drop.textContent='Quitar';
    drop.onclick=()=>{
      // Quitar no es dar por hecho: lo dado por hecho se queda guardado.
      if(!confirm(`Se quitará «${row.text}» sin darlo por hecho. ¿Seguro?`))return;
      task('Quitando…',async()=>{
        pendingView((await api('forget',{id:current.id,which:row.id})).pending);
        return 'Quitado.';
      });
    };
    const ok=document.createElement('button');
    ok.textContent='Ya está';
    ok.onclick=()=>task('Dando por hecho…',async()=>{
      const out=await api('finish',{id:current.id,which:row.id});
      pendingView(out.pending);
      return 'Hecho: '+out.finished;
    });
    li.append(what,fix,drop,ok);return li;
  }));
  $('pendingInfo').textContent=rows.length
    ?(rows.length===1?'Queda uno.':'Quedan '+rows.length+'.')
      +(rows.some(r=>r.late)?' Hay algo pasado de fecha.':'')
    :'Nada pendiente. Dile «recuérdame llamar a Hidrotec el viernes», o escribe /pendiente.';
}
function unload(){
  $('player').pause();$('player').removeAttribute('src');$('player').hidden=true;
  if(activeURL)URL.revokeObjectURL(activeURL);activeURL='';
  $('file').value='';$('fileName').textContent='';
}
function show(data){
  if(current && current.id!==data.project.id){
    unload();$('query').value='';$('responseTime').textContent='';
    window.speechSynthesis?.cancel();
  }
  if(current && current.id!==data.project.id){openMeeting=0;openMeetingTitle=''}
  current=data.project;dirty=saved=0;
  $('projects').replaceChildren(...data.projects.map(p=>new Option(p.name,p.id)));
  $('projects').value=current.id;$('projectName').textContent=current.name;
  for (let k of textFields)$(k).value=current[k];
  $('welcome').hidden=false;$('thread').replaceChildren();lastAnswer='';
  for(let x of data.history)message(x.speaker,x.body,x.stamp);
  askAgain();
  pendingView(data.pending||[]);
  meetingsView(data.meetings||[]);
  paperView(data.papers||[]);
  entryView(data.entries||[]);
  folderView(current.folder||'');
  if($('thisProject'))$('thisProject').textContent=current.name;
  $('saveState').textContent='Guardado en este PC';
}
$('projects').onchange=()=>{
  const id=Number($('projects').value);
  $('projects').value=current.id;
  task('Abriendo proyecto…',async()=>{show(await api('open',{id}))});
};
$('create').onclick=()=>{$('projectInput').value='';$('newProject').showModal();$('projectInput').focus()};
$('dismiss').onclick=()=>$('newProject').close();
$('createProject').onsubmit=e=>{
  e.preventDefault();$('newProject').close();
  task('Creando proyecto…',async()=>{show(await api('create',{name:$('projectInput').value}));page('chat')});
};
$('clear').onclick=()=>{
  if(confirm('¿Borrar el historial de conversación de este proyecto? Se conservan tus notas y el acta.'))
    task('Borrando historial…',async()=>{show(await api('clear',{id:current.id}));$('responseTime').textContent=''});
};
$('noteBtn').onclick=()=>{$('query').value='/nota ';$('query').focus()};
$('query').onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('composer').requestSubmit()}
};
$('composer').onsubmit=async e=>{
  e.preventDefault();const q=$('query').value.trim();if(!q||blocked)return;
  if(['/equipo','/acta'].includes(q.toLowerCase())){
    page(q.toLowerCase()==='/acta'?'meeting':'device');$('query').value='';return;
  }
  if(!q.startsWith('/')&&!ready()){
    page('device');
    notice(isCloud($('model').value)
      ?'Para conversar en la nube falta la clave. Tu mensaje queda en el Asistente.'
      :'Para conversar, activa el modelo local. Tu mensaje queda en el Asistente.',true);
    return;
  }
  const cmd=q.split(' ')[0].toLowerCase();
  await task('Procesando en este equipo…',async()=>{
    const response=await api('chat',{id:current.id,model:$('model').value,question:q});
    $('query').value='';
    if(response.pending)pendingView(response.pending);
    if(response.kept===false){
      // Una búsqueda no se guarda, así que recargar el hilo la borraría de la vista.
      message('Tú',q,clock());message('ALPHA',response.answer,clock(),MARKS[cmd]||'consultado');
    }else{
      show(await api('open',{id:current.id}));
      // El hilo se recarga del servidor, que no guarda en qué se apoyó: se pone aquí,
      // sobre la última respuesta, que es la que acaba de llegar.
      if(response.looked&&response.looked.length){
        const last=$('thread').lastElementChild;
        if(last)last.append(sources(response.looked));
        $('chatlog').scrollTop=$('chatlog').scrollHeight;
      }
    }
    if(response.asks&&response.asks.length){
      waiting={id:current.id,asks:response.asks};
      const last=$('thread').lastElementChild;
      if(last)last.append(permission(response.asks));
      $('chatlog').scrollTop=$('chatlog').scrollHeight;
    }
    $('responseTime').textContent=response.elapsed?$('model').value+' · '+response.elapsed+' s':'Herramienta local';
  });
  $('query').focus();
};
$('saveNotes').onclick=()=>task('Guardando…',async()=>'Notas guardadas en '+current.name);
$('downloadNotes').onclick=()=>saveBlob(new Blob(['\ufeff',$('notes').value],{type:'text/plain;charset=utf-8'}),filename('Notas','txt'));

// La tarjeta de la nube: si hay con que llamarla, y lo que costo la ultima
// vuelta. Nunca ensena la clave: solo si la hay.
async function cloudState(){
  try{brain=await api('brain');}
  catch(e){$('cloudInfo').textContent='No se pudo comprobar la nube. '+e.message;return;}
  const spent=brain.spent||{}, last=brain.last||{};
  $('cloudInfo').textContent=brain.cloud_ready
    ?'Clave guardada. ALPHA puede pensar en la nube.'
    :'Sin clave. ALPHA piensa en este PC.';
  const partes=[];
  if(spent.usd!==undefined&&spent.usd!==null)
    partes.push('La última respuesta costó '+spent.usd.toFixed(4)+' $');
  if(spent.cached)partes.push(spent.cached.toLocaleString('es-ES')+' palabras leídas de caché, a la veinteava parte de precio');
  if(last.fell)partes.push('La última vez pensó en este PC: '+last.fell);
  $('cloudSpent').textContent=partes.join(' · ');
  // Lo elegido manda sobre lo que ponga la ventana, que arranca en la primera.
  if(brain.chosen)$('model').value=brain.chosen;
  engineState();
}
$('saveKey').onclick=()=>task('Guardando la clave…',async()=>{
  const key=$('cloudKey').value.trim();
  if(!key)throw new Error('Pega la clave primero.');
  await api('save_key',{key});
  $('cloudKey').value='';          // no se queda en pantalla
  await cloudState();
  return 'Clave guardada. Ya puedes elegir un modelo de la nube.';
});
$('dropKey').onclick=()=>task('Quitando la clave…',async()=>{
  await api('forget_key',{});
  await cloudState();
  return 'Clave quitada. ALPHA vuelve al modelo de este PC.';
});

// Donde piensa ALPHA. `brain` lo dice el servidor; hasta que conteste se va por
// el prefijo, que no depende de la red.
let brain=null;
const isCloud=name=>brain?.cloud?.includes(name)??String(name).startsWith('claude-');
// Lista para poder decirte lo que cuesta ANTES de elegirlo, no en la factura.
const PRICE={'claude-haiku-5-5':'unos 0,20 $ al mes con tu uso',
             'claude-sonnet-5-6':'unos 4 $ al mes con tu uso',
             'claude-opus-5-6':'unos 8 $ al mes con tu uso'};

// Si el modelo elegido puede pensar ahora mismo. Para la nube la pregunta es si
// hay clave, no si Ollama lo tiene: preguntarle a la lista equivocada fue lo
// que tuvo la vista rota sin que nadie lo viera.
function ready(){
  const name=$('model').value;
  return isCloud(name)?!!brain?.cloud_ready:!!info?.models.includes(name);
}

function engineState(){
  const name=$('model').value, cloud=isCloud(name), can=ready();
  $('connect').classList.toggle('ready',can);
  $('pull').hidden=cloud||!info?.online||can;
  $('modelStatus').textContent=can?$('model').selectedOptions[0].text+(cloud?' · nube':' local'):
    cloud?'Falta la clave':info?.online?'Configurar IA':'IA sin verificar';
  eyesState();
  $('greeting').textContent=can?'Escríbeme una pregunta o usa una herramienta del proyecto.':
    'Las herramientas locales están disponibles. Revisa la conversación en Equipo.';
  $('brainNote').textContent=cloud
    ?'Piensa en la nube: razona mucho mejor y se paga por uso. Si te quedas sin internet, ALPHA cae al modelo de este PC y te lo dice.'
    :'La descarga necesita internet. Después, ALPHA consulta el modelo en este equipo.';
  $('engineInfo').textContent=cloud
    ?(can?'Listo. '+(PRICE[name]||'Se paga por uso.'):'Elegido, pero falta la clave: ponla aquí abajo.')
    :!info?'Pulsa Actualizar para comprobar los modelos instalados.'
    :!info.online?'No se pudo consultar la lista de modelos. Revisa Ollama y pulsa Actualizar. ['+info.model_error+']'
    :can?'Modelo disponible. Ya puedes conversar en Asistente.':'Ollama está abierto. Descarga el modelo seleccionado para comenzar.';
}
// Al cambiar se GUARDA. Si no, al cerrar ALPHA volverias al modelo del PC sin
// enterarte y creerias que la nube va cuando no la esta usando.
$('model').onchange=async()=>{
  engineState();
  try{await api('save_brain',{model:$('model').value});}catch(e){notice(e.message,true);}
};
async function refresh(){
  $('pull').hidden=true;
  $('report').disabled=true;
  try{
    info=await api('diagnostic');
  }catch(e){
    info=null;
    $('host').textContent='Equipo local';
    $('specs').replaceChildren();
    $('hardwareStatus').hidden=false;
    $('hardwareStatus').textContent='No se completó la lectura. Pulsa Actualizar para reintentar.';
    $('audioInfo').textContent='Estado de voz sin verificar. Puedes probar Whisper directamente.';
    engineState();
    throw e;
  }
  $('report').disabled=false;
  const labels={DIAG_CPU:'procesador',DIAG_RAM:'RAM',DIAG_GPU:'GPU',DIAG_DISK_C:'disco C',
    DIAG_DISK_D:'disco D',DIAG_VOICE:'instalación de voz'};
  $('hardwareStatus').hidden=!info.warnings.length;
  $('hardwareStatus').textContent='Lectura pendiente de '+info.warnings.map(code=>labels[code]||code).join(', ')+'.';
  $('host').textContent=info.host;
  const specs=$('specs');specs.replaceChildren();
  const disk=Object.entries(info.disk).map(([d,n])=>d+' '+n+' GB libres').join('  ·  ');
  for(const [k,v] of [['Procesador',info.cpu],['RAM',info.ram],['GPU',info.gpu],['Discos',disk||'Sin lectura'],['Datos locales',info.path]]){
    const dt=document.createElement('dt'),dd=document.createElement('dd');
    dt.textContent=k;dd.textContent=v;specs.append(dt,dd);
  }
  // Solo se corrige una eleccion LOCAL que no este. Pisar una de nube aqui era
  // perder lo elegido cada vez que refrescas, sin decir nada.
  if(!isCloud($('model').value)&&info.models.length&&!info.models.includes($('model').value))
    $('model').value=info.models[0];
  await cloudState();
  $('audioInfo').textContent=info.audio===null?'No se pudo leer el estado de voz. Prueba Whisper directamente.':
    info.audio?'Instalación de voz detectada. Prueba Whisper sin encender el micrófono.':
     'Para dictar y transcribir, ejecuta ACTIVAR_AUDIO.cmd una vez en la carpeta de ALPHA. Después pulsa Actualizar.';
  engineState();
}
$('refresh').onclick=()=>task('Leyendo equipo…',refresh);
$('report').onclick=()=>task('Reuniendo lo que ha fallado…',async()=>{
  // Antes bajaba solo la ficha de la máquina. Para entender un fallo hace
  // falta además qué falló y por qué, y eso obligaba a pedir capturas.
  let caja;
  try{caja=await api('blackbox',{});}
  catch(e){
    if(!info)throw e;
    const {path,...diag}=info;
    saveBlob(new Blob([JSON.stringify(diag,null,2)],{type:'application/json'}),
             'ALPHA_Diagnostico.json');
    return 'Descargado lo del equipo; lo que ha fallado no se ha podido leer.';
  }
  saveBlob(new Blob([JSON.stringify(caja,null,2)],{type:'application/json'}),
           'ALPHA_Diagnostico.json');
  const n=caja.fails?.length||0;
  return n?'Descargado, con '+(n===1?'el último fallo y su motivo.'
                                     :'los últimos '+n+' fallos y su motivo.')
          :'Descargado. No hay ningún fallo registrado desde que abriste ALPHA.';
});
$('pull').onclick=async()=>{
  const model=$('model').value;
  if(!info?.online||info.models.includes(model))return;
  if(!confirm('¿Descargar '+model+' desde Ollama? Se necesitan varios GB de espacio y conexión a internet.'))return;
  $('pull').disabled=true;
  try{
    await api('pull',{model});
    $('engineInfo').textContent='empezando…';
    downloading(model,'engineInfo',async ok=>{
      $('pull').disabled=false;
      await refresh();
      if(ok&&!info?.models?.includes(model))
        $('engineInfo').textContent='Se ha descargado, pero Ollama no lo lista. Pulsa Actualizar.';
    });
  }catch(e){$('pull').disabled=false;notice(e.message,true);}
};

$('saveOwner').onclick=()=>task('Guardando…',async()=>{
  const out=await api('remember',{name:$('ownerName').value,about:$('ownerAbout').value});
  $('ownerName').value=out.owner.name;$('ownerAbout').value=out.owner.about;
  $('ownerState').textContent=out.owner.name?'ALPHA ya sabe quién eres.':'Guardado. ALPHA no sabe tu nombre.';
  return 'Guardado en este PC';
});
// Un repliegue silencioso deja ALPHA funcionando y a nadie sabiendo por qué.
function whyView(out){
  // El botón sale siempre que ALPHA haya decidido la CPU, con motivo guardado
  // o sin él: quien instala las bibliotecas después necesita poder reintentar.
  const onCpu=out&&out.device!=='cuda'&&out.remembered==='cpu';
  $('gpuWhy').textContent=!onCpu?''
    :out.why?'Probó la gráfica y no pudo: '+out.why
    :'Decidió usar la CPU en algún intento anterior, sin apuntar el motivo.';
  $('retryGpu').hidden=!onCpu;
}
$('retryGpu').onclick=()=>task('Probando la gráfica otra vez…',async()=>{
  await api('retry_gpu',{});
  $('gpuWhy').textContent='';$('retryGpu').hidden=true;
  // El botón dice «volver a probar», así que prueba: dejarlo a medias y pedir
  // otro clic es hacer que el usuario adivine el segundo paso.
  const out=await api('probe');
  if(info)info.audio=true;
  const won=out&&out.device==='cuda';
  $('probeResult').textContent='Whisper completó la prueba '
    +(won?'en la gráfica':'en la CPU')+'. Falta comprobar el micrófono con Dictar.';
  whyView(out);
  return won?'Ahora usa la gráfica.':'Sigue en la CPU. Mira el motivo debajo.';
});
$('probeVoice').onclick=()=>task('Comprobando Whisper con una señal sintética…',async()=>{
  $('probeResult').textContent='Cargando el modelo local…';
  try{
    const out=await api('probe');
    if(info)info.audio=true;
    // Ya no es siempre la CPU: decirlo mal escondería justo lo que queremos ver.
    $('probeResult').textContent='Whisper completó la prueba '
      +(out&&out.device==='cuda'?'en la gráfica':'en la CPU')
      +'. Falta comprobar el micrófono con Dictar.';
    whyView(out);
    return 'Motor de voz comprobado. Ya puedes probar el dictado.';
  }catch(e){
    $('probeResult').textContent=e.message;
    throw e;
  }
});
let auditSnapshot=null;
$('verifyAudit').onclick=()=>task('Verificando la bitácora local…',async()=>{
  $('auditDownload').disabled=true;
  $('auditInfo').textContent='Verificando…';
  $('auditList').replaceChildren();
  auditSnapshot=null;
  try{
    const report=await api('audit');
    auditSnapshot=report;
    $('auditInfo').textContent='Cadena verificada · '+report.count+' registros · '+
      report.unfinished.length+' operaciones sin cierre.';
    const rows=report.events.filter(e=>['OK','ERROR','REJECT'].includes(e.phase)
      && e.action!=='audit').reverse().slice(0,8);
    const labels={chat:'Consulta',dictate:'Dictado',audio:'Reunión',open:'Abrir proyecto',
      diagnostic:'Equipo',probe:'Prueba de voz',clear:'Borrar conversación',save:'Guardar',word:'Word',      create:'Nuevo proyecto',minutes:'Acta',pull:'Descarga',note_add:'Nota',help:'Ayuda',
      notes_read:'Lectura de notas',quit:'Cierre',unknown:'No admitida'};
    for(const e of rows){
      const row=document.createElement('li');
      if(e.phase!=='OK')row.className='failed';
      const title=document.createElement('strong');
      title.textContent=labels[e.action]||e.action;
      const stamp=new Date(e.utc).toLocaleString('es-CL',{dateStyle:'short',timeStyle:'medium'});
      const detail=document.createElement('span');
      detail.textContent=stamp+' · '+e.elapsed_ms+' ms · '+e.run_id.slice(0,8);
      const result=document.createElement('code');
      result.textContent=e.phase==='OK'?'Correcto':e.code;
      row.append(title,detail,result);
      $('auditList').append(row);
    }
    $('auditDownload').disabled=false;
    return 'Se verificó la cadena de registros de ALPHA.';
  }catch(e){
    $('auditInfo').textContent='No se pudo verificar la bitácora. Conserva los archivos originales.';
    throw e;
  }
});
$('auditDownload').onclick=()=>{
  // Manda a Equipo en vez de bajar media verdad. Este archivo llevaba la
  // bitácora SIN los motivos, y es el que se acabó mandando cuando algo
  // fallaba: dos botones obligan a acertar cuál.
  page('device');
  notice('Usa «Descargar diagnóstico», ahí arriba: lleva esto y además el '
        +'motivo de cada fallo. Es el archivo que hay que mandar.');
  $('report')?.focus();
};

function audioReady(){
  if(!info){page('device');notice('Pulsa Actualizar en Equipo para comprobar la voz.');return false}
  if(info.audio===false){page('device');notice('Falta preparar el reconocimiento de voz. Revisa Entrada y salida de voz.');return false}
  return true;
}
function voices(){
  voice=window.speechSynthesis?.getVoices().find(v=>v.localService&&/^es[-_]/i.test(v.lang));
  $('voiceInfo').textContent=voice?'Voz local de lectura · '+voice.name:'No se encontró una voz local en español en este navegador.';
}
if(window.speechSynthesis)window.speechSynthesis.onvoiceschanged=voices;
voices();
$('read').onclick=async()=>{
  // Leer en voz alta usa la misma voz que la conversación: la de ALPHA si
  // está instalada, y si no la de Windows.
  if(spoken||window.speechSynthesis?.speaking){silence();$('read').textContent='Leer respuesta';return}
  if(!lastAnswer){notice('Aún no hay una respuesta para leer.');return}
  voices();
  $('read').textContent='Detener voz';
  let how;
  try{how=await speak(lastAnswer.slice(0,3000))}
  finally{$('read').textContent='Leer respuesta'}
  // Quedarse muda sin decir por que es peor que no tener voz. Si ninguna de
  // las dos ha sonado, se dice, con el motivo que haya dado ALPHA.
  if(how==='fallo')notice(natural===false
    ? 'No hay voz instalada. Ejecuta ACTIVAR_VOZ_NATURAL.cmd, o instala una voz en español en Windows.'
    : 'La voz no ha podido sonar.',true);
};
const MIC_MESSAGES={
  UnsupportedError:'Este navegador no permite grabar. Prueba con Edge. [MIC_UNSUPPORTED]',
  NotAllowedError:'Permite el acceso al micrófono en Windows y en el navegador. [MIC_PERMISSION]',
  NotFoundError:'No se encontró un micrófono activo. [MIC_MISSING]',
  NotReadableError:'No se pudo abrir el micrófono. Revisa si otra aplicación lo está usando. [MIC_BUSY]',
  OverconstrainedError:'El micrófono no admite la captura que pide ALPHA. [MIC_FORMAT]'
};
function micFailure(e){
  return MIC_MESSAGES[e.name]||e.message||'No se pudo grabar en este navegador. Prueba con Edge. [MIC_START]';
}
function stampText(s){return s.replace(/^\[\d\d:\d\d:\d\d\]\s*/gm,'').replace(/\n/g,' ')}

/* Conversacion por voz. El turno de palabra vive en talk.js; aqui estan el
   microfono, la voz del sistema y la pantalla. Nada de esto se guarda. */
// Lo que ALPHA hizo, para que se vea en la conversación y no solo se oiga.
// Qué se escribe junto a una respuesta que ALPHA no guarda: dice de dónde salió.
const MARKS={'/busca':'buscado en lo guardado','/pendientes':'lo que queda por hacer',
  '/hoy':'lo de hoy','/semana':'esta semana'};
const ACTED={ACT_NOTE:'nota guardada',ACT_NOTES:'notas',ACT_PROJECT:'proyecto',
  ACT_HELP:'qué sé hacer',ACT_REPEAT:'repetido',ACT_REMIND:'apuntado como pendiente',ACT_PENDING:'lo que queda por hacer',ACT_AGENDA:'lo de hoy',ACT_DONE:'dado por hecho',ACT_SEARCH:'buscado en lo guardado',ACT_REFUSED:'no lo hago dictado',
  ACT_OPEN:'abierto',ACT_PC:'mandado al equipo',ACT_PC_LOCK:'sesión bloqueada',
  ACT_SHOT:'captura hecha',ACT_CONFIRMED:'hecho con tu permiso',
  ACT_ASKED:'te he preguntado',ACT_WEATHER:'el tiempo, de internet',
  ACT_WIKI:'Wikipedia',ACT_SEE:'he mirado tu pantalla'};
const STATES={escuchando:'Te escucho…',transcribiendo:'Entendiendo lo que dijiste…',
  pensando:'ALPHA está pensando…',hablando:'ALPHA responde…',
  pausa:'En pausa · el micrófono está en silencio',reposo:''};
function clock(){
  // Igual que el sello que pone el servidor, o al recargar cambiaría de forma.
  const d=new Date(),dd=n=>String(n).padStart(2,'0');
  return dd(d.getDate())+'/'+dd(d.getMonth()+1)+' '+dd(d.getHours())+':'+dd(d.getMinutes());
}
function loudness(){
  meter.analyser.getFloatTimeDomainData(meter.data);
  let sum=0;
  for(const x of meter.data)sum+=x*x;
  return Math.sqrt(sum/meter.data.length);
}
async function openMic(){
  if(!audioReady())throw Error('Falta preparar el reconocimiento de voz en Equipo. [VOICE_SETUP]');
  voices();
  if(!voice)throw Error('Instala una voz en español en Windows y abre ALPHA en Edge. [VOICE_MISSING]');
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder||!window.AudioContext)
    throw Error('Este navegador no permite conversar. Prueba con Edge. [MIC_UNSUPPORTED]');
  try{
    mic=await navigator.mediaDevices.getUserMedia(
      {audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
  }catch(e){throw Error(micFailure(e))}
  const context=new AudioContext();
  const analyser=context.createAnalyser();
  analyser.fftSize=1024;
  context.createMediaStreamSource(mic).connect(analyser);
  meter={context,analyser,data:new Float32Array(analyser.fftSize)};
}
function recordPhrase(alive){
  return new Promise((resolve,reject)=>{
    let rec;
    try{rec=new MediaRecorder(mic)}
    catch(e){reject(Error('No se pudo grabar en este navegador. [MIC_RECORD]'));return}
    const chunks=[], feed=AlphaTalk.phrase();
    let said=false, closing=false;
    const stop=()=>{closing=true;clearInterval(watch);if(rec.state==='recording')rec.stop();else resolve(null)};
    const watch=setInterval(()=>{
      if(closing)return;
      if(!alive()){stop();return}
      const verdict=feed(loudness(),performance.now());
      if(verdict==='frase'){said=true;stop()}
      else if(verdict==='nada')stop();
    },100);
    rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
    rec.onerror=()=>{clearInterval(watch);closing=true;
      reject(Error('El navegador interrumpió la grabación. Revisa el micrófono. [MIC_RECORD]'))};
    rec.onstop=async()=>{
      clearInterval(watch);
      if(!said||!alive()){resolve(null);return}
      const clip=new Blob(chunks,{type:rec.mimeType});
      resolve(clip.size?await AlphaVoice.prepare(clip):null);
    };
    rec.start();
  });
}
/* Los pendientes que el acta deja escritos. ALPHA los propone; apuntarlos es
   un clic de quien revisa, no del modelo. */
function proposalView(rows){
  $('proposed').hidden=!rows.length;
  $('proposedList').replaceChildren(...rows.map((row,i)=>{
    const li=document.createElement('li');
    const box=document.createElement('input');
    box.type='checkbox';box.checked=true;box.id='prop'+i;
    const label=document.createElement('label');
    label.htmlFor=box.id;label.className='';
    const what=document.createElement('span');
    what.textContent=row.text;
    const when=document.createElement('time');
    when.textContent=row.when;
    li.append(box,what,when);
    li.dataset.text=row.text;li.dataset.due=row.due;
    return li;
  }));
  // Las propuestas nacen debajo de los dos cuadros de texto: sin esto el aviso dice
  // que hay tres y no se ve ninguna.
  if(rows.length)$('proposed').scrollIntoView({block:'nearest',behavior:'smooth'});
}
function marked(){
  return [...$('proposedList').children]
    .filter(li=>li.querySelector('input').checked)
    .map(li=>({text:li.dataset.text,due:li.dataset.due}));
}
// Los cuatro pasos de una vez. Antes habia que pedirlos uno a uno, y esa era la
// diferencia entre un cuaderno y una secretaria.
$('close').onclick=()=>task('Cerrando la reunión: acta, pendientes y correo…',async()=>{
  if(!$('source').value.trim()&&!$('minutes').value.trim())
    throw new Error('No hay ninguna reunión abierta que cerrar.');
  const out=await api('close_meeting',{id:project,model:$('model').value});
  // La reunion queda archivada y el panel limpio: se recarga lo que hay ahora.
  await load();
  const partes=[];
  partes.push(out.written_by_you?'Acta: la tuya, sin tocar.':'Acta generada.');
  partes.push(out.pending.length
    ?`${out.pending.length} pendiente${out.pending.length===1?'':'s'} apuntado${out.pending.length===1?'':'s'}: `
      +out.pending.map(p=>p.text+(p.when&&p.when!=='sin fecha'?` (${p.when})`:'')).join('; ')+'.'
    :'Sin pendientes en el acta.');
  partes.push(out.trouble?`El correo no ha salido: ${out.trouble}`
                         :'Correo de seguimiento escrito en Redactar. No se ha mandado.');
  return partes.join(' ');
});
$('propose').onclick=()=>task('Leyendo el acta en este equipo…',async()=>{
  const out=await api('propose',{model:$('model').value,source:$('minutes').value||$('source').value});
  proposalView(out.proposed);
  return out.proposed.length
    ?`${out.proposed.length} pendiente${out.proposed.length===1?'':'s'} en el acta. Marca los que quieras apuntar.`
    :'No he leído nada pendiente en el acta.';
});
$('dropProposal').onclick=()=>{proposalView([])};
$('keep').onclick=()=>task('Apuntando…',async()=>{
  const chosen=marked();
  if(!chosen.length){proposalView([]);return 'No había nada marcado.'}
  let last;
  for(const one of chosen)last=await api('remind',{id:current.id,text:one.text,due:one.due});
  proposalView([]);
  if(last)pendingView(last.pending);
  return `Apuntado${chosen.length>1?'s':''} ${chosen.length} en Memoria.`;
});

/* Grabar una reunion. El reparto en tramos vive en meeting.js; aqui estan el
   microfono y la pantalla. El audio no sale de este PC. */
let meeting=null, meetMic=null, carry=null, flight=null, meetClock=null;
let openMeeting=0, openMeetingTitle='';   // la reunión guardada abierta en el panel, si la hay

async function openMeetingMic(){
  if(!audioReady())throw Error('Falta preparar el reconocimiento de voz en Equipo. [VOICE_SETUP]');
  if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)
    throw Error('Este navegador no permite grabar. Prueba con Edge. [MIC_UNSUPPORTED]');
  try{
    meetMic=await navigator.mediaDevices.getUserMedia(
      {audio:{channelCount:1,echoCancellation:false,noiseSuppression:false}});
  }catch(e){throw Error(micFailure(e))}
}
// Un tramo. Antes de parar el grabador se arranca el siguiente, así que dos tramos
// seguidos se solapan: una palabra puede salir dos veces, pero ninguna se pierde.
function newSegment(){
  let rec;
  try{rec=new MediaRecorder(meetMic)}
  catch(e){throw Error('No se pudo grabar en este navegador. [MIC_RECORD]')}
  const chunks=[];
  const piece={rec,chunks,ready:new Promise((resolve,reject)=>{
    rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
    rec.onerror=()=>reject(Error('El navegador interrumpió la grabación. [MIC_RECORD]'));
    rec.onstop=()=>resolve(new Blob(chunks,{type:rec.mimeType}));
  })};
  rec.start();
  return piece;
}
function recordSegment(alive,segment,overlap){
  const piece=carry||newSegment();
  carry=null;flight=piece;
  setTimeout(()=>{
    if(alive()&&!carry){try{carry=newSegment()}catch(e){/* lo dirá el tramo siguiente */}}
    setTimeout(()=>{if(piece.rec.state==='recording')piece.rec.stop()},overlap);
  },Math.max(0,segment-overlap));
  return piece.ready;
}
function releaseMeetingMic(){
  // Parar el tramo en curso es lo que lo cierra: ahí está lo último que se dijo.
  for(const piece of [flight,carry])
    if(piece&&piece.rec.state==='recording')piece.rec.stop();
  carry=null;flight=null;
  meetMic?.getTracks().forEach(t=>t.stop());
  meetMic=null;
}
function meetFace(state){
  // El tiempo grabado no avanza solo: sin este latido el reloj se queda en 0:00.
  if(state?.live&&!meetClock)meetClock=setInterval(()=>meeting?.refresh(),1000);
  if(!state?.live&&meetClock){clearInterval(meetClock);meetClock=null}
  const on=!!state?.live;
  $('meetRec').textContent=on?'Parar y cerrar la transcripción':'Grabar la reunión';
  const mins=Math.floor((state?.recorded||0)/60000), secs=Math.floor((state?.recorded||0)/1000)%60;
  const waiting=state?.pending?`  ·  ${state.pending} tramo${state.pending>1?'s':''} por transcribir`:'';
  $('meetState').textContent=!state?'':on
    ?`Grabando  ·  ${mins}:${String(secs).padStart(2,'0')}${waiting}`
    :(state.pending?`Terminando${waiting}`:'');
  // El micrófono y el reconocimiento de voz son los mismos: o se graba o se conversa.
  for(const id of ['talk','mic','toText','make','export','fileBtn','clearMeeting','propose'])
    $(id).disabled=on||blocked;
  $('meetState').classList.toggle('error',!!state?.slow);
  if(state?.slow)notice('Este PC transcribe más despacio de lo que dura la reunión. '
    +'Se graba igual y se irá poniendo al día al parar.',false,9000);
}
function meetingAppend(line){
  const box=$('source');
  box.value=(box.value?box.value.replace(/\s*$/,'\n'):'')+line+'\n';
  edit();
}
$('meetRec').onclick=async()=>{
  if(meeting?.live){
    $('meetRec').disabled=true;
    try{
      const out=await meeting.stop();
      notice(out.lost?`Transcritos ${out.done} de ${out.pieces} tramos. Revisa la transcripción.`
                     :`Reunión transcrita en ${out.pieces} tramo${out.pieces===1?'':'s'}. Revisa antes de generar el acta.`,
             !!out.lost,0);
    }finally{
      releaseMeetingMic();meeting=null;$('meetRec').disabled=false;meetFace(null);
    }
    return;
  }
  if(blocked)return;
  meeting=AlphaMeeting.recording({
    open:openMeetingMic,
    record:recordSegment,
    close:releaseMeetingMic,
    transcribe:async clip=>(await api('audio',await AlphaVoice.prepare(clip))).text||'',
    write:meetingAppend,
    state:meetFace,
    fail:(e,mark)=>notice(`${mark} no se pudo transcribir: ${e.message}`,true,0),
    now:()=>performance.now(),
    wait:(go,ms)=>setTimeout(go,ms)
  });
  try{await meeting.start()}
  catch(e){releaseMeetingMic();meeting=null;meetFace(null);failure(e)}
};
// ───── Avisos de lo que vence ─────────────────────────────────────────────────
// Un pendiente con hora no sirve si hay que abrir ALPHA y mirarlo. Cada medio
// minuto se pregunta qué venció, y se avisa una sola vez por pendiente.
const RING_EVERY=30000;
let ringing=null;
async function ring(){
  // Mientras se graba una reunión no se interrumpe: lo vencido sigue vencido y se
  // avisa al parar. Cortar una reunión por un recordatorio es peor que llegar tarde.
  if(meeting||!current)return;
  let due;
  try{due=(await api('ring',{})).ringing}catch(e){return}   // sin red, se reintenta solo
  if(!due.length)return;
  for(const row of due){
    notice(`${row.text}   ·   ${row.when}   ·   ${row.project}`,true);
    try{await api('rung',{which:row.id})}catch(e){}
    // Hablando, se dice: ALPHA ya tiene la palabra. Callado, no habla solo.
    if(talking?.live&&voice)await speak(`Te recuerdo: ${row.text}.`);
  }
  if($('pendingList'))show(await api('open',{id:current.id}));
}
function startRinging(every=RING_EVERY){
  if(ringing)clearInterval(ringing);
  ringing=setInterval(ring,every);
  return ringing;
}
// Un fallo NO condena la sesión a Helena. Antes `natural=false` era para
// siempre: si la primera frase fallaba —el motor cargándose, una frase lenta—
// ALPHA se quedaba con la voz de Windows hasta cerrar, sin decir nada. Ahora
// solo se rinde si el servidor dice que no está instalada, y el motivo se
// cuenta una vez.
let naturalTold=false;
async function whyBrowserVoice(){
  let out;
  try{out=await api('voice_state',{});}catch(e){return;}
  if(!out.installed){
    natural=false;                       // Sin ella, Helena es lo que hay.
    if(!naturalTold){
      naturalTold=true;
      notice('Hablo con la voz de Windows: la natural no está instalada. '
            +'Ejecuta ACTIVAR_VOZ_NATURAL.cmd.',true);
    }
    return;
  }
  natural=null;                          // Instalada: la siguiente se reintenta.
  notice('Esa frase no ha salido con la voz de ALPHA'
        +(out.why?': '+out.why:'.')+' La siguiente lo intenta otra vez.',true);
}
async function alphaVoice(text){
  if(natural===false)return null;
  let got;
  try{got=await api('say',{text:text.slice(0,600)})}
  catch(e){whyBrowserVoice();return null}
  if(!(got instanceof Blob)){
    // Sin audio: puede ser que no esté instalada (y entonces no se insiste) o
    // que esta frase no haya salido (y la siguiente sí puede).
    try{natural=(await api('voice_state',{})).installed?null:false}catch(e){}
    whyBrowserVoice();
    return null;
  }
  natural=true;
  return got;
}
function playBlob(blob){
  return new Promise(resolve=>{
    const url=URL.createObjectURL(blob);
    const sound=new Audio(url);
    spoken=sound;
    function done(how){
      URL.revokeObjectURL(url);
      if(spoken===sound)spoken=null;
      resolve(cutting?'corte':how);
    }
    sound.onended=()=>done('fin');
    sound.onerror=()=>done('fallo');
    // Cortar es pausar, y pausar no avisa del final: sin esto, saltar una
    // respuesta con la voz natural dejaba el turno esperando para siempre.
    sound.onpause=()=>{if(cutting)done('corte')};
    sound.play().catch(()=>done('fallo'));
  });
}
async function speak(text){
  cutting=false;
  const blob=await alphaVoice(text);
  if(blob&&!cutting)return playBlob(blob);
  if(cutting)return 'corte';
  // Con la voz natural puesta, la de Windows no habla. Antes entraba en
  // silencio ante cualquier tropiezo —el motor cargando, una frase lenta— y
  // quedaba de patrona hasta recargar la ventana. Prefiero que un fallo se
  // oiga como lo que es: el texto está en pantalla, y el motivo en el aviso.
  if(natural===null||natural===true){
    await whyBrowserVoice();
    return 'fallo';
  }
  return browserVoice(text);
}
function browserVoice(text){
  return new Promise(resolve=>{
    if(!voice||!window.speechSynthesis){resolve('fallo');return}
    cutting=false;
    const u=new SpeechSynthesisUtterance(text.slice(0,3000));
    u.voice=voice;u.lang=voice.lang;
    // Edge a veces no avisa del final con textos largos: el turno no puede quedarse colgado.
    const rescue=setTimeout(()=>done('fin'),Math.min(90000,5000+120*text.length));
    function done(how){clearTimeout(rescue);resolve(cutting?'corte':how)}
    u.onend=()=>done('fin');
    u.onerror=()=>done('fallo');
    speechSynthesis.speak(u);
  });
}
function silence(){
  cutting=true;
  window.speechSynthesis?.cancel();
  // El audio de ALPHA no lo para speechSynthesis: es un <audio> aparte.
  if(spoken){try{spoken.pause();spoken.currentTime=0}catch(e){}}
}
function talkFace(){
  if(!$('talk'))return;                         // la pagina puede estar ya cerrada
  const on=!!talking?.live;
  $('talk').textContent=on?'Colgar':'Conversar';
  // Pausar y saltar mandan sobre la conversación: no los apaga el bloqueo general.
  $('hold').hidden=$('skip').hidden=!on;
  $('hold').disabled=!on;
  $('hold').textContent=talking?.paused?'Reanudar':'Pausar';
  $('skip').disabled=!on||talkStage!=='hablando';
}
$('hold').onclick=()=>{
  if(!talking?.live)return;
  if(talking.paused)talking.resume();else talking.pause();
  talkFace();
};
$('skip').onclick=()=>{
  if(talking?.live)talking.skip();
};
function releaseMic(){
  window.speechSynthesis?.cancel();
  mic?.getTracks().forEach(t=>t.stop());
  meter?.context.close().catch(()=>{});
  mic=null;meter=null;
}
$('talk').onclick=async()=>{
  if(talking?.live){await talking.stop();busy(false);return}
  if(blocked)return;
  await flush().catch(()=>{});
  talking=AlphaTalk.conversation({
    open:openMic,
    record:recordPhrase,
    say:speak,
    silence,
    hush:releaseMic,
    api,
    model:()=>$('model').value,
    project:()=>current.id,
    state:name=>{
      talkStage=name;
      talkFace();
      if(!blocked)return;
      $('activity').textContent=STATES[name]||'';
      if(name!=='pausa'||!$('notice').classList.contains('error'))notice(STATES[name]||'',false,0);
    },
    heard:text=>message('Tú',text,clock()),
    answer:async(text,out)=>{
      // Cambiar de proyecto se aplica antes de escribir, para no borrar la respuesta.
      if(out&&out.project)show(await api('open',{id:out.project}));
      // Un apunte dictado ya no toca las notas del proyecto, así que lo que estés
      // escribiendo en ellas no se pisa ni cambia de revisión. Solo se pone al día
      // la lista de apuntes.
      if(out&&out.entries)entryView(out.entries);
      if(out&&out.pending)pendingView(out.pending);
      message('ALPHA',text,clock(),ACTED[out&&out.acted]);
      // Hablando también puede querer algo que no se deshace: la misma caja.
      if(out&&out.asks&&out.asks.length){waiting={id:current.id,asks:out.asks};askAgain();}
    },
    fail:(e,stage)=>{
      if(stage){
        // La sesión sigue abierta: se dice dónde falló y se espera a la persona.
        notice('Falló '+stage+'. '+(e.message||e)+' · Pulsa Reanudar para seguir.',true,0);
        talkFace();
        return;
      }
      busy(false);failure(e);talkFace();
    }
  });
  busy(true,'Preparando el micrófono…');
  talkFace();
  $('talk').disabled=false;
  $('quit').disabled=false;
  await talking.start();
  talkFace();
  if(blocked)busy(false);
};
$('mic').onclick=async()=>{
  if(record){if(record.state==='recording')record.stop();return}
  if(!audioReady()||blocked)return;
  let stream, stopAfter;
  function reset(){
    clearTimeout(stopAfter);
    stream?.getTracks().forEach(t=>t.stop());
    record=null;
    $('mic').textContent='Dictar';
    $('mic').classList.remove('live');
    busy(false);
  }
  try{
    busy(true,'Solicitando acceso al micrófono…');
    window.speechSynthesis?.cancel();
    if(!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder){
      const unsupported=Error('Sin grabación en este navegador.');
      unsupported.name='UnsupportedError';
      throw unsupported;
    }
    stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1}});
    const rec=new MediaRecorder(stream);
    record=rec;
    const chunks=[];
    rec.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)};
    rec.onerror=()=>{
      rec.onstop=null;
      reset();
      notice('El navegador interrumpió la grabación. Revisa el micrófono. [MIC_RECORD]',true,0);
    };
    rec.onstop=async()=>{
      reset();
      await task('Transcribiendo dictado en este PC…',async()=>{
        const clip=new Blob(chunks,{type:rec.mimeType});
        if(!clip.size)throw Error('El navegador entregó una grabación vacía. [MIC_EMPTY]');
        const out=await api('dictate',await AlphaVoice.prepare(clip));
        $('query').value=($('query').value+' '+stampText(out.text)).trim();
        page('chat');return 'Revisa el dictado antes de enviarlo.';
      });
    };
    rec.start();
    stopAfter=setTimeout(()=>{if(rec.state==='recording')rec.stop()},60000);
    $('mic').textContent='Detener';$('mic').classList.add('live');
    busy(true,'Grabando hasta 60 s · Pulsa Detener para transcribir.');
  }catch(e){
    reset();
    notice(micFailure(e),true,0);
  }
};
$('fileBtn').onclick=()=>$('file').click();
$('file').onchange=()=>{
  const f=$('file').files[0];if(!f)return;
  if(activeURL)URL.revokeObjectURL(activeURL);
  activeURL=URL.createObjectURL(f);$('player').src=activeURL;$('player').hidden=false;
  $('fileName').textContent=f.name;
};
$('toText').onclick=()=>{
  if(!audioReady())return;
  const f=$('file').files[0];
  if(!f){notice('Selecciona una grabación primero.');return}
  if(f.size>128*1024*1024){notice('Divide el audio en archivos de hasta 128 MB.',true);return}
  if($('source').value.trim()&&!confirm('¿Reemplazar solo la transcripción actual? El acta anterior se mantendrá hasta generar otra.'))return;
  task('Transcribiendo en CPU. Mantén esta ventana abierta…',async()=>{
    const out=await api('audio',f);$('source').value=out.text;edit();await flush();
    return 'Transcripción guardada. Revisa cifras, códigos y nombres.';
  });
};
$('source').ondblclick=()=>{
  if(!activeURL)return;
  const pos=$('source').selectionStart;
  const line=$('source').value.slice(0,pos).split('\n').length-1;
  const m=$('source').value.split('\n')[line].match(/^\[(\d+):(\d+):(\d+)\]/);
  if(m){$('player').currentTime=(+m[1])*3600+(+m[2])*60+(+m[3]);$('player').play().catch(failure)}
};
$('make').onclick=()=>{
  if(!info?.models.includes($('model').value)){page('device');notice('Configura un modelo local para redactar el acta.');return}
  if($('minutes').value.trim()&&!confirm('¿Reemplazar el borrador del acta al terminar la generación?'))return;
  task('Redactando el acta con Qwen…',async()=>{
    const out=await api('minutes',{model:$('model').value,source:$('source').value});
    $('minutes').value=out.text;edit();await flush();return 'Borrador guardado. Comprueba el texto con el audio.';
  });
};
$('measure').onclick=()=>task('Midiendo…',async()=>{
  const out=await api('timings',{});
  const rows=worthShowing(out.timings);
  measured=measureText(rows,out.version);
  timingView(rows);
  // Si Ollama no contesta, la medición de lo demás sigue valiendo.
  try{engineView(await api('engine',{}))}catch(e){$('engineWhere').textContent=''}
  $('copyMeasure').disabled=!rows.length;
  return rows.length?null:'Todavía no hay nada que medir. Usa ALPHA un rato y vuelve.';
});
$('copyMeasure').onclick=async()=>{
  // Si el portapapeles no está disponible, el texto tiene que poder copiarse a mano.
  try{await navigator.clipboard.writeText(measured);notice('Medición copiada.')}
  catch(e){
    const box=document.createElement('textarea');
    box.value=measured;box.className='fallback';
    $('timings').after(box);box.select();
    notice('Copia el texto de abajo a mano.',true);
  }
};
$('findForm').onsubmit=e=>{
  e.preventDefault();
  const words=$('findWords').value.trim();
  if(words.length<3){notice('Escribe al menos tres letras.',true);return}
  task('Buscando en lo guardado…',async()=>{
    const out=await api('find',{words});
    findView(out.found,words,out.limit);
    return null;
  });
};
$('paperFile').onchange=async e=>{
  const files=[...e.target.files];e.target.value='';
  if(files.length)await task('Leyendo…',()=>takePapers(files));
};
$('drop').ondragenter=$('drop').ondragover=e=>{
  e.preventDefault();$('drop').classList.add('over');
};
$('drop').ondragleave=e=>{e.preventDefault();$('drop').classList.remove('over')};
$('drop').ondrop=async e=>{
  e.preventDefault();$('drop').classList.remove('over');
  const files=[...(e.dataTransfer?.files||[])];
  if(files.length)await task('Leyendo…',()=>takePapers(files));
};
$('backup').onclick=()=>task('Preparando la copia…',async()=>{
  await flush();
  saveBlob(await api('backup',{}),
    'ALPHA_copia_'+new Date().toISOString().replace(/\D/g,'').slice(0,8)+'.zip');
  return 'Copia descargada. Guárdala fuera de este PC.';
});
$('renameProject').onclick=()=>{
  const name=prompt('¿Cómo quieres que se llame este proyecto?',current.name);
  if(name===null||!name.trim())return;
  task('Cambiando el nombre…',async()=>{
    await flush();show(await api('rename',{id:current.id,name}));
    return 'Ahora se llama '+current.name+'.';
  });
};
$('removeProject').onclick=()=>{
  // Se lleva por delante las notas, las reuniones, los pendientes y lo hablado.
  if(!confirm(`Se borrará el proyecto «${current.name}» con TODO lo suyo: notas, reuniones `
    +'guardadas, pendientes y lo conversado. No se puede deshacer.'))return;
  if(!confirm('Última vez: ¿seguro que quieres borrar «'+current.name+'»?'))return;
  const gone=current.name;
  task('Borrando el proyecto…',async()=>{
    unload();show(await api('remove',{id:current.id}));proposalView([]);
    return `«${gone}» ya no está. Estás en ${current.name}.`;
  });
};
$('clearMeeting').onclick=()=>{
  if(!$('source').value.trim()&&!$('minutes').value.trim()){notice('No hay ninguna reunión abierta.');return}
  const title=prompt('¿Cómo se llama esta reunión? Déjalo vacío y se llamará por su primera línea.',
    openMeeting?openMeetingTitle:'');
  if(title===null)return;
  const which=openMeeting;
  task(which?'Guardando los cambios…':'Guardando la reunión…',async()=>{
    await flush();
    const out=await api('keep',{id:current.id,title,which});
    openMeeting=0;openMeetingTitle='';unload();show(out);proposalView([]);
    return which?'Actualizada en Memoria.':'Guardada en Memoria. Puedes empezar otra.';
  });
};
$('export').onclick=()=>task('Preparando Word…',async()=>{
  saveBlob(await api('word',{id:current.id,which:0}),filename('Acta','docx'));
});
// Colgar deja el turno deshaciendose unos instantes: cerrar espera a que acabe.
async function quitWhenFree(patience=40000){
  const until=Date.now()+patience;
  for(;;){
    try{return await api('quit')}
    catch(e){
      if(e.code!=='BUSY'||Date.now()>until)throw e;
      $('activity').textContent='Esperando a que termine el turno en curso…';
      await new Promise(r=>setTimeout(r,400));
    }
  }
}
$('quit').onclick=async()=>{
  if(talking?.live){await talking.stop();busy(false)}
  if(meeting?.live){
    // Lo grabado y sin transcribir se perdería: se cierra la reunión primero.
    notice('Cerrando la transcripción de la reunión antes de salir…',false,0);
    try{await meeting.stop()}finally{releaseMeetingMic();meeting=null;meetFace(null)}
  }
  task('Cerrando…',async()=>{
    window.speechSynthesis?.cancel();await quitWhenFree();
    document.body.replaceChildren();const h=document.createElement('h3');
    h.textContent='ALPHA se cerró. Ya puedes cerrar esta ventana.';document.body.append(h);
  });
};
window.addEventListener('beforeunload',e=>{
  if(dirty!==saved||(blocked&&!talking?.live)){e.preventDefault();e.returnValue=''}
});
async function start(){
  if(!secret){notice('Abre INICIAR_ALPHA.cmd y usa la ventana que aparece.',true,0);return}
  busy(true,'Abriendo tus proyectos…');
  try{
    show(await api('open',{id:1}));
    const me=(await api('owner')).owner;
    $('ownerName').value=me.name;$('ownerAbout').value=me.about;
    if(me.name)$('ownerState').textContent='ALPHA ya sabe quién eres.';
    // Los ajustes se leen a la vez: son lecturas sueltas y encadenarlas solo
    // hace que ALPHA tarde más en abrir.
    await Promise.all([loadOutside(),loadVoiceTools(),loadLivingEar(),
                       loadLastLetter(),loadHotkey(),loadNaturalVoice(),loadEngine()]);
    await refresh();busy(false);
    const today=(await api('agenda',{scope:'today'})).agenda;
    greet(me.name,today);
    // Si ya te dijo lo de hoy, no se le añade una observación encima.
    if(!today.length)await remark();
    // Lo que venció mientras ALPHA estaba cerrado se avisa al abrir, no se pierde.
    await ring();
    startRinging();
  }catch(e){busy(false);failure(e)}
}
start();

// Superficie luminosa que responde a la captura y al cálculo.
const canvas=$('core'),ctx=canvas.getContext('2d');
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
let last=0;
function paint(now){
  if(!still)requestAnimationFrame(paint);
  if(!still&&(!canvas.offsetWidth||now-last<40))return;
  last=now;
  const t=now*.00055, tau=2*Math.PI;
  ctx.clearRect(0,0,740,440);
  ctx.save();ctx.translate(370,220);
  const halo=ctx.createRadialGradient(0,0,16,0,0,215);
  halo.addColorStop(0,'#142753');halo.addColorStop(.67,'#12395496');halo.addColorStop(1,'#0b101800');
  ctx.fillStyle=halo;ctx.fillRect(-230,-220,460,440);
  ctx.globalCompositeOperation='lighter';
  ctx.rotate(-.38+.12*Math.sin(t*.8));
  for(let j=0;j<93;j++){
    const lat=(j/92-.5)*Math.PI,cl=Math.cos(lat),sl=Math.sin(lat);
    const color=record?'255,123,94':j<42?'85,164,255':'48,227,218';
    const r=158+3*Math.sin(t*1.8)+(record?12:blocked?6:1)*Math.sin(j*.19+t*9);
    ctx.beginPath();
    for(let k=0;k<=154;k++){
      const a=k*tau/154+t*.15, wave=Math.sin(3*a+lat*4+t*1.3);
      const x=r*cl*Math.cos(a),z=r*cl*Math.sin(a);
      const y=(r*sl+cl*cl*(23*wave+12*Math.sin(2*a-lat*4-t)))*.86+z*.51;
      if(k===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
    }
    ctx.lineWidth=.88;ctx.strokeStyle='rgba('+color+','+(.12+.18*cl)+')';ctx.stroke();
  }
  for(let i=0;i<550;i++){
    const a=i*2.39996+t*.09,r=160+21*Math.sin(i*19.4+t)+7*Math.cos(i*3.7);
    const q=i%6===0?2.3:1.25;
    ctx.fillStyle='rgba(95,219,255,'+(.25+.21*Math.cos(i+t))+')';
    ctx.fillRect(Math.cos(a)*r,Math.sin(a)*r,q,q);
  }
  ctx.restore();
}
paint(0);

