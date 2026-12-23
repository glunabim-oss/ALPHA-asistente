'use strict';
// node --test tests/talk.test.js. Sin navegador, micrófono ni servidor.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const talk=vm.runInNewContext(
  fs.readFileSync(path.join(__dirname,'../ui/talk.js'),'utf8')+'\nAlphaTalk;',{});

function fakes(overrides={}){
  const log=[];
  const env={
    open:async()=>log.push('micrófono'),
    record:async()=>new Blob?null:null,
    say:async text=>{log.push('dice: '+text);return 'fin'},
    silence:()=>log.push('silencia'),
    hush:()=>log.push('calla'),
    api:async(route,data)=>{
      log.push('api '+route);
      if(route==='dictate')return {text:'¿Qué nombre elegí?'};
      if(route==='converse')return {session:'s1',turn:1,answer:'Luna.'};
      return {done:true};
    },
    model:()=>'qwen',
    project:()=>7,
    state:name=>log.push('estado '+name),
    heard:text=>log.push('oído: '+text),
    answer:text=>log.push('respuesta: '+text),
    fail:(e,stage)=>log.push('fallo: '+(e.message||e)+(stage?' · '+stage:'')),
    ...overrides
  };
  return {env,log};
}

// Una grabación que entrega una frase y después se queda en silencio para siempre.
function once(clip='audio'){
  let given=false;
  return async alive=>{
    if(given){while(alive())await new Promise(r=>setTimeout(r,1));return null}
    given=true;return clip;
  };
}

test('Un turno completo va del micrófono a la voz sin tocar un botón',async()=>{
  const {env,log}=fakes({record:once()});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  await chat.stop();
  assert.deepEqual(log.slice(0,9),[
    'micrófono','estado escuchando','estado transcribiendo','api dictate',
    'oído: ¿Qué nombre elegí?','estado pensando','api converse','respuesta: Luna.','estado hablando']);
  assert.ok(log.includes('dice: Luna.'));
});

test('ALPHA no graba mientras habla',async()=>{
  const order=[];
  const {env}=fakes({
    record:(()=>{const next=once();return async alive=>{order.push('graba');return next(alive)}})(),
    say:async()=>{order.push('habla inicio');await new Promise(r=>setTimeout(r,15));order.push('habla fin')}
  });
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,40));
  await chat.stop();
  assert.deepEqual(order.slice(0,4),['graba','habla inicio','habla fin','graba']);
});

test('Colgar mientras ALPHA piensa descarta la respuesta tardía',async()=>{
  let release;
  const waited=new Promise(r=>{release=r});
  const {env,log}=fakes({
    record:once(),
    api:async route=>{
      log.push('api '+route);
      if(route==='dictate')return {text:'¿Me oyes?'};
      if(route==='converse'){await waited;return {session:'s1',turn:1,answer:'Tarde.'}}
      return {done:true};
    }
  });
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  await chat.stop();
  release();
  await new Promise(r=>setTimeout(r,20));
  assert.ok(!log.includes('respuesta: Tarde.'),'la respuesta tardía no debe llegar a la pantalla');
  assert.ok(!log.some(l=>l.startsWith('dice:')),'ni debe sonar');
  assert.equal(chat.live,false);
});

test('Colgar cierra la sesión en el servidor y calla la voz',async()=>{
  const {env,log}=fakes({record:once()});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  assert.equal(chat.session,'s1');
  await chat.stop();
  assert.ok(log.includes('calla'));
  assert.ok(log.includes('api hush'));
  assert.equal(chat.session,'');
  assert.equal(chat.live,false);
});

test('El silencio no genera turnos ni llega al servidor',async()=>{
  const {env,log}=fakes({record:async alive=>{while(alive())await new Promise(r=>setTimeout(r,1));return null}});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,30));
  await chat.stop();
  assert.ok(!log.some(l=>l.startsWith('api dictate')));
  assert.ok(!log.some(l=>l.startsWith('oído:')));
});

