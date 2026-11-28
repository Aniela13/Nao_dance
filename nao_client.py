"""Puente SDK aislado: JSON por tuberías, nunca una shell."""
import json
import subprocess
from config import ROOT
from speech_text import clean_text


class NaoError(Exception):
    pass


class NaoClient:
    def __init__(self, config):
        self.config = config

    def say(self, text):
        c = self.config
        text = clean_text(text, c.max_response)
        if not text:
            raise NaoError('No hay texto pronunciable.')
        request = {'text': text, 'ip': c.nao_ip, 'port': c.nao_port,
                   'language': c.voice_language, 'speed': c.speed, 'sdk': c.sdk}
        try:
            result = subprocess.run([c.nao_python, str(ROOT / 'tts_bridge.py')],
                                    input=json.dumps(request), text=True,
                                    capture_output=True, timeout=c.nao_timeout, check=False)
            replies = [s[10:] for s in result.stdout.splitlines() if s.startswith('TTS_REPLY:')]
            reply = json.loads(replies[-1]) if replies else {}
            if not isinstance(reply, dict):
                raise NaoError('Respuesta inválida del puente NAOqi.')
            if result.returncode or reply.get('ok') is not True:
                if reply.get('code') == 'language_unavailable':
                    languages = reply.get('available_languages', [])
                    available = ', '.join(clean_text(item, 80) for item in languages
                                          if isinstance(item, str)) if isinstance(languages, list) else ''
                    raise NaoError('La voz %s no está instalada en el NAO. Voces disponibles: %s. '
                                   'Configura NAO_LANGUAGE y RESPONSE_LANGUAGE o instala la voz requerida.'
                                   % (c.voice_language, available or 'sin información'))
                if reply.get('code') == 'speech':
                    raise NaoError('NAO conectado, pero falló el servicio de voz ALTextToSpeech.')
                raise NaoError('No se pudo conectar el puente NAOqi: revisa IP, puerto y SDK.')
        except subprocess.TimeoutExpired as exc:
            raise NaoError('NAO no respondió a tiempo; la voz podría seguir en el robot.') from exc
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            raise NaoError('No se pudo usar el puente NAOqi; revisa NAO_PYTHON y el SDK.') from exc
