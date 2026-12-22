# ALPHA — Seguimiento del desarrollo

GELA Engineering Lab, 22 de diciembre de 2026. Revisión R00. Estado inicial de planificación.

La referencia es de 20 horas semanales para desarrollo y revisión. Las semanas se cuentan desde el inicio efectivo. El alcance suma 200 h más 40 h de reserva para correcciones. Las integraciones posteriores se estiman por separado.

Marcar cada tarea al comprobar el resultado. Anotar en el registro de cierre la revisión, las horas reales y dónde encontrar la evidencia. Mantener audios y archivos de clientes fuera del repositorio.

## Semana 1 — Configuración local (20 h)

- [ ] A01 (4 h) Crear el repositorio y el entorno Python. Fijar versiones, preparar carpetas de entrada y salida y desactivar el uso de modelos remotos.
- [ ] A02 (4 h) Preparar un audio autorizado de 5 min, corregir su transcripción a mano y marcar los términos técnicos, códigos, cifras y acuerdos esperados.
- [ ] A03 (6 h) Comparar dos tamaños de modelo local y transcripción por CPU y GPU. Medir tres ejecuciones de la configuración elegida con y sin Revit abierto.
- [ ] A04 (4 h) Procesar la grabación sin conexión y vincular cada acuerdo con el intervalo de audio que lo respalda.
- [ ] A05 (2 h) Elegir el perfil que conserve mejor los términos y permita seguir trabajando. Registrar tiempos y memoria, revisar el plazo y documentar las limitaciones.

| Perfil | Revit | Audio de 5 min, tiempo real | Demora del resumen | RAM y VRAM máximas | Errores en cifras o siglas |
| --- | --- | --- | --- | --- | --- |
| CPU / modelo pequeño | Cerrado y abierto | | | | |
| GPU / modelo pequeño | Cerrado y abierto | | | | |
| CPU / modelo mayor | Cerrado y abierto | | | | |
| GPU / modelo mayor | Cerrado y abierto | | | | |

**Cierre.** Completar tres ciclos seguidos sin internet ni cierres inesperados en cada condición de Revit. Si falta memoria, alternar transcripción y generación, reducir el contexto y repetir.

## Semanas 2 y 3 — Actas en Word (40 h)

- [ ] A06 (8 h) Crear una ventana para elegir proyecto y audio, ver el avance y cancelar el trabajo.
- [ ] A07 (10 h) Transcribir en español con marcas de tiempo. Permitir corregir texto y reproducir un fragmento desde el acta.
- [ ] A08 (8 h) Extraer acuerdos, responsables y fechas. Diferenciar propuestas de decisiones. Mostrar «Por definir» cuando el audio no respalde un dato.
- [ ] A09 (8 h) Preparar una plantilla Word editable con antecedentes, acuerdos, pendientes y referencias de tiempo. Generar una revisión nueva por exportación.
- [ ] A10 (6 h) Comparar tres grabaciones con diez acuerdos marcados en total. Abrir los archivos Word y revisar títulos, tablas, códigos, fechas y referencias.

**Cierre.** Recuperar al menos 9 de 10 acuerdos. Todos los acuerdos incluidos deben tener respaldo localizable. Ningún nombre ni fecha inventados. Sin este control, conservar solo la transcripción para revisión.

## Semanas 4 y 5 — Beta de escritorio y voz (40 h)

- [ ] A11 (10 h) Incorporar atajo para hablar, estado visible del micrófono, cancelación y selector de dispositivo.
- [ ] A12 (8 h) Incorporar voz local en español. Permitir interrumpir la respuesta y continuar por escrito.
- [ ] A13 (10 h) Crear un catálogo de acciones para abrir aplicaciones permitidas, buscar archivos del proyecto y preparar un acta. Validar los parámetros antes de ejecutar.
- [ ] A14 (6 h) Guardar preferencias e historial por proyecto en SQLite. Permitir eliminar audios y limpiar el historial desde la aplicación.
- [ ] A15 (6 h) Registrar el resultado de 20 órdenes habituales y 5 fuera del catálogo. Revisar las acciones ambiguas y actualizar el plazo restante.

**Cierre.** Resolver al menos 18 de las 20 órdenes válidas, bloquear las 5 no admitidas y detener la voz al cancelar. Abrir un segundo proyecto y comprobar que no hereda el historial del primero.

