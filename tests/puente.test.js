'use strict';
// node --test tests/puente.test.js
// El puente entre la cara y el motor, entero, contra un motor fingido. Lo que
// se vigila: que un turno escrito llega al motor y se ve, que un fallo se dice
// y no deja a ALPHA «pensando» para siempre, que lo irreversible espera un
// clic, y que cortar la voz no cuelga el turno.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const ui=name=>fs.readFileSync(path.join(__dirname,'../ui',name),'utf8');
const html=ui('index.html');

class El{
  constructor(tag='div'){
    this.tag=tag;this.children=[];this.textContent='';this.value='';this.hidden=false;
    this.disabled=false;this.className='';this.parent=null;this.scrollTop=0;this.scrollHeight=0;
    const names=new Set();
    this.classList={
      add:n=>names.add(n),remove:n=>names.delete(n),contains:n=>names.has(n),
      toggle:(n,on)=>{(on===undefined?!names.has(n):on)?names.add(n):names.delete(n)}};
  }
  append(...kids){for(const k of kids){k.parent=this;this.children.push(k)}}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(k=>k!==this)}
  replaceChildren(...kids){this.children=[];this.append(...kids)}
  replaceWith(other){
    const at=this.parent.children.indexOf(this);
    other.parent=this.parent;this.parent.children[at]=other;
  }
  get childElementCount(){return this.children.length}
  get firstElementChild(){return this.children[0]}
}

// routes: {ruta: cuerpo => respuesta | Blob | Error}. Lo que no esté, falla la prueba.
async function abrir(routes={},{secret='#clave'}={}){
  const ids=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(([,id])=>[id,new El()]));
  const calls=[], face=[], intervals=[];
  const base={
    open:()=>({project:{id:1,name:'Personal'},projects:[],history:[]}),
    owner:()=>({owner:{name:'Gabriel',about:''}}),
    brain:()=>({cloud:['claude-sonnet-5-6'],cloud_ready:true,local:['qwen3:8b','qwen3:4b'],
                local_here:['qwen3:8b'],chosen:'',last:{},spent:{}}),
    hotkey:()=>({on:false,said:'Ctrl + Alt + Espacio'}),
    diagnostic:()=>({audio:true}),
    voice_state:()=>({installed:true}),
    agenda:()=>({agenda:[]}),
    noticed:()=>({say:''}),
    ring:()=>({ringing:[]}),
  };
  const all={...base,...routes};
  const box={
    document:{getElementById:id=>ids[id],createElement:tag=>new El(tag),body:new El('body')},
    location:{hash:secret,pathname:'/'},
    sessionStorage:{getItem:()=>'',setItem(){}},history:{replaceState(){}},
    navigator:{},performance,console,Blob,
    window:{},
    URL:{createObjectURL:()=>'blob:x',revokeObjectURL(){}},
    setTimeout,clearTimeout,
    setInterval:fn=>{intervals.push(fn);return intervals.length},clearInterval(){},
    AlphaCara:{estado:f=>face.push(['estado',f]),voz:v=>face.push(['voz',v]),
               lecturas:rows=>face.push(['lecturas',rows])},
    fetch:async(url,options)=>{
      const route=url.replace('/api/','');
      const body=typeof options.body==='string'?JSON.parse(options.body):options.body;
      calls.push([route,body]);
      assert.ok(route in all,'el puente llamó a '+route+', que esta prueba no esperaba');
      let out;
      try{out=await all[route](body)}
      catch(e){return {ok:false,json:async()=>({error:e.message,code:e.code||'',run_id:'0123456789'})}}
      if(out instanceof Blob)return {ok:true,headers:{get:()=>'audio/wav'},blob:async()=>out};
      return {ok:true,headers:{get:()=>'application/json'},json:async()=>out};
    },
  };
  box.Audio=class{
    constructor(url){this.url=url;box.lastAudio=this}
    play(){return Promise.resolve()}
    pause(){if(this.onpause)this.onpause()}
  };
  box.globalThis=box;
  vm.createContext(box);
  vm.runInContext(ui('voice.js')+'\n'+ui('talk.js'),box);
  const alpha=vm.runInContext(ui('puente.js')
    +'\n({modelo,hablable,decir,sonar,callar,estado:()=>({etapa,ocupado,natural})})',box);
  await new Promise(r=>setTimeout(r,25));            // lo que tarda en abrir
  const lines=()=>ids.hablado.children.map(k=>[k.className,k.textContent]);
  const type=async text=>{
    ids.dicho.value=text;
    await ids.barra.onsubmit({preventDefault(){}});
  };
  return {alpha,ids,calls,face,lines,type,box,called:route=>calls.filter(c=>c[0]===route)};
}

