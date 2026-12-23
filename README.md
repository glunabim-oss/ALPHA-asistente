# ALPHA

Asistente local para Windows de GELA Engineering Lab. Escucha, conversa, abre
programas, manda en el equipo, mira la pantalla, toma notas y redacta, todo en
tu propio PC: ni una frase sale a internet al hablar.

Hecho con **Qwen3** en Ollama, **faster-whisper** para oír y **Chatterbox** para
hablar. Licencia Apache 2.0.

> La versión de prueba 0.1.1-rc2 está pendiente de validación completa en
> MOONBIM. Lo que aún no se ha ejecutado en Windows se dice en cada documento.

## Primer inicio

1. Descarga el ZIP (Code → Download ZIP) y extráelo en una carpeta vacía.
2. Ejecuta `INICIAR_ALPHA.cmd`. La versión recomendada de Python es 3.12 de 64 bits.
   Después, `CREAR_ACCESO_DIRECTO.cmd` deja ALPHA en el menú inicio y lo abre sin consola.
3. Abre **Equipo**. Comprueba el hardware y la disponibilidad de Ollama. Para una primera consulta sin modelo, escribe `/ayuda`.
4. Para dictar y transcribir, instala las dependencias opcionales con `ACTIVAR_AUDIO.cmd`.

Consulta la [guía de uso](LEEME.txt) para preparar los modelos, hacer copias de seguridad y cerrar la aplicación.

## Si algo no funciona

Ejecuta **`COMPROBAR_TODO.cmd`**: prueba de una pasada las doce cosas que solo
se pueden probar en tu PC —la captura, la tecla de llamada, el oído, la voz,
Ollama y el modelo de vista—, sigue aunque alguna falle, y deja un informe.
Detalles en la [guía de comprobación](docs/COMPROBAR.md).

## Operación y auditoría

En **Equipo** puedes probar Whisper sin activar el micrófono, verificar la caja negra y exportar un comprobante. Ejecuta `COMPROBAR_ALPHA.cmd` para usar datos sintéticos. Consulta el [diseño y los límites de la auditoría](docs/ARQUITECTURA.md).

## Desarrollo

| Recurso | Para qué sirve |
| --- | --- |
| [Trabajo pendiente](https://github.com/glunabim-oss/ALPHA-asistente/issues) | Seguimiento de los hitos y sus resultados |
| [Hoja de ruta](docs/ROADMAP.md) | Prioridades y criterios para pasar de una versión a la siguiente |
| [Plan R00](docs/ALPHA_Plan_de_desarrollo_R00.pdf) | Alcance inicial, cronograma y supuestos originales |
| [29 tareas originales](docs/ALPHA_Tareas_de_desarrollo_R00.md) | Identificadores A01 a A29 y horas de referencia |
| [Conversación por voz](docs/CONVERSACION.md) | Hablar con ALPHA por turnos: qué hace, sus límites y qué falta medir |
| [Aplicación de Windows](docs/APLICACION_WINDOWS.md) | Ventana propia, identidad, instalador y lo que falta |
| [Forma de trabajo](docs/DESARROLLO.md) | Ramas, revisiones y empaquetado |
| [Cambios por versión](CHANGELOG.md) | Qué recibió el usuario y qué falta validar |

La aplicación activa se compone de `alpha.py`, `motor/`, `ui/` y los iniciadores de Windows. El código de `archive/csharp/` se reconstruyó a partir del borrador previo. Queda fuera del paquete y no se debe ejecutar contra la base de datos de la aplicación.

Los datos de trabajo se mantienen en el perfil local de Windows. La base de datos, modelos, grabaciones, transcripciones, proyectos de clientes y credenciales no deben entrar al repositorio.
