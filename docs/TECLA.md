# La tecla que llama a ALPHA

Hasta ahora ALPHA era **una ventana que abrías**. Esto es lo que separa un
asistente de un programa: lo llamas con Revit delante, sin soltar el ratón.

Pulsas **Ctrl + Alt + Espacio** y ALPHA viene al frente, escuchando.

## Qué pasa al pulsarla

1. Se trae la ventana de ALPHA al frente (eso ya sabía hacerlo: es lo mismo que
   hace cuando abres ALPHA dos veces).
2. Se deja dicho que la llamaste.
3. La ventana lo recoge y abre la conversación sola.

## Lo que no hace

- **No registra cualquier tecla.** La combinación sale de una tabla cerrada de
  cuatro. Registrar un texto libre es pedirle a Windows que secuestre, por
  ejemplo, Ctrl+C para todo el sistema.
- **No te interrumpe.** Si ya estás conversando o grabando una reunión, la
  pulsación no corta nada: ya te está atendiendo.
- **No dispara mil veces** si la mantienes pulsada (`MOD_NOREPEAT`).
- **No finge fuera de Windows.** Dice que no se pudo y ALPHA funciona igual, solo
  que hay que buscar la ventana.
- **No la coge si otro programa la tiene.** Eso es lo normal, no un fallo: se
  dice y eliges otra en Equipo.

## Por qué el sondeo no se audita

La ventana pregunta cada segundo y medio si la llamaste. Ese sondeo es la única
ruta **callada** de ALPHA: no deja rastro en la caja negra.

El motivo no es ahorrar: la caja negra existe para recordar **lo que ALPHA
hizo**, y un sondeo que contesta «nada» no hizo nada. Auditarlo serían unos
57.000 eventos al día, y la medición de Equipo diría que ALPHA se pasa el día
preguntándose si la han llamado.

Lo que sí queda registrado es **la pulsación**, en el momento en que ocurre y
por quien la causó. Hay una prueba de que `called` es la única ruta callada: una
de más sería un hueco en la caja negra.

## Lo que no sé

**No he podido probar la tecla en Windows.** `RegisterHotKey` y el bucle de
mensajes son las dos únicas piezas que no se pueden ejercitar desde Linux. Lo
que sí está probado, y en un navegador de verdad: que al llegar la llamada ALPHA
abre la conversación, que pulsarla otra vez mientras escucha no corta nada, y
que el sondeo no deja rastro.

Y una cosa que razoné pero no pude medir: **Chromium frena los temporizadores de
una ventana que está en segundo plano**, a veces a uno por minuto. Eso dejaría
la tecla muerta justo en el caso para el que existe. Funciona porque la ventana
se trae al frente **antes** de dejar dicho que la llamaste: al estar visible, el
temporizador vuelve a su ritmo y el sondeo la recoge enseguida. Si en MOONBIM
tarda varios segundos en reaccionar, es esto, y se arregla.
