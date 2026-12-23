# ALPHA · Conversación por voz

**23 de diciembre de 2026 · Estado de la función · Hito R01**

Hablar con ALPHA y oír su respuesta, sin escribir ni pulsar nada entre frases. Este documento dice qué funciona hoy, cómo está hecho y qué falta. Sigue el orden de construcción del [plan R01](ROADMAP.md).

## 1. Lo que hace

Se pulsa **Conversar** una vez. ALPHA pide el micrófono, escucha, detecta el final de la frase por el silencio, transcribe con Whisper, responde con Qwen, lee la respuesta con la voz local en español de Windows y vuelve a escuchar. Durante la conversación aparecen tres mandos más:

| Mando | Qué hace |
| --- | --- |
| **Pausar** y **Reanudar** | Silencia el micrófono sin terminar la conversación. Si ALPHA estaba hablando, se calla. El contexto se conserva. |
| **Saltar respuesta** | Corta la lectura y vuelve a escucharte en el acto, sin pausar. Solo se puede pulsar mientras ALPHA habla. |
| **Colgar** | Termina, suelta el micrófono y olvida el contexto. |

**Cerrar ALPHA** funciona en plena conversación: cuelga primero y espera a que el turno en curso termine antes de detener el servicio.

| Pieza | Dónde | Responsabilidad |
| --- | --- | --- |
| Turno de palabra | `ui/talk.js` | Ordena escuchar, transcribir, pensar y hablar. No toca el micrófono ni la red. |
| Micrófono y voz | `ui/alpha.js` | Captura, mide el volumen, reproduce y suelta los dispositivos. |
| Sesión y contexto | `motor/conversation.py` | Una sola sesión activa, un solo turno válido, contexto en memoria. |
| Permisos y plazos | `motor/harness.py` | `converse` es tarea pesada; `hush` nunca lo es, para poder colgar mientras ALPHA piensa. |

## 2. Límites deliberados

- **ALPHA sabe el día y con quién habla.** `motor/context.py` añade a las instrucciones la fecha y la hora de este PC, el proyecto abierto y, si se ha escrito en Equipo · Sobre ti, el nombre y una línea de contexto. Sin eso el modelo se inventa la fecha. Los dos campos se guardan en este PC, en una sola línea cada uno —un salto allí podría hacerse pasar por una instrucción más— y no entran en la bitácora. Las instrucciones le dicen además que no suponga cargo, empresa ni lugar.
- **Lo hablado se guarda en el proyecto** desde el 23/12/2026, por decisión del dueño. Antes el contexto vivía en memoria y moría al colgar; ahora queda en la misma tabla que la conversación escrita, aparece en el hilo del Asistente, se puede buscar con `/busca` y se borra con «Borrar historial». La sesión sigue siendo nueva cada vez —el turno vuelve a contar desde uno—, pero arranca sabiendo lo anterior de **ese** proyecto.
- **Una orden dictada no se guarda como conversación.** Su efecto ya está en el proyecto: «apunta que X» deja X en las notas, y guardar además la frase duplicaría lo mismo con dos etiquetas.
- **Lo que se dice no pasa por el intérprete de órdenes de texto.** La voz tiene su propia lista cerrada de órdenes, en `docs/ORDENES_DE_VOZ.md`; lo que no esté en ella se responde hablando, no se ejecuta. Y lo que el modelo conteste nunca se ejecuta.
- **La bitácora no guarda lo hablado.** Registra `dictate`, `converse` y `hush` con fase, código y duración. Ni la transcripción ni la respuesta.
- **Una respuesta tardía se descarta.** Si se cuelga mientras el modelo piensa, ese turno deja de valer y no reabre la sesión, ni en el servidor ni en la pantalla.
- **Mientras ALPHA habla no se graba**, de modo que no se responde a sí mismo. No hay interrupción por voz: para cortarlo se pulsa Colgar.
- **Un turno por vez.** El arnés ya impide dos tareas pesadas a la vez.
- **Un fallo a mitad no tira la conversación.** Si falla la transcripción, el modelo o la lectura, ALPHA dice en qué etapa fue, se queda en pausa y espera a que pulses Reanudar. No reintenta por su cuenta. Solo terminan la sesión los fallos del micrófono, porque sin él no hay nada que seguir.
- **La bitácora acredita si la respuesta llegó a sonar**, con `spoken_done`, `spoken_cut` o `spoken_failed`. Lo informa quien reproduce, no quien responde, así que un turno que se corta o se queda sin confirmar se distingue de uno que se oyó entero.

## 3. Qué está comprobado y qué no

Comprobado en Linux, con un navegador real y motores simulados:

- **Cinco turnos seguidos sin tocar un botón** entre frases, con cinco lecturas en voz alta y ningún mensaje repetido.
- La prueba de contexto de R01 («Luna») dentro de una sesión y su olvido en la siguiente.
- El silencio no genera turnos ni llega al servidor. Colgar mientras el modelo piensa descarta esa respuesta.
- Pausar deja de generar turnos y Reanudar sigue donde estaba; Saltar corta la lectura y vuelve a escuchar sin colgar.
- Un fallo provocado del modelo deja el aviso «Falló al pedir la respuesta», la sesión en pausa, y Reanudar continúa la misma conversación.
- Cerrar ALPHA en plena conversación cierra limpio.
- La bitácora de esa sesión quedó con siete turnos, cinco `spoken_done` y dos `spoken_cut`, sin una sola palabra de lo hablado.

**No comprobado todavía**, porque exige MOONBIM: el micrófono real, la voz de Windows, el eco real de unos altavoces abiertos, el tiempo que tarda Whisper en cada turno y si conviene reutilizar el proceso en lugar de lanzarlo por frase. Ese tiempo es el dato que decide si la conversación resulta fluida, y es la medición V0 que el plan pide hacer primero.

## 4. Ajustes

En `ui/talk.js`: `LEVEL` es el volumen que ya cuenta como voz, `HUSH` el silencio que cierra una frase, `PATIENCE` lo que se espera sin oír nada y `MAX` la frase más larga que se envía entera. En `motor/conversation.py`: `TURNS` son los intercambios que se recuerdan y `TOKENS` el largo máximo de la respuesta, corto a propósito porque se lee en voz alta.
