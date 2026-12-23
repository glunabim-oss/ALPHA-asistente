# Qué hace falta para un Jarvis de verdad

Investigado el 23 de diciembre de 2026, antes de escribir una línea de código.
Lo que sigue separa lo medido de lo que dicen los fabricantes, porque casi todas
las cifras de latencia de este campo son marketing hasta que las mides tú.

---

## 1. Por qué ALPHA no se siente como Jarvis

No es una cosa, son tres, y conviene no confundirlas porque se arreglan distinto.

**a) El modelo es pequeño.** `qwen3:8b` con la temperatura que venía de fábrica.
Un 8B contesta corto y formulista, y en cuanto hay que encadenar dos pasos se
pierde. Esto es lo que se nota como «bot básico».

**b) La voz es lenta y pesada.** Chatterbox ocupa 3,5 GB y en MOONBIM una frase
tardó más de 60 segundos con la tarjeta ocupada. Un asistente que tarda un
minuto en contestar no es un asistente.

**c) Habla por turnos.** Tú dices algo, ALPHA calla, tú terminas, ALPHA contesta.
Jarvis te interrumpe y tú le interrumpes a él. Eso se llama *full-duplex* y es
un cambio de arquitectura, no un ajuste.

Y por encima de las tres: **en 12 GB no caben a la vez** el modelo que conversa
(5,9), la voz (3,5), el oído (0,6) y el de vista (6). Son 16 GB en una tarjeta de
12. Esa es la causa real de casi todos los fallos de esta semana.

---

## 2. Lo que hay hoy, pieza por pieza

### El oído (hoy: faster-whisper small, en cuda)

| | |
|---|---|
| **Candidato** | NVIDIA **Parakeet TDT 0.6B v3** |
| **Por qué** | En español empata o gana a Whisper según el test, y es bastante más rápido |
| **Medido** | FLEURS: Whisper large-v3 3,12 % frente a Parakeet 3,45 %. CoVoST2: Parakeet 3,41 % frente a 4,32 % |
| **Pega** | Parakeet v3 **no es nativo de streaming**. Para escuchar en continuo, NVIDIA Nemotron 3.5 sí lo es, con trozos de 80 ms a 1120 ms |

**Lo que no se sabe:** no hay ninguna medida pública de español *en streaming*
para ninguno de los dos. Hay que medirlo con audio tuyo.

### La voz (hoy: Chatterbox, 3,5 GB, decenas de segundos)

| | |
|---|---|
| **Candidato** | **Qwen3-TTS 0.6B** |
| **Licencia** | Apache 2.0, pesos abiertos |
| **Por qué** | Español nativo, **streaming**, clonación de voz con 3 segundos de referencia |
| **Dicen** | 97 ms al primer paquete de audio |
| **VRAM** | Las fuentes no se ponen de acuerdo: entre 4 y 8 GB para el 1.7B, menos para el 0.6B |

**Este es el mayor salto disponible, y por mucho.** Pasar de 3,5 GB y decenas de
segundos a menos de un giga y un primer paquete casi inmediato cambia la
sensación entera. La alternativa es **CosyVoice 3.0**, que hace streaming *en los
dos sentidos*: va diciendo la frase mientras el modelo la escribe, en vez de
esperar a que termine. Eso es lo que hace que una voz suene instantánea.

**Lo que no se sabe:** si la voz que elegiste —«viva 4»— se puede reproducir con
3 segundos de referencia en Qwen3-TTS. Habría que probarlo y escucharlo.

### El que piensa (hoy: qwen3:8b)

| | |
|---|---|
| **Candidato** | **Qwen3.5-9B** |
| **Por qué** | Es el más citado para llamar herramientas en tarjetas de 12 GB |
| **Dicen** | BFCL-V4 de 66,1 en Q4_K_M, 5,68 GB de archivo, deja sitio para 64k de contexto |
| **Alternativas** | Granite 4.2 8B, gpt-oss-20b |

**Lo que no se sabe:** no hay ningún banco de pruebas independiente de llamada a
herramientas para 12 GB. Las cifras son del fabricante o de guías con
afiliación. Lo mide uno mismo o no lo mide nadie.

### Mandar en el PC (hoy: PowerShell a mano)

Lo que ALPHA hace con PowerShell lo hace ya un estándar: **MCP**, que es cómo
hablan hoy los agentes con las herramientas. Su especificación se cerró el 28 de
julio de 2026 y hay más de 10.000 servidores desplegados.

Para Windows hay dos vivos: **Windows-MCP**, que lee la pantalla por el árbol de
accesibilidad —no por capturas, así que es más exacto y más barato—, y uno sobre
**AutoIt** con 50 herramientas.

Esto importa más de lo que parece: **con MCP, cada capacidad nueva deja de ser
código mío.**

### Oírte sin que la llames (hoy: no existe)

Es lo que define a Jarvis y ALPHA no lo tiene. **openWakeWord**, Apache 2.0,
marcos de 80 ms, y se entrena una palabra propia —«Alpha»— en menos de una hora.
**LiveKit** tiene una versión con menos falsos positivos.

---

## 3. La decisión que no es mía

Todo lo de arriba cabe en tu 3060 **menos una cosa: no caben todos a la vez.**
Hay tres caminos y la diferencia es dinero y privacidad, no técnica.

### A. Todo local, turnándose
Los modelos entran y salen de la tarjeta según haga falta. Gratis, privado,
y cada cambio cuesta segundos. Es lo que hay hoy, hecho bien.