test('Una pregunta escrita llega al motor con el proyecto y el modelo, y la respuesta se ve',async()=>{
  const a=await abrir({
    chat:()=>({answer:'Son las tres.',steps:[{tool:'abrir',tier:'safe',code:'OK'}],looked:[],asks:[]}),
    say:()=>({installed:true}),
  });
  await a.type('¿qué hora es?');
  assert.deepEqual(a.called('chat')[0][1],{id:1,model:'qwen3:8b',question:'¿qué hora es?'});
  assert.deepEqual(a.lines(),[['pides','¿qué hora es?'],['hace','abrir'],['dice','Son las tres.']]);
  assert.equal(a.ids.dicho.value,'','lo escrito se borra al mandarlo');
  assert.equal(a.alpha.estado().etapa,'reposo');
  assert.equal(a.alpha.estado().ocupado,false);
});

test('Si el motor falla, se dice el motivo y ALPHA no se queda pensando',async()=>{
  const a=await abrir({chat:()=>{const e=Error('Ollama no contesta.');e.code='LOCAL_DOWN';throw e}});
  await a.type('hola');
  assert.match(a.ids.aviso.textContent,/Ollama no contesta\. \[LOCAL_DOWN · 01234567\]/);
  assert.equal(a.ids.aviso.hidden,false);
  assert.equal(a.alpha.estado().etapa,'reposo','se quedó en '+a.alpha.estado().etapa);
  assert.equal(a.alpha.estado().ocupado,false,'no dejaría escribir otra vez');
  assert.deepEqual(a.face.filter(f=>f[0]==='estado').pop(),['estado','espera']);
});

test('Un paso que falló se ve como fallo, no como hecho',async()=>{
  const a=await abrir({
    chat:()=>({answer:'No he podido.',steps:[{tool:'captura_pantalla',tier:'safe',code:'SHOT_FAILED'}],
               looked:[],asks:[]}),
    say:()=>({installed:true}),
  });
  await a.type('captura');
  const step=a.ids.hablado.children[1];
  assert.equal(step.textContent,'captura pantalla · falló [SHOT_FAILED]');
  assert.ok(step.classList.contains('falla'));
});

test('Lo que no se deshace espera un clic, y el clic manda exactamente lo pedido',async()=>{
  const a=await abrir({
    chat:()=>({answer:'¿Lo quito?',steps:[],looked:[],
               asks:[{tool:'quitar_pendiente',args:{which:7}}]}),
    say:()=>({installed:true}),
    confirm:()=>({answer:'Quitado.'}),
  });
  await a.type('quita el pendiente 7');
  assert.equal(a.called('confirm').length,0,'no debe hacerlo sin permiso');
  const box=a.ids.hablado.children.find(k=>k.className==='permiso');
  assert.ok(box,'falta la caja de permiso');
  assert.match(box.children[0].textContent,/Quitar un pendiente de la lista · which: 7/);
  await box.children[1].onclick();                    // «hazlo»
  assert.deepEqual(a.called('confirm')[0][1],{id:1,tool:'quitar_pendiente',args:'{"which":7}'});
  assert.deepEqual(a.lines().pop(),['hace','Quitado.']);
});

test('«Déjalo» no llama al motor',async()=>{
  const a=await abrir({
    chat:()=>({answer:'¿Lo borro?',steps:[],looked:[],asks:[{tool:'borrar_proyecto',args:{id:3}}]}),
    say:()=>({installed:true}),
  });
  await a.type('borra el proyecto');
  const box=a.ids.hablado.children.find(k=>k.className==='permiso');
  box.children[2].onclick();                          // «déjalo»
  assert.equal(a.called('confirm').length,0);
  assert.deepEqual(a.lines().pop(),['hace','lo he dejado como estaba']);
});

test('El modelo elegido en el panel manda; sin elección, el que haya en este PC',async()=>{
  const chosen=await abrir({brain:()=>({cloud:['claude-sonnet-5-6'],cloud_ready:true,
    local:['qwen3:8b'],local_here:['qwen3:8b'],chosen:'claude-sonnet-5-6',last:{},spent:{usd:0.0019}})});
  assert.equal(chosen.alpha.modelo(),'claude-sonnet-5-6');
  assert.equal(chosen.ids.cerebro.textContent,'Sonnet · nube · 0.0019 USD');
  assert.match(chosen.ids.pie.textContent,/a la nube solo va el texto/);
  const local=await abrir({brain:()=>({cloud:['claude-sonnet-5-6'],cloud_ready:false,
    local:['qwen3:8b','qwen3:4b'],local_here:['qwen3:4b'],chosen:'',last:{},spent:{}})});
  assert.equal(local.alpha.modelo(),'qwen3:4b');
  assert.equal(local.ids.cerebro.textContent,'qwen3:4b · este PC');
  assert.equal(local.ids.pie.textContent,'todo ocurre en este PC');
});