test('Una transcripción vacía no se envía a ALPHA',async()=>{
  const {env,log}=fakes({record:once(),api:async route=>{
    log.push('api '+route);
    return route==='dictate'?{text:'   '}:{done:true};
  }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  await chat.stop();
  assert.ok(!log.includes('api converse'));
});

test('Un fallo a mitad conserva la sesión, dice dónde fue y espera',async()=>{
  const fallo=Object.assign(Error('No se pudo transcribir. [VOICE_DECODE]'),{code:'VOICE_DECODE'});
  const {env,log}=fakes({record:once(),api:async route=>{
    if(route==='dictate')throw fallo;
    log.push('api '+route);return {done:true};
  }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  assert.equal(chat.live,true,'la sesión no se tira por un fallo de una etapa');
  assert.equal(chat.paused,true);
  assert.equal(log.filter(l=>l.startsWith('fallo:')).length,1);
  assert.ok(log.includes('fallo: No se pudo transcribir. [VOICE_DECODE] · al transcribir lo que dijiste'));
  await chat.stop();
});

test('Un fallo del micrófono sí termina la sesión',async()=>{
  const roto=Object.assign(Error('No se encontró un micrófono activo. [MIC_MISSING]'),{code:'MIC_MISSING'});
  const {env,log}=fakes({record:async()=>{throw roto}});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  assert.equal(chat.live,false);
  assert.ok(log.includes('calla'));
  assert.ok(log.some(l=>l.startsWith('fallo:')));
});

test('Reanudar después de un fallo sigue la conversación',async()=>{
  let primera=true;
  const {env,log}=fakes({
    record:async alive=>{await new Promise(r=>setTimeout(r,2));return alive()?'audio':null},
    api:async(route,data)=>{
      if(route==='dictate'){
        if(primera){primera=false;throw Object.assign(Error('rota [VOICE_DECODE]'),{code:'VOICE_DECODE'})}
        return {text:'Segunda frase'};
      }
      log.push('api '+route);
      return route==='converse'?{session:'s1',turn:1,answer:'Ahora sí.'}:{done:true};
    }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,30));
  assert.equal(chat.paused,true);
  chat.resume();
  await new Promise(r=>setTimeout(r,30));
  assert.ok(log.includes('respuesta: Ahora sí.'));
  assert.equal(chat.paused,false);
  await chat.stop();
});

test('En pausa el micrófono calla y no se generan turnos',async()=>{
  let grabaciones=0;
  const {env,log}=fakes({record:async alive=>{
    grabaciones++;await new Promise(r=>setTimeout(r,2));return alive()?'audio':null;
  }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  chat.pause();
  assert.ok(log.includes('silencia'),'la voz se corta al pausar');
  const hechas=grabaciones;
  await new Promise(r=>setTimeout(r,40));
  assert.equal(grabaciones,hechas,'en pausa no se vuelve a grabar');
  assert.ok(log.includes('estado pausa'));
  chat.resume();
  await new Promise(r=>setTimeout(r,20));
  assert.ok(grabaciones>hechas,'al reanudar se vuelve a escuchar');
  await chat.stop();
});

test('Saltar corta la lectura y vuelve a escuchar en el mismo turno',async()=>{
  const orden=[];
  let corte;
  const {env}=fakes({
    record:(()=>{const next=once();return async alive=>{orden.push('graba');return next(alive)}})(),
    silence:()=>{orden.push('silencia');corte&&corte()},
    say:async()=>{orden.push('habla');return new Promise(r=>{corte=()=>r('corte')})}
  });
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  assert.deepEqual(orden,['graba','habla']);
  chat.skip();
  await new Promise(r=>setTimeout(r,20));
  assert.deepEqual(orden,['graba','habla','silencia','graba']);
  assert.equal(chat.live,true,'saltar no cuelga');
  await chat.stop();
});

test('El turno dice en qué proyecto se habla y ALPHA puede actuar', async()=>{
  // La nota se guarda en el proyecto abierto, no en el que estuviera cuando empezó.
  let enviado=null;
  const {env,log}=fakes({
    record:once(),
    api:async(route,data)=>{
      if(route==='dictate')return {text:'apunta revisar el VEX-03'};
      if(route==='converse'){enviado=data;return {session:'s9',turn:1,
        answer:'Apuntado: revisar el VEX-03',acted:'ACT_NOTE',notes:'revisar el VEX-03',
        revision:4}}
      return {done:true};
    },
    answer:(text,out)=>log.push('respuesta: '+text+' ['+(out&&out.acted)+']'),
  });
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  await chat.stop();
  assert.equal(enviado.id,7);
  assert.ok(log.includes('respuesta: Apuntado: revisar el VEX-03 [ACT_NOTE]'));
});

test('La bitácora recibe si la respuesta sonó o se cortó',async()=>{
  const avisos=[];
  const {env}=fakes({record:once(),api:async(route,data)=>{
    if(route==='dictate')return {text:'Hola'};
    if(route==='converse')return {session:'s7',turn:3,answer:'Qué tal.'};
    if(route==='spoken')avisos.push(data);
    return {done:true};
  }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,25));
  await chat.stop();
  assert.equal(avisos.length,1);
  assert.equal(avisos[0].session,'s7');
  assert.equal(avisos[0].turn,3);
  assert.equal(avisos[0].outcome,'fin');
});

test('Una sesión caducada se abandona y la siguiente empieza limpia',async()=>{
  const enviados=[];
  let frases=2;
  const {env}=fakes({
    record:async alive=>{
      await new Promise(r=>setTimeout(r,2));
      if(frases>0&&alive()){frases--;return 'audio'}
      while(alive())await new Promise(r=>setTimeout(r,1));
      return null;
    },
    api:async(route,data)=>{
      if(route==='dictate')return {text:'Hola'};
      if(route==='converse'){
        enviados.push(data.session);
        if(enviados.length===1)throw Object.assign(Error('caducada [VOICE_STALE]'),{code:'VOICE_STALE'});
        return {session:'nueva',turn:1,answer:'Empezamos.'};
      }
      return {done:true};
    }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,30));
  chat.resume();
  await new Promise(r=>setTimeout(r,30));
  assert.deepEqual(enviados,['',''],'el testigo caducado no se vuelve a enviar');
  assert.equal(chat.session,'nueva');
  await chat.stop();
});

test('Sin micrófono no se abre la sesión',async()=>{
  const {env,log}=fakes({open:async()=>{throw Error('Permite el acceso al micrófono. [MIC_PERMISSION]')}});
  const chat=talk.conversation(env);
  await chat.start();
  assert.equal(chat.live,false);
  assert.ok(log.includes('fallo: Permite el acceso al micrófono. [MIC_PERMISSION]'));
  assert.ok(!log.some(l=>l.startsWith('api')));
});

test('El final de frase llega tras el silencio, no antes',()=>{
  const feed=talk.phrase({hush:1000,patience:5000,max:30000});
  assert.equal(feed(0.001,0),'esperando');
  assert.equal(feed(0.2,100),'oyendo');
  assert.equal(feed(0.2,600),'oyendo');
  assert.equal(feed(0.001,700),'oyendo');
  assert.equal(feed(0.001,1500),'oyendo');
  assert.equal(feed(0.001,1700),'frase');
});

test('Un silencio que nunca habla se abandona sin enviar nada',()=>{
  const feed=talk.phrase({hush:1000,patience:3000});
  assert.equal(feed(0.0,0),'esperando');
  assert.equal(feed(0.0,2999),'esperando');
  assert.equal(feed(0.0,3000),'nada');
});

test('Una frase interminable se corta y se envía',()=>{
  const feed=talk.phrase({hush:1000,patience:5000,max:2000});
  assert.equal(feed(0.5,0),'oyendo');
  assert.equal(feed(0.5,1999),'oyendo');
  assert.equal(feed(0.5,2000),'frase');
});

test('Volver a hablar reinicia la cuenta del silencio',()=>{
  const feed=talk.phrase({hush:1000,patience:5000});
  feed(0.5,0);
  assert.equal(feed(0.001,500),'oyendo');
  assert.equal(feed(0.5,900),'oyendo');
  assert.equal(feed(0.001,1500),'oyendo');
  assert.equal(feed(0.001,2400),'oyendo');   // el silencio se cuenta desde 1500, no desde 500
  assert.equal(feed(0.001,2500),'frase');
});
