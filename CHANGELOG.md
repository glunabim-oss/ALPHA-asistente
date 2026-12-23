# Historial de ALPHA

## En preparación

### Añadido
- La pantalla nueva: una sola, sin pestañas, con la cara de ALPHA en el centro.
  Es un retrato generado —no es ninguna persona ni personaje— vuelto holograma:
  respira, parpadea con un párpado que se despliega en arco, mueve la boca con
  el volumen real de la voz y sigue al ratón. `ui/cara.js` dibuja y no sabe
  nada del motor; `ui/puente.js` la une con él.
- Lo que ALPHA hace se ve en la misma pantalla, un paso por línea, y un paso
  que falla se ve como fallo. Lo que no se deshace espera «hazlo» o «déjalo».
- La cabecera dice dónde piensa y lo que costó la última respuesta en la nube.
  Si la nube cayó al modelo del PC, o no se pudo comprobar, lo dice.
- El panel de antes (proyectos, reuniones, pendientes, redactar, Equipo) sigue
  entero en `/panel`, con vuelta a la cara.
- `tests/test_pantalla.py` y `tests/puente.test.js`: que la página solo pida
  archivos que el servidor sirve, que el puente solo llame a rutas que el motor
  tiene, que nada dependa de código dentro de la página, y el turno entero
  contra un motor fingido.
- La voz natural de ALPHA (`motor/speak.py`), que sustituye a la de Windows.
  Chatterbox hablando español imitando un timbre sintético, elegido escuchando
  23 muestras. El proceso vive mientras ALPHA viva, porque cargar el modelo
  tarda segundos. Si no está instalado o falla, se usa la voz del navegador:
  muda nunca. Ver `docs/VOZ_NATURAL.md`.
- `ACTIVAR_VOZ_NATURAL.cmd`, que lo instala con PyTorch para la gráfica.
- La ventana ya habla con la voz de ALPHA: `say` sirve el WAV y la ventana lo
  reproduce, cayendo a la del navegador si no está. «Leer respuesta» usa la
  misma voz que la conversación.
- Las pruebas se ejecutan en un Windows de verdad en cada subida: 673 pruebas,
  0 fallos, 3 minutos. La primera pasada encontró una prueba que abría un cuadro
  de diálogo modal y otra que borraba su carpeta mientras un hilo escribía.
- COMPROBAR_TODO.cmd: prueba de una pasada las doce cosas que solo se pueden
  probar en Windows, sigue aunque alguna falle, y deja un informe.
- La captura de pantalla no había funcionado nunca: el guion de PowerShell
  recibía la ruta de una forma que PowerShell no admite.
- Un solo archivo para mandar cuando algo falla, con la bitácora dentro.
- La voz se carga al abrir ALPHA, no en la primera frase. Y con la natural
  instalada, la de Windows ya no habla: era lo que obligaba a pulsar F5.
- «Descargar diagnóstico» trae ahora el motivo de cada fallo, no solo la ficha
  del equipo. Es el archivo que hay que mandar cuando algo no funciona.
- Elegir un oído que no estaba descargado dejaba a ALPHA sin dictado. Ahora
  solo se ofrecen los que están, y los demás se descargan desde Equipo.
- El modelo no sabía qué sabe hacer ALPHA: negaba que pudiera ver la pantalla
  y saludaba como un asistente cualquiera. Ahora lo lee del catálogo real.
- Puedes elegir qué oído escucha. «Pequeño» entiende el español a medias.
- Una captura fallida dice lo que dijo PowerShell.
- El modelo que mira la pantalla no salía nunca como instalado: se preguntaba
  por la lista de modelos de conversar, donde no está a propósito. La vista no
  había funcionado ni una vez.
- Equipo dice si la voz natural va en la gráfica o en el procesador. En el
  procesador cada frase tarda bastante, que no es lo mismo que «funciona».
- Equipo dice quién ocupa la gráfica y tiene un botón para soltarla. Son 12 GB
  y la quieren tres cosas: el modelo que conversa, el oído y la voz.
- Descargar un modelo dice por dónde va, en gigas y por ciento, y si falla dice
  el motivo que da Ollama en vez de «Ollama rechazó la solicitud». Seis gigas
  sin decir nada no se distinguen de un cuelgue.
- El eco: hablando, ALPHA repetía tu frase palabra por palabra. Al bucle le
  llegaba la conversación entera en un solo mensaje, acabada en «ALPHA:», que es
  un prompt de autocompletar dentro de una API de chat. Ahora va por turnos.
