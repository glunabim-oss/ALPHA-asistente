# Corregir y quitar

Durante mucho tiempo en ALPHA todo se podía crear y nada deshacer. Se apuntaba un
pendiente, se guardaba una reunión, se creaba un proyecto, y ahí se quedaban. Un
pendiente mal dictado solo salía de la lista **dándolo por hecho sin estarlo**, que es
mentirle a tu propia memoria.

Con un micrófono de verdad esto no es un caso raro: una transcripción falla de vez en
cuando, y «llamar a Hidrotec» sale «llamar a hidro tec».

## Un pendiente

- **Cambiar** lo reescribe entero, **con su fecha en palabras**: «llamar a Hidrotec el
  viernes». La lee la misma regla que al dictarlo, la que no adivina. Escribirlo sin
  fecha también se la quita.
- **Quitar** lo borra. **No es lo mismo que «Ya está»**: lo que se da por hecho se queda
  guardado —existió y se hizo—, mientras que lo quitado desaparece, porque nunca debió
  estar ahí. Se nota al mirar la base de datos, y era justo la distinción que faltaba.

## Una reunión guardada

**Quitar**, en Memoria, con su acta y su transcripción. No se puede deshacer, así que lo
pregunta antes.

## Un proyecto

En **Memoria · Este proyecto**: cambiarle el nombre, que no toca nada de lo suyo, y
borrarlo, que **se lleva todo**: notas, reuniones guardadas, pendientes y lo conversado.
Lo pregunta dos veces, y lo dice con esas palabras.

**El último proyecto no se puede borrar.** ALPHA sin ninguno no sabría dónde escribir la
siguiente nota. Al borrar uno, te deja en el primero que quede.

## La copia de seguridad

Poder borrar pide poder copiar. **Memoria · Copia de seguridad** descarga un zip con
todo lo que ALPHA guarda, de **todos** los proyectos:

- `alpha.db`, la base de datos tal cual. Se saca con la copia propia de SQLite, no
  copiando el archivo: copiarlo a mano mientras hay una escritura a medias da una base
  rota que parece buena hasta que hace falta.
- Un `.md` con lo mismo en texto: notas, pendientes con su fecha, cada reunión guardada
  con su acta y su transcripción, y lo conversado. Se lee con cualquier editor, **sin
  ALPHA y sin SQLite**. Es el que sirve si algún día no tienes el programa.
- `COMO_RESTAURAR.txt`, que dice dónde va el `alpha.db`.

Guárdala fuera de este PC. ALPHA no la sube a ningún sitio ni la manda a ninguna parte:
la descarga y ya.

## Lo que queda registrado

La bitácora anota **qué** se corrigió o se quitó —`fix`, `forget`, `discard`, `remove`—
y nunca **qué decía**. Hay una prueba que corrige un pendiente a «llamar a Bovone», lo
quita, y comprueba que «Bovone» no aparece en ninguna columna de la bitácora.
