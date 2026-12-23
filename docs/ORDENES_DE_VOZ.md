# Lo que ALPHA hace cuando se lo dices

Hasta ahora ALPHA conversaba: oía, respondía y leía la respuesta. Ahora, además,
**ejecuta un puñado de órdenes**. Sigue siendo la misma conversación por voz; lo
que cambia es que algunas frases hacen algo en el proyecto abierto.

## Las órdenes que reconoce

| Dices algo como | ALPHA hace | Marca |
| --- | --- | --- |
| «apunta que hay que revisar el VEX-03 el lunes» | Guarda la nota en el proyecto abierto | `nota guardada` |
| «léeme las notas» | Lee las últimas ocho en voz alta | `notas` |
| «qué apunté sobre el VEX-03» · «qué sé de Hidrotec» | Busca en las notas, las actas, lo pendiente y lo conversado de **todos** los proyectos, y dice de dónde sale cada pasaje | `buscado en lo guardado` |
| «recuérdame llamar a Hidrotec el viernes» | Apunta algo por hacer, con fecha si la dijiste | `apuntado como pendiente` |
| «qué tengo pendiente» · «qué tengo que hacer» | Lo lee del proyecto abierto, lo vencido primero | `lo que queda por hacer` |
| «qué tengo para hoy» · «qué tengo esta semana» · «todo lo que tengo pendiente» | Lo mismo pero de **todos** los proyectos, diciendo de cuál es cada cosa | `lo de hoy` |
| «ya hice lo del seguro» · «ya llamé a Hidrotec» | Lo da por hecho, si no hay duda de cuál es | `dado por hecho` |
| «en qué proyecto estoy» · «abre el proyecto Torre Norte» | Lo dice · cambia | `proyecto` |
| «repite eso» | Vuelve a decir lo último | `repetido` |
| «qué puedes hacer» | Enumera esto mismo, hablando | `qué sé hacer` |
| «borra la conversación», «ciérrate» | No lo hace y lo explica | `no lo hago dictado` |

Cualquier otra cosa es conversación y la responde el modelo, como antes.

## Preguntar por lo que ya tienes guardado

Es la orden que convierte a ALPHA en un asistente de lo tuyo y no solo en alguien
con quien hablar. `motor/memory.py` **busca sin modelo**: compara el texto, aplanado
sin tildes ni signos, contra las notas, el acta y los turnos de conversación de cada
proyecto. Decir «vex 03» encuentra «VEX-03».

Cada pasaje dice **en qué proyecto está y de dónde sale** —las notas, el acta, lo que
dijiste, lo que respondió ALPHA, y cuándo—, para que la respuesta se pueda contrastar.
No se parafrasea: se devuelve el texto tal cual se escribió.

Dos cosas que no se buscan, y conviene saberlo:

- **Los comandos no son conversación.** «/nota X» ya dejó X en las notas, y la
  respuesta de «/notas» es un volcado de todas: aparecería en cualquier búsqueda.
- **Una búsqueda no se guarda.** Si quedara en el historial, la siguiente búsqueda
  encontraría los resultados de la anterior y el ruido crecería solo. Por eso la
  respuesta a `/busca` se ve en pantalla pero no sobrevive a una recarga.

**Lo hablado por voz también se busca.** Desde el 23/12/2026 la conversación por voz se
guarda en el proyecto, igual que la escrita, así que lo que dices en voz alta aparece
luego en las búsquedas y en el hilo del Asistente. Lo que no se guarda son las órdenes:
«apunta que X» ya dejó X en las notas.

## Lo que queda por hacer, y sus fechas

Un asistente que no sabe lo que tienes pendiente no es un asistente. `motor/pending.py`
lee la fecha de lo que dices —«hoy», «mañana», «pasado mañana», «el viernes», «el 5 de
enero», «en 3 días», «la semana que viene», «antes del viernes»— y guarda el pendiente en
el proyecto abierto. Aparecen en **Memoria · Lo que queda por hacer**, con un botón «Ya
está», y lo vencido se marca.

La regla que manda, y que está probada una y otra vez: **una fecha nunca se adivina**. Si
lo dicho no encaja con una de las formas reconocidas, el pendiente se guarda sin fecha y
ALPHA lo dice. Inventar un vencimiento es peor que no tener ninguno, porque parece un dato.
De ahí salen dos distinciones que costaron encontrar:

