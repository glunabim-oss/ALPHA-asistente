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

Hoy son nueve herramientas: `buscar`, `agenda`, `pendientes`, `proyectos`,
`abrir`, `apuntar`, `recordar`, `quitar_pendiente` y `borrar_proyecto`. Las dos
últimas son las de nivel `pedir`.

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

## Lo que falta

Nada de esto se ha ejecutado contra Qwen de verdad. Lo probado es el bucle, los
niveles y la ventana, con un modelo de guion. Cómo de bien pide herramientas un
Qwen3 8B en español es lo siguiente que hay que medir en MOONBIM.
