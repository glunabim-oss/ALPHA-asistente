# Abrir cosas del PC

La primera cosa que ALPHA hace **fuera de sí mismo**. Hasta ahora, todo lo que «hacía»
era escribir en su propia base de datos.

## Lo que entiende

- «Abre Revit», «pon Spotify», «arranca el AutoCAD» — programas instalados.
- «Abre la carpeta de Torre Norte» — la carpeta del proyecto, si la has puesto.
- «Abre aemet.es» — una dirección web.

Por escrito, lo mismo: `/abre Revit`.

## La regla que manda aquí

**ALPHA no ejecuta lo que le dices. Elige entre lo que ya existe.**

Lo que puede abrir se averigua **antes** de oír la frase: los accesos directos del menú
inicio de Windows, las carpetas que tú has asignado a tus proyectos, y una dirección web
solo si lo que dijiste tiene forma de dirección. La frase elige de esa lista; no puede
crear una orden nueva.

Eso significa que una transcripción mala no puede ejecutar nada raro. Si Whisper oye
«formatea el disco», ALPHA busca un programa llamado así, no lo encuentra, y lo dice.

Tres frenos más, cada uno con su prueba:

- **Un trozo de menos de tres letras no abre nada.** «re» coincide con media lista.
- **Si dos programas empatan, no se abre ninguno.** Abrir el equivocado es peor que
  decir que no se encontró.
- **«Abre la carpeta de X» nunca llega a un programa.** Pedir una carpeta y recibir un
  ejecutable sería la peor sorpresa posible.

## La carpeta del proyecto

En Memoria, cada proyecto puede tener su carpeta en el disco. **Se comprueba que exista
al guardarla**: una carpeta inventada daría una orden que falla cada vez que se dice.

La bitácora anota que se puso una carpeta, nunca cuál: dónde están tus obras es tuyo.

## Lo que no puede abrir

Si Windows no puede abrir algo —un acceso directo a un programa desinstalado, una carpeta
en un disco desconectado— ALPHA lo dice con esas palabras. Eso es un caso corriente, no
un fallo del programa.
