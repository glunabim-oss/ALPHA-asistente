'use strict';
// Una reunión de una hora, probada en milisegundos: el módulo recibe el micrófono y
// la red de fuera, así que aquí se le dan dobles y se mira qué ordena.
const test=require('node:test');
const assert=require('node:assert');
const AlphaMeeting=require('../ui/meeting.js');

// Un reloj y una espera de mentira: el tiempo avanza cuando lo decimos nosotros.
function world(){
  let at=0;
  const timers=[];
  return {
    now:()=>at,
    wait:(go,ms)=>timers.push({go,when:at+ms}),
    async tick(ms=0){
      at+=ms;
      for(;;){
        const ready=timers.filter(t=>t.when<=at);
        if(!ready.length)break;
        timers.splice(0,timers.length,...timers.filter(t=>t.when>at));
        ready.forEach(t=>t.go());
        await Promise.resolve();
      }
      for(let i=0;i<6;i++)await Promise.resolve();
    }
  };
}

function setup(options={}){
  const w=world();
  const written=[], fails=[], states=[], closers=[];
  let number=0;
  // Grabar un tramo ocupa lo que dura el tramo: si devolviera al instante, el
  // bucle de la reunión giraría sin parar, que no es lo que hace el de verdad.
  const grabar=(alive,segment,overlap)=>new Promise(
    go=>w.wait(()=>go(alive()?{size:100,n:++number}:null),segment-overlap));
  const env={
    now:w.now,wait:w.wait,
    open:async()=>{},
    // Soltar el micrófono cierra el tramo en curso, como en el navegador.
    close:()=>{env.closed=true;closers.splice(0).forEach(f=>f())},
    // Grabar un tramo ocupa lo que dura el tramo: si devolviera al instante, el
    // bucle de la reunión giraría sin parar, que no es lo que hace el de verdad.
    record:(...args)=>new Promise((go,no)=>{
      // Cualquier tramo en curso se cierra al soltar el micrófono, lo grabe quien lo grabe.
      closers.push(()=>go(null));
      (options.record?options.record(w):grabar)(...args).then(go,no);
    }),
    transcribe:options.transcribe||(async clip=>'tramo '+clip.n),
    write:line=>written.push(line),
    fail:(e,mark)=>fails.push(mark+' '+e.message),
    state:s=>states.push(s),
    segment:1000,overlap:100,retry:500
  };
  return {w,env,written,fails,states,rec:AlphaMeeting.recording(env)};
}

test('Lo grabado va apareciendo mientras la reunión ocurre',async()=>{
  const {w,written,rec}=setup();
  await rec.start();
  await w.tick(900);
  assert.ok(rec.live);
  assert.deepEqual(written,['[00:00:00] tramo 1']);
  await w.tick(900);
  assert.equal(written.length,2,'el segundo tramo entra solo, sin pulsar nada');
  await rec.stop();
  assert.equal(rec.live,false);
});

test('Cada tramo se marca con el minuto de la reunión, que es lo que lee el acta',async()=>{
  // Tramos de 65 segundos, para ver que la marca es el minuto de la reunión.
  let n=0;
  const {w,written,rec}=setup({record:w=>alive=>new Promise(
    go=>w.wait(()=>go(alive()?{size:100,n:++n}:null),65000))});
  await rec.start();
  await w.tick(65000);
  await w.tick(65000);
  assert.equal(written[0],'[00:00:00] tramo 1');
  assert.ok(written[1].startsWith('[00:01:05]'),written[1]);
  assert.equal(written.length,2);
  await rec.stop();
});

test('Un tramo en silencio no escribe una línea vacía',async()=>{
  const {w,written,rec}=setup({transcribe:async()=>'   '});
  await rec.start();
  await w.tick(900);
  await rec.stop();
  assert.deepEqual(written,[]);
});

