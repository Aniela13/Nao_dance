# Inspección previa al chat (27/11/2026)

Ubuntu 24.04.4 x86_64, Python 3.12.3. `.venv` permite importar `qi==3.1.5`.
No hay `python2.7` ni `ollama` en PATH, pero HTTP localhost:11434 responde y
reporta el modelo local `qwen3:4b`. No se ha conectado ni hecho hablar al robot.

El SDK clásico NAOqi 2.8 se distribuye para Python 2.7 y sistemas antiguos
(Linux Ubuntu 16.04 de 64 bits). No se debe importar ese binario desde Python 3.12.
Fuente: https://doc.aldebaran.com/2-8/dev/python/install_guide.html
Distribuciones V6: https://github.com/aldebaran/nao6-doc-sdk

También existen bindings oficiales LibQi para Python moderno:
https://github.com/aldebaran/libqi-python . Su importación en esta laptop está
verificada; eso no demuestra compatibilidad de voz con cualquier firmware.
Consultar la versión instalada del robot y usar el SDK adecuado para su sistema,
arquitectura y ABI. No actualizar firmware automáticamente.

Decisión: aplicación Python >=3.10 sin SDK importado; proceso de voz aislado
`tts_bridge.py`, protocolo JSON por stdin/stdout, timeout y sin shell. Soporta
`qi.Session` en Python 3 o `naoqi.ALProxy` en Python 2.7 mediante NAO_SDK.
El puente solo obtiene ALTextToSpeech. No reutiliza robot.py/bridge.py porque
contienen movimiento. Python 2.7 solo se usa si lo requiere el SDK antiguo.

## Ajuste durante la verificación

Ollama HTTP reporta versión 0.40.16. La plantilla local de `qwen3:4b` abre
`<think>` y devolvió razonamiento como contenido incluso con `think=false`.
Se descargó `qwen2.5:1.5b` (aprox. 986 MB), sin cambiar ni borrar Qwen3,
para usar un modelo sin ese modo como predeterminado. El ejecutable existente
se localizó después en `/home/aniela/.local/ollama/bin/ollama` (fuera del PATH).

## Diagnóstico posterior del servicio de voz

Con la IP actualizada a `169.254.32.225`, el enlace Ethernet NAO-direct está
activo y la conexión NAOqi/TCP 9559 funciona. Se consultó ALTextToSpeech:
idiomas instalados `Japanese`, `Chinese`, `English`; idioma actual `English`,
velocidad 100. No está instalada la voz `Spanish`, causa del rechazo del puente.
La prueba del puente confirmó el error específico sin llamar a `say` en el robot.
Para probar temporalmente en inglés sin modificar `.env`:
`NAO_LANGUAGE=English RESPONSE_LANGUAGE=inglés python3 main.py`.
El puente ahora informa los idiomas disponibles. Pasaron 33 pruebas.
