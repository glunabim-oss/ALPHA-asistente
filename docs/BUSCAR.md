# Buscar en todo

Buscar existía, pero solo como comando dentro del chat: `/busca VEX-03`, o dicho en voz
alta. Con notas, actas, reuniones guardadas, documentos, pendientes y lo conversado
dentro, eso ya no bastaba: cuando no es una conversación, uno quiere una caja de
búsqueda, no acordarse de un comando.

Está en **Memoria · Buscar en todo**, y mira en todos los proyectos.

## Lo que se ve

Cada pasaje dice de dónde sale: el proyecto, el origen —las notas, el acta, la reunión
«Semanal de obra», el documento «ESPEC_VEX-03.docx», lo pendiente, lo que dijiste— y
cuándo.

**Lo buscado se ilumina donde está.** Se compara sin tildes y en minúsculas, así que
«vex 03» ilumina «VEX-03», y el guion se queda en medio: lo que se ve es lo que
escribiste, no una versión limpiada.

**Un pasaje de otro proyecto trae su botón** para ir allí. Encontrar algo y no poder
llegar a ello no sirve de nada.

Devuelve como mucho 24 pasajes, y lo dice cuando hay más.

## Una cosa que no se ve

El marcado **se arma con nodos de texto, nunca con HTML**. Lo que se ilumina es texto
tuyo: una nota que diga `<b>F7</b>` tiene que verse así, no convertirse en una etiqueta.
Hay una prueba de eso.

Y el aplanado del cliente **conserva la longitud** del texto. Si no, la marca caería
desplazada: «presión» tiene siete letras antes y después de quitarle la tilde, y de eso
depende que se ilumine la palabra y no la de al lado. También hay prueba.

## Un tropiezo

La función del marcado se llamaba `marked`, y `marked` ya existía en la interfaz: es la
que recoge las propuestas marcadas de un acta. Declararla otra vez la habría sustituido
en silencio y habría roto esa pantalla sin que ninguna prueba lo notara. Se llama
`highlighted`, y ahora hay una comprobación que falla si dos funciones de la interfaz
comparten nombre.
