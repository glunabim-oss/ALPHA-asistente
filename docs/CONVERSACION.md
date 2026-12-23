# ALPHA · Conversación por voz

**23 de diciembre de 2026 · Estado de la función · Hito R01**

Hablar con ALPHA y oír su respuesta, sin escribir ni pulsar nada entre frases. Este documento dice qué funciona hoy, cómo está hecho y qué falta. Sigue el orden de construcción del [plan R01](ROADMAP.md).

## 1. Lo que hace

Se pulsa **Conversar** una vez. ALPHA pide el micrófono, escucha, detecta el final de la frase por el silencio, transcribe con Whisper, responde con Qwen, lee la respuesta con la voz local en español de Windows y vuelve a escuchar. **Colgar** termina.

| Pieza | Dónde | Responsabilidad |
| --- | --- | --- |
| Turno de palabra | `ui/talk.js` | Ordena escuchar, transcribir, pensar y hablar. No toca el micrófono ni la red. |
| Micrófono y voz | `ui/alpha.js` | Captura, mide el volumen, reproduce y suelta los dispositivos. |
| Sesión y contexto | `motor/conversation.py` | Una sola sesión activa, un solo turno válido, contexto en memoria. |
| Permisos y plazos | `motor/harness.py` | `converse` es tarea pesada; `hush` nunca lo es, para poder colgar mientras ALPHA piensa. |

## 2. Límites deliberados

- **El contexto no se guarda.** Vive en memoria y muere al colgar. Una sesión nueva no recupera la anterior.
- **Lo que se dice no se ejecuta.** La voz no pasa por el intérprete de órdenes ni escribe en los proyectos: decir «/ducto 1395 300 300» se responde, no se calcula. Conectar la voz con las acciones de ALPHA es una decisión posterior, no un descuido.
- **La bitácora no guarda lo hablado.** Registra `dictate`, `converse` y `hush` con fase, código y duración. Ni la transcripción ni la respuesta.
- **Una respuesta tardía se descarta.** Si se cuelga mientras el modelo piensa, ese turno deja de valer y no reabre la sesión, ni en el servidor ni en la pantalla.
- **Mientras ALPHA habla no se graba**, de modo que no se responde a sí mismo. No hay interrupción por voz: para cortarlo se pulsa Colgar.
- **Un turno por vez.** El arnés ya impide dos tareas pesadas a la vez.

## 3. Qué está comprobado y qué no

Comprobado en Linux, con un navegador real y motores simulados: un turno completo sin tocar un botón; la prueba de contexto de R01 («Luna») dentro de una sesión y su olvido en la siguiente; el silencio que no genera turnos; colgar mientras el modelo piensa; y la bitácora sin texto hablado.

**No comprobado todavía**, porque exige MOONBIM: el micrófono real, la voz de Windows, el tiempo que tarda Whisper en cada turno y si conviene reutilizar el proceso en lugar de lanzarlo por frase. Ese tiempo es el dato que decide si la conversación resulta fluida, y es la medición V0 que el plan pide hacer primero.

## 4. Ajustes

En `ui/talk.js`: `LEVEL` es el volumen que ya cuenta como voz, `HUSH` el silencio que cierra una frase, `PATIENCE` lo que se espera sin oír nada y `MAX` la frase más larga que se envía entera. En `motor/conversation.py`: `TURNS` son los intercambios que se recuerdan y `TOKENS` el largo máximo de la respuesta, corto a propósito porque se lee en voz alta.
