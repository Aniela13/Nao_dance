import io
import json
import os
import subprocess
import sys
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from config import Config
from llm_client import LLMClient, LLMError
from nao_client import NaoClient, NaoError
from speech_text import clean_text
import main


class ChatTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, {}, clear=True):
            self.config = Config.from_env()

    def test_http_is_stateless_and_recovers(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path == '/api/show':
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{}')
                    return
                requests.append(body)
                mode = requests[-1]['messages'][-1]['content']
                self.send_response(404 if mode == 'missing' else 200)
                self.end_headers()
                self.wfile.write(b'bad' if mode == 'bad' else json.dumps(
                    {'message': {'content': '' if mode == 'empty' else 'Hola. \\rspd=999\\'}}).encode())
        server = HTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = LLMClient(replace(self.config, ollama_url='http://127.0.0.1:%s' % server.server_port))
            self.assertEqual(client.generate('uno'), 'Hola.')
            self.assertEqual(client.generate('dos'), 'Hola.')
            for body in requests:
                self.assertEqual([m['role'] for m in body['messages']], ['system', 'user'])
                self.assertFalse(body['stream'])
                self.assertNotIn('tools', body)
            self.assertNotIn('uno', json.dumps(requests[1]))
            for mode in ('missing', 'empty', 'bad'):
                with self.assertRaises(LLMError):
                    client.generate(mode)
            self.assertEqual(client.generate('recuperado'), 'Hola.')
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_connection_failure_and_limits(self):
        with patch('llm_client.build_opener') as opener:
            opener.return_value.open.side_effect = TimeoutError()
            client = LLMClient(self.config)
            with self.assertRaises(LLMError):
                client.generate('hola')
            with self.assertRaises(LLMError):
                client.generate('x' * (self.config.max_input + 1))

    def test_remote_model_rejected_before_sending_message(self):
        with patch('llm_client.build_opener') as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"remote_model":"hidden","remote_host":"https://ollama.com"}'
            with self.assertRaisesRegex(LLMError, 'nube'):
                LLMClient(self.config).generate('Mensaje privado')
            self.assertEqual(opener.return_value.open.call_count, 1)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(json.loads(request.data), {'model': self.config.model})

    def test_sanitizer(self):
        result = clean_text('Hola \\rspd=999\\ <tag> ```python\nprint(1)``` 😀\x1b[31m https://a.b', 30)
        self.assertNotIn('\\', result)
        self.assertNotIn('print', result)
        self.assertNotIn('\x1b', result)
        self.assertNotIn('😀', result)
        self.assertLessEqual(len(result), 30)
        self.assertEqual(clean_text('<think>private</think>Hola', 100), 'Hola')
        self.assertEqual(clean_text('<think>unfinished', 100), '')
        self.assertEqual(clean_text('¿Cómo estás? ¡Bien!', 100), '¿Cómo estás? ¡Bien!')

    def test_bridge_is_json_without_shell_and_handles_failures(self):
        with patch('nao_client.subprocess.run') as run:
            run.return_value = subprocess.CompletedProcess([], 0, 'SDK log\nTTS_REPLY:{"ok": true}\n', '')
            NaoClient(self.config).say('Hola \\pau=1\\')
            kwargs = run.call_args.kwargs
            self.assertNotIn('shell', kwargs)
            self.assertEqual(json.loads(kwargs['input'])['text'], 'Hola')
            run.side_effect = subprocess.TimeoutExpired('bridge', 1)
            with self.assertRaises(NaoError):
                NaoClient(self.config).say('hola')
            run.side_effect = None
            run.return_value = subprocess.CompletedProcess([], 1, '', '')
            with self.assertRaises(NaoError):
                NaoClient(self.config).say('hola')

    def test_missing_voice_reports_available_languages(self):
        with patch('nao_client.subprocess.run') as run:
            run.return_value = subprocess.CompletedProcess([], 1, 'TTS_REPLY:' + json.dumps({
                'ok': False, 'code': 'language_unavailable',
                'available_languages': ['Japanese', 'Chinese', 'English']}), '')
            with self.assertRaisesRegex(NaoError, 'Spanish.*no está instalada.*English'):
                NaoClient(self.config).say('Hola')

    def test_terminal_without_nao_and_ollama_failure(self):
        with patch.object(sys, 'argv', ['main.py', '--sin-nao']), \
                patch.object(sys, 'stdin', io.StringIO('primero\nsegundo\nsalir\n')), \
                patch('main.LLMClient') as llm, patch('main.NaoClient') as nao, \
                patch('sys.stdout', new_callable=io.StringIO) as output:
            llm.return_value.generate.side_effect = [LLMError('Fallo de prueba'), 'Hola.']
            self.assertEqual(main.main(), 0)
            self.assertIn('Fallo de prueba', output.getvalue())
            self.assertIn('NAO: Hola.', output.getvalue())
            nao.return_value.say.assert_not_called()

    def test_terminal_recovers_from_nao_failure(self):
        with patch.object(sys, 'argv', ['main.py']), \
                patch.object(sys, 'stdin', io.StringIO('uno\ndos\nquit\n')), \
                patch('main.LLMClient') as llm, patch('main.NaoClient') as nao, \
                patch('sys.stdout', new_callable=io.StringIO) as output:
            llm.return_value.generate.return_value = 'Hola.'
            nao.return_value.say.side_effect = NaoError('Sin conexión')
            self.assertEqual(main.main(), 0)
            self.assertEqual(nao.return_value.say.call_count, 2)
            self.assertIn('queda en pantalla', output.getvalue())

    def test_config_rejects_cloud_or_invalid_settings(self):
        for setting in ({'OLLAMA_URL': 'https://ollama.com'},
                        {'OLLAMA_MODEL': 'model:cloud'}, {'NAO_SPEED': 'nan'},
                        {'OLLAMA_URL': 'http://localhost:11434@evil.com'},
                        {'OLLAMA_URL': 'http://localhost:11434/path'}):
            with patch.dict(os.environ, setting, clear=True), self.assertRaises(ValueError):
                Config.from_env()


if __name__ == '__main__':
    unittest.main()
