"""Configuración local; .env simple, sin expansión ni ejecución."""
import ipaddress
import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent


def load_env(path=ROOT / '.env'):
    if path.exists():
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            key, sep, value = line.partition('=')
            if not sep or not key.strip().isidentifier():
                raise ValueError('Línea .env inválida: %s' % number)
            os.environ.setdefault(key.strip(), value.strip().strip('\"\''))


def number(name, default, low, high, kind=int):
    value = kind(os.getenv(name, str(default)))
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError('%s fuera de rango (%s–%s)' % (name, low, high))
    return value


@dataclass(frozen=True)
class Config:
    nao_ip: str
    nao_port: int
    ollama_url: str
    model: str
    language: str
    voice_language: str
    speed: int
    timeout: float
    nao_timeout: float
    max_input: int
    max_response: int
    temperature: float
    top_p: float
    num_predict: int
    nao_python: str
    sdk: str

    @classmethod
    def from_env(cls):
        load_env()
        url = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/')
        parts = urlsplit(url)
        # Loopback only: never route user messages to a remote service or proxy.
        if (parts.scheme != 'http' or parts.hostname not in ('127.0.0.1', 'localhost', '::1')
                or parts.path or parts.query or parts.fragment or parts.username or parts.password):
            raise ValueError('OLLAMA_URL debe ser HTTP local (localhost o loopback) sin ruta.')
        _ = parts.port
        ip = os.getenv('NAO_IP', '127.0.0.1')
        ipaddress.ip_address(ip)
        sdk = os.getenv('NAO_SDK', 'qi')
        model = os.getenv('OLLAMA_MODEL', 'qwen2.5:1.5b').strip()
        if sdk not in ('qi', 'naoqi') or not model or 'cloud' in model.lower():
            raise ValueError('Revisa NAO_SDK y OLLAMA_MODEL (solo modelos locales).')
        language = os.getenv('RESPONSE_LANGUAGE', 'español').strip()
        voice = os.getenv('NAO_LANGUAGE', 'Spanish').strip()
        if not language or not voice or len(language) > 80 or len(voice) > 80:
            raise ValueError('Idioma inválido.')
        return cls(ip, number('NAO_PORT', 9559, 1, 65535), url, model, language,
                   voice, number('NAO_SPEED', 100, 50, 200),
                   number('OLLAMA_TIMEOUT', 120, 1, 600, float),
                   number('NAO_TIMEOUT', 60, 1, 300, float),
                   number('MAX_INPUT_CHARS', 2000, 1, 10000),
                   number('MAX_RESPONSE_CHARS', 600, 1, 2000),
                   number('TEMPERATURE', .4, 0, 2, float),
                   number('TOP_P', .9, 0, 1, float),
                   number('NUM_PREDICT', 180, 1, 2048),
                   os.getenv('NAO_PYTHON', str(ROOT / '.venv/bin/python')
                             if (ROOT / '.venv/bin/python').exists() else sys.executable), sdk)
