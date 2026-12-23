# La hora, y avisar cuando llega

Un pendiente tenía día pero no hora, y nada avisaba: había que abrir ALPHA y mirar. Una
lista que no te dice nada cuando llega el momento es una lista que acabas no mirando.

## Decir la hora

«Recuérdame llamar a Hidrotec **el viernes a las 10**», «mañana a las 9:30», «el viernes
a las 4 de la tarde», «a las 10 y media». Se entiende en cifras, que es como lo escribe
Whisper al dictar.

**La hora se exige con su preposición**: «a las 3». Sin ella, «comprar **las 3** válvulas»
se habría guardado para las tres de la madrugada, y eso es justo la clase de error que no
se ve hasta que falla.

Una hora imposible —«a las 99»— no es una hora, y el pendiente se queda con el día solo.

**Una hora sin día** quiere decir la próxima vez que sean esas horas: hoy si aún no han
pasado, mañana si ya. Es la única lectura posible de «recuérdame a las diez», y es una
excepción deliberada a la regla de no adivinar. Por eso la respuesta **siempre dice qué
día**: «Pendiente en Personal, mañana a las 10:00».

## El aviso

Mientras ALPHA está abierto, cada medio minuto mira qué ha vencido y lo dice en pantalla.
Tres reglas:

- **Avisa una sola vez.** Se marca al avisar, en la base, así que recargar la ventana no
  repite el aviso.
- **Lo que venció con ALPHA cerrado se avisa al abrir.** No se pierde.
- **Mientras se graba una reunión, no interrumpe.** Lo vencido sigue vencido y se avisa al
  parar. Cortar una reunión por un recordatorio es peor que llegar tarde.

Hablando, además lo dice en voz alta: ALPHA ya tiene la palabra. Callado, no habla solo.

**Solo avisa lo que tiene hora.** Un día entero no es un momento: eso lo dice la agenda al
abrir, no una alarma.

## Bases de versiones anteriores

Esto añade una columna a una tabla que ya existía. `CREATE TABLE IF NOT EXISTS` crea
tablas nuevas pero no toca una que ya está, así que una base de una versión anterior se
habría quedado sin la columna y ALPHA habría fallado al abrirla. Ahora, al arrancar, se
comprueba y se añade lo que falte.

Hay una prueba que crea una base con el esquema viejo, la abre y comprueba que conserva
sus datos y gana la columna. Al escribirla descubrí que una primera versión de esa prueba
no probaba nada: usaba el nombre de archivo equivocado, así que ALPHA creaba una base
nueva en vez de abrir la vieja.
