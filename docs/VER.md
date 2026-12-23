# Que ALPHA vea tu pantalla

«Mira la pantalla y dime qué error pone». ALPHA hace una captura y la mira un
segundo modelo, **en este PC**.

| lo que dices | qué hace |
|---|---|
| «qué hay en mi pantalla», «qué ves», «mira la pantalla» | la describe |
| «mira la pantalla y dime qué error pone» | contesta a eso |
| «haz una captura», «pantallazo» | solo la guarda, sin mirarla |

Las dos últimas son cosas distintas a propósito: una captura para guardarla no
tiene por qué pasar por un modelo.

## La imagen no sale de aquí

Va a Ollama, en `127.0.0.1`, igual que todo lo que ALPHA le pregunta. No pasa
por el interruptor de internet porque no lo necesita: no hay internet de por
medio.

La captura se guarda en tu disco, con la obra si el proyecto tiene carpeta, y
**se queda aunque el modelo falle**: la pediste tú, y vale por sí sola. Hay una
prueba de eso.

## Hace falta un segundo modelo

`qwen2.5vl:7b`, unos 6 GB. Va aparte de los de conversar, y no entra en la lista
de modelos para hablar: ofrecerlo para eso sería confundir. Se descarga en
**Equipo · Que ALPHA vea tu pantalla**, y mientras no esté, ALPHA lo dice y
nombra dónde se instala.

Si no lo quieres, no instales nada. El resto de ALPHA funciona igual.

En una 3060 de 12 GB cabe junto a Qwen3 8B, pero los dos cargados a la vez
aprietan: espera que la primera mirada tarde más, porque hay que cargarlo.

## Dos cuidados que no se ven

**Siempre se le exige español y no inventar.** Un modelo de vista rellena huecos
con lo que parece: si no distingue un número, se lo inventa plausible. No lo
arregla del todo —eso no tiene arreglo—, pero el aviso ayuda y la respuesta la
lees tú.

**«Mira la pantalla Y dime qué error pone»:** la «y» sobra en la pregunta que
llega al modelo. Se quita, igual que «e» y «a ver».

## Lo que falta

Esto no se ha ejecutado nunca contra un modelo de vista de verdad. Lo probado
es la cadena —captura, bytes al modelo, respuesta, y qué pasa si falla— con un
modelo de mentira. Lo que no sé es **cuánto tarda** ni **si qwen2.5vl acierta
leyendo un diálogo de Windows en español**, que es justo para lo que lo querrías.

Ese es el siguiente número que hay que medir en MOONBIM, después del de la voz.
