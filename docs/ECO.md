# El eco: por qué ALPHA repetía tu frase

> Tú: Hola, hola, ¿me escuchas?
> ALPHA: Hola, hola, ¿me escuchas?

## La causa

Mía, y de una línea. `Conversation._context()` arma la conversación así:

```
Conversación hasta ahora:
Tú: Hola, hola, ¿me escuchas?
ALPHA:
```

Eso es un **prompt de autocompletar**: un texto a medias que el modelo termina.
Funcionaba, porque iba a `complete()`, que es justo eso.

Cuando le puse el bucle a la voz, ese mismo texto pasó a entrar **en una API de
chat**, como un único mensaje de rol `user`. Un modelo de chat que recibe una
transcripción acabada en `ALPHA:` hace lo que le pide la forma: **continúa la
transcripción**. Y lo más barato de continuar es repetir lo último.

## El arreglo

La conversación va como turnos de verdad:

```python
for who, what in history:
    talk.append({"role": "user" if who == "Tú" else "assistant", "content": what})
talk.append({"role": "user", "content": heard})
```

Roles antes: `['system', 'user']` con la transcripción dentro.
Roles ahora: `['system', 'user', 'assistant', 'user']`.

## Lo segundo que se veía en la misma captura

> ALPHA: La conversación que mencionas está registrada en el proyecto
> "Personal". En "lo que dijiste" del 23/12 02:37, escribiste...

Eso no era un fallo del modelo: **estaba obedeciendo**. El texto que acompaña a
los pasajes decía literalmente «di de dónde lo sacas: el proyecto y el origen».

Escrito está bien, y la ventana enseña los pasajes debajo. **Dicho en voz alta
es un volcado**, no una respuesta. Hablando ahora se le pide lo contrario, y
además los turnos ya conversados no se le pasan como dato: están en la
conversación, y repetirlos invita a recitarlos.

## Cómo se evita que vuelva

Una prueba recorre todos los mensajes que salen hacia el modelo y falla si
alguno acaba en `ALPHA:` o contiene «Conversación hasta ahora:». Y el modelo de
mentira del banco de pruebas **hace eco a propósito** si recibe una
transcripción, así que el fallo saltaría en el navegador, no solo en una prueba.
