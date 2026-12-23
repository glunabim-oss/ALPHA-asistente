# Quién ocupa la gráfica

Tu RTX 3060 son **12 GB**, y ALPHA mete en ella tres cosas:

| | |
|---|---|
| El modelo que conversa (`qwen3:8b`) | **5,9 GB** |
| El oído (Whisper small) | unos 0,6 GB |
| La voz natural (Chatterbox) | **3,5 GB** |

Son unos 10 GB. Caben en 12, pero **justo**, y encima Windows y el navegador
donde corre ALPHA se llevan lo suyo.

## Por qué está tan llena, y de quién es la culpa

De dos decisiones mías, las dos para que ALPHA fuese rápido:

- **El modelo se queda cargado media hora.** Antes Ollama lo soltaba a los dos
  minutos y cada pregunta costaba 97 segundos de recarga. Con esto, 1,4 s.
- **El oído vive entre frases.** Antes Whisper arrancaba de cero cada vez: de
  1,4 s por transcripción, 1,07 s era preparación. Ahora, 375 ms.

Las dos cambian **memoria de la tarjeta por velocidad**. Es el canje correcto
mientras haya sitio; deja de serlo cuando la voz no cabe.

## Qué hacer

En **Equipo → Quién ocupa la gráfica** ves lo que hay cargado y tienes
**Soltar la gráfica**. Suelta los modelos de Ollama y el oído.

Nada se pierde: **vuelven solos** cuando hagan falta. Lo que cuesta es el
tiempo de volver a cargarlos, y no es igual para los dos:

- El oído vuelve en menos de un segundo. Soltarlo sale casi gratis.
- `qwen3:8b` tarda unos 60 segundos en volver a la tarjeta. Eso se nota, y es
  el precio de hacer sitio.

Por eso el botón no se pulsa solo. Lo pulsas tú cuando quieres el sitio para
otra cosa: instalar la voz, o cargar el modelo de vista.

## Lo que no sé

No tengo una NVIDIA, así que **no he medido cuánta memoria pide la voz de
verdad**. Los 3,5 GB salen del tamaño de sus pesos (3,0 GB en disco) más lo que
suele gastar al generar. Si en MOONBIM pide más, la voz caerá al procesador y
`ALPHA_SPEAK_READY` dirá `cpu`.
