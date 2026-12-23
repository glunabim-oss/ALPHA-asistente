# Documentos del proyecto

Todo lo que ALPHA sabía lo habías escrito tú a mano. Un ingeniero tiene la información
en archivos: una especificación, una hoja de datos, un correo guardado.

Ahora los arrastras a **Memoria · Documentos del proyecto** —o los eliges— y ALPHA los
lee. Desde ese momento entran en lo que mira para responderte y en `/busca`, citados por
su nombre: «el documento «ESPEC_VEX-03.docx»».

No salen de este PC, como todo lo demás. Y el archivo original no se toca: ALPHA guarda
una copia del **texto**, no el archivo.

## Qué lee

- **Texto plano**: .txt, .md, .csv, .log. Se prueba UTF-8 (con o sin BOM) y luego el
  cp1252 de Windows, que es lo que suelta el Bloc de notas en español.
- **Word moderno (.docx)**, que es un zip con el texto en un XML. Se lee en una sola
  pasada, tomando el texto de los `<w:t>` y los saltos de los cierres de párrafo. Quitar
  todas las etiquetas habría traído también los códigos de campo, que no son texto del
  documento.

Como mucho 200.000 caracteres por documento; lo que pase de ahí se corta.

## Qué no lee, y por qué lo dice

**PDF, todavía no.** Podría sacarle algo, pero un PDF mal leído sale como texto
plausible y desordenado, y después entra en las respuestas **como si lo hubieras escrito
tú**. Media lectura es peor que ninguna. ALPHA lo dice y propone guardarlo como texto o
como .docx.

Tampoco un binario, ni un zip que no sea un Word, ni un archivo vacío. Cada caso con su
motivo, nunca con un «no se pudo».

**Lo que falla se dice siempre.** Al probarlo en el navegador, el rechazo del PDF se
perdía: el aviso se borraba al terminar la tarea y el documento parecía guardado. Un
documento rechazado en silencio es peor que uno que falla, porque cuentas con él.

Si sueltas varios y uno falla, los demás entran y se dice cuál no.

## Dónde más aparecen

En la copia de seguridad, dentro del texto legible, con su día. Y se van con el proyecto
si lo borras.
