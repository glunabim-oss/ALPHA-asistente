'use strict';
/* El puente entre la cara y el motor.

   La cara (cara.js) no sabe nada de ALPHA y el turno de palabra (talk.js) no
   toca ni el micrófono ni la red. Aquí se juntan: se abre el micrófono, se
   llama al motor, se enseña lo que pasa y se le dice a la cara cómo está.

   Tres reglas que mandan sobre todo lo demás:
   · Lo que ALPHA hace se ve. Una acción callada no se puede comprobar.
   · Un fallo se dice con su motivo. Quedarse muda es peor que fallar.
   · Lo que no se deshace no se hace sin que tú pulses. */
const $=id=>document.getElementById(id);
const secret=location.hash.slice(1)||sessionStorage.getItem('alpha-key')||'';
sessionStorage.setItem('alpha-key',secret);
history.replaceState(null,'','/');

const CALL_EVERY=1500, RING_EVERY=30000;
let proyecto=null, cerebro=null, equipo=null, tecla=null;
let charla=null, mic=null, medidor=null, salida=null;
let sonando=null, cortando=false, ocupado=false, etapa='reposo', cerrada=false;
// La voz natural. null = sin probar, true = suena, false = no está instalada.
let natural=null, dichoPorQue=false, caida='', sinCerebro=false;
let llamadas=null, timbre=null, avisoTimer=null;

async function api(route,body={}){
  let r;
  const sound=route==='dictate';
  try{
    r=await fetch('/api/'+route,{method:'POST',headers:{'X-Alpha':secret,
      'Content-Type':sound?'application/octet-stream':'application/json'},body:sound?body:JSON.stringify(body)});
  }catch(e){throw Error('Sin conexión con ALPHA. Abre INICIAR_ALPHA.cmd y usa la ventana nueva.')}
  if(!r.ok){
    const data=await r.json();
    const id=data.run_id?' · '+data.run_id.slice(0,8):'';
    const tag=data.code?' ['+data.code+id+']':'';
    const problem=Error((data.error||'La operación no se completó.')+tag);
    problem.code=data.code||'';
    throw problem;
  }
  // «say» vuelve en audio cuando hay voz natural, y en JSON cuando no la hay.
  if(route==='say')return (r.headers.get('Content-Type')||'').startsWith('audio/')?r.blob():r.json();
  return r.json();
}

// ───── Lo que se ve ─────────────────────
// Las etapas del turno de palabra, y la cara que le toca a cada una.
const CARA={escuchando:'oye',transcribiendo:'piensa',pensando:'piensa',hablando:'habla',
            pausa:'espera',reposo:'espera'};
const DICE={escuchando:'escuchando',transcribiendo:'entendiendo',pensando:'pensando',
            hablando:'respondiendo',pausa:'en pausa · pulsa el micrófono para seguir'};
function enReposo(){
  if(cerrada)return 'cerrada';
  return 'en espera'+(tecla&&tecla.on&&tecla.said?' · '+tecla.said:'');
}
function poner(nombre){
  etapa=nombre;
  AlphaCara.estado(CARA[nombre]||'espera');
  // Escuchando y hablando, el nivel lo pone el sonido de verdad. Pensando, un pulso.
  if(nombre!=='escuchando'&&nombre!=='hablando')
    AlphaCara.voz(nombre==='pensando'||nombre==='transcribiendo'?.14:0);
  $('estado').textContent=DICE[nombre]||enReposo();
  $('estado').classList.toggle('vivo',nombre!=='reposo'&&nombre!=='pausa');
  $('mic').classList.toggle('oyendo',!!(charla&&charla.live));
  document.body.classList.toggle('suena',nombre==='hablando');
  lecturas();
}
function di(texto,clase='dice'){
  document.body.classList.add('hablando');
  const p=document.createElement('p');
  p.className=clase+(clase==='dice'&&texto.length>260?' larga':'');
  p.textContent=texto;
  const hilo=$('hablado');
  hilo.append(p);
  while(hilo.childElementCount>60)hilo.firstElementChild.remove();
  hilo.scrollTop=hilo.scrollHeight;
  return p;
}
function aviso(msg='',fijo=false){
  clearTimeout(avisoTimer);
  $('aviso').hidden=!msg;
  $('aviso').textContent=msg;
  if(msg&&!fijo)avisoTimer=setTimeout(()=>aviso(),12000);
}
function fallo(e){aviso((e&&e.message)||String(e),true)}

