# Lo que ALPHA hace cuando se lo dices

Hasta ahora ALPHA conversaba: oía, respondía y leía la respuesta. Ahora, además,
**ejecuta un puñado de órdenes**. Sigue siendo la misma conversación por voz; lo
que cambia es que algunas frases hacen algo en el proyecto abierto.

## Las órdenes que reconoce

### Conversiones

| Dices algo como | ALPHA hace |
| --- | --- |
| «cuántos metros cúbicos por hora son 500 CFM» | m³/h ↔ CFM ↔ litros por segundo |
| «500 pascales cuántos milímetros de columna de agua son» | Pa ↔ mmca |

También entiende medidas en milímetros, centímetros, metros y pulgadas. ALPHA mira
**qué unidad acompaña a cada número**, no el puesto en que llegó, así que da igual
decir primero la cifra o primero la unidad de destino.

### Proyecto y conversación

| Dices algo como | ALPHA hace | Marca |
| --- | --- | --- |
| «apunta que hay que revisar el VEX-03 el lunes» | Guarda la nota en el proyecto abierto | `nota guardada` |
| «léeme las notas» | Lee las últimas ocho en voz alta | `notas` |
| «en qué proyecto estoy» · «abre el proyecto Torre Norte» | Lo dice · cambia | `proyecto` |
| «repite eso» | Vuelve a decir lo último | `repetido` |
| «qué puedes hacer» | Enumera esto mismo, hablando | `qué sé hacer` |
| «borra la conversación», «ciérrate» | No lo hace y lo explica | `no lo hago dictado` |

Cualquier otra cosa es conversación y la responde el modelo, como antes.

## Por qué el modelo no decide esto

El plan R01 prohibía a propósito que la voz ejecutara nada, y la razón era buena:
una frase mal oída no puede acabar haciendo algo que no pediste. Al abrir esa
puerta, la razón sigue en pie y por eso **las órdenes no las elige el modelo**.

- `motor/intents.py` reconoce la orden con **reglas fijas**, legibles de una
  sentada y probadas una por una. No hay modelo en el camino de la decisión.
- `motor/actions.py` la ejecuta sobre las **mismas piezas que usan los botones**
  y con cuentas deterministas.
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
bitácora quedó con el nombre de cada orden —`ACT_CONVERT`, `ACT_NOTE`,
`ACT_REPEAT`, `ACT_HELP`…— sin una palabra de lo dicho.

**Falta MOONBIM**: con Whisper de verdad, una orden puede llegar con las palabras
cambiadas. Lo que hay que mirar allí es cuántas veces se reconoce bien una orden
dictada en voz alta, y si los números sobreviven a la transcripción.