test('Si la nube cayó y pensó en este PC, se dice',async()=>{
  const a=await abrir({brain:()=>({cloud:['claude-sonnet-5-6'],cloud_ready:true,local:['qwen3:8b'],
    local_here:['qwen3:8b'],chosen:'claude-sonnet-5-6',last:{fell:'sin internet'},spent:{}})});
  assert.match(a.ids.aviso.textContent,/se pensó en este PC: sin internet/);
  assert.ok(a.ids.cerebro.classList.contains('cae'));
});

test('Sin la clave de la ventana no llama al motor y dice cómo abrirla',async()=>{
  const a=await abrir({},{secret:''});
  assert.equal(a.calls.length,0);
  assert.match(a.ids.aviso.textContent,/INICIAR_ALPHA\.cmd/);
});

test('Con voz natural, la respuesta suena con ella; cortarla no deja el turno colgado',async()=>{
  const a=await abrir({say:()=>new Blob(['wav'])});
  const speaking=a.alpha.decir('Buenos días.');
  await new Promise(r=>setTimeout(r,5));
  assert.ok(a.box.lastAudio,'no llegó a reproducir');
  a.alpha.callar();                                    // pausa el audio: no hay «ended»
  assert.equal(await Promise.race([speaking,new Promise(r=>setTimeout(()=>r('COLGADO'),200))]),'corte');
  assert.equal(a.alpha.estado().natural,true);
});

test('Si la voz natural no está instalada, se dice una vez y no se insiste',async()=>{
  const a=await abrir({say:()=>({installed:false}),voice_state:()=>({installed:false})});
  assert.equal(await a.alpha.decir('Hola.'),'fallo');   // sin voces de Windows en la prueba
  assert.equal(a.alpha.estado().natural,false);
  const before=a.called('say').length;
  await a.alpha.decir('Otra.');
  assert.equal(a.called('say').length,before,'volvió a pedir una voz que no está');
});

test('Lo que se lee en voz alta va sin marcas y no pasa de lo que admite la voz',()=>{
  const src=ui('puente.js');
  const from=src.indexOf('function hablable');
  const hablable=vm.runInNewContext('('+src.slice(from,src.indexOf('\n}\n',from)+2)+')');
  assert.equal(hablable('**Hecho.**  Tienes `3`\ncosas.'),'Hecho. Tienes 3 cosas.');
  const long=hablable('Una frase. '.repeat(120));
  assert.ok(long.length<=600&&long.endsWith('.'),'cortó a mitad de frase');
});

test('Al abrir enseña lo de hoy, y la cara recibe solo lecturas ciertas',async()=>{
  const a=await abrir({agenda:()=>({agenda:[{text:'Mandar el plano',late:true,when:'vencido ayer',project:'Hospital'}]})});
  assert.deepEqual(a.lines()[0],['hace','hoy · una cosa · una pasada de fecha']);
  assert.match(a.lines()[1][1],/Gabriel, esto es lo de hoy:\n· Mandar el plano/);
  const rows=a.face.filter(f=>f[0]==='lecturas').pop()[1];
  assert.deepEqual([...rows].map(r=>r.t),['cerebro','oído','voz','proyecto']);
  assert.equal(rows[3].v,'Personal');
});

test('Si no se puede leer dónde piensa, se dice en vez de poner un modelo sin comprobar',async()=>{
  const a=await abrir({brain:()=>{throw Error('La operación falló.')}});
  assert.equal(a.ids.cerebro.textContent,'cerebro sin comprobar');
  assert.ok(a.ids.cerebro.classList.contains('cae'));
});

test('Un fallo al releer dónde piensa no borra el modelo que ya estaba elegido',async()=>{
  let veces=0;
  const a=await abrir({
    brain:()=>{
      if(++veces>1)throw Error('La operación falló.');
      return {cloud:['claude-sonnet-5-6'],cloud_ready:true,local:['qwen3:8b'],
              local_here:['qwen3:8b'],chosen:'claude-sonnet-5-6',last:{},spent:{}};
    },
    chat:()=>({answer:'Vale.',steps:[],looked:[],asks:[]}),
    say:()=>({installed:true}),
  });
  await a.type('una');
  await new Promise(r=>setTimeout(r,10));
  await a.type('otra');
  assert.equal(a.called('chat')[1][1].model,'claude-sonnet-5-6','cambió de modelo sin que nadie lo pidiera');
});