// ───── Dónde piensa ─────────────────────
const NOMBRES={'claude-sonnet-5-6':'Sonnet','claude-haiku-5-5':'Haiku','claude-opus-5-6':'Opus'};
const enNube=m=>!!cerebro&&(cerebro.cloud||[]).includes(m);
// Lo elegido en el panel manda. Sin elección, el primer modelo que haya en este PC.
function modelo(){
  if(cerebro&&cerebro.chosen)return cerebro.chosen;
  const aqui=(cerebro&&cerebro.local_here)||[], hay=(cerebro&&cerebro.local)||[];
  return hay.find(m=>aqui.includes(m))||hay[0]||'qwen3:8b';
}
function pintarCerebro(){
  const m=modelo(), nube=enNube(m);
  const gasto=cerebro&&cerebro.spent?cerebro.spent.usd:null;
  const partes=[NOMBRES[m]||m, nube?'nube':'este PC'];
  // El gasto se enseña solo si lo hubo: un cero inventado parecería una medida.
  if(nube&&typeof gasto==='number'&&gasto>0)partes.push(gasto.toFixed(4)+' USD');
  const donde=$('cerebro');
  // Si no se pudo preguntar, se dice: poner un modelo sin haberlo comprobado
  // es afirmar algo que no se sabe.
  donde.textContent=sinCerebro?'cerebro sin comprobar':partes.join(' · ');
  // Si la nube falló y pensó en este PC, se dice: creer que va cuando no va es peor.
  const cayo=(cerebro&&cerebro.last&&cerebro.last.fell)||'';
  donde.classList.toggle('cae',!!cayo||sinCerebro);
  if(cayo&&cayo!==caida)aviso('La última respuesta se pensó en este PC: '+cayo);
  caida=cayo;
  $('pie').textContent=nube?'oído y voz en este PC · a la nube solo va el texto'
                           :'todo ocurre en este PC';
  lecturas();
}
async function leerCerebro(){
  // Un fallo no borra lo que ya se sabía: la elección sigue valiendo.
  try{cerebro=await api('brain');sinCerebro=false}catch(e){sinCerebro=true}
  pintarCerebro();
}
// Lo que se lee junto a la cara. Solo cosas ciertas: nada de decorado.
function lecturas(){
  AlphaCara.lecturas([
    {t:'cerebro',v:enNube(modelo())?'nube':'local'},
    {t:'oído',v:charla&&charla.live?'abierto':'cerrado'},
    {t:'voz',v:natural===true?'natural':natural===false?'windows':'sin probar'},
    {t:'proyecto',v:proyecto?String(proyecto.name).slice(0,14):'—'},
  ]);
}

