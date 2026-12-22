# Hoja de ruta

## Próxima entrega — v0.1.1

Validar el prototipo en MOONBIM (i5-12400F, 24 GB de RAM, RTX 3060 de 12 GB). El plan R00 usaba el notebook ASUS como referencia. No se atribuyen las mediciones de ese equipo al escritorio.

| Prioridad | Trabajo | Listo cuando |
| --- | --- | --- |
| 1 | A01 y A03. Arranque y recursos | Registrar qué versión abre, consumo de RAM y VRAM y tiempo de respuesta con y sin Revit. Probar tres ejecuciones por condición, distinguiendo el arranque en frío. |
| 2 | A02 y A04. Transcripción de 5 minutos | Comparar un audio autorizado con su texto corregido y comprobar que cada decisión puede localizarse por su marca de tiempo. |
| 3 | A03 y A05. Elegir modelo | Comparar Qwen3 4B y 8B en la misma consulta. Documentar los errores en códigos, cantidades y unidades, y seleccionar el perfil de uso diario. El audio del prototipo usa CPU. La ruta GPU queda pendiente. |
| 4 | A09 y A14. Continuidad | Abrir el DOCX, cambiar entre dos proyectos, reiniciar y confirmar que notas y conversaciones siguen separadas. |

## Entregas posteriores propuestas

| Versión | Objetivo | Referencia |
| --- | --- | --- |
| 0.2 | Actas con revisión de acuerdos, reproducción por marca de tiempo y cancelación | A06–A10 |
| 0.3 | Voz, memoria y acciones explícitas sobre Windows | A11–A15 |
| 0.4 | Informe HVAC con trazabilidad de datos y discrepancias | A16–A20 |
| 0.5 | Transición rectangular DXF validada en CAD | A21–A25 |
| 1.0 | Instalación limpia, respaldo y recuperación sin internet | A26–A29 |

Las versiones ordenan el trabajo pendiente. Que una función aparezca en pantalla no significa que haya cumplido los criterios del plan. Las 240 horas de R00 son una estimación que se revisará con los resultados del primer ciclo.

## Arquitectura prevista

La casa de ALPHA será el servicio local en MOONBIM. La interfaz y los canales de texto y voz comparten el historial del proyecto. El motor local interpreta la consulta. El orquestador selecciona herramientas permitidas, conserva el estado y comprueba el resultado. Hoy hay comandos explícitos, cálculo de ductos y borradores de actas. La autonomía, la activación por voz, la visión y el acceso multidispositivo requieren desarrollo adicional.
