'use strict';
// node --test tests/say.test.js
// La voz de ALPHA en la ventana. Lo que se vigila: que un fallo de la voz
// natural NO deje a ALPHA muda, y que cortar corte las dos voces.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

// Se carga solo el trozo de alpha.js que habla, con su estado.
function load(api,{voice=null,blobIsAudio=true}={}){
  const src=fs.readFileSync(path.join(__dirname,'../ui/alpha.js'),'utf8');
  const pieces=['async function whyBrowserVoice','async function alphaVoice',
                'function playBlob','async function speak',
                'function browserVoice','function silence'];
  let code='let natural=null, spoken=null, cutting=false, naturalTold=false;\n'
          +'const notices=[]; function notice(t){notices.push(t)}\n';
  for(const head of pieces){
    const from=src.indexOf(head);
    assert.notEqual(from,-1,'falta '+head);
    // Hasta el principio de la siguiente función de primer nivel.
    const rest=src.slice(from+head.length);
    const to=rest.search(/\n(?:async )?function |\nlet |\nconst /);
    code+=src.slice(from,from+head.length+(to<0?rest.length:to))+'\n';
  }
  const played=[];
  const spokenText=[];
  class FakeAudio{
    constructor(url){this.url=url;played.push(url)}
    play(){ setTimeout(()=>this.onended&&this.onended(),0); return Promise.resolve() }
    pause(){this.paused=true}
  }
  class FakeUtterance{
    constructor(text){this.text=text;spokenText.push(text);
      setTimeout(()=>this.onend&&this.onend(),0)}
  }
  const box={api,Audio:FakeAudio,Blob,
    SpeechSynthesisUtterance:FakeUtterance,
    URL:{createObjectURL:()=>'blob:x',revokeObjectURL(){}},
    voice,
    window:{speechSynthesis:voice?{speak(){},cancel(){}}:null},
    speechSynthesis:voice?{speak(){},cancel(){}}:null,
    setTimeout,clearTimeout,console};
  box.globalThis=box;
  Object.assign(box,{played,spokenText});
  return vm.runInNewContext(
    code+'\n({speak,silence,state:()=>({natural,spoken}),played,spokenText,notices})',box);
}

test('Con voz natural suena el audio de ALPHA, no el del navegador',async()=>{
  const asked=[];
  const alpha=load(async(route,body)=>{asked.push([route,body]);return new Blob(['wav'])},
                   {voice:{lang:'es-ES'}});
  assert.equal(await alpha.speak('Buenos días.'),'fin');
  assert.deepEqual(asked[0][0],'say');
  assert.equal(asked[0][1].text,'Buenos días.');
  assert.equal(alpha.played.length,1);
  assert.equal(alpha.spokenText.length,0,'no debió usar la voz del navegador');
});

test('Si ALPHA contesta que no hay voz natural, habla el navegador',async()=>{
  const alpha=load(async()=>({natural:false,why:'no instalada'}),{voice:{lang:'es-ES'}});
  assert.equal(await alpha.speak('Hola.'),'fin');
  assert.equal(alpha.played.length,0);
  assert.deepEqual(alpha.spokenText,['Hola.']);
});

test('Si la voz NO está instalada, deja de pedirla',async()=>{
  let veces=0;
  const alpha=load(async(ruta)=>{
    if(ruta==='voice_state')return {installed:false,why:''};
    veces++;return {natural:false,why:'no instalada'};
  },{voice:{lang:'es-ES'}});
  await alpha.speak('Una.');
  await alpha.speak('Dos.');
  assert.equal(veces,1,'si no está instalada, insistir no sirve de nada');
  assert.deepEqual(alpha.spokenText,['Una.','Dos.']);
});

test('Instalada pero con una frase fallida, la siguiente se reintenta',async()=>{
  // Este era el fallo: natural=false era para siempre, así que una primera
  // frase fallida dejaba a ALPHA con la voz de Windows hasta cerrarla.
  let veces=0;
  const alpha=load(async(ruta)=>{
    if(ruta==='voice_state')return {installed:true,why:'Esa frase no ha salido.'};
    veces++;
    return veces===1?{natural:false,why:'Esa frase no ha salido.'}:new Blob(['wav']);
  },{voice:{lang:'es-ES'}});
  await alpha.speak('Una.');
  await alpha.speak('Dos.');
  assert.equal(veces,2,'estando instalada, la siguiente frase se vuelve a pedir');
  assert.deepEqual(alpha.spokenText,[],'con la natural puesta, Windows no habla');
  assert.equal(alpha.played.length,1,'la segunda sonó con la voz de ALPHA');
});

test('Con la natural puesta, la de Windows no entra de tapadillo',async()=>{
  // Entraba ante cualquier tropiezo y se quedaba de patrona hasta recargar la
  // ventana: de ahí el F5 de cada arranque.
  const alpha=load(async(ruta)=>ruta==='voice_state'
    ?{installed:true,why:'cargando'}:{natural:false,why:'cargando'},
    {voice:{lang:'es-ES'}});
  assert.equal(await alpha.speak('Una.'),'fallo');
  assert.deepEqual(alpha.spokenText,[],'habló Windows teniendo la natural');
  assert.match(alpha.notices[0],/no ha salido/);
});

test('Sin la natural, Windows sigue hablando: ALPHA no se queda muda',async()=>{
  const alpha=load(async(ruta)=>ruta==='voice_state'
    ?{installed:false,why:''}:{natural:false,why:'no instalada'},
    {voice:{lang:'es-ES'}});
  assert.equal(await alpha.speak('Una.'),'fin');
  assert.deepEqual(alpha.spokenText,['Una.']);
});

test('El repliegue dice por qué, una sola vez',async()=>{
  const alpha=load(async(ruta)=>ruta==='voice_state'
    ?{installed:false,why:''}:{natural:false,why:'no instalada'},
    {voice:{lang:'es-ES'}});
  await alpha.speak('Una.');
  await alpha.speak('Dos.');
  assert.equal(alpha.notices.length,1,'repetirlo en cada frase sería ruido');
  assert.match(alpha.notices[0],/ACTIVAR_VOZ_NATURAL/);
});

test('Sin voz natural y sin voz del navegador, no se queda colgada',async()=>{
  const alpha=load(async()=>({natural:false}),{voice:null});
  assert.equal(await alpha.speak('Hola.'),'fallo');
});

test('La frase se recorta antes de mandarla',async()=>{
  const asked=[];
  const alpha=load(async(r,b)=>{asked.push(b);return new Blob(['wav'])},{voice:{lang:'es-ES'}});
  await alpha.speak('x'.repeat(900));
  assert.equal(asked[0].text.length,600);
});

test('Cortar para las dos voces, la de ALPHA y la del navegador',async()=>{
  let cancelled=false;
  const alpha=load(async()=>new Blob(['wav']),{voice:{lang:'es-ES'}});
  const sounding=alpha.speak('Una frase larga.');
  alpha.silence();
  assert.equal(await sounding,'corte');
});

test('Si ALPHA tarda y le cortas, no empieza a sonar',async()=>{
  let suelta;
  const alpha=load(()=>new Promise(r=>{suelta=()=>r(new Blob(['wav']))}),
                   {voice:{lang:'es-ES'}});
  const sounding=alpha.speak('Hola.');
  alpha.silence();            // cortas mientras ALPHA genera el audio
  suelta();
  assert.equal(await sounding,'corte');
  assert.equal(alpha.played.length,0,'no debió llegar a sonar');
});
