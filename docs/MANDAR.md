# Mandar en el PC

Lo que harías con las teclas, dicho en voz alta. Nada de esto necesita modelo,
internet ni dependencias nuevas: son llamadas a Windows.

| lo que dices | qué hace |
|---|---|
| «sube el volumen», «más volumen», «sube la música» | sube un escalón |
| «baja el volumen», «menos volumen» | baja un escalón |
| «quita el sonido», «silencia la música», «mutea» | silencia |
| «pausa», «pausa la música», «dale al play» | pausa o reanuda |
| «siguiente canción», «pasa de canción» | siguiente |
| «canción anterior», «vuelve a la anterior» | anterior |
| «para la música» | para |
| «bloquea el pc», «bloquea la sesión» | bloquea la sesión |
| «haz una captura», «pantallazo» | guarda una captura |

## La regla: ALPHA no ejecuta texto

No hay ninguna orden que pase una cadena a una consola. Cada cosa que ALPHA
sabe hacer es **una función con nombre**, y lo único que llega de la frase es
**cuál** de ellas —elegida de una tabla cerrada— y, como mucho, cuántas veces.

Pulsar una tecla de volumen es exactamente eso: `keybd_event` con el código de
la tecla que tiene tu teclado. No hay una vía especial ni privilegios de más.

La captura la hace PowerShell con un guion escrito entero en el código, al que
**la ruta se le pasa como argumento**, nunca pegada al texto.

Un «sube el volumen» mueve **tres pulsaciones** (un 6%), no una, porque una no
se nota. Y no se puede pedir cien: el tope son diez, así que una orden no puede
dejarlo al máximo de golpe.

## Por qué una orden tiene que ser la frase entera

Al probarlo salió un falso positivo que en esta casa importa: **«sube el
volumen del VEX-03»** se tomaba por subir el sonido. En climatización el volumen
es **caudal de aire**, así que esa frase es una pregunta técnica, no una orden al
equipo.

Ahora una orden del PC solo cuenta si **es** la frase: puede llevar detrás una
cortesía («por favor», «un poco», «ya»), pero nada más. «Sube el volumen del
VEX-03» y «bloquea el pc cuando acabes» vuelven a ser conversación.

## Qué nivel tiene cada una

Volumen, multimedia y captura **van solas**: son reversibles y no tocan tus
datos. Bloquear la sesión también se hace sin preguntar, porque no pierde nada
—no cierra programas ni descarta trabajo—, pero se dice antes de hacerlo.

Apagar o reiniciar el PC **no está**, y es deliberado: eso sí cierra programas
con trabajo sin guardar, y una palabra mal entendida por el micrófono no puede
costarte una hora.

## Un fallo de una letra

`_open` devolvía `"action"` donde todas las demás devuelven `"acted"`. El arnés
lee `"acted"`, así que abrir algo se anotaba en la bitácora como `DONE` en vez
de `ACT_OPEN`, y la ventana no sabía cómo llamarlo. No lo detectaba nada.

Ahora hay dos pruebas que lo impiden: una falla si alguna acción vuelve a usar
`"action"`, y otra falla si la ventana no tiene nombre para algún código.

## Lo que falta

Probarlo en Windows. Aquí está comprobado con un teclado de mentira que verifica
qué códigos se pulsan y cuántas veces, pero `keybd_event`, `LockWorkStation` y la
captura con PowerShell no se han ejecutado nunca en MOONBIM.
