'use strict';
// El turno de palabra. No toca el micrófono ni la red: recibe esas piezas y las
// ordena, de modo que la conversación se puede probar entera sin hablar.
const AlphaTalk=(()=>{
  const LEVEL=0.018;      // nivel que ya cuenta como voz
  const HUSH=1200;        // silencio que cierra una frase, en ms
  const PATIENCE=20000;   // sin oír nada, se reinicia la escucha
  const MAX=30000;        // frase más larga que se envía de una vez

  // Decide cuándo terminó una frase. Devuelve: oyendo, esperando, frase o nada.
  function phrase(options={}){
    const level=options.level??LEVEL, hush=options.hush??HUSH;
    const patience=options.patience??PATIENCE, max=options.max??MAX;
    let begun=null, spoke=false, quiet=0;
    return function feed(loudness,at){
      if(begun===null)begun=at;
      if(loudness>=level){
        spoke=true;quiet=0;
        return at-begun>=max?'frase':'oyendo';
      }
      if(!spoke)return at-begun>=patience?'nada':'esperando';
      if(!quiet)quiet=at;
      return at-quiet>=hush?'frase':'oyendo';
    };
  }

  // env: open, record, say, hush, api, model, state, heard, answer, fail.
  function conversation(env){
    let token='', live=false, turn=0;
    const mine=()=>turn;
    const valid=n=>live&&n===turn;

    async function start(){
      if(live)return;
      live=true;token='';
      const n=++turn;
      try{await env.open()}
      catch(e){live=false;env.state('reposo');env.fail(e);return}
      while(valid(n)){
        env.state('escuchando');
        let clip;
        try{clip=await env.record(()=>valid(n))}
        catch(e){if(valid(n)){await stop();env.fail(e)}return}
        if(!valid(n))return;
        if(!clip)continue;                       // silencio: se sigue escuchando
        try{
          env.state('transcribiendo');
          const heard=((await env.api('dictate',clip)).text||'').trim();
          if(!valid(n))return;
          if(!heard)continue;
          env.heard(heard);
          env.state('pensando');
          const out=await env.api('converse',{session:token,model:env.model(),heard});
          if(!valid(n))return;                   // colgaron mientras pensaba
          token=out.session;
          env.answer(out.answer);
          env.state('hablando');
          await env.say(out.answer);             // no se graba mientras ALPHA habla
        }catch(e){
          if(!valid(n))return;
          await stop();
          env.fail(e);
          return;
        }
      }
    }

    async function stop(){
      if(!live)return;
      live=false;turn++;
      const ending=token;token='';
      try{env.hush()}catch{}
      env.state('reposo');
      if(ending){try{await env.api('hush',{session:ending})}catch{}}
    }

    return Object.freeze({start,stop,mine,
      get live(){return live},
      get session(){return token}});
  }

  return Object.freeze({phrase,conversation});
})();