- Hablando ya no recita lo guardado ni dice dónde está: contesta. Y los turnos
  ya conversados no se le pasan otra vez como dato.
- Equipo dice qué voz está sonando. Caer en la de Windows en silencio parecía
  que ALPHA sonaba así.
- La tecla que llama a ALPHA: Ctrl + Alt + Espacio en todo Windows trae la
  ventana al frente y abre la conversación. Combinación de una lista cerrada, no
  interrumpe si ya te está atendiendo, y fuera de Windows lo dice en vez de
  fingir. El sondeo de la ventana es la única ruta que no se audita, y la
  pulsación sí queda registrada.
- Redactar: correos, cartas y notas internas con lo que ALPHA sabe de tus
  proyectos, citando en qué se apoyó. No los manda: los lees, los corriges y los
  mandas tú. Lo corregido se guarda, y el Word lleva ese texto. El bucle también
  puede redactar, hablando.
- El oído, vivo: Whisper se queda cargado entre frases, en vez de arrancar de
  cero en cada una. Medido en MOONBIM, tres cuartas partes del tiempo era
  preparación. Se retira solo tras cinco minutos sin usarse, se puede apagar en
  Equipo, y si falla se oye por el camino de siempre.
- Hablando también hay bucle: las órdenes fijas siguen siendo instantáneas y el
  bucle entra solo cuando ninguna regla reconoció la frase. Se puede apagar en
  Equipo. Lo que espera permiso llega a la ventana también desde la voz.
- Reglas de carácter en los dos prompts: al grano, sin «claro» ni «por
  supuesto», sin repetir la pregunta y sin usar tu nombre en cada frase. Con un
  tope de tamaño, porque cada carácter entra en cada vuelta del modelo.
- «Qué sabes hacer» estaba dos días atrasada: no mencionaba abrir programas,
  mandar en el equipo, mirar la pantalla ni salir a internet.
- ALPHA nota cosas sin que se lo pidas (`motor/notice.py`): una reunión grabada
  y sin acta, apuntes sin fecha de hace semanas. Una sola por apertura, nunca la
  misma dos veces seguidas. Ver `docs/NOTAR.md`.
- El bucle ya puede mandar en el equipo y mirar la pantalla, así que
  escribiendo se hace lo mismo que hablando, y se encadena: «mira la pantalla y
  apunta el error» son dos pasos que nadie pidió uno a uno. Bloquear la sesión
  sigue sin dársele al modelo.
- Ver la pantalla: «mira la pantalla y dime qué error pone». La captura y un
  segundo modelo local, encadenados. La imagen no sale del PC. Necesita
  `qwen2.5vl:7b`, que se descarga en Equipo. Ver `docs/VER.md`.
- Salir a internet (`motor/outside.py`), lo único de ALPHA que lo hace: el
  tiempo y Wikipedia. Apagado de fábrica, con interruptor en Equipo. Lo único
  que sale es el sitio o el término. Ver `docs/INTERNET.md`.
- Mandar en el PC (`motor/control.py`): volumen, multimedia, bloquear la sesión
  y captura de pantalla, dicho hablando. Sin modelo, sin internet y sin
  dependencias. Ver `docs/MANDAR.md`.
- El bucle de agente (`motor/agent.py`): el modelo elige qué herramienta llamar
  y encadena, viendo el resultado de cada una. El permiso por niveles decide si
  se ejecuta; lo que no se puede deshacer se para y pregunta.

### Corregido
- Cortar una respuesta dicha con la voz natural dejaba el turno esperando para
  siempre: pausar un audio no avisa de que terminó. Pasaba en el panel desde
  que existe la voz natural.
- La animación medía cuadros y no tiempo: en un monitor de 144 Hz todo iba 2,4
  veces más rápido. Ahora dura lo mismo a 60, 144 y 240 Hz.
- La barra de progreso del motor de voz llenaba la tubería de `stderr` y dejaba
  el proceso bloqueado: ALPHA se habría quedado muda tras unas frases.
- Un motor de voz vivo pero callado tenía a ALPHA esperando 90 segundos con el
  procesador al máximo.
- Sin voz natural y sin voz en español en Windows, ALPHA se quedaba muda sin
  decir por qué. Ahora lo dice y nombra el instalador.
- Un paso del bucle que fallaba solo se le contaba al modelo, que podía
  contestar «Hecho» cuando no se hizo. Ahora el fallo va delante de lo que
  conteste.