test('Si el equipo está ocupado, el tramo espera en vez de perderse',async()=>{
  let intentos=0;
  const {w,written,rec}=setup({transcribe:async clip=>{
    if(++intentos<3){const e=Error('ocupado');e.code='BUSY';throw e}
    return 'por fin '+clip.n;
  }});
  await rec.start();
  await w.tick(900);
  assert.deepEqual(written,[],'todavía nada: el equipo estaba ocupado');
  await w.tick(500);
  await w.tick(500);
  assert.ok(written.some(l=>l.includes('por fin')),'el tramo acabó entrando: '+written);
  assert.equal(intentos>=3,true);
  await rec.stop();
});

test('Un fallo de un tramo no se lleva por delante la reunión',async()=>{
  let n=0;
  const {w,env,written,fails,rec}=setup({transcribe:async clip=>{
    if(++n===1)throw Error('no se entendió el audio');
    return 'sigue '+clip.n;
  }});
  await rec.start();
  await w.tick(900);
  assert.equal(fails.length,1);
  assert.ok(fails[0].startsWith('[00:00:00]'),'dice en qué minuto fue: '+fails[0]);
  assert.ok(rec.live,'la reunión sigue grabando');
  await w.tick(900);
  assert.ok(written.some(l=>l.includes('sigue')));
  await rec.stop();
});

test('Si el micrófono se cae, se deja de grabar y se dice',async()=>{
  const {w,env,fails,rec}=setup();
  await rec.start();
  await w.tick(900);
  env.record=async()=>{throw Error('micrófono desconectado')};
  await w.tick(900);
  assert.equal(rec.live,false,'no sigue grabando a ciegas');
  assert.ok(fails.some(f=>f.includes('desconectado')));
});

test('Al parar se transcribe lo que quedaba, no se tira',async()=>{
  let suelta;
  const {w,env,written,rec}=setup({transcribe:clip=>new Promise(go=>{suelta=()=>go('tardío '+clip.n)})});
  await rec.start();
  await w.tick(900);
  const parando=rec.stop();
  assert.equal(env.closed,true,'el micrófono se suelta al instante');
  suelta();
  const cuenta=await parando;
  assert.ok(written.some(l=>l.includes('tardío')),'el último tramo se transcribió igual');
  assert.equal(cuenta.lost,0);
});

test('Al parar, el tramo a medias entra antes de decir que está transcrita',async()=>{
  // Soltar el micrófono cierra el tramo en curso: ahí está lo último que se dijo.
  const {w,env,written,rec}=setup();
  let cerrar=null;
  env.record=alive=>new Promise(go=>{cerrar=()=>go({size:100,n:99})});
  env.close=()=>{if(cerrar)cerrar()};
  await rec.start();
  await w.tick(0);
  assert.deepEqual(written,[],'todavía no ha terminado ningún tramo');
  const cuenta=await rec.stop();
  assert.deepEqual(written,['[00:00:00] tramo 99'],'lo último dicho entró');
  assert.deepEqual([cuenta.pieces,cuenta.done,cuenta.lost],[1,1,0],
    'y la cuenta lo sabe: nada de «0 tramos» con una línea por llegar');
});

test('Cuando la transcripción no sigue el ritmo, se avisa',async()=>{
  const {w,states,rec}=setup({transcribe:()=>new Promise(()=>{})});
  await rec.start();
  for(let i=0;i<4;i++)await w.tick(900);
  assert.ok(states.some(s=>s.slow),'hay que decirlo: el equipo va más lento que la reunión');
  assert.ok(rec.pending>=AlphaMeeting.BACKLOG);
});

test('La pantalla puede preguntar cuánto lleva grabado, sin llevar su propia cuenta',async()=>{
  const {w,states,rec}=setup();
  await rec.start();
  await w.tick(30000);
  states.length=0;
  rec.refresh();
  assert.equal(states.length,1);
  assert.equal(states[0].recorded,30000);
  assert.equal(states[0].live,true);
  await rec.stop();
});

test('Las marcas se escriben con dos cifras',()=>{
  assert.equal(AlphaMeeting.stamp(0),'[00:00:00]');
  assert.equal(AlphaMeeting.stamp(61000),'[00:01:01]');
  assert.equal(AlphaMeeting.stamp(3723000),'[01:02:03]');
  assert.equal(AlphaMeeting.stamp(-5),'[00:00:00]');
});
