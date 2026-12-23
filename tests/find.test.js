// El marcado de lo encontrado se arma con nodos, nunca con HTML: lo que se ilumina
// es texto de la persona, y un «<b>» suyo tiene que verse, no ejecutarse.
const {test}=require('node:test');
const assert=require('node:assert');
const fs=require('fs');
const vm=require('node:vm');

function load(){
  // Solo las dos funciones del marcado: el resto del archivo necesita un DOM entero.
  const src=fs.readFileSync(__dirname+'/../ui/alpha.js','utf8');
  const from=src.indexOf('function flatten(');
  const to=src.indexOf('function findView(');
  const {JSDOM}=lightDom();
  const context={document:JSDOM};
  vm.runInNewContext(src.slice(from,to)+';this.highlighted=highlighted;this.flatten=flatten;',context);
  return context;
}
function lightDom(){
  // Un documento mínimo: nodos de texto, elementos y fragmentos.
  function node(text){return {nodeValue:text,children:[],get text(){return text}}}
  return {JSDOM:{
    createTextNode:text=>({kind:'text',value:text}),
    createElement:name=>({kind:name,children:[],set textContent(v){this.value=v},
      get textContent(){return this.value}}),
    createDocumentFragment:()=>({kind:'fragment',parts:[],
      append(...items){this.parts.push(...items)}}),
  }};
}
function plain(fragment){
  return fragment.parts.map(p=>p.kind==='text'?p.value:'['+p.value+']').join('');
}

test('ilumina lo buscado donde está, sin tildes ni signos', ()=>{
  const {highlighted}=load();
  // El guion se queda entre las dos marcas: lo que se ilumina es lo que escribiste.
  assert.equal(plain(highlighted('Revisar el VEX-03 el lunes','vex 03')),
    'Revisar el [VEX]-[03] el lunes');
  assert.equal(plain(highlighted('La presión del conducto','presion')),
    'La [presión] del conducto');
});

test('lo que no está no se ilumina', ()=>{
  const {highlighted}=load();
  assert.equal(plain(highlighted('Revisar el VEX-03','bovone')),'Revisar el VEX-03');
});

test('las marcas son nodos, así que el texto de la persona nunca es HTML', ()=>{
  const {highlighted}=load();
  const out=highlighted('Usa <b>F7</b> y & nada más','f7');
  // El «<b>» viaja como texto dentro de un nodo, no como etiqueta.
  assert.ok(out.parts.some(p=>p.kind==='text'&&p.value.includes('<b>')));
  assert.ok(out.parts.some(p=>p.kind==='mark'&&p.textContent==='F7'));
});

test('dos palabras que se solapan no parten el texto', ()=>{
  const {highlighted}=load();
  const out=plain(highlighted('filtros F7','filtros filtro'));
  assert.equal(out,'[filtros] F7');
});

test('aplanar no cambia la longitud, o la marca caería desplazada', ()=>{
  const {flatten}=load();
  for(const text of ['presión','mañana','VEX-03','Señal áéíóú ÑÇ','sin tildes']){
    assert.equal(flatten(text).length,text.length,text);
  }
});

test('la hora de un turno recien dicho se ve como la de uno guardado', () => {
  // El servidor sella "%d/%m %H:%M". Si el cliente pone otra cosa, el mismo
  // mensaje cambia de forma al recargar, delante de ti.
  const src=fs.readFileSync(__dirname+'/../ui/alpha.js','utf8');
  const from=src.indexOf('function clock(){');
  const body=src.slice(from, src.indexOf('\n}', from)+2);
  const clock=vm.runInNewContext(body+'; clock');
  assert.match(clock(), /^\d\d\/\d\d \d\d:\d\d$/);
});
