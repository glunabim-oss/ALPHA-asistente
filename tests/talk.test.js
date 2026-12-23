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
    say:async text=>log.push('dice: '+text),
    hush:()=>log.push('calla'),
    api:async(route,data)=>{
      log.push('api '+route);
      if(route==='dictate')return {text:'¿Qué nombre elegí?'};
      if(route==='converse')return {session:'s1',turn:1,answer:'Luna.'};
      return {done:true};
    },
    model:()=>'qwen',
    state:name=>log.push('estado '+name),
    heard:text=>log.push('oído: '+text),
    answer:text=>log.push('respuesta: '+text),
    fail:e=>log.push('fallo: '+(e.message||e)),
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

test('Un fallo termina la sesión y se explica una sola vez',async()=>{
  const {env,log}=fakes({record:once(),api:async route=>{
    if(route==='dictate')throw Error('No se pudo transcribir. [VOICE_DECODE]');
    log.push('api '+route);return {done:true};
  }});
  const chat=talk.conversation(env);
  chat.start();
  await new Promise(r=>setTimeout(r,20));
  assert.equal(chat.live,false);
  assert.equal(log.filter(l=>l.startsWith('fallo:')).length,1);
  assert.ok(log.includes('fallo: No se pudo transcribir. [VOICE_DECODE]'));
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
