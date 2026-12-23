'use strict';
// Cliente real con una interfaz mínima y respuestas controladas, sin usar el PC del usuario.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

const html=fs.readFileSync(path.join(__dirname,'../ui/panel.html'),'utf8');
const script=fs.readFileSync(path.join(__dirname,'../ui/alpha.js'),'utf8');

function element(){
  return {classList:{toggle(){}}, replaceChildren(){},append(){},getContext(){return {}},
    value:'',textContent:'',hidden:false,disabled:false};
}
async function openDevice(diagnostic){
  const items=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(([,id])=>[id,element()]));
  items.model.value='qwen3:8b';
  items.model.selectedOptions=[{text:'Qwen3 8B'}];
  items.pull.hidden=/<button [^>]*id="pull"[^>]*hidden/.test(html);
  const calls=[];
  const env={
    document:{getElementById:id=>items[id],querySelectorAll:()=>[],createElement:element},
    location:{hash:'#simulado'},sessionStorage:{setItem(){}},history:{replaceState(){}},
    window:{addEventListener(){}},Option:function(){},matchMedia:()=>({matches:false}),
    requestAnimationFrame(){},setTimeout(){},clearTimeout(){},
    fetch:async url=>{
      calls.push(url);
      if(url==='/api/open')return {ok:true,json:async()=>({
        project:{id:1,name:'Personal',notes:'',source:'',minutes:''},projects:[],history:[]})};
      if(url==='/api/owner')return {ok:true,json:async()=>({owner:{name:'',about:''}})};
      if(url==='/api/agenda')return {ok:true,json:async()=>({agenda:[],scope:'today'})};
      if(url==='/api/diagnostic')return {ok:!!diagnostic,json:async()=>diagnostic||{error:'Fallo',code:'INTERNAL'}};
      throw Error('Solicitud inesperada');
    }
  };
  vm.runInNewContext(script,env);
  assert.equal(items.pull.hidden,true);
  await new Promise(resolve=>setImmediate(resolve));
  // Al abrir: el proyecto, quién eres, los ajustes y el diagnóstico. Los
  // ajustes van en paralelo, así que se comprueba QUÉ se pide y que el
  // diagnóstico va después, no en qué orden llegan entre ellos.
  assert.deepEqual(calls.slice(0,2),['/api/open','/api/owner']);
  const before=calls.slice(0,calls.indexOf('/api/diagnostic'));
  for(const route of ['/api/outside','/api/voice_tools'])
    assert.ok(before.includes(route),'no se leyó '+route+' al abrir');
  assert.ok(calls.includes('/api/diagnostic'),'no se pidió el diagnóstico');
  // El saludo con lo de hoy solo se pide si el arranque fue bien: si el diagnóstico
  // falla, el aviso de error tiene que quedarse en pantalla, no taparlo la agenda.
  assert.equal(calls.includes('/api/agenda'),!!diagnostic);
  assert.equal(items.refresh.disabled,false);
  return items;
}
const online={host:'Equipo simulado',online:true,cpu:'CPU',ram:'24 GB',gpu:'Sin lectura',
  disk:{},audio:true,path:'temporal',models:['qwen3:8b'],warnings:['DIAG_GPU']};

test('Una GPU sin lectura permite usar Qwen y probar Whisper',async()=>{
  const ui=await openDevice(online);
  assert.equal(ui.pull.hidden,true);
  assert.match(ui.modelStatus.textContent,/Qwen3 8B local/);
  assert.equal(ui.probeVoice.disabled,false);
  assert.match(ui.hardwareStatus.textContent,/GPU/);
  assert.equal(ui.report.disabled,false);
});
test('Un fallo de diagnóstico no ofrece descargar un modelo',async()=>{
  const ui=await openDevice(null);
  assert.equal(ui.pull.hidden,true);
  assert.equal(ui.report.disabled,true);
  assert.match(ui.notice.textContent,/INTERNAL/);
  assert.equal(ui.probeVoice.disabled,false);
});
test('La descarga solo aparece si se confirma que falta el modelo',async()=>{
  const offline=await openDevice({...online,models:[],online:false,model_error:'MODEL_OFFLINE'});
  assert.equal(offline.pull.hidden,true);
  const empty=await openDevice({...online,models:[]});
  assert.equal(empty.pull.hidden,false);
});