- `_open` devolvía `"action"` donde el resto devuelve `"acted"`: abrir algo se
  anotaba como `DONE` en la bitácora y la ventana no sabía nombrarlo.
- Cada medición dejaba una conexión de SQLite abierta: `with` sobre una conexión
  cierra la transacción, no la conexión. La medición se consulta en cada
  arranque.

- Conversación por voz: Conversar escucha, transcribe, responde y lee la respuesta en voz alta por turnos, sin pulsar nada entre frases. El contexto vive en memoria y se pierde al colgar; lo hablado no se ejecuta como orden ni se guarda en el proyecto, y la bitácora registra los turnos sin su texto.
- Fuera el cálculo de ductos: la sección Ductos, el comando /ducto y su motor. Venía de la entrega 0.1.0 y se retira por decisión de alcance, no por un error: ALPHA va hacia un asistente, no hacia una calculadora con pestañas. Sigue en el historial de git si alguna vez hace falta.
- Fuera también las conversiones de unidades y el lector de números dictados, que se habían añadido sin pedirlos.
- La medición añade «Últimamente», la mediana de las 5 últimas veces. La de toda la historia arrastra lo de antes y tapa justo lo que se quiere ver cuando acabas de cambiar algo.
- «Volver a probar la gráfica» prueba de verdad: olvida lo decidido y vuelve a comprobar en el acto, en vez de pedir un segundo clic que el usuario tenía que adivinar.
- Si Whisper se replegó a la CPU, Equipo dice por qué y ofrece «Volver a probar la gráfica». Y DIAGNOSTICO_GRAFICA.cmd deja en un archivo todo lo que contesta el motor, sin pedir una consola.
- Los tramos de una transcripción suman siempre el total, y la línea dice si fue una prueba, un dictado o un tramo de reunión.
- ALPHA dice en qué se va una transcripción: arrancar Python, cargar las bibliotecas, leer el audio, cargar el modelo y transcribir. Cada etapa apunta el reloj y un tramo es la resta de dos.
- Confirmado en MOONBIM: con Whisper en la RTX 3060, transcribir baja de 3,1 s a 1,4 s, y un turno hablado completo queda en unos 2,1 s.
- Whisper puede correr en la gráfica. En Windows, las DLL de CUDA que instala pip no están en la ruta donde Windows las busca, así que ALPHA abre esas carpetas antes de importar nada, buscándolas en vez de adivinar su nombre; y el instalador lee el ctranslate2 que haya para pedir la versión de cuDNN que le toca. ALPHA lo intenta una vez, recuerda el resultado y se repliega solo al procesador si falla; lo decide el proceso padre por el código de salida, porque un CUDA incompleto tumba el proceso en vez de lanzar un error. Las bibliotecas van aparte, en ACTIVAR_GRAFICA.cmd, porque pesan cerca de 1 GB. Ver docs/WHISPER_GRAFICA.md.
- ALPHA dice dónde corre el modelo —en la gráfica, en la memoria del PC o repartido— y en qué se fue el tiempo de la última respuesta: cuánto en cargar el modelo y cuánto en escribir, con las palabras por segundo. Distingue «tardó porque se estaba cargando» de «tarda siempre».
- Ollama mantiene el modelo cargado media hora en vez de dos minutos: antes, en una conversación, casi cada turno pagaba otra vez la carga entera.
- ALPHA se mide a sí mismo: en Equipo, «Qué tarda ALPHA en este PC» lee la bitácora y dice cuántas veces y cuánto tarda cada operación en esta máquina, con un botón para copiar el resumen. Y docs/VALIDAR_MOONBIM.md es la ficha para estrenarlo en Windows.
- Los apuntes dejan de ser un único bloque de texto: cada uno es suyo, con su día, se quita por separado y se cita con fecha al buscar y al responder. Un apunte dictado ya no toca las notas del proyecto ni les sube la revisión, así que no pisa lo que estés escribiendo. Ver docs/APUNTES.md.
- Buscar en todo tiene pantalla propia en Memoria, con lo buscado iluminado donde está, de dónde sale cada pasaje y un botón para ir al proyecto. Antes solo se podía buscar escribiendo /busca en el chat. Ver docs/BUSCAR.md.
- Documentos del proyecto: arrastra un .txt, .md, .csv o un Word (.docx) y ALPHA lo lee, lo guarda y lo tiene en cuenta al responder y al buscar. PDF todavía no, y lo dice. Lo que falla se dice siempre. Ver docs/DOCUMENTOS.md.
- Los pendientes admiten hora —«el viernes a las 10», «mañana a las 9:30»— y ALPHA avisa cuando llega el momento, una sola vez, también de lo que venció mientras estaba cerrado. No interrumpe una reunión que se esté grabando. Ver docs/AVISOS.md.
- ALPHA responde apoyándose en lo que ya le contaste: antes de preguntarle al modelo, busca en notas, actas, reuniones guardadas, pendientes y lo hablado —de todos los proyectos— los pasajes que la pregunta toca, y se los da. Qué entra lo decide la búsqueda, no el modelo, con tope de seis pasajes y 1.800 caracteres. Debajo de la respuesta se ve en qué se apoyó. Ver docs/APOYARSE.md.
- Copia de seguridad: un zip con la base de datos y un texto legible de todo —notas, pendientes, reuniones guardadas y lo conversado, de todos los proyectos—, más cómo restaurarla. La base se copia con la copia propia de SQLite, no copiando el archivo. Un acta sigue descargándose en Word: el servidor ya distingue qué es cada descarga, en vez de mandar cualquier binario como si fuera un Word.
- Corregir y quitar: un pendiente se cambia entero con su fecha en palabras, o se quita, que no es lo mismo que darlo por hecho. Las reuniones guardadas y los proyectos también se pueden borrar, y un proyecto se puede renombrar. El último proyecto no se borra. Ver docs/DESHACER.md.
- Las reuniones se guardan. Antes solo cabía una por proyecto y la siguiente borraba la anterior: «Guardar y empezar otra» la archiva, y las guardadas se ven en Memoria con su día, se vuelven a abrir, se descargan en Word y las encuentra /busca. Volver a guardar una abierta la actualiza en vez de duplicarla.
- Sacar los pendientes del acta: ALPHA lee el borrador y propone lo que queda por hacer, con la fecha que el acta diga. Propone, no apunta: nada se guarda hasta que lo marcas. Lo que el modelo no haya copiado del acta se cae antes de verse. Ver docs/REUNIONES.md.
- Grabar la reunión desde ALPHA: graba por tramos de dos minutos y los va transcribiendo mientras la reunión ocurre, con su marca [hh:mm:ss]. Los tramos se solapan medio segundo largo a propósito, así que alguna palabra sale dos veces en la costura: perder la frase de un acuerdo es peor. Si el PC no sigue el ritmo lo dice y se pone al día al parar; nada se descarta. Ver docs/REUNIONES.md.
- Lo de hoy, de todos los proyectos: «qué tengo para hoy», «qué tengo esta semana» y «todo lo que tengo pendiente» cruzan los proyectos y dicen de cuál es cada cosa; por escrito son /hoy y /semana. Al abrir, ALPHA saluda con lo que haya para hoy y lo vencido, y calla si no hay nada. «Esta semana» termina el domingo.
- Pendientes: «recuérdame llamar a Hidrotec el viernes» apunta algo por hacer con su fecha, «qué tengo pendiente» lo lee con lo vencido primero y «ya hice lo del seguro» lo da por hecho. Se ven en Memoria con un botón «Ya está», los encuentra /busca y por escrito son /pendiente y /pendientes. Las fechas se leen en español hablado y **nunca se adivinan**: lo que no se entiende se guarda sin fecha y ALPHA lo dice. Ver docs/ORDENES_DE_VOZ.md.
- ALPHA sabe en qué día vive y con quién habla: cada respuesta se pide con la fecha y la hora de este PC, el proyecto abierto y, si lo escribes en Equipo · Sobre ti, tu nombre y una línea sobre ti. Los nombres de día y mes van en el código, porque el idioma del sistema no se puede dar por hecho. Se guarda en este PC, no entra en la bitácora, y se le dice al modelo que no suponga nada más ni invente fechas.
- ALPHA recuerda lo hablado: la conversación por voz se guarda en el proyecto, aparece en el hilo del Asistente, se puede buscar y se borra con «Borrar historial». Colgar ya no lo olvida: una conversación nueva arranca sabiendo lo anterior de ese proyecto. Las órdenes dictadas no se guardan como conversación, porque su efecto ya está en el proyecto. La bitácora sigue sin recoger una palabra de lo hablado. Cambia una promesa anterior, a petición del dueño. Ver docs/CONVERSACION.md.
- Preguntar por lo guardado: «qué apunté sobre el VEX-03» o `/busca VEX-03` busca en las notas, las actas y lo conversado de todos los proyectos, y devuelve cada pasaje diciendo de dónde sale. La búsqueda es determinista, sin modelo, y no se guarda como conversación. Ver docs/ORDENES_DE_VOZ.md.
- ALPHA ejecuta órdenes dictadas: apuntar una nota, leer las notas, decir o cambiar el proyecto abierto, repetir lo último y enumerar lo que entiende. Las reconoce una lista fija de reglas, no el modelo, y lo que el modelo conteste nunca se ejecuta. Borrar y cerrar no se aceptan dictados. La bitácora anota qué orden se ejecutó, nunca su texto. Ver docs/ORDENES_DE_VOZ.md.
- Pausar silencia el micrófono sin terminar la conversación, Saltar respuesta corta la lectura y vuelve a escuchar, y Cerrar ALPHA funciona en plena conversación. Un fallo a mitad dice en qué etapa fue y espera a Reanudar en lugar de tirar la sesión. La bitácora acredita si cada respuesta llegó a sonar o se cortó.

