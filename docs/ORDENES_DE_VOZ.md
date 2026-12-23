# Lo que ALPHA hace cuando se lo dices

Hasta ahora ALPHA conversaba: oía, respondía y leía la respuesta. Ahora, además,
**ejecuta un puñado de órdenes**. Sigue siendo la misma conversación por voz; lo
que cambia es que algunas frases hacen algo en el proyecto abierto.

## Las órdenes que reconoce

| Dices algo como | ALPHA hace | En la conversación aparece |
| --- | --- | --- |
| «cuál es la velocidad de un ducto de 1395 metros cúbicos por hora y 300 por 300» | Calcula y contesta hablando | `cálculo` |
| «apunta que hay que revisar el VEX-03 el lunes» | Guarda la nota en el proyecto abierto | `nota guardada` |
| «léeme las notas» | Lee las últimas ocho en voz alta | `notas` |
| «en qué proyecto estoy» | Dice cuál está abierto y cuáles hay | `proyecto` |
| «abre el proyecto Torre Norte» | Cambia de proyecto | `proyecto` |
| «borra la conversación», «ciérrate» | No lo hace y lo explica | `no lo hago dictado` |

Cualquier otra cosa es conversación y la responde el modelo, como antes.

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

En Linux, con un navegador real y motores simulados: cinco órdenes dictadas
seguidas, sin tocar un botón, ejecutadas las cinco sin que ninguna llegara al
modelo; la nota apareció en el proyecto y en la caja de Memoria; escribir a mano
después de dictar una nota se guardó sin conflicto y sobrevivió a una recarga; y
la bitácora quedó con `ACT_DUCT`, `ACT_NOTE`, `ACT_NOTES`, `ACT_PROJECT` y
`ACT_REFUSED`, sin una palabra de lo dicho.

**Falta MOONBIM**: con Whisper de verdad, una orden puede llegar con las palabras
cambiadas. Lo que hay que mirar allí es cuántas veces se reconoce bien una orden
dictada en voz alta, y si los números sobreviven a la transcripción.
