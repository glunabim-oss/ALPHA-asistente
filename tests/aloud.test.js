'use strict';
// node --test tests/aloud.test.js
// Lo que llega a la ventana desde una respuesta HABLADA. Lo que se vigila: que
// algo que no se deshace se pregunte igual que por escrito, y que no se
// pregunte lo que nadie pidió.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

// Se carga el `answer:` de la conversación hablada, con lo justo alrededor.
function load(){
  const src=fs.readFileSync(path.join(__dirname,'../ui/alpha.js'),'utf8');
  const from=src.indexOf('    answer:async(text,out)=>{');
  assert.notEqual(from,-1,'falta el answer: de la conversación hablada');
  const to=src.indexOf('    fail:(e,stage)=>{',from);
  assert.notEqual(to,-1,'falta el fail: de después');
  const body=src.slice(from,to).replace(/^\s*answer:async\(text,out\)=>\{/,'')
                               .replace(/\},\s*$/,'');
  const seen={messages:[],asked:0,entries:0,pending:0,opened:0};
  const env={
    ACTED:{ACT_PC:'mandado al equipo'},
    current:{id:1},
    waiting:null,
    api:async()=>{seen.opened++;return {}},
    show:()=>{},
    clock:()=>'23/12 09:00',
    entryView:()=>{seen.entries++},
    pendingView:()=>{seen.pending++},
    message:(who,what,when,mark)=>seen.messages.push([who,what,mark]),
    askAgain:()=>{seen.asked++},
  };
  vm.createContext(env);
  const answer=vm.runInContext(
    '(async(text,out)=>{'+body+'\n})',env);
  return {answer,seen,env};
}

test('lo que no se deshace se pregunta también hablando',async()=>{
  const {answer,seen,env}=load();
  const asks=[{tool:'quitar_pendiente',tier:'pedir',args:{cual:1}}];
  await answer('¿Quito el del seguro?',{asks});
  assert.equal(seen.asked,1,'no abrió la caja de permiso');
  // Un objeto nacido dentro del vm no comparte prototipo, así que se compara
  // por su contenido y no con deepEqual.
  assert.equal(JSON.stringify(env.waiting),JSON.stringify({id:1,asks}),
    'no recordó qué espera permiso, así que se perdería al cambiar de pantalla');
});

test('una respuesta corriente no pregunta nada',async()=>{
  const {answer,seen,env}=load();
  await answer('Son las nueve.',{acted:'ACT_PC'});
  assert.equal(seen.asked,0);
  assert.equal(env.waiting,null);
});

test('una lista vacía de permisos no cuenta como pregunta',async()=>{
  const {answer,seen}=load();
  await answer('Hecho.',{asks:[]});
  assert.equal(seen.asked,0,'preguntó sin que hubiera nada que preguntar');
});

test('la respuesta se escribe antes de preguntar',async()=>{
  // Si se preguntara primero, la caja saldría encima de una respuesta que aún
  // no está: se vería la pregunta sin saber a qué viene.
  const order=[];
  const {answer,env}=load();
  env.message=(who,what)=>order.push('dice: '+what);
  env.askAgain=()=>order.push('pregunta');
  await answer('¿Lo quito?',{asks:[{tool:'quitar_pendiente',tier:'pedir',args:{}}]});
  assert.deepEqual(order,['dice: ¿Lo quito?','pregunta']);
});

test('sin respuesta del servidor no revienta',async()=>{
  const {answer,seen}=load();
  await answer('Hola.',null);
  assert.equal(seen.messages.length,1);
  assert.equal(seen.asked,0);
});
