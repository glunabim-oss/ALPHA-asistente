# Plan de desarrollo de ALPHA

Escrito el 23 de diciembre de 2026, después de que Gabriel dijera que ALPHA
sigue pareciendo «un simple chat básico que toma notas».

## Por qué lo parece

Porque la ventana lo es. ALPHA sabe hacer catorce cosas y **siete no tienen
sitio en la pantalla**: abrir programas, mandar en el PC, mirar la pantalla, el
tiempo, Wikipedia, la agenda y recordar algo con su fecha. Solo existen si se te
ocurre pedirlas hablando.

Lo que se ve al abrir: Conversar, Proyectos, Reuniones, Pendientes, Redactar,
Equipo. Un cuaderno con un chat. **La conclusión es correcta a partir de lo que
se ve.**

Y hay una segunda razón, más de fondo: **ALPHA es reactiva.** La abres,
preguntas, contesta. Todo ocurre dentro de una pregunta. Un asistente vivo se
entera de lo que pasa y hace cosas sin que se lo pidan.

## Lo que hice mal

Dos días en cosas invisibles: pruebas en Windows, caja negra, comprobación,
reescribir el historial, mover el repositorio. Y en fontanería: la voz, el oído,
la gráfica.

Era necesario —la voz sonaba a robot y nada se podía verificar— pero **desde su
silla ALPHA no ha ganado una sola capacidad que se note** desde que entraron las
acciones y el modelo de vista. Eso es lo que está viendo, y tiene razón.

## El plan

### 1. Que se note lo que ya sabe hacer

Las siete capacidades sin sitio. No es cosmética: una capacidad que nadie sabe
que existe no existe.

- Una pantalla de **Equipo** que no sea solo diagnóstico: abrir programas y
  carpetas, el volumen, mirar la pantalla.
- Que al abrir ALPHA se vea **lo que tienes hoy**, no un chat vacío.
- Que «qué sabes hacer» no sea una lista de 23 segundos, sino que se vea.

### 2. Que actúe en vez de contestar

Hoy «escribe un correo a Bovone» deja un borrador en un panel. Un asistente de
verdad **abre tu correo con el borrador puesto**. La distancia entre redactar y
mandar es exactamente la distancia entre un cuaderno y una secretaria.

- El borrador va al cliente de correo, listo para que lo leas y lo mandes.
- «Abre el proyecto» abre la carpeta, no te dice dónde está.
- Lo que se apunta se apunta, sin pasar por un panel.

**ALPHA nunca manda nada.** Deja el correo abierto y escrito; el botón de enviar
lo pulsas tú. Eso no se negocia.

### 3. Que se entere sin que le preguntes

Es lo que separa un chat de un asistente.

- Qué programa tienes delante, qué hora es, qué hay pendiente.
- Mirar la pantalla cuando hace falta, no solo cuando lo pides.
- Que al llamarla con la tecla ya sepa en qué estabas.

### 4. Que trabaje cuando no la miras

Hoy no corre nada fuera de una pregunta.

- La reunión de Teams: escucha, y al terminar tienes el acta, los pendientes con
  sus fechas y el correo de seguimiento escrito. **Sin haber pedido nada.**
- Avisos a su hora, no cuando abres la pantalla de Pendientes.

## Lo primero

**El escenario de la reunión, de punta a punta.** Las piezas están todas
—oído, acta, pendientes, redactar— y lo que falta es que nadie las encadena sin
que se lo pidan. Es el caso donde ALPHA deja de parecer un cuaderno en un solo
paso, y es trabajo real de Gabriel, no una demostración.

No añadir capacidades nuevas hasta que ese escenario funcione entero.
