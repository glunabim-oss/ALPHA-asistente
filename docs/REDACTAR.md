# Redactar

Lo que marcaste con tus propias palabras: **secretaria**. ALPHA sabía redactar
actas y nada más, y un ingeniero escribe a clientes y proveedores todo el día.

## La regla que manda

**ALPHA redacta; tú mandas.** No hay ningún correo conectado, así que no hay
nada con que mandarlo — y eso es a propósito, no una limitación pendiente de
arreglar: una carta mandada no se puede deshacer.

Por eso `redactar` es una herramienta de **mirar** y no de pedir permiso. Lo que
hace es dejar un texto en pantalla. Lo irreversible es mandarlo, y eso ocurre
fuera de ALPHA.

## Qué escribe

| | Cómo |
|---|---|
| **Un correo** | Empieza por «Asunto:», va al grano en la primera frase, firma «Un saludo,» |
| **Una carta** | Formal, para imprimir, sin asunto, firma «Atentamente,» |
| **Una nota interna** | Sin cortesías, frases cortas, lo que hay que hacer en una lista al final |

El tono va en el código, no en lo que le pides: «un correo» y «una carta» no se
parecen, y pedírselo en la misma frase daría siempre lo mismo.

## De dónde salen los datos

De lo tuyo. Se busca primero en lo guardado —apuntes, actas, reuniones,
documentos, lo conversado, de todos los proyectos— y se le dan los pasajes que
el encargo toca, con su origen. **Debajo del borrador se ven tal cual están**,
en el mismo desplegable que lleva una respuesta del asistente.

Eso no es adorno. Con un modelo de 8B es la única forma de saber si el texto
sale de ahí o se lo inventó.

Y si no hay nada guardado sobre el asunto, **se le dice expresamente**: sin
datos, un modelo tiende a rellenar con cifras plausibles, que es el peor caso
posible — una cifra inventada dentro de una carta tiene cara de dato. Donde
falte algo escribe `[por definir]`.

## Lo que se limpia

Un modelo cuela un preámbulo («Aquí tienes el correo:») y negritas de markdown
por mucho que se le diga que no. Las dos cosas se quitan antes de enseñarlo.

## Hablando también

«Escribe un correo a Bovone pidiendo la fecha de entrega de los filtros» va por
el bucle, y ALPHA contesta que te lo ha dejado en Redactar. **Y está de
verdad**: el borrador se guarda, así que la pantalla lo tiene aunque cambies de
pantalla o recargues.

## Lo que corriges es lo bueno

El texto de la pantalla se guarda según lo escribes. Sin eso, recargar la
ventana devolvía el del modelo y se perdía tu trabajo — lo encontró probarlo en
un navegador, no las pruebas. El Word que descargas lleva **lo que tienes
delante**, no lo que salió del modelo.

## Lo que falta por saber

Si un Qwen de 8B redacta un correo decente en español. Aquí está probado contra
un modelo de mentira, así que lo comprobado es la tubería —los datos llegan, el
preámbulo se cae, lo corregido se guarda, el Word sale—, no la calidad de la
prosa. Esa la juzgas tú a la primera que leas.
