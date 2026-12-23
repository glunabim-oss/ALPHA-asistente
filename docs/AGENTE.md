# El bucle de agente

Hasta ahora una frase se comparaba contra una lista cerrada de reglas y
disparaba **una** acción. El modelo solo redactaba la respuesta: no elegía nada.

Eso era lo correcto mientras todas las herramientas escribían en la libreta de
ALPHA y nada más. Dejó de serlo el día que una empezó a **abrir cosas del PC**.

Ahora el modelo elige qué herramienta llamar y **encadena**: ve el resultado de
cada una antes de pedir la siguiente. Lo que **no** decide es si se ejecuta.

## Los cuatro niveles

El nivel vive en el catálogo (`motor/agent.py`), no en el modelo, y no se puede
cambiar desde fuera.

| nivel | qué hace | qué pasa |
|---|---|---|
| `mirar` | lee lo que ya tienes guardado | va sola |
| `abrir` | abre algo que ya está en el PC | va sola |
| `escribir` | escribe en la libreta, y se deshace | va sola |
| `pedir` | **no se puede deshacer** | **se para y te pregunta** |

Hoy son trece: `buscar`, `agenda`, `pendientes`, `proyectos`, `ver_pantalla` y
`tiempo` y `wikipedia` en `mirar`; `abrir` y `mandar` en `abrir`; `apuntar` y
`recordar` en `escribir`; y `quitar_pendiente` y `borrar_proyecto` en `pedir`.

**Bloquear la sesión no se le da al modelo**, aunque ALPHA sepa hacerlo. Eso
interrumpe lo que estés haciendo, y lo decide una frase tuya, no un modelo que
ha entendido algo a medias. Hay una prueba que falla si aparece en el catálogo.

**Las dos que salen a internet** (`tiempo`, `wikipedia`) solo están en el
catálogo si tú has encendido el interruptor. Ver `docs/INTERNET.md`.

## Lo que un modelo de 8B no puede hacer

Qwen3 8B se equivoca. El diseño parte de eso:

- **El catálogo es cerrado.** Una herramienta que el modelo se invente recibe
  «No existe esa herramienta» y el bucle sigue. No se adivina a qué se parecía.
- **El nivel no se puede subir desde los argumentos.** Mandar `tier: "escribir"`
  dentro de una llamada a `quitar_pendiente` no cambia nada: el nivel se lee del
  catálogo.
- **Los argumentos se comprueban uno a uno.** Falta uno y se rechaza; los que
  sobran se descartan; un valor anidado (`{"$ne": null}`) se rechaza; y los
  saltos de línea se aplanan, para que no se hagan pasar por una instrucción más.
- **El bucle se rinde a los seis pasos.** Un modelo que nunca contesta no puede
  tener a ALPHA dando vueltas.
- **Una herramienta que falla se le cuenta tal cual**, en vez de rellenar el
  hueco con lo que parezca.

## Es un superconjunto, no un reemplazo

Si el modelo no pide ninguna herramienta, el bucle es **exactamente** una llamada
y una respuesta, igual que antes. El coste extra solo se paga cuando de verdad
quiere usar una.

Los comandos (`/nota`, `/busca`, `/hoy`…) **no pasan por el modelo**: siguen
siendo deterministas. Hay una prueba que lo exige, con el guion del modelo vacío
para que reviente si alguien lo toca.

La búsqueda en lo tuyo se sigue haciendo **antes** de preguntarle, sin que él la
pida. Un 8B es más fiable con los pasajes ya delante que llamando a `buscar`. Las
herramientas son para **actuar y encadenar**, no para buscar.

## Lo que hizo se dice

Una acción silenciosa es una acción que no puedes comprobar. Lo ejecutado va
delante de la respuesta («Apuntado: revisar el VEX-03»), y lo que espera permiso
sale escrito en una caja aparte, con lo que haría y dos botones.

La bitácora recibe un apunte por paso: `agent_step` con un código del tipo
`STEP_OPEN_OK`, `STEP_WRITE_FULL`, `STEP_ASKED_PREGUNTA` o
`STEP_UNKNOWN_NO_EXISTE`. Qué herramienta, de qué nivel y cómo acabó. **Nunca
qué decía.**

`confirm` es la única puerta que ejecuta algo de nivel `pedir`, y solo llega ahí
después de que lo hayas visto escrito y le hayas dado al botón. Comprueba el
nombre contra el catálogo y que el pendiente sea de tu proyecto.

## Dos fallos que encontró probarlo en el navegador

**La pregunta desaparecía al cambiar de pantalla.** El hilo se redibuja desde el
servidor, y la caja de permiso vivía solo en la pantalla: te ibas a Memoria,
volvías, y no había nada. Volverías pensando que ALPHA ya lo hizo. Ahora se
recuerda lo que espera permiso, con su proyecto, y se vuelve a poner al
redibujar.

**Aprobar no se veía.** Al confirmar, el hilo se recarga y la línea con el
resultado se iba con él: dabas a «Hazlo» y la caja desaparecía sin decir nada.
Aprobar algo irreversible y que no pase nada visible es el peor final posible.
Ahora lo hecho queda en pantalla.

## Un paso que falla lo ves tú, no solo el modelo

Al probarlo salió esto: una herramienta falló y el modelo contestó **«Hecho. Lo
he mirado y ya está»**. Contarle el fallo solo al modelo le deja mentir sin
querer, y con un 8B eso pasa.

Ahora el fallo va **delante** de lo que el modelo diga, con sus palabras: «No he
podido: esto solo funciona en Windows.» Y su respuesta se queda detrás, no se
tapa. Lo que el modelo cree que pasó no manda sobre lo que pasó.

## Lo que esto desbloquea

«Mira la pantalla y apunta el error» son **dos pasos que nadie pidió uno a uno**:
mirar y escribir. Comprobado en el navegador, con el apunte guardado y su texto
sacado de la pantalla.

## Hablando todavía no hay bucle

Esto es una asimetría real, y está así a propósito hasta poder medirla.

**Escribiendo**: órdenes (`/nota`, `/hoy`…) → el bucle → el modelo.
**Hablando**: órdenes fijas de `intents` → conversación, **sin herramientas**.

Así que «sube el volumen» o «mira la pantalla» dichos funcionan, porque son
reglas fijas, pero **«mira la pantalla y apunta el error» dicho solo mira**: no
encadena. Encadenando solo funciona escrito.

El motivo es el tiempo. Una vuelta del modelo son unos 690 ms en MOONBIM; tres
vueltas son dos segundos **encima** de los 1,4 s de transcribir. Un turno hablado
pasaría de 2,1 s a cerca de 4 s, y hablando eso se nota mucho más que escribiendo.

La forma de arreglarlo sin pagarlo siempre es la misma que ya usa el camino
escrito: las reglas fijas primero —instantáneas, y cubren lo corriente— y el
bucle **solo cuando ninguna regla reconoció la frase**, que es justo donde hoy
va una conversación a secas. Falta, además, que lo que espera permiso llegue a
la ventana desde la voz.

No está hecho porque no se puede medir desde aquí qué le hace eso a una
conversación hablada, y es el único cambio pendiente que puede empeorarla.

## Lo que falta

Nada de esto se ha ejecutado contra Qwen de verdad. Lo probado es el bucle, los
niveles y la ventana, con un modelo de guion. Cómo de bien pide herramientas un
Qwen3 8B en español es lo siguiente que hay que medir en MOONBIM.
