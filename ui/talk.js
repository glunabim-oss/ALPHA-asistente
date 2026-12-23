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

  // Fallos que dejan la conversacion sin arreglo posible desde aqui.
  const FATAL=['MIC_UNSUPPORTED','MIC_PERMISSION','MIC_MISSING','MIC_BUSY','MIC_FORMAT',
               'MIC_RECORD','VOICE_SETUP','VOICE_MISSING'];
  // Etapas, para poder decir donde fallo en lugar de solo que fallo.
  const STAGE={transcribiendo:'al transcribir lo que dijiste',
               pensando:'al pedir la respuesta',hablando:'al leer la respuesta'};

  // env: open, record, say, silence, hush, api, model, project, state, heard, answer, fail.
  function conversation(env){
    let token='', live=false, turn=0, paused=false, wake=null;
    const valid=n=>live&&n===turn;

    function rouse(){const go=wake;wake=null;if(go)go()}

    async function held(n){
      while(valid(n)&&paused){
        env.state('pausa');
        await new Promise(resolve=>{wake=resolve});
      }
    }

    async function start(){
      if(live)return;
      live=true;token='';paused=false;
      const n=++turn;
      try{await env.open()}
      catch(e){live=false;env.state('reposo');env.fail(e);return}
      let stage='escuchando';
      while(valid(n)){
        await held(n);
        if(!valid(n))return;
        try{
          stage='escuchando';
          env.state('escuchando');
          const clip=await env.record(()=>valid(n)&&!paused);
          if(!valid(n))return;
          if(!clip)continue;                     // silencio o pausa: no hay turno
          stage='transcribiendo';
          env.state('transcribiendo');
          const heard=((await env.api('dictate',clip)).text||'').trim();
          if(!valid(n))return;
          if(!heard)continue;
          env.heard(heard);
          stage='pensando';
          env.state('pensando');
          const out=await env.api('converse',
            {id:env.project(),session:token,model:env.model(),heard});
          if(!valid(n))return;                   // colgaron mientras pensaba
          token=out.session;
          await env.answer(out.answer,out);      // puede cambiar de proyecto o guardar la nota
          if(!valid(n))return;
          stage='hablando';
          env.state('hablando');
          // No se graba mientras ALPHA habla, asi que no se responde a si mismo.
          const outcome=paused?'corte':await env.say(out.answer);
          if(paused&&outcome==='corte')try{env.silence()}catch{}
          if(!valid(n))return;
          report(token,out.turn,outcome);
        }catch(e){
          if(!valid(n))return;
          if(e&&e.code==='VOICE_STALE')token='';   // la sesion murio: la siguiente sera nueva
          if(FATAL.includes(e&&e.code)||stage==='escuchando'){
            await stop();
            env.fail(e);
            return;
          }
          paused=true;                              // se conserva la sesion y se espera a la persona
          env.fail(e,STAGE[stage]||'');
        }
      }
    }

    // La bitacora quiere saber si la respuesta llego a sonar. Nunca frena el turno.
    function report(session,played,outcome){
      if(!session||!played)return;
      Promise.resolve(env.api('spoken',{session,turn:played,outcome})).catch(()=>{});
    }

    function pause(){
      if(!live||paused)return;
      paused=true;
      try{env.silence()}catch{}
      env.state('pausa');
    }

    function resume(){
      if(!live||!paused)return;
      paused=false;
      rouse();
    }

    // Saltar corta la lectura sin pausar: se vuelve a escuchar enseguida.
    function skip(){
      if(!live||paused)return;
      try{env.silence()}catch{}
    }

    async function stop(){
      if(!live)return;
      live=false;turn++;paused=false;
      rouse();
      const ending=token;token='';
      try{env.hush()}catch{}
      env.state('reposo');
      if(ending){try{await env.api('hush',{session:ending})}catch{}}
    }

    return Object.freeze({start,stop,pause,resume,skip,
      get live(){return live},
      get paused(){return paused},
      get session(){return token}});
  }

  return Object.freeze({phrase,conversation});
})();
