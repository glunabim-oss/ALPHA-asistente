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

Al comenzar desde otro PC, clonar el repositorio privado de GitHub en una carpeta nueva. No sobrescribir un prototipo que tenga cambios sin guardar. Si se trabaja en una copia con el mismo historial, actualizar con `git pull --ff-only`. Los prototipos originales del notebook y de la nube tienen identificadores de commit distintos de los de GitHub.

## Privacidad

Revisar los archivos preparados antes de cada commit. Incluir únicamente código, plantillas y datos sintéticos. No adjuntar bases de datos, documentación de clientes, audios, tokens ni el enlace temporal de la consola. Las mediciones de hardware se registran como cifras resumidas.
