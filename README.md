# Chat por terminal: NAO V6 + Ollama local

Aplicación Python >=3.10, zero-shot: cada consulta contiene exactamente el prompt
actual de sistema y el mensaje actual. No guarda historial, no tiene ejemplos,
RAG, herramientas, agentes ni movimientos. El panel NAO Studio preexistente se
documenta más abajo; el chat no lo importa ni lo inicia.

## Compatibilidad antes de instalar

Lee [COMPATIBILITY.md](COMPATIBILITY.md). Esta laptop tiene Ubuntu 24.04,
Python 3.12 y `.venv` con `qi==3.1.5` importable. El SDK clásico NAOqi 2.8
requiere Python 2.7 y un sistema/arquitectura compatibles; no instales un paquete
arbitrario llamado naoqi desde PyPI. Los [bindings oficiales qi](https://github.com/aldebaran/libqi-python)
son una alternativa moderna, pero hay que verificar el firmware y la voz en cada robot.

El chat llama a `tts_bridge.py` con el intérprete elegido en `NAO_PYTHON`.
Intercambia un objeto JSON por stdin y una respuesta `TTS_REPLY:` por stdout,
sin servidor HTTP adicional ni shell. El proceso termina después de cada frase.
Con `NAO_SDK=qi` utiliza `qi.Session`; con `NAO_SDK=naoqi`, el SDK clásico
`ALProxy` en Python 2.7. Solo solicita `ALTextToSpeech`.

## 1. Instalar y ejecutar Ollama

Instala Ollama desde [su descarga oficial](https://ollama.com/download).
En Linux puedes descargar e inspeccionar el instalador antes de ejecutarlo:

```bash
curl -fsSL https://ollama.com/install.sh -o /tmp/ollama-install.sh
less /tmp/ollama-install.sh
sh /tmp/ollama-install.sh
```

Ejecuta un servidor local con funciones de nube desactivadas:

```bash
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

Si ya existe un servicio, configura esas variables en ese servicio y reinícialo;
no inicies otro servidor en el mismo puerto. La aplicación no arranca ni
reconfigura Ollama. Desactivar la nube en el servidor evita también que un alias
local apunte a un modelo remoto. No se necesita iniciar sesión ni una API key.
La descarga inicial del instalador/modelo necesita internet; las consultas se
procesan localmente. El cliente bloquea URLs remotas, proxies HTTP y redirecciones; consulta
`/api/show` sin mensajes para rechazar metadatos `remote_model`/`remote_host`
antes de consultar el modelo.

## 2. Descargar y seleccionar un modelo

En otra terminal:

```bash
ollama pull qwen2.5:1.5b
ollama list
curl http://127.0.0.1:11434/api/tags
```

Selecciona ese nombre exacto con `OLLAMA_MODEL=qwen2.5:1.5b`, o un modelo local
que quepa en tu RAM/VRAM. No uses variantes cloud ni aliases remotos.
`think=false` solicita respuesta sin razonamiento adicional; usa un modelo y una
versión de Ollama que soporten esa opción. No se envían ejemplos ni herramientas.
La inspección inicial encontró `qwen3:4b`, cuya plantilla en este servidor no
respeta `think=false`. Se usa Qwen2.5 sin razonamiento como valor inicial.
Ollama no está en PATH en esta laptop, pero su API local está disponible.
Su ejecutable está en `~/.local/ollama/bin/ollama`; puedes usar esa ruta para
`list` y `pull`, o añadir `~/.local/ollama/bin` al PATH.

## 3. Configurar el NAO y los parámetros

```bash
cp .env.example .env
```

Edita `NAO_IP` con la dirección anunciada por tu robot; `NAO_PORT=9559` es el
puerto habitual, configurable. Conecta computadora y robot a la misma red.
No se asume que la IP de una sesión anterior siga vigente. El valor inicial
127.0.0.1 es un marcador: cámbialo para usar un robot real.

`RESPONSE_LANGUAGE` controla el prompt; `NAO_LANGUAGE=Spanish` debe coincidir
con un idioma instalado en el sintetizador. Si cambias idioma, configura ambos.
`NAO_SPEED` admite 50–200, inicialmente 100. También puedes configurar
`TEMPERATURE`, `TOP_P`, `NUM_PREDICT`, los timeouts y límites de caracteres.
Se rechazan valores fuera de rango. El prompt editable está en `prompts.py`.

`.env` admite líneas `CLAVE=valor`, comillas exteriores y comentarios en líneas
separadas. No expande variables, no ejecuta comandos, no admite comentarios al
final de un valor. Variables ya exportadas tienen prioridad. Se lee el `.env`
del directorio de la aplicación, independientemente de dónde ejecutes Python.

## 4. Instalar dependencias

Para probar solo Ollama no hay dependencias externas:

```bash
python3 -m venv .venv-chat
.venv-chat/bin/python main.py --sin-nao
```

Para el puente moderno, en un Python compatible con el wheel oficial:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

`requirements.txt` conserva `qi==3.1.5`, dependencia del puente y del panel
existente; HTTP, JSON, configuración, limpieza y CLI usan la biblioteca estándar.
El chat usa `.venv/bin/python` para voz si existe, o su propio intérprete.
Puedes fijarlo con `NAO_PYTHON=/ruta/absoluta/al/python` en `.env`.
No es una línea de comandos: indica únicamente el ejecutable.

Para el SDK clásico, instala la distribución oficial compatible con tu firmware
y configura `PYTHONPATH` según la [guía NAOqi 2.8](https://doc.aldebaran.com/2-8/dev/python/install_guide.html).
En ese caso no instales el requirements moderno en Python 2.7:

```dotenv
NAO_PYTHON=/ruta/al/python2.7
NAO_SDK=naoqi
```

Comprueba el entorno de voz por separado: `/ruta/al/python -c "import qi"`
o `/ruta/al/python2.7 -c "from naoqi import ALProxy"`. El puente heredará
`PYTHONPATH`; el chat principal permanece en Python 3.10 o posterior.

## 5. Ejecutar

```bash
python3 main.py
```

Escribe un mensaje y pulsa Enter. Verás la respuesta antes de enviarla a voz.
`salir`, `exit`, `quit`, Ctrl+C o fin de entrada terminan el chat. Si falla
Ollama puedes escribir otra consulta. Si falla el robot, la respuesta permanece
en pantalla y el siguiente turno vuelve a intentar voz. No hay reintento automático
que pueda duplicar una frase. Un timeout del puente no garantiza que una frase
ya enviada deje de sonar en el robot.

## 6. Probar sin NAO

```bash
python3 main.py --sin-nao
printf 'Hola, ¿qué puedes hacer?\nsalir\n' | python3 main.py --sin-nao
python3 -m unittest discover -s tests -v
```

Este modo no inicia el puente ni conecta al robot. Usa el servidor Ollama real,
no una respuesta fija. Las pruebas automatizadas incluyen un HTTP local simulado
para comprobar el cuerpo de cada solicitud, ausencia de historial, errores HTTP,
respuesta vacía/JSON inválido, timeout, limpieza y continuidad del bucle.

## Verificación realizada

El 27/11/2026 se completó el flujo real `main.py --sin-nao` con el Ollama local
y `qwen2.5:1.5b`. A «Hola, ¿qué puedes hacer?» contestó «¡Hola! Soy un asistente
conversacional creado para ayudarte. ¿En qué te puedo ser útil hoy?»; una segunda
consulta aritmética recibió «¡Dos más dos es cuatro!». El programa salió con
`salir` y código 0. Estos son resultados de prueba, no ejemplos del prompt.

Pasaron 32 pruebas Python, incluidas las preexistentes del panel. Se verificó
la importación de qi en el entorno local, pero no se conectó ni se probó la voz
en el NAO físico. El puente clásico Python 2.7 no se ejecutó porque ese intérprete
no está instalado; su validación con el SDK real queda pendiente.

## Límites y tratamiento del texto

Entrada máxima inicial: 2000 caracteres. Respuesta: 600 caracteres y presupuesto
de 180 tokens generados. El prompt recomienda hasta tres frases y 80 palabras;
los límites de caracteres se aplican también fuera del modelo. Respuestas
excesivas pueden quedar cortadas. El HTTP tiene timeout configurable y límite de
lectura de 1 MiB. La entrada excesiva se descarta antes de consultar Ollama.

Se eliminan bloques de código, etiquetas, URLs, emojis, caracteres de control y
marcado NAOqi entre barras invertidas. Se conservan letras, números y puntuación
sencilla. El puente vuelve a limpiar el texto. La salida se trata exclusivamente
como texto: no se evalúa, no se ejecuta y no selecciona funciones ni servicios.
El prompt no garantiza que el modelo siempre respete el estilo o diga hechos
correctos; ninguna respuesta puede activar movimientos desde esta aplicación.

## 7. Problemas comunes

- Ollama inaccesible: verifica `/api/tags`, puerto, servidor y `OLLAMA_URL`.
  Solo se permiten HTTP localhost, 127.0.0.1 o ::1, sin ruta ni credenciales.
- HTTP 404/modelo inexistente: usa `ollama list`, descarga con `ollama pull` y
  copia el nombre exacto a `.env`.
- Timeout: el primer turno puede cargar el modelo. Aumenta `OLLAMA_TIMEOUT`,
  reduce `NUM_PREDICT` o elige un modelo más pequeño.
- `ollama` no encontrado pero HTTP funciona: el servidor puede estar en otro
  entorno; usa su instalación para gestionar modelos o añade su binario al PATH.
- NAO no disponible: comprueba IP, TCP 9559, red/firewall, idioma instalado y
  `NAO_PYTHON`. No es necesario despertar ni preparar motores para este chat.
- Error al importar qi/naoqi, ELF, biblioteca compartida o ABI: comprueba Python,
  arquitectura y sistema del SDK. Cambia el intérprete aislado; no copies un
  módulo binario de Python 2 a Python 3. Consulta COMPATIBILITY.md.
- Voz Spanish no instalada: el puente muestra los idiomas disponibles. Para
  probar temporalmente en inglés sin editar `.env`, ejecuta
  `NAO_LANGUAGE=English RESPONSE_LANGUAGE=inglés python3 main.py`. Para voz
  española se necesita instalar el paquete compatible con el firmware/licencia
  del robot mediante las herramientas del fabricante; cambiar `.env` no instala voces.
- Texto visible sin voz: repite la comprobación de conexión/SDK y verifica que
  Spanish esté entre los idiomas de ALTextToSpeech. Nunca se cierra el bucle
  por un fallo normal del puente.

Referencias: [API chat Ollama](https://docs.ollama.com/api/chat),
[Ollama local](https://docs.ollama.com/quickstart),
[ALTextToSpeech](https://doc.aldebaran.com/2-8/naoqi/audio/altexttospeech-api.html).

---

# NAO Studio

Panel local en español para teleoperación y una coreografía inicial de brazos y cabeza. Sin dependencias para el modo demo.

## Probar ahora

```bash
python3 server.py
```

Abre http://127.0.0.1:8765. Selecciona **Demo**, conecta y pulsa **Preparar**. Mantén WASD o los botones para caminar; suelta para parar. A/D giran. Elige velocidad y pulsa Reproducir para el baile. La demo simula estados, no física ni equilibrio.

## Robot real (Python 3)

Conexión verificada con NAO V6 y NAOqi 2.8.7.4 usando el SDK oficial `qi==3.1.5` en Python 3.12.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
python3 server.py
```

El servidor utiliza `.venv/bin/python` para el puente. Opcionalmente define `NAO_PYTHON` con la ruta de otro Python 3 que tenga `qi` instalado.

Conecta el cable y activa el perfil:

```bash
nmcli connection up NAO-direct
```

La laptop usa `169.254.190.1/16`. Tras el reinicio, el robot anunció `169.254.136.202`; consulta su IP con una pulsación breve del pecho si cambia. El panel permite editarla.

Selecciona Robot real e introduce la IP. **Conectar solo consulta el robot**. Preparar ordena despertar, StandInit y preparación de marcha. Comprueba que esté en el suelo, con espacio y el cable libre antes de preparar o mover. La coreografía aún necesita validación física.

## Comportamiento

- Servidor limitado a 127.0.0.1 con token por sesión. No exponerlo a internet.
- El puente `bridge.py` ejecuta el SDK `qi`; servidor y puente usan Python 3.
- Watchdog independiente en el puente: intenta parar tras 0.8 segundos sin heartbeat del navegador. El navegador envía señales cada 0.2 segundos y para al perder foco.
- El baile usa `pCall("angleInterpolation", ...)` con el ID de tarea del robot, se cancela por ID y excluye caminar simultáneamente. No se cambian las protecciones de caída o colisión.
- Parar detiene marcha y la tarea del baile; no desactiva motores. Descansar ejecuta `rest`.
- La parada por software no garantiza detener un robot cuyo enlace de red se ha perdido. Mantén acceso a los controles físicos del modelo. La coreografía y la integración real necesitan validación en tu NAO.
- No incluye cámara, audio, editor de coreografías ni sincronización musical.

## Verificar

```bash
python3 -m unittest discover -s tests -v
```

Referencias: [SDK Python](https://doc.aldebaran.com/2-8/dev/python/install_guide.html), [marcha](https://doc.aldebaran.com/2-8/naoqi/motion/control-walk-api.html), [articulaciones](https://doc.aldebaran.com/2-8/naoqi/motion/control-joint-api.html).

## Conexión verificada en esta laptop (27 de noviembre de 2026)

Perfil NetworkManager `NAO-direct`, interfaz `enp44s0`. Laptop: `169.254.190.1/16`; NAO (`nao.local`): `169.254.190.110`. Se verificaron TCP 9559 (NAOqi), 80 (web) y 22 (SSH), sin enviar órdenes de movimiento. Wi-Fi permanece activo. La IP del robot puede cambiar.

Para reactivar este perfil al conectar el cable:

```bash
nmcli connection up NAO-direct
```

Para volver al perfil Ethernet anterior:

```bash
nmcli connection up 'Wired connection 1'
```

Falta instalar/configurar el SDK compatible e identificar la versión de NAOqi.

Última conexión verificada: `169.254.136.202`, NAOqi `2.8.7.4`, consulta desde Python 3.12 sin movimientos.

## Control de brazos, manos y velocidad

- Marcha: deslizador de 5 a 40% de la velocidad máxima normalizada de NAO (valor inicial: 20%). Se aplica también a los giros; retroceso al 75% del valor seleccionado.
- Brazos/manos: velocidad independiente de 5 a 30% de la máxima articular (inicial: 10%).
- Cada brazo permite ajustar hombro (dos ejes), codo (dos ejes), muñeca y apertura de mano. Cambia una articulación y suelta el deslizador para ejecutar. Los valores son objetivos, no telemetría continua.
- Apertura: 0% cierra y 100% abre. NAO acciona los dedos de cada mano juntos.
- «Leer posición actual de brazos» consulta los sensores y actualiza los controles; también se consultan al conectar y preparar.
- No se permite iniciar brazos durante marcha/baile, ni caminar durante un movimiento articular. PARAR cancela la tarea por su ID en NAOqi.
- Se aplican rangos conservadores del panel y se verifican los límites del robot antes de enviar cada objetivo. Las protecciones del robot permanecen activas.

Validación: 11 pruebas automáticas y lectura real de articulaciones/límites. Los nuevos movimientos de brazos no fueron ejecutados automáticamente en el robot.

## Modo fiesta y música

Dos coreografías originales: Estadio (estilo Waka Waka) y Fiesta (estilo Salió el Sol). Usan 14 articulaciones de brazos, manos y cabeza, con frases de intensidad variable y pies apoyados. No reproducen las coreografías oficiales ni incluyen las grabaciones comerciales.

- Instrumental original sintetizada incluida: percusión, bajo y melodía; no necesita descargar audio.
- Para tu canción, selecciona «Mi canción», carga un MP3/WAV/OGG y elige el segundo de inicio. El archivo se decodifica en el navegador, no se sube al servidor ni al robot. Suena por la laptop.
- Ajusta BPM (70–130), duración (32/64/128 tiempos), energía (40–100%), velocidad (50/75/100%) y volumen. El BPM no se detecta automáticamente. El cambio de velocidad del archivo también cambia su tono.
- Música y baile comparten entrada de dos segundos y tempo; la sincronización es aproximada y depende de la latencia de red y reproducción. El cierre del robot dura dos segundos.
- PARAR, pérdida de foco, fin del archivo y pérdida del enlace del panel detienen la reproducción y solicitan detener el robot. El watchdog del robot sigue activo.
- Antes de lanzar la rutina se comprueban límites físicos y velocidades articulares (hasta 45% del máximo reportado). Reduce tempo/intensidad si se rechaza una combinación.

Validación: 15 pruebas Python; pruebas de lógica de audio con Web Audio simulado (`node tests/test_music.cjs`); comprobación de sintaxis JavaScript. Se consultaron límites y posiciones del NAO para validar las rutinas predeterminadas sin ejecutarlas. Falta comprobar baile y audio físicamente y revisar la interfaz en navegador.

## Parada prioritaria y canciones originales

PARAR TODO utiliza un canal IPC independiente entre servidor y puente. No espera el bloqueo de las llamadas ordinarias. Cancela primero la tarea articular por su ID y después detiene la marcha. Los movimientos en preparación comprueban si hubo una parada antes/después de enviarse; si una tarea se crea durante la parada, se cancela al obtener su ID. Si falla la cancelación se informa «Parada sin confirmar». Espacio y Escape tienen prioridad incluso con foco en un deslizador.

El modo musical inicial ahora es «Canción original · YouTube oficial», con los videos oficiales de Shakira y Don Omar. Requiere internet y que YouTube permita la reproducción integrada. Puede haber anuncios; la sincronización no está garantizada. No se descargaron ni extrajeron los audios de esos videos. Para reproducir sin internet se requiere un archivo local obtenido por el usuario.

El panel explica los gestos de cada rutina; son secuencias originales de tren superior, no copias de las coreografías oficiales.

Pruebas: 19 Python, incluyendo parada con los bloqueos de servidor/robot ocupados, fallo de cancelación y cancelación de tarea enviada durante la parada; `node tests/test_stop_ui.cjs` verifica los atajos con foco en controles; `node tests/test_music.cjs` verifica la lógica local de audio. La reproducción integrada y la parada durante un baile físico necesitan validación con el usuario.

## Saludo y panel oscuro

Interfaz oscura en tonos grafito con controles sobrios, disposición adaptable y parada fija al pie. En Conexión, pulsa **Preparar** y después **Saludar con la mano**: el brazo derecho se eleva, hace un gesto breve y regresa a su posición leída por sensores (10 segundos). No envía objetivos a cabeza, brazo izquierdo ni piernas. Usa validación de límites y velocidades, tarea cancelable y watchdog existentes.

Validación: 20 pruebas Python y pruebas JavaScript de audio/parada. El saludo no se ejecutó en el robot físico. La inspección visual en navegador quedó pendiente por indisponibilidad de la herramienta de vista previa. Reinicia el servidor Python para cargar la nueva operación y recarga el panel.

## Preparación y conexión

Preparar y Descansar disponen de hasta 90 segundos de respuesta para transiciones de postura; las consultas ordinarias mantienen 6 segundos. Un lector independiente procesa respuestas del puente sin que los registros del SDK oculten mensajes en el búfer. Si vence el plazo, el canal ordinario queda bloqueado hasta reconectar para no confundir respuestas tardías; PARAR conserva su canal independiente. Durante Preparar se muestra el progreso y se evitan solicitudes periódicas en espera. Una preparación fallida deja el robot sin habilitar para movimiento.

Validación: 24 pruebas Python, incluidas espera de preparación, mensajes del SDK, aislamiento de respuestas tardías y preparación fallida; pruebas JavaScript de música y parada.
