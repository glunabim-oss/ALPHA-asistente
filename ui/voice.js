'use strict';
// La decodificación del navegador remuestrea a 16 kHz. El WAV PCM evita que el
// dictado dependa de los códecs de la instalación de Python.
const AlphaVoice=(()=>{
  const rate=16000;
  function wav(audio){
    const size=audio.length*2;
    const bytes=new ArrayBuffer(44+size);
    const view=new DataView(bytes);
    const tag=(offset,text)=>{
      for(let i=0;i<text.length;i++)view.setUint8(offset+i,text.charCodeAt(i));
    };
    tag(0,'RIFF');view.setUint32(4,36+size,true);tag(8,'WAVE');tag(12,'fmt ');
    view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);
    view.setUint32(24,rate,true);view.setUint32(28,rate*2,true);
    view.setUint16(32,2,true);view.setUint16(34,16,true);
    tag(36,'data');view.setUint32(40,size,true);
    const channels=Array.from({length:audio.numberOfChannels},(_,c)=>audio.getChannelData(c));
    for(let i=0;i<audio.length;i++){
      let sum=0;
      for(const channel of channels)sum+=channel[i];
      const x=Math.max(-1,Math.min(1,sum/channels.length));
      view.setInt16(44+2*i,Math.round(x*(x<0?32768:32767)),true);
    }
    return new Blob([bytes],{type:'audio/wav'});
  }
  async function prepare(clip){
    try{
      const context=new OfflineAudioContext(1,1,rate);
      const audio=await context.decodeAudioData(await clip.arrayBuffer());
      if(audio.sampleRate===rate && audio.length)return wav(audio);
    }catch{
      // Si el navegador no admite su contenedor, el motor conserva la vía PyAV.
    }
    return clip;
  }
  return Object.freeze({prepare});
})();
