'use strict';
// node --test tests/voice.test.js. Sin navegador, servidor ni micrófono real.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');

function load(OfflineAudioContext){
  const js=fs.readFileSync(path.join(__dirname,'../ui/voice.js'),'utf8');
  return vm.runInNewContext(js+'\nAlphaVoice;', {OfflineAudioContext,Blob});
}

test('El audio estéreo produce PCM mono a 16 kHz con signo y longitud correctos',async()=>{
  class Context {
    constructor(channels,length,rate){
      assert.equal(rate,16000);
    }
    async decodeAudioData(){
      const buffers=[Float32Array.of(-1,1,1,0.5),Float32Array.of(-1,1,-1,0.5)];
      return {sampleRate:16000,length:4,numberOfChannels:2,getChannelData:i=>buffers[i]};
    }
  }
  const result=await load(Context).prepare(new Blob(['contenido sintético']));
  assert.equal(result.type,'audio/wav');
  const bytes=Buffer.from(await result.arrayBuffer());
  assert.equal(bytes.toString('ascii',0,4),'RIFF');
  assert.equal(bytes.readUInt32LE(4),bytes.length-8);
  assert.equal(bytes.toString('ascii',8,12),'WAVE');
  assert.equal(bytes.readUInt16LE(20),1);
  assert.equal(bytes.readUInt16LE(22),1);
  assert.equal(bytes.readUInt32LE(24),16000);
  assert.equal(bytes.readUInt16LE(34),16);
  assert.equal(bytes.readUInt32LE(40),8);
  assert.deepEqual([44,46,48,50].map(offset=>bytes.readInt16LE(offset)),[-32768,32767,0,16384]);
});

test('Se conserva el contenedor original si el navegador no puede leerlo',async()=>{
  const clip=new Blob(['synthetic'],{type:'audio/webm'});
  class Unsupported{async decodeAudioData(){throw Error('Formato no admitido')}}
  assert.equal(await load(Unsupported).prepare(clip),clip);
  assert.equal(await load(undefined).prepare(clip),clip);
});

test('Los elementos usados por el cliente existen una sola vez y se carga primero la voz',()=>{
  const html=fs.readFileSync(path.join(__dirname,'../ui/index.html'),'utf8');
  const js=fs.readFileSync(path.join(__dirname,'../ui/alpha.js'),'utf8');
  const ids=Array.from(html.matchAll(/\bid="([^"]+)"/g),m=>m[1]);
  assert.equal(new Set(ids).size,ids.length);
  for(const [,id] of js.matchAll(/\$\('([^']+)'\)/g))assert.ok(ids.includes(id),id);
  assert.ok(html.includes('src="/voice.js"') && html.indexOf('src="/voice.js"')<html.indexOf('src="/alpha.js"'));
});