Organización del repositorio, archivo del prototipo inicial en C#, plan, criterios de validación y plantillas de seguimiento.

Correcciones propuestas sobre 0.1.1-rc2, aún sin número de versión propio:

- Un cierre rechazado o con fallo de bitácora ya no deja ALPHA sin aceptar operaciones. Antes había que terminar el proceso desde la consola.
- Cerrar la ventana a mitad de una operación ya no escribe un seguimiento de Python en la consola.
- El navegador que no admite grabación muestra su propio código MIC_UNSUPPORTED.
- ALPHA se abre en su propia ventana de Windows, con perfil de navegador separado, consola minimizada y cierre del servicio al cerrar la ventana. Sin Edge ni Chrome se mantiene la pestaña del navegador predeterminado.
- La ventana y la barra de tareas muestran el icono de ALPHA. Un segundo iniciador ya no levanta otro servicio: trae al frente la ventana abierta.
- CREAR_ACCESO_DIRECTO.cmd deja ALPHA en el menú inicio con su icono. Abierto desde ahí, arranca sin consola; el resultado de cada inicio queda en inicio.log y un fallo se avisa en pantalla.

## 0.1.1-rc2 · 22 de diciembre de 2026

- ALPHA se publica bajo Apache 2.0, con LICENSE y NOTICE. Hasta ahora no tenía licencia declarada, así que nadie sabía qué podía hacer con él, ni ALPHA podía tomar nada prestado.
- Whisper le pregunta a la tarjeta qué formatos de número admite en vez de suponerlo. Idea tomada de OpenJarvis, citada en NOTICE.
- ALPHA abre cosas del PC: «abre Revit», «abre la carpeta de Torre Norte», «abre aemet.es». Es lo primero que hace fuera de su propia base de datos.
- Cada proyecto puede tener su carpeta en el disco, comprobada al guardarla.
- Se corrigió un fallo de inicio del diagnóstico de Windows al buscar nvidia-smi.exe. Faltaba importar pathlib en rc1.
- Las lecturas de CPU, memoria, gráfica y discos se realizan por separado. Una lectura no disponible se indica en Equipo.
- Se oculta la descarga de modelos hasta comprobar el inventario de Ollama. Probar Whisper queda junto a los datos del equipo.
- Se incorporaron pruebas de diagnóstico con interfaces de Windows simuladas. La prueba de sonido en MOONBIM sigue pendiente.

## 0.1.1-rc1 · 22 de diciembre de 2026

- Registro cerrado de herramientas, validación de solicitudes y control de concurrencia.
- Bitácora local por operación, comprobantes de integridad y panel en Equipo.
- Dictado en PCM mono de 16 kHz cuando el navegador lo permite, diagnóstico por etapa y comprobación local de Whisper.
- Pruebas con proyectos temporales y motores simulados. La validación en Windows con voz real sigue pendiente.
- La base de proyectos sigue siendo compatible con 0.1.0. Se crea audit.sqlite por separado.

## [0.1.0](https://github.com/glunabim-oss/ALPHA-asistente/tree/474a975) — 22 de diciembre de 2026

Primera entrega en Python para Windows. Incluye interfaz en el navegador local, memoria SQLite por proyecto, diagnóstico, cálculo de velocidad en ductos, conexión a Ollama, actas editables en Word y reconocimiento opcional de voz en CPU.

El código se recuperó del paquete distribuido. El identificador del commit de importación es nuevo. La validación en MOONBIM está pendiente.