- «Revisar el informe **del lunes pasado**» no vence el lunes que viene: habla del pasado,
  y se guarda sin fecha.
- «Enviar el acta **antes del viernes**» sí es un plazo, y «la reunión **de mañana**»
  también. El «de» solo estorba delante de un día de la semana.

**«Qué tengo pendiente» mira el proyecto abierto; «qué tengo para hoy» mira todos.** Es
una distinción a propósito: trabajando dentro de un proyecto se pregunta por él, pero
«¿qué tengo hoy?» no se pregunta por proyectos. La respuesta de todos dice siempre de
cuál es cada cosa, porque «llamar a Hidrotec» no dice desde dónde hay que llamar. Lo
vencido entra siempre: haber pasado de fecha no lo quita de en medio. Y «esta semana»
termina el domingo, que es lo que significa, no dentro de siete días.

**Al abrir, ALPHA lo dice sin que se lo pidas:** «Gabriel, tienes 2 cosas para hoy, y una
pasada de fecha». Si no hay nada para hoy, no dice nada, y si el arranque falló manda el
aviso del fallo, que no se puede tapar con la agenda.

Darlo por hecho tiene su propio cuidado. «Ya hice lo del seguro» encuentra «pagar el
seguro» comparando las palabras con peso, no la frase entera, porque nadie repite el
pendiente tal cual lo apuntó. Pero **si hay la más mínima duda, pregunta cuál**: cerrar el
que no era deja la tarea de verdad sin volver a aparecer nunca.

## Por qué el modelo no decide esto

El plan R01 prohibía a propósito que la voz ejecutara nada, y la razón era buena:
una frase mal oída no puede acabar haciendo algo que no pediste. Al abrir esa
puerta, la razón sigue en pie y por eso **las órdenes no las elige el modelo**.

- `motor/intents.py` reconoce la orden con **reglas fijas**, legibles de una
  sentada y probadas una por una. No hay modelo en el camino de la decisión.
- `motor/actions.py` la ejecuta sobre las **mismas piezas que usan los botones**.
- Lo que el modelo conteste **nunca se ejecuta**. Si responde «/nota algo», eso
  es texto, no una orden. Hay una prueba que lo vigila.

Consecuencias de haberlo hecho así: ALPHA no entiende una orden dicha de una
forma que no esté en la lista, y lo dice en vez de inventarse algo. Es el
intercambio que elegí: cobertura más estrecha a cambio de que no haya sorpresas.

## Lo que no se acepta dictado

Borrar y cerrar, a propósito. Se hacen con los botones. Una palabra mal oída no
puede llevarse por delante una conversación ni cerrar el programa.

Tampoco **abre un proyecto adivinando**: si el nombre no coincide, enumera los
que hay en lugar de elegir el más parecido. Abrir el proyecto equivocado
mandaría las notas siguientes al sitio equivocado, y eso se nota tarde.

## Dos detalles que importan

- **La nota va al proyecto abierto** en ese momento, y la ventana se pone al día
  sola: verás la nota aparecer en Memoria. Si escribes ahí a mano después, se
  guarda sin chocar con lo dictado.
- **Apuntar no guarda la conversación.** Se guarda la nota, no lo hablado. La
  bitácora anota qué orden se ejecutó (`ACT_NOTE`, `ACT_DUCT`…), nunca su texto.

## Qué está comprobado

En Linux, con un navegador real y motores simulados: varias órdenes dictadas
seguidas, sin tocar un botón, ejecutadas todas sin que ninguna llegara al modelo;
la nota apareció en el proyecto y en la caja de Memoria; escribir a mano después
de dictar una nota se guardó sin conflicto y sobrevivió a una recarga; y la
bitácora quedó con el nombre de cada orden —`ACT_NOTE`, `ACT_NOTES`,
`ACT_REPEAT`, `ACT_HELP`…— sin una palabra de lo dicho.

**Falta MOONBIM**: con Whisper de verdad, una orden puede llegar con las palabras
cambiadas. Lo que hay que mirar allí es cuántas veces se reconoce bien una orden
dictada en voz alta, y si los números sobreviven a la transcripción.
