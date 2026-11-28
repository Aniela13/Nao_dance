"""HTTP local sin proxies, redirecciones, herramientas ni estado de conversación."""
import json
import socket
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from prompts import SYSTEM_PROMPT
from speech_text import clean_text


class LLMError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LLMClient:
    def __init__(self, config):
        self.config = config
        self.http = build_opener(ProxyHandler({}), NoRedirect())

    def generate(self, message):
        c = self.config
        if not message.strip() or len(message) > c.max_input:
            raise LLMError('Entrada vacía o demasiado larga (máximo %s caracteres).' % c.max_input)
        payload = {'model': c.model, 'stream': False, 'think': False,
                   'messages': [
                       {'role': 'system', 'content': SYSTEM_PROMPT.format(
                           language=c.language, max_response=c.max_response)},
                       {'role': 'user', 'content': message}],
                   'options': {'temperature': c.temperature, 'top_p': c.top_p,
                               'num_predict': c.num_predict}}
        request = Request(c.ollama_url + '/api/chat',
                          data=json.dumps(payload).encode('utf-8'),
                          headers={'Content-Type': 'application/json'})
        try:
            # Comprobar aliases remotos sin enviar todavía el mensaje del usuario.
            show = Request(c.ollama_url + '/api/show',
                           data=json.dumps({'model': c.model}).encode('utf-8'),
                           headers={'Content-Type': 'application/json'})
            with self.http.open(show, timeout=c.timeout) as response:
                metadata_raw = response.read(1048577)
            if len(metadata_raw) > 1048576:
                raise LLMError('Metadatos del modelo demasiado grandes.')
            metadata = json.loads(metadata_raw)
            if not isinstance(metadata, dict) or metadata.get('error'):
                raise LLMError('No se pudo verificar el modelo local.')
            if metadata.get('remote_model') or metadata.get('remote_host'):
                raise LLMError('El modelo apunta a la nube. Selecciona un modelo local descargado.')
            with self.http.open(request, timeout=c.timeout) as response:
                raw = response.read(1048577)
            if len(raw) > 1048576:
                raise LLMError('Respuesta de Ollama demasiado grande.')
            data = json.loads(raw)
            if not isinstance(data, dict) or data.get('error'):
                raise LLMError('Ollama devolvió un error; revisa el modelo local.')
            result = data.get('message', {})
            text = result.get('content') if isinstance(result, dict) else None
            if not isinstance(text, str):
                raise LLMError('Ollama no devolvió texto válido.')
            text = clean_text(text, c.max_response)
            if not text:
                raise LLMError('Ollama devolvió una respuesta vacía.')
            return text
        except HTTPError as exc:
            if exc.code == 404:
                raise LLMError('Modelo no encontrado. Descárgalo con ollama pull y revisa OLLAMA_MODEL.') from exc
            raise LLMError('Ollama devolvió HTTP %s; revisa su servidor y modelo.' % exc.code) from exc
        except (URLError, OSError, socket.timeout) as exc:
            raise LLMError('No se pudo consultar Ollama: revisa el servidor local y el timeout.') from exc
        except (ValueError, UnicodeError) as exc:
            raise LLMError('Ollama devolvió JSON inválido.') from exc
