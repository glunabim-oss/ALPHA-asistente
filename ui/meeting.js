'use strict';
// Grabar una reunión entera. No toca el micrófono ni la red: recibe esas piezas y
// las ordena, de modo que una reunión de una hora se puede probar en milisegundos.
//
// Se graba por tramos porque una hora de audio no se transcribe de una sentada: así
// la transcripción va apareciendo mientras la reunión ocurre. Los tramos se solapan
// un poco a propósito. Entre parar un grabador y arrancar el siguiente se pierde
// audio, y perder una frase de un acuerdo es mucho peor que oírla dos veces.
const AlphaMeeting=(()=>{
  const SEGMENT=120000;   // cada tramo, en ms
  const OVERLAP=1500;     // lo que se solapan dos tramos seguidos
  const BACKLOG=3;        // tramos esperando que ya son un aviso
  const RETRY=4000;       // lo que se espera si el equipo está ocupado

  // [hh:mm:ss] desde que empezó la reunión. El acta ya sabe leer estas marcas.
  function stamp(ms){
    const whole=Math.max(0,Math.floor(ms/1000));
    const two=n=>String(n).padStart(2,'0');
    return `[${two(Math.floor(whole/3600))}:${two(Math.floor(whole/60)%60)}:${two(whole%60)}]`;
  }

  // env: open, record, close, transcribe, write, state, fail, now, wait, segment, overlap
  function recording(env){
    const segment=env.segment??SEGMENT, overlap=env.overlap??OVERLAP;
    const retry=env.retry??RETRY;
    let live=false, started=0, queue=[], draining=null, loop=null, pieces=0, done=0;

    const sleep=ms=>new Promise(go=>env.wait(go,ms));
    const say=()=>env.state({live,recorded:live?env.now()-started:0,
                            pending:queue.length+(draining?1:0),pieces,done});

    // Se devuelve la tanda en curso, para que parar pueda esperarla: si no, «listo»
    // llegaría con un tramo todavía transcribiéndose y faltaría una línea del acta.
    function drain(){
      if(!draining)draining=sweep().finally(()=>{draining=null;say()});
      return draining;
    }

    async function sweep(){
      while(queue.length){
        const next=queue[0];
        try{
          const text=(await env.transcribe(next.clip)).trim();
          queue.shift();
          done++;
          // Un tramo sin palabras no escribe nada: un silencio no es una línea.
          if(text)env.write(`${stamp(next.at)} ${text}`);
        }catch(e){
          if(e.code==='BUSY'){await sleep(retry);continue}
          queue.shift();
          env.fail(e,stamp(next.at));
        }
        say();
      }
    }

    async function segments(){
      while(live){
        const at=env.now()-started;
        let clip;
        try{
          clip=await env.record(() => live, segment, overlap);
        }catch(e){
          live=false;env.fail(e,stamp(at));break;
        }
        if(clip&&clip.size!==0){
          pieces++;
          queue.push({clip,at});
          if(queue.length>=BACKLOG)env.state({live,recorded:env.now()-started,
            pending:queue.length+(draining?1:0),pieces,done,slow:true});
          drain();
        }
      }
    }

    return {
      async start(){
        if(live)return;
        await env.open();
        live=true;started=env.now();queue=[];pieces=0;done=0;
        say();
        loop=segments();
      },
      async stop(){
        // Parar deja de grabar, pero lo ya grabado se transcribe hasta el final.
        live=false;
        env.close();
        say();
        // Soltar el micrófono cierra el tramo a medias, y ese tramo tiene lo último
        // que se dijo. Hay que esperarlo antes de dar la reunión por transcrita, o
        // la cuenta sale mal y la última línea aparece cuando ya nadie mira.
        if(loop)await loop;
        loop=null;
        await drain();
        return {pieces,done,lost:pieces-done};
      },
      // Para que la pantalla pueda refrescar el tiempo grabado sin llevar su propia
      // cuenta: quien sabe cuánto lleva la reunión es esto, no la pantalla.
      refresh(){say()},
      get live(){return live},
      get pending(){return queue.length+(draining?1:0)}
    };
  }

  return Object.freeze({recording,stamp,SEGMENT,OVERLAP,BACKLOG});
})();
if(typeof module!=='undefined')module.exports=AlphaMeeting;
