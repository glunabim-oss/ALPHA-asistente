# Arquitectura de ALPHA

**Decisión 001 · 22 de diciembre de 2026 · Propuesta para 0.1.1-rc2**

ALPHA funciona en un PC con un único usuario de Windows. El proceso local atiende la interfaz y coordina herramientas. La transcripción se ejecuta en otro proceso para liberar memoria al terminar. El modelo de conversación recibe texto y devuelve texto. El usuario elige las acciones desde la interfaz.

## Límites del sistema

```mermaid
flowchart TD
  UI["Cara y canales · ui/"] --> HTTP["Servidor local"]
  HTTP --> H["Arnés de ejecución"]
  H --> A["Caja negra"]
  H --> S["Casos de uso"]
  H --> D["Cálculos deterministas"]
  S --> D
  S --> DB["Proyectos"]
  S --> AI["Ollama"]
  S --> W["Exportación Word"]
  H --> V["Proceso de voz"]
  V --> M["Whisper local"]
```

| Componente | Responsabilidad | Límite |
| --- | --- | --- |
| Casa · `alpha.py` y `motor/server.py` | Componer dependencias, gestionar el ciclo de vida y validar host, origen y clave efímera | Solo escucha en 127.0.0.1. No hay servicio de acceso remoto. |
| Cara y canales · `ui/` | Chat, notas, reuniones, micrófono y presentación de resultados | El usuario revisa el dictado antes de enviarlo. |
| Arnés · `motor/harness.py` | Registro cerrado, validación de campos y tamaños, exclusión de tareas pesadas, trazabilidad y tratamiento de fallos | No admite nombres de módulos ni comandos de sistema procedentes de un modelo. |
| Casos de uso · `motor/services.py` | Conversación, comandos escritos por el usuario, documentos y actas | Inyecta adaptadores intercambiables mediante `Engines`. |
| Cerebro y voz · `motor/local.py`, `hardware.py`, `voice.py` y `audio.py` | Adaptadores de Ollama, diagnóstico y proceso local de Whisper | La instalación y las descargas requieren red. El audio no se envía a Ollama. |
| Ingeniería · `motor/ducts.py` y `document.py` | Cálculo verificable y exportación DOCX en memoria | No ejecutan acciones sugeridas por el modelo. |
| Persistencia · `motor/projects.py` | Proyectos, revisión de cambios y conversaciones | Mantiene el esquema SQLite de 0.1.0. |
| Auditoría · `motor/audit.py` y `verify.py` | Registro de operaciones y contraste de comprobantes | Usa un archivo separado de la base de proyectos. |

## Contrato de ejecución

1. El servidor comprueba que la solicitud procede de la interfaz local y asigna un identificador aleatorio de 128 bits en formato UUID4. Las solicitudes sin autorización se rechazan antes de entrar al arnés. Las llamadas HTTP de lectura de recursos estáticos tampoco crean eventos.
2. El arnés registra `START`, valida la herramienta, longitud, tipos y campos. Un rechazo de entrada termina en `REJECT`. Una ruta desconocida se guarda como `unknown`.
3. La etapa `RUN` registra la operación validada. En el chat, solo se distinguen comandos conocidos, por ejemplo `note_add`. Las demás entradas quedan como `chat`.
4. El resultado del servidor genera `OK` o `ERROR`, con duración monotónica y código estable. El identificador se devuelve en `X-Alpha-Run`. Los errores muestran sus ocho primeros caracteres en la interfaz. Los fallos de permisos del navegador suceden antes del servidor y se identifican con códigos `MIC_*`.
5. Un inicio sin resultado queda visible como operación sin cierre. Puede corresponder a una ejecución activa o interrumpida. No se reintenta automáticamente. La entrega de la respuesta al navegador ocurre después del registro del resultado.

El control de concurrencia es por proceso. Chat, generación de actas, descarga de modelo, comprobación de bitácora y tareas de voz comparten una sola plaza. El cierre se rechaza si hay una operación activa. El arnés limita el dictado a 8 MiB y la importación a 128 MiB. La interfaz detiene el dictado a los 60 segundos. Los procesos de dictado y prueba tienen un plazo de 180 segundos. Las reuniones tienen 1.800 segundos. Ollama tiene tiempos de espera por petición. No se garantiza un plazo global para actas largas.

## Datos y garantías de la caja negra

Cada evento incluye secuencia, hora UTC, versión, identificador de ejecución, acción, fase, código y milisegundos. La aplicación encadena los eventos con SHA-256 y mantiene la última posición y huella en una tabla de control. Cada escritura valida la cola y actualiza el control en la misma transacción. El inicio y la verificación manual recorren toda la cadena. Dos disparadores de SQLite impiden ediciones y borrados directos comunes.

La bitácora excluye texto libre, nombres de proyecto, rutas, audios, transcripciones, resultados, secretos y trazas de excepciones. Los horarios y tipos de operación siguen siendo datos sensibles. Los proyectos y la bitácora están en el perfil de Windows, sin cifrado adicional de aplicación. El registro cubre las operaciones autenticadas de la aplicación, no la actividad completa de Windows ni el instalador.

Si la escritura inicial falla, se detiene la operación. Los cambios del proyecto y el registro de cierre viven en bases distintas. Si falla la escritura final, la acción podría haberse aplicado. Se informa al usuario para que compruebe el resultado antes de repetirla.

El panel muestra los ocho resultados recientes. El JSON conserva hasta 100 eventos y la huella de toda la historia hasta la instantánea. Esta se toma durante la propia operación de verificación, que se excluye del conteo de pendientes. El verificador de solo lectura contrasta la instantánea completa con su posición en la cadena, aunque ya existan eventos posteriores.

Una persona con control del perfil puede reemplazar el archivo y recalcular una cadena. Si se borra la base entre dos arranques, la aplicación puede crear otra. Para detectar un reemplazo anterior al último comprobante, custodia ese JSON en una ubicación separada y usa `python -m motor.verify ruta_al_json`. No hay firma externa, almacenamiento inmutable ni rotación automática. La verificación no acredita la exactitud del contenido de un informe.

## Añadir una herramienta

- Definir los argumentos, efectos, límites, resultado y códigos de error. Registrar el adaptador explícitamente en el arnés.
- Separar cálculo, acceso al sistema y presentación. Usar datos sintéticos para el contrato HTTP y los fallos de dependencias.
- Para cualquier futura acción externa o irreversible, diseñar antes una vista previa, consentimiento explícito y recuperación. La versión actual no otorga al modelo control libre del PC.
- Documentar compatibilidad, vuelta atrás y evidencia de pruebas en cada solicitud de incorporación. La reproducción automática de acciones reales queda fuera de alcance.

## Validación reproducible

```powershell
python -E -s -B -m unittest discover -s tests -v
node --test tests/voice.test.js tests/device.test.js
```

Los clientes de caja negra usan el servidor HTTP y SQLite reales en una carpeta temporal. Los motores externos se sustituyen por simuladores. Se cubren conflictos de revisión, proyectos independientes, contenido del DOCX, rechazo de entradas, fugas de información, cierre concurrente, alteración de registros y contraste de comprobantes. La prueba de JavaScript proporciona un contexto de audio sintético. Estas pruebas dejan pendiente la captura real con el navegador, la calidad de Whisper y la experiencia en Windows.

En MOONBIM, ejecutar **Equipo → Probar Whisper**, dictar una frase y confirmar que solo se completa el borrador. Usar después una grabación de reunión autorizada, verificar marcas de tiempo y contrastar la bitácora. Registrar versión, código, identificador corto y resultado. Mantener fuera de GitHub los datos y audios de clientes.