// ───── La voz de ALPHA ─────────────────────
// Un fallo no la condena a la voz de Windows: solo se rinde si el servidor dice
// que la natural no está instalada, y el motivo se cuenta una vez.
async function porQueNoSuena(){
  let out;
  try{out=await api('voice_state',{})}catch(e){return}
  if(!out.installed){
    natural=false;
    if(!dichoPorQue){
      dichoPorQue=true;
      aviso('Hablo con la voz de Windows: la natural no está instalada. Ejecuta ACTIVAR_VOZ_NATURAL.cmd.');
    }
    return;
  }
  natural=null;
  aviso('Esa frase no ha salido con la voz de ALPHA'+(out.why?': '+out.why:'.')
       +' La siguiente lo intenta otra vez.');
}
async function vozNatural(texto){
  if(natural===false)return null;
  let got;
  try{got=await api('say',{text:texto.slice(0,600)})}
  catch(e){await porQueNoSuena();return null}
  if(!(got instanceof Blob)){await porQueNoSuena();return null}
  natural=true;
  return got;
}
// El contexto de audio solo arranca tras un gesto tuyo. Si no está en marcha,
// no se le pasa el sonido: pasarlo por un contexto parado lo dejaría mudo.
function despertarSalida(){
  try{
    if(!salida&&window.AudioContext)salida=new AudioContext();
    if(salida&&salida.state==='suspended')salida.resume().catch(()=>{});
  }catch(e){salida=null}
}
// Cuánto suena lo que se reproduce, para mover la boca con la voz de verdad.
function nivelDe(sonido){
  try{
    if(!salida||salida.state!=='running')return null;
    const fuente=salida.createMediaElementSource(sonido), oido=salida.createAnalyser();
    oido.fftSize=512;
    fuente.connect(oido);oido.connect(salida.destination);
    const datos=new Float32Array(oido.fftSize);
    return ()=>{
      oido.getFloatTimeDomainData(datos);
      let s=0;
      for(const x of datos)s+=x*x;
      return Math.min(1,Math.sqrt(s/datos.length)*4.5);
    };
  }catch(e){return null}
}
// Sin medida posible, la boca se mueve a un ritmo de habla: mejor que quieta.
const ritmo=()=>.2+Math.random()*.42;
function sonar(blob){
  return new Promise(resolve=>{
    const url=URL.createObjectURL(blob);
    const sonido=new Audio(url);
    sonando=sonido;
    const mide=nivelDe(sonido);
    const late=setInterval(()=>AlphaCara.voz(mide?mide():ritmo()),mide?33:90);
    let hecho=false;
    function fin(como){
      if(hecho)return;
      hecho=true;
      clearInterval(late);AlphaCara.voz(0);
      URL.revokeObjectURL(url);
      if(sonando===sonido)sonando=null;
      resolve(cortando?'corte':como);
    }
    sonido.onended=()=>fin('fin');
    sonido.onerror=()=>fin('fallo');
    // Cortar es pausar, y pausar no avisa del final: sin esto el turno se quedaba colgado.
    sonido.onpause=()=>{if(cortando)fin('corte')};
    sonido.play().catch(()=>fin('fallo'));
  });
}
function vozNavegador(texto){
  return new Promise(resolve=>{
    const voces=window.speechSynthesis?speechSynthesis.getVoices():[];
    const voz=voces.find(v=>/^es/i.test(v.lang));
    if(!voz){resolve('fallo');return}
    const u=new SpeechSynthesisUtterance(texto.slice(0,3000));
    u.voice=voz;u.lang=voz.lang;
    const late=setInterval(()=>AlphaCara.voz(ritmo()),90);
    // Edge a veces no avisa del final con textos largos: el turno no puede quedarse colgado.
    const rescate=setTimeout(()=>fin('fin'),Math.min(90000,5000+120*texto.length));
    let hecho=false;
    function fin(como){
      if(hecho)return;
      hecho=true;
      clearTimeout(rescate);clearInterval(late);AlphaCara.voz(0);
      resolve(cortando?'corte':como);
    }
    u.onend=()=>fin('fin');
    u.onerror=()=>fin('fallo');
    speechSynthesis.speak(u);
  });
}
async function decir(texto){
  cortando=false;
  const blob=await vozNatural(texto);
  if(cortando)return 'corte';
  if(blob)return sonar(blob);
  // Con la natural instalada, la de Windows no habla: un tropiezo se oye como
  // lo que es. El texto está en pantalla y el motivo en el aviso.
  if(natural===false)return vozNavegador(texto);
  return 'fallo';
}
function callar(){
  cortando=true;
  if(window.speechSynthesis)speechSynthesis.cancel();
  if(sonando){try{sonando.pause();sonando.currentTime=0}catch(e){}}
}
// Lo que se lee en voz alta de una respuesta escrita: sin marcas, y sin pasarse.
function hablable(texto){
  const limpio=String(texto).replace(/[*_#`>|]/g,' ').replace(/\s+/g,' ').trim();
  if(limpio.length<=600)return limpio;
  const corte=limpio.slice(0,600), punto=corte.lastIndexOf('. ');
  return punto>200?corte.slice(0,punto+1):corte;
}

// ───── El micrófono ─────────────────────
const MIC_MESSAGES={
  NotAllowedError:'Permite el acceso al micrófono en Windows y en el navegador. [MIC_PERMISSION]',
  NotFoundError:'No se encontró un micrófono activo. [MIC_MISSING]',
  NotReadableError:'No se pudo abrir el micrófono. Revisa si otra aplicación lo está usando. [MIC_BUSY]',
  OverconstrainedError:'El micrófono no admite la captura que pide ALPHA. [MIC_FORMAT]'
};
function volumen(){
  medidor.oido.getFloatTimeDomainData(medidor.datos);
  let sum=0;
  for(const x of medidor.datos)sum+=x*x;
  return Math.sqrt(sum/medidor.datos.length);
}
async function abrirMic(){
  if(equipo&&equipo.audio===false)
    throw Error('Falta preparar el oído de ALPHA: ejecuta ACTIVAR_AUDIO.cmd. [VOICE_SETUP]');
  if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia||!window.MediaRecorder||!window.AudioContext)
    throw Error('Este navegador no permite conversar. Prueba con Edge. [MIC_UNSUPPORTED]');
  try{
    mic=await navigator.mediaDevices.getUserMedia(
      {audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
  }catch(e){throw Error(MIC_MESSAGES[e.name]||e.message||'No se pudo abrir el micrófono. [MIC_START]')}
  const contexto=new AudioContext(), oido=contexto.createAnalyser();
  oido.fftSize=1024;
  contexto.createMediaStreamSource(mic).connect(oido);
  medidor={contexto,oido,datos:new Float32Array(oido.fftSize)};
}
function soltarMic(){
  if(window.speechSynthesis)speechSynthesis.cancel();
  if(mic)mic.getTracks().forEach(t=>t.stop());
  if(medidor)medidor.contexto.close().catch(()=>{});
  mic=null;medidor=null;
}
function grabarFrase(viva){
  return new Promise((resolve,reject)=>{
    let rec;
    try{rec=new MediaRecorder(mic)}
    catch(e){reject(Error('No se pudo grabar en este navegador. [MIC_RECORD]'));return}
    const trozos=[], frase=AlphaTalk.phrase();
    let dicho=false, cerrando=false;
    const parar=()=>{cerrando=true;clearInterval(vigila);if(rec.state==='recording')rec.stop();else resolve(null)};
    const vigila=setInterval(()=>{
      if(cerrando)return;
      if(!viva()){parar();return}
      const fuerte=volumen();
      AlphaCara.voz(Math.min(1,fuerte*7));         // la cara reacciona a tu voz
      const veredicto=frase(fuerte,performance.now());
      if(veredicto==='frase'){dicho=true;parar()}
      else if(veredicto==='nada')parar();
    },100);
    rec.ondataavailable=e=>{if(e.data.size)trozos.push(e.data)};
    rec.onerror=()=>{clearInterval(vigila);cerrando=true;
      reject(Error('El navegador interrumpió la grabación. Revisa el micrófono. [MIC_RECORD]'))};
    rec.onstop=async()=>{
      clearInterval(vigila);
      if(!dicho||!viva()){resolve(null);return}
      const clip=new Blob(trozos,{type:rec.mimeType});
      resolve(clip.size?await AlphaVoice.prepare(clip):null);
    };
    rec.start();
  });
}

// ───── Lo que hizo, y lo que pide permiso ─────────────────────
const HECHO={ACT_NOTE:'nota guardada',ACT_NOTES:'notas',ACT_PROJECT:'proyecto cambiado',
  ACT_HELP:'qué sé hacer',ACT_REPEAT:'repetido',ACT_REMIND:'apuntado como pendiente',
  ACT_PENDING:'lo que queda por hacer',ACT_AGENDA:'lo de hoy',ACT_DONE:'dado por hecho',
  ACT_SEARCH:'buscado en lo guardado',ACT_REFUSED:'no lo hago dictado',
  ACT_OPEN:'abierto',ACT_PC:'mandado al equipo',ACT_PC_LOCK:'sesión bloqueada',
  ACT_SHOT:'captura hecha',ACT_CONFIRMED:'hecho con tu permiso',
  ACT_ASKED:'te he preguntado',ACT_WEATHER:'el tiempo, de internet',
  ACT_WIKI:'Wikipedia',ACT_SEE:'he mirado tu pantalla'};
const PIDE={quitar_pendiente:'Quitar un pendiente de la lista',
  borrar_proyecto:'Borrar un proyecto entero con todo lo suyo'};
const SALIO={PREGUNTA:'espera tu permiso',NO_EXISTE:'no sé hacer eso'};
// Cada paso que dio, uno por línea: qué herramienta y cómo acabó.
function pasos(filas){
  for(const paso of filas||[]){
    const bien=paso.code==='OK';
    const linea=di(String(paso.tool).replace(/_/g,' ')
      +(bien?'':' · '+(SALIO[paso.code]||'falló ['+paso.code+']')),'hace');
    if(!bien&&paso.code!=='PREGUNTA')linea.classList.add('falla');
  }
}
function permiso(asks,pid){
  for(const ask of asks||[]){
    const caja=document.createElement('div');
    caja.className='permiso';
    const que=document.createElement('p');
    const detalle=Object.entries(ask.args||{}).map(([k,v])=>k+': '+v).join(', ');
    que.textContent=(PIDE[ask.tool]||String(ask.tool).replace(/_/g,' '))+(detalle?' · '+detalle:'');
    const si=document.createElement('button'), no=document.createElement('button');
    si.type=no.type='button';
    si.textContent='hazlo';no.textContent='déjalo';
    const queda=texto=>{
      const p=document.createElement('p');
      p.className='hace';p.textContent=texto;
      caja.replaceWith(p);
    };
    no.onclick=()=>queda('lo he dejado como estaba');
    si.onclick=async()=>{
      si.disabled=no.disabled=true;
      try{
        const out=await api('confirm',{id:pid,tool:ask.tool,args:JSON.stringify(ask.args||{})});
        // Aprobar algo y que no pase nada visible es lo peor: lo hecho queda escrito.
        queda(out.answer||'hecho');
      }catch(e){si.disabled=no.disabled=false;fallo(e)}
    };
    caja.append(que,si,no);
    $('hablado').append(caja);
    $('hablado').scrollTop=$('hablado').scrollHeight;
  }
}

// ───── Conversar hablando ─────────────────────
async function conversar(){
  if((charla&&charla.live)||ocupado||cerrada||!proyecto)return;
  despertarSalida();
  aviso();
  charla=AlphaTalk.conversation({
    open:abrirMic,
    record:grabarFrase,
    say:decir,
    silence:callar,
    hush:soltarMic,
    api,
    model:modelo,
    project:()=>proyecto.id,
    state:poner,
    heard:texto=>di(texto,'pides'),
    answer:async(texto,out)=>{
      // Cambiar de proyecto se aplica antes de escribir, para que se vea dónde está.
      if(out&&out.project){
        try{proyecto=(await api('open',{id:out.project})).project}catch(e){}
      }
      if(out&&HECHO[out.acted])di(HECHO[out.acted],'hace');
      for(const mal of (out&&out.failed)||[])di(mal,'hace falla');
      di(texto,'dice');
      if(out&&out.asks&&out.asks.length)permiso(out.asks,proyecto.id);
      leerCerebro();                              // lo que costó esa vuelta
    },
    fail:(e,donde)=>{
      const motivo=(e&&e.message)||String(e);
      // Con etapa, la sesión sigue abierta: se dice dónde falló y se espera a la persona.
      aviso(donde?'Falló '+donde+'. '+motivo+' · Pulsa el micrófono para seguir.':motivo,true);
      poner(donde?'pausa':'reposo');
    }
  });
  poner('reposo');
  await charla.start();
  poner(etapa==='pausa'?'pausa':'reposo');
}
$('mic').onclick=()=>{
  if(!charla||!charla.live){conversar();return}
  if(charla.paused){aviso();charla.resume();return}
  charla.stop();
};
// Tocar la cara mientras habla la hace callar: en conversación, sigue escuchando.
$('nucleo').onclick=()=>{
  if(etapa!=='hablando')return;
  if(charla&&charla.live)charla.skip();else callar();
};

// ───── Conversar escribiendo ─────────────────────
$('barra').onsubmit=async e=>{
  e.preventDefault();
  const q=$('dicho').value.trim();
  if(!q||ocupado||cerrada)return;
  if(!proyecto){aviso('ALPHA aún no ha abierto tus proyectos. Espera un momento.');return}
  despertarSalida();
  // Escribir cuelga la llamada: dos turnos a la vez se pisarían.
  if(charla&&charla.live)await charla.stop();
  callar();
  $('dicho').value='';
  aviso();
  ocupado=true;
  di(q,'pides');
  poner('pensando');
  try{
    const r=await api('chat',{id:proyecto.id,model:modelo(),question:q});
    pasos(r.steps);
    if(r.looked&&r.looked.length)
      di('consultado en lo guardado · '+(r.looked.length===1?'un pasaje':r.looked.length+' pasajes'),'hace');
    di(r.answer,'dice');
    if(r.asks&&r.asks.length)permiso(r.asks,proyecto.id);
    leerCerebro();
    poner('hablando');
    await decir(hablable(r.answer));
  }catch(err){fallo(err)}
  finally{ocupado=false;poner('reposo')}
};

// ───── La tecla, los recordatorios y el saludo ─────────────────────
async function leerTecla(){
  try{tecla=await api('hotkey',{})}catch(e){tecla=null}
  // Si la tecla pedida estaba cogida y ALPHA tomó otra, se dice una vez.
  if(tecla&&tecla.on&&tecla.moved)aviso('La tecla '+tecla.moved+' la usa otro programa. Te atiendo con '+tecla.said+'.');
  clearInterval(llamadas);
  llamadas=null;
  if(!tecla||!tecla.on)return;
  llamadas=setInterval(async()=>{
    // Mientras habla o piensa, no se interrumpe: ya te está atendiendo.
    if((charla&&charla.live)||ocupado||cerrada)return;
    try{if((await api('called',{})).called)conversar()}catch(e){}
  },CALL_EVERY);
}
async function recordar(){
  if(!proyecto||cerrada)return;
  let due;
  try{due=(await api('ring',{})).ringing}catch(e){return}      // sin red, se reintenta solo
  for(const row of due){
    di('recordatorio · '+row.when+' · '+row.project,'hace');
    di(row.text,'dice');
    try{await api('rung',{which:row.id})}catch(e){}
    // En conversación ya tiene la palabra el turno; en silencio, lo dice.
    if(!(charla&&charla.live)&&!ocupado){
      poner('hablando');
      await decir('Te recuerdo: '+row.text+'.');
      poner('reposo');
    }
  }
}
async function saludar(nombre){
  const hoy=(await api('agenda',{scope:'today'})).agenda||[];
  if(hoy.length){
    const tarde=hoy.filter(r=>r.late).length;
    di('hoy · '+(hoy.length===1?'una cosa':hoy.length+' cosas')
       +(tarde?' · '+(tarde===1?'una pasada de fecha':tarde+' pasadas de fecha'):''),'hace');
    di((nombre?nombre+', esto':'Esto')+' es lo de hoy:\n'
       +hoy.slice(0,5).map(r=>'· '+r.text).join('\n')
       +(hoy.length>5?'\n· y '+(hoy.length-5)+' más, en el panel':''),'dice');
    return;
  }
  // Sin agenda, lo que ALPHA haya notado por su cuenta, si hay algo.
  try{
    const out=await api('noticed',{});
    if(out.say)di(out.say,'dice');
  }catch(e){/* Notar es un extra: si falla, ALPHA abre igual. */}
}

// ───── Cerrar ─────────────────────
$('salir').onclick=async()=>{
  if(cerrada)return;
  if(charla&&charla.live)await charla.stop();
  callar();
  $('estado').textContent='cerrando';
  const hasta=Date.now()+40000;
  for(;;){
    try{await api('quit');break}
    catch(e){
      // Un turno en curso se deja terminar: cortarlo perdería lo que estaba haciendo.
      if(e.code!=='BUSY'||Date.now()>hasta){fallo(e);poner('reposo');return}
      await new Promise(r=>setTimeout(r,400));
    }
  }
  cerrada=true;
  clearInterval(llamadas);clearInterval(timbre);
  $('hablado').replaceChildren();
  di('ALPHA se cerró. Ya puedes cerrar esta ventana.','dice');
  poner('reposo');
};

async function arrancar(){
  poner('reposo');
  pintarCerebro();
  if(!secret){aviso('Abre INICIAR_ALPHA.cmd y usa la ventana que aparece.',true);return}
  try{proyecto=(await api('open',{id:1})).project}
  catch(e){fallo(e);return}
  let nombre='';
  try{nombre=(await api('owner')).owner.name||''}catch(e){}
  await Promise.all([leerCerebro(),leerTecla()]);
  // Lecturas sueltas que no deben retrasar la apertura.
  api('diagnostic').then(d=>{equipo=d}).catch(()=>{});
  api('voice_state',{}).then(v=>{if(!v.installed)natural=false;lecturas()}).catch(()=>{});
  poner('reposo');
  try{await saludar(nombre)}catch(e){}
  await recordar();
  timbre=setInterval(recordar,RING_EVERY);
}
arrancar();