## Semanas 6 y 7 — Informe HVAC con respaldo documental (40 h)

- [ ] A16 (10 h) Importar PDF con texto, DOCX y una tabla XLSX. Identificar archivo, revisión, página, sección o celda. Señalar los PDF que necesiten OCR.
- [ ] A17 (10 h) Extraer código, caudal, presión, potencia, dimensiones y unidades desde documentos de muestra. Mostrar diferencias entre revisiones.
- [ ] A18 (8 h) Generar un informe de selección de equipos con una plantilla GELA o BOVONE, tablas editables y referencias a las fuentes.
- [ ] A19 (6 h) Incorporar una vista de revisión que permita corregir datos, resolver discrepancias y guardar sin sobrescribir el original.
- [ ] A20 (6 h) Comparar veinte campos, incluidos valores ausentes y contradictorios, con una ficha de control preparada manualmente.

**Cierre.** Los 20 campos deben reflejar el dato y la unidad de la fuente o indicar la ausencia o discrepancia esperada. El informe debe abrirse en Word y conservar sus tablas editables.

## Semanas 8 y 9 — Primer detalle DXF (40 h)

- [ ] A21 (6 h) Definir una transición rectangular centrada con ancho y alto de entrada y salida, largo y unidad en mm. Rechazar medidas faltantes o no positivas.
- [ ] A22 (12 h) Calcular la geometría en planta y elevación desde los parámetros confirmados. Dibujar a escala real con ezdxf.
- [ ] A23 (8 h) Separar contornos, ejes, cotas y textos en capas. Usar Arial Narrow si está disponible. Verificar legibilidad en CAD.
- [ ] A24 (8 h) Mostrar una vista previa con dimensiones, proyecto y revisión. Exportar una copia DXF con nombre único.
- [ ] A25 (6 h) Abrir tres variantes en el visor CAD elegido y contrastar medidas y capas. Intentar una cuarta exportación omitiendo el largo.

**Cierre.** Las tres variantes deben coincidir con las dimensiones de entrada y abrirse sin reparación. La cuarta debe pedir el largo antes de producir el archivo.

## Semana 10 — Instalador y entrega (20 h)

- [ ] A26 (8 h) Empaquetar la aplicación de Windows y documentar cómo descargar o importar modelos y configurar rutas.
- [ ] A27 (4 h) Preparar copia y restauración de configuración, proyectos y plantillas. Documentar cómo volver a la versión anterior.
- [ ] A28 (6 h) Instalar en un perfil limpio y repetir, sin internet y con los modelos disponibles, los flujos de acta, informe y DXF.
- [ ] A29 (2 h) Entregar guía de uso, incidencias conocidas y registro de versión. Revisar las muestras con Gabriel.

**Cierre.** Los tres flujos producen archivos utilizables. La copia se restaura correctamente. Una nueva exportación conserva la revisión anterior.

## Semanas 11 y 12 — Reserva (40 h)

Destinar estas horas a fallos de memoria, compatibilidad, precisión o instalación. Priorizar pérdida de archivos, mezcla de proyectos, cifras incorrectas y acciones inesperadas. Si un problema bloquea la entrega, actualizar la fecha y registrar el motivo. No contar esta reserva dos veces.

## Registro de cierre

| Hito | Horas previstas | Horas reales | Versión y evidencia | Decisión |
| --- | ---: | ---: | --- | --- |
| Base local | 20 | | | Pendiente |
| Actas | 40 | | | Pendiente |
| Voz y escritorio | 40 | | | Pendiente |
| Informe HVAC | 40 | | | Pendiente |
| Dibujo DXF | 40 | | | Pendiente |
| Instalación | 20 | | | Pendiente |
| Reserva | 40 | | | Sin asignar |

## Próximas capacidades por evaluar

1. Escucha en vivo, activación por «Hola, Alpha» y separación de hablantes con audios autorizados.
2. Lectura de pantalla bajo demanda y OCR de documentos escaneados.
3. Conector de Blender para modelar un equipo desde parámetros aprobados y exportar vistas para GELA.
4. Integraciones independientes con Revit, CYPE, Monday.com y acceso remoto mediante la red privada.
