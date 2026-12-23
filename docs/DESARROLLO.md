# Cómo se desarrolla ALPHA

1. Abrir una incidencia para el objetivo inmediato. Vincular las tareas A01–A29 que correspondan y fijar un criterio de aceptación. Usar estados Pendiente, En curso, En validación y Cerrado.
2. Crear una rama corta desde `main`, por ejemplo `feat/actas` o `fix/inicio-windows`. Registrar cambios pequeños con un propósito claro.
3. Abrir una solicitud de incorporación a `main`. Indicar alcance, limitaciones, cambios de datos, evidencia disponible y cómo recuperar la versión anterior. Si falta comprobar el comportamiento en MOONBIM, indicarlo expresamente.
4. Antes de una entrega, revisar el cambio, anotar la validación técnica y actualizar el historial. Integrar en `main` y marcar la versión con etiqueta `vX.Y.Z`.
5. Publicar en Releases el paquete para Windows generado desde esa etiqueta, con sus cambios y limitaciones. Mantener la última versión validada disponible.

Para generar el paquete desde Git, sustituir la etiqueta de ejemplo por la versión aprobada.

```powershell
git archive --format=zip --prefix=ALPHA/ --output=ALPHA_MOONBIM_0.1.1.zip v0.1.1
```

## Cambio de equipo

Al comenzar desde otro PC, clonar `glunabim-oss/ALPHA-asistente` en una carpeta nueva. No sobrescribir un prototipo que tenga cambios sin guardar. Si se trabaja en una copia con el mismo historial, actualizar con `git pull --ff-only`. Los prototipos originales del notebook y de la nube tienen identificadores de commit distintos de los de GitHub.

## Privacidad

Revisar los archivos preparados antes de cada commit. Incluir únicamente código, plantillas y datos sintéticos. No adjuntar bases de datos, documentación de clientes, audios, tokens ni el enlace temporal de la consola. Las mediciones de hardware se registran como cifras resumidas.

## Dónde vive el proyecto

`glunabim-oss/ALPHA-asistente`, público, desde el 23 de diciembre de 2026. El
repositorio privado anterior se queda como está: sus PR e incidencias no se
movieron, y los documentos que las citan dicen que son de aquel repositorio.

El historial se reescribió al mudarse para quitar el correo personal del autor
de nueve commits, sustituido por la dirección anónima de GitHub. El contenido
de los 96 commits es idéntico: se comprobó archivo a archivo antes de empujar.

Público por una razón concreta: en un repositorio privado cada minuto de
Windows en GitHub Actions cuenta doble contra los 2.000 gratis al mes; en uno
público son ilimitados. Sin eso no hay pruebas automáticas en Windows, y sin
ellas los fallos de PowerShell y de las rutas los acaba encontrando el usuario.

## Comprobar que algo llegó, no que parezca que llegó

El 23 de diciembre empujé dos commits a `origin` creyendo que era el
repositorio público. `git remote rename origin privado` seguido de
`git remote rename nuevo origin` dejó **las dos URL apuntando al privado**, y
el push «funcionó»: sin error, y `git ls-remote origin` devolvía mis commits,
porque preguntaba al repositorio equivocado.

Lo delató que GitHub no disparaba ninguna ejecución. La comprobación que sí
vale es preguntar por el commit concreto:

```
gh api repos/<dueño>/<repo>/commits/<sha> --jq .sha
```

Es la misma lección de toda esta semana: comprobar el efecto, no el mensaje de
éxito. Un `git push` sin error dice que *un* remoto lo aceptó, no cuál.

**Y volvió a pasar.** Arreglé `remote.origin.url` con `git remote set-url`,
funcionaron cuatro subidas seguidas, y en la quinta `origin` había vuelto solo
a apuntar al repositorio privado: el entorno de la sesión rehace los remotos de
los repositorios que tiene adjuntos. Así que el nombre del remoto no es de
fiar. Lo que se hace:

```
git push https://github.com/glunabim-oss/ALPHA-asistente HEAD:main
gh api repos/glunabim-oss/ALPHA-asistente/commits/<sha> --jq .sha
```

La URL entera, y después la comprobación. Dos órdenes, siempre las dos.
