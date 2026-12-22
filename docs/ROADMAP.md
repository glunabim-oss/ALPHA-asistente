# ALPHA · Plan de desarrollo R01

**22 de diciembre de 2026 · Propuesta de trabajo · Hito 01 · Conversación local por voz**

La primera función solicitada es poder hablar con ALPHA y escuchar su respuesta. El producto es un asistente personal de propósito general. Las funciones de otras áreas quedan fuera de este hito. Las decisiones de interacción, los umbrales y las horas siguientes son propuestas de ingeniería. Esta revisión cambia las prioridades de la hoja de ruta y conserva R00 como antecedente.

## 1. Qué debe poder hacer una persona

Inicia una sesión, habla en español, oye una respuesta y hace una segunda pregunta relacionada sin escribir ni pulsar «Enviar» o «Leer respuesta». Puede silenciar el micrófono, interrumpir la reproducción y terminar la sesión. Al cerrar se libera el micrófono. La próxima sesión empieza sin escuchar.

**Prueba de contexto.** «Voy a llamar Luna a mi próxima mascota». Después de la respuesta, preguntar «¿Qué nombre elegí?». Debe contestar «Luna» sin que se repita el nombre. Al terminar la sesión y abrir otra, ALPHA no debe recuperar ese dato de la anterior.

**Propuesta de interacción.** Una pulsación para iniciar. Turnos alternados, con detección de silencio al terminar cada frase. El micrófono deja de alimentar el reconocimiento durante la reproducción. Un botón permite interrumpir la respuesta y volver a escuchar. La activación por la palabra «Alpha» y la interrupción manos libres requieren una decisión posterior.

## 2. Punto de partida y primer trabajo