### B. Local para la voz, nube para pensar
El oído y la voz en tu tarjeta —rápidos, privados, siempre cargados— y el
razonamiento en un modelo grande por API. **Es el salto de calidad más grande
que existe**: la diferencia entre un 9B y un modelo frontera no se arregla con
ajustes. Cuesta dinero por uso, y lo que preguntes sale de tu PC.

### C. Más tarjeta
Una de 24 GB y cabe todo a la vez, incluido el full-duplex. Entre 800 y 2.000 €.

### Lo que cuesta de verdad el camino B

No estimado a ojo: medido sobre lo que ALPHA manda hoy en cada turno hablado.

| | |
|---|---|
| Instrucciones | 989 caracteres |
| Las 15 herramientas | 3.178 caracteres |
| **Fijo por vuelta** | **~1.190 tokens** |
| La conversación (12 turnos) | ~720 tokens |
| **Entrada por vuelta** | **~1.910 tokens** |
| Salida | ~150 tokens |

Una pregunta simple es una vuelta. Una que usa herramientas, hasta tres. Con la
mitad y mitad, y 22 días laborables:

| modelo | 30 turnos/día | 100 turnos/día |
|---|---|---|
| Haiku 5.5 / Flash-Lite | **0,40 USD/mes** | 1,20 USD/mes |
| Sonnet 5 | **7,00 USD/mes** | 23,40 USD/mes |
| Opus 5 | 17,60 USD/mes | 58,50 USD/mes |

**Y esto es antes del descuento por caché**, que aquí es grande: los 1.190
tokens fijos son idénticos en cada vuelta, así que se cachean. Eso recorta la
entrada alrededor de un 60 %: Sonnet se queda cerca de **4 USD al mes** con uso
normal.

Para comparar: una tarjeta de 24 GB son 800-2.000 €, es decir **más de diez años
de Sonnet** a ese ritmo.

**Lo barato no es tontería.** Un Haiku o un Flash-Lite por menos de medio euro
al mes ya razona bastante mejor que un 9B local, y se puede mezclar: lo simple al
barato, lo que encadena pasos al bueno. Eso se decide por turno, no de una vez
para siempre.

**La pega real del camino B no es el dinero: es que lo que preguntes sale de tu
PC.** Con proyectos de clientes dentro, eso es una decisión tuya, no mía.

---

## 4. La ruta

### Fase 0 — Medir antes de tocar (1 día)
Qwen3-TTS y Parakeet contra audio tuyo, en tu tarjeta, con tu español. Sin esto
estaríamos cambiando cifras de marketing por cifras de marketing.

**Sabremos que ha ido bien si:** hay un número de time-to-first-audio y un WER en
español medidos aquí, no citados.

### Fase 1 — La voz instantánea (2-3 días)
Chatterbox fuera, Qwen3-TTS o CosyVoice dentro, con streaming: ALPHA empieza a
hablar mientras el modelo sigue escribiendo.

**Sabremos que ha ido bien si:** empieza a sonar en menos de medio segundo.

### Fase 2 — Que la llames sin tocar nada (1-2 días)
openWakeWord con «Alpha» entrenada. Siempre escuchando, en tu PC, sin enviar
nada hasta que la nombras.

**Sabremos que ha ido bien si:** la llamas desde otra habitación y menos de un
falso positivo al día.

### Fase 3 — El cerebro (depende de la decisión de arriba)
Qwen3.5-9B si es camino A, o la API si es B.

**Sabremos que ha ido bien si:** encadena tres pasos sin perderse y deja de
sonar a formulario.

### Fase 4 — Las manos, por MCP (3-4 días)
Windows-MCP en lugar de PowerShell a mano. Y entonces, cada herramienta nueva
—tu correo, tu calendario, Revit— es conectar un servidor, no escribir código.

**Sabremos que ha ido bien si:** añadir una capacidad cuesta una tarde.

### Fase 5 — Que te interrumpa (abierto)
Full-duplex de verdad. Hoy pide más tarjeta de la que tienes y los modelos que
lo hacen razonan peor. **Yo esperaría**, y lo digo aunque sea lo más vistoso.

---

## 5. Qué se tira y qué se queda

**Se queda, y no es poco:**
- Tus datos: proyectos, apuntes, reuniones, pendientes.
- El bucle de agente con sus cuatro niveles de permiso. Eso está bien pensado y
  probado, y es lo que impide que un modelo pequeño haga algo que no se deshace.
- Lo de Windows recién verificado: la captura, las teclas, la tecla de llamada.
- 701 pruebas y un CI que corre en un Windows de verdad. Eso es lo que impide
  que cada arreglo rompa otra cosa.

**Se tira:**
- La capa de voz entera.
- El modelo de turnos.
- La ventana. Un cuaderno con pestañas no es un asistente: un Jarvis está
  siempre ahí, encima de lo que estés haciendo.

---

## 6. Lo que no me creo de esta investigación

Casi todo lo de arriba viene de blogs de fabricantes y de guías con afiliación.
Las cifras de latencia son reclamaciones de marketing. No he encontrado ni un
banco de pruebas independiente de llamada a herramientas para 12 GB, ni ninguna
medida de español en streaming.

Por eso la Fase 0 es medir, y por eso no hay ninguna fase que empiece por
instalar algo porque una página diga que es lo mejor.
