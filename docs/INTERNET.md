# Salir a internet

Todo lo demás de ALPHA pasa en este PC: los apuntes, las actas, la voz, el
modelo, la búsqueda. Esto no. Por eso vive en su propio archivo
(`motor/outside.py`), con su propio interruptor, y **apagado de fábrica**.

## Qué sale, exactamente

| para | sale | servicio |
|---|---|---|
| el tiempo | el nombre del sitio que preguntes | Open-Meteo |
| Wikipedia | el término que busques | Wikipedia en español |

**Lo que no sale nunca:** tus apuntes, tus actas, tus pendientes, tus
documentos, el nombre de tus proyectos, tu nombre, tu correo.

Eso no es una promesa, es la forma del código: las funciones de `outside.py`
reciben **una palabra** y devuelven un dato. No reciben la base ni tienen cómo
leerla. Hay una prueba que guarda tu nombre y una nota con «VEX-03», pregunta el
tiempo, y comprueba que ninguna de esas palabras aparece en la petición.

Tampoco se manda **quién eres**. La cabecera dice `ALPHA/0.1 (asistente local)`,
como cualquier programa, sin nada tuyo dentro. Hay una prueba de eso también.

Ninguno de los dos servicios pide cuenta ni clave.

## El interruptor

Está en **Equipo · Salir a internet**, apagado mientras no lo enciendas. Ahí
también se guarda **tu sitio**, para cuando preguntes el tiempo sin decir dónde.

Apagarlo **no borra la ciudad**: volver a encenderlo no debería obligarte a
escribirla otra vez.

## Apagado, no se intenta

No es que ALPHA salga y le digan que no. Apagado:

- Las órdenes habladas (`qué tiempo hace`, `qué es un recuperador de calor`)
  contestan que está apagado y **dónde se enciende**, sin tocar la red.
- Y al modelo **ni se le ofrecen** esas dos herramientas: no aparecen en el
  catálogo que recibe. No se puede pedir lo que no existe.

Lo segundo es lo que de verdad lo cierra. Una herramienta que se niega sigue
estando ahí; una que no está en el catálogo, no.

## Lo que dirías

«Qué tiempo hace» · «qué tiempo hace en Valencia» · «el tiempo en Madrid» ·
«va a llover mañana» · «qué es un recuperador de calor» · «quién fue Carrier» ·
«busca en wikipedia ventilación».

Escribiéndolo funciona igual: el bucle de agente tiene las mismas dos
herramientas.

## Dos cosas que encontró probarlo

**«Sube el volumen del VEX-03» no es subir el sonido.** En climatización el
volumen es caudal de aire. Ese fue el motivo de exigir que una orden del PC sea
la frase entera, y el mismo cuidado aplica aquí.

**«Va a llover mañana» tomaba «mañana» por una ciudad** y la buscaba en el mapa.
Ahora, si lo que queda tras la pregunta son solo palabras de tiempo —«mañana»,
«el viernes», «esta tarde», «el fin de semana»—, vale tu sitio guardado. Se
comparan palabra a palabra y **todas**: por eso «La Coruña» y «Las Palmas» siguen
siendo ciudades.

## Lo medido y lo no medido

El tiempo está comprobado contra la API real, también desde la ventana: pregunta
escrita, el modelo pide la herramienta, y la respuesta llega con la temperatura
de verdad.

**Wikipedia no.** Desde donde se ha desarrollado ALPHA, Wikipedia responde 429
—demasiadas peticiones desde una IP compartida—, así que la llamada en vivo no
se ha visto funcionar. Lo que sí está probado es que un 429 se dice con palabras
y no rompe nada. En tu PC, con tu propia IP, debería ir; si no, dímelo.

Un servicio caído, lento o ilegible se dice y ya: 12 segundos de espera como
tope, para que no pueda colgar una conversación.