- La base técnica que se evaluará es [0.1.1-rc2, revisión 1d5be7c](https://github.com/glunabim-oss/ALPHA/tree/1d5be7cf1be41c0a255a87e86de0150be45bdefc), pendiente de validación física en MOONBIM. La [PR #3](https://github.com/glunabim-oss/ALPHA/pull/3) es independiente de esta planificación. Ver también la [arquitectura de la candidata](https://github.com/glunabim-oss/ALPHA/blob/1d5be7cf1be41c0a255a87e86de0150be45bdefc/docs/ARQUITECTURA.md).
- «Dictar» alimenta el borrador. «Leer respuesta» es manual. «Probar Whisper» usa una señal sintética y no comprueba el micrófono. El chat actual interpreta ciertos comandos y registra texto por proyecto.
- **V0 comienza con una medición.** En MOONBIM verificar el arranque y las lecturas de Equipo, ejecutar la prueba sintética, dictar una frase breve, enviarla a Qwen y escuchar la respuesta con la voz local en español. Repetir la pregunta de contexto. Usar una conversación de prueba sin datos personales, ya que el flujo manual existente guarda texto. Comprobar el cierre y repetir sin internet con los modelos instalados.
- Registrar versión, navegador, dispositivos, etapa, código y tiempos por separado. Aislar el primer tramo que falle. Si falta una voz local, resolver antes la salida en español. Si Whisper tarda en cargar en cada turno, medir cuánto y estudiar su reutilización durante la sesión antes de cambiar el motor.

## 3. Arquitectura propuesta

Mantener el servicio local y sus módulos. Añadir una sesión de voz con responsabilidades explícitas y adaptadores sustituibles. Conservar los datos existentes y evitar una migración para este hito.

| Pieza | Responsabilidad | Límite |
| --- | --- | --- |
| Casa · `alpha.py`, `motor/server.py` | Iniciar el servicio local y validar origen y sesión. | No decide cuándo termina una frase. |
| Cara y canal · `ui/` | Capturar, mostrar el estado, reproducir y liberar dispositivos. | La pantalla representa el estado. No encadena clics ni interpreta órdenes. |
| Sesión de voz · módulo nuevo | Coordinar los turnos, el contexto temporal y la cancelación. | Una única sesión activa y un solo turno válido. |
| Arnés · `motor/harness.py` | Aplicar permisos, validar entradas, imponer plazos y correlacionar etapas. | Un turno de voz utiliza una sola reserva de trabajo. Cancelar debe seguir disponible aun con esa reserva ocupada. |
| Cerebro y voz · adaptadores | Whisper transcribe localmente. Qwen vía Ollama responde en texto. Una voz local en español reproduce la respuesta. | El modelo no controla el micrófono, no ejecuta acciones y no recibe audio. |
| Caja negra · `motor/audit.py` | Correlacionar sesión, turno, etapa, duración y resultado. | No guardar grabaciones, transcripciones, respuestas, secretos ni rutas personales. |

**Separación clave.** No reenviar directamente la transcripción a `Assistant.chat`. Extraer y compartir solo la generación de respuesta, con instrucciones generales y contexto efímero. No llamar al intérprete de comandos, a las notas ni a la persistencia de proyectos. Usar los adaptadores existentes detrás del arnés, sin invocar recursivamente operaciones que compitan por el mismo bloqueo.

**Estados.** Reposo → Escuchando → Transcribiendo → Pensando → Hablando → Escuchando. Una pausa detiene la captura hasta que el usuario la reanude. Al terminar se invalidan los resultados pendientes, se libera el audio y se descarta el contexto. Tras un fallo, mostrar la etapa y ofrecer reintento explícito. Nunca reactivar la sesión por un resultado tardío.

**Trazabilidad.** La respuesta del servidor acredita la generación de texto. El canal debe informar por separado el inicio y fin de reproducción, cancelación o error. Vincularlos con un identificador opaco de turno y eventos cerrados con valores permitidos. Un cierre sin confirmación aparece como incompleto. Preservar la verificación de los registros anteriores. Una revisión humana confirma la audibilidad real.

## 4. Orden de construcción y esfuerzo

| Paso | Trabajo acotado | Evidencia de cierre | Horas estimadas |
| --- | --- | --- | ---: |
| V0 | Validar por separado entrada, Whisper, Qwen y salida local en MOONBIM. | Una conversación manual de dos turnos, tiempos y fallos identificados. | 3–5 |
| V1 | Definir estados, contratos, identificadores, cancelación y adaptadores simulados. | Los tests rechazan dobles turnos, resultados tardíos y comandos. | 4–6 |
| V2 | Conectar un turno completo. La primera demostración permite indicar manualmente el fin de la frase. | Una frase genera una respuesta audible sin escribir ni pulsar Enviar o Leer. | 6–9 |
| V3 | Detectar final de frase, mantener contexto temporal y reanudar la escucha. | Cinco turnos seguidos sin clics entre frases, sin eco ni duplicados. | 5–8 |
| V4 | Completar interrupción, pausa, cierre, errores y auditoría de reproducción. | Fallos controlados y cierre limpio con una solicitud en curso. | 6–10 |
| V5 | Ejecutar la matriz en Windows, revisar tiempos y preparar una entrega reversible. | Evidencia de las pruebas, revisión y vuelta a la base comprobada. | 4–6 |

**Estimación orientativa.** 13–20 horas hasta la primera respuesta automática de V2. 28–44 horas de trabajo en total, incluida la primera demostración. Supone reutilizar los motores instalados. Reestimar después de V0 si hay que sustituir un motor, resolver un controlador o cambiar la forma de cargar el modelo. No son horas ya trabajadas ni una fecha comprometida.

## 5. Aceptación propuesta para el primer hito

| Prueba | Criterio para avanzar |
| --- | --- |
| Conversación | Tres sesiones de cinco turnos en español, una de ellas sin internet. Una única respuesta audible por turno y una pregunta de seguimiento correcta en cada sesión. |
| Silencio y eco | En 30 segundos de silencio no hay respuesta. Durante la reproducción no se genera un turno a partir de la propia voz de ALPHA. |
| Interrupción y cierre | Interrumpir la voz, pausar y terminar mientras escucha, procesa o habla. El indicador del micrófono se apaga al cerrar. Un resultado tardío no reabre la sesión. |
| Fallos y recuperación | Probar permiso denegado, micrófono desconectado, Whisper no disponible, Ollama detenido y voz ausente. Cada caso identifica la etapa y permite reintentar tras resolver la causa. |
| Privacidad y límites | Un texto que parezca un comando no ejecuta herramientas. Comprobar que los turnos no escriben notas ni conversaciones en la base de proyectos. Cero contenido hablado en la bitácora. |
| Demora percibida | Medir un arranque en frío aparte y 15 turnos con los motores cargados. Desde el fin acústico de la frase hasta el primer sonido de respuesta, registrar mediana y peor caso. Objetivo inicial de mediana ≤ 5 s para frases breves, sujeto a V0. |

Registrar únicamente los resultados técnicos de cada prueba. La ficha de prueba incluirá versión, entorno, caso, repetición, tiempos por etapa, resultado, código y referencia del registro. Si se supera la meta de demora, localizar la etapa dominante y revisar la meta o el diseño antes de aprobar. La captura y la reproducción requieren una verificación real de extremo a extremo.

## 6. Gestión del desarrollo

- Mantener la [planificación R00](ALPHA_Tareas_de_desarrollo_R00.md) como antecedente. Reaprovechar las partes aplicables de A01, A03, A11 y A12. Los plazos de R00 cubrían otro alcance y no se suman a R01.
- Resolver la base de voz y auditoría de [#2](https://github.com/glunabim-oss/ALPHA/issues/2) y la validación pertinente de [#1](https://github.com/glunabim-oss/ALPHA/issues/1). Registrar el resultado de V0 antes de iniciar V1. Si hay partes de la PR #3 que no corresponden al hito, separar solo las dependencias necesarias en una revisión acotada.
- Seguir el [flujo de desarrollo](DESARROLLO.md). Una rama corta desde la base revisada por cada cambio, pruebas automatizadas y revisión de alcance, privacidad y recuperación. No mezclar ajustes de audio con cambios de proyectos, interfaz general o herramientas de terceros.
- Probar primero los estados con motores simulados, después el contrato HTTP y finalmente la instalación de Windows. Conservar la versión anterior y comprobar su arranque con una copia de prueba. Publicar una versión identificable después de validar el hito.
- **Después del hito.** Revisar con el usuario qué aporta más valor entre activación por nombre, conversación más fluida y preferencias de voz. La memoria permanente, el control del PC y las especialidades quedan sin compromiso de desarrollo hasta definir su alcance.
