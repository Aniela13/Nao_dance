"""Chat terminal zero-shot con Ollama local y voz NAO opcional."""
import argparse
import sys
from config import Config
from llm_client import LLMClient, LLMError
from nao_client import NaoClient, NaoError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sin-nao', action='store_true', help='No iniciar el puente ni conectar el robot')
    args = parser.parse_args()
    try:
        config = Config.from_env()
    except (ValueError, OSError) as exc:
        print('Configuración inválida: %s' % exc)
        return 2
    llm, nao = LLMClient(config), NaoClient(config)
    print('Chat local sin historial. Escribe salir, exit o quit para terminar.')
    if args.sin_nao:
        print('Modo sin NAO: solo texto.')
    try:
        while True:
            print('Tú: ', end='', flush=True)
            message = sys.stdin.readline(config.max_input + 2)
            if not message:
                break
            if len(message.rstrip('\r\n')) > config.max_input:
                while message and not message.endswith('\n'):
                    message = sys.stdin.readline(config.max_input + 2)
                print('Entrada demasiado larga (máximo %s caracteres).' % config.max_input)
                continue
            message = message.strip()
            if message.casefold() in ('salir', 'exit', 'quit'):
                break
            if not message:
                continue
            try:
                answer = llm.generate(message)
            except LLMError as exc:
                print('Error: %s' % exc)
                continue
            print('NAO: %s' % answer)
            if not args.sin_nao:
                try:
                    nao.say(answer)
                except NaoError as exc:
                    print('Aviso: %s La respuesta queda en pantalla.' % exc)
    except (KeyboardInterrupt, EOFError):
        print('\nChat terminado.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
