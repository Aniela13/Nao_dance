# -*- coding: utf-8 -*-
"""Proceso de un solo mensaje; Python 2.7/3. Solo ALTextToSpeech."""
from __future__ import print_function
import json
import sys
from speech_text import clean_text


def main():
    session = None
    stage = 'request'
    try:
        raw = sys.stdin.read(32769)
        if len(raw) > 32768:
            raise ValueError('Solicitud demasiado grande')
        data = json.loads(raw)
        text = clean_text(data['text'], 2000)
        speed = int(data['speed'])
        port = int(data['port'])
        if not text or not 50 <= speed <= 200 or not 1 <= port <= 65535:
            raise ValueError('Solicitud inválida')
        stage = 'connection'
        if data['sdk'] == 'qi':
            import qi
            session = qi.Session()
            session.connect('tcp://%s:%s' % (data['ip'], port), _async=True).value(5000)
            tts = session.service('ALTextToSpeech')
        elif data['sdk'] == 'naoqi':
            from naoqi import ALProxy
            tts = ALProxy('ALTextToSpeech', data['ip'], port)
        else:
            raise ValueError('SDK inválido')
        stage = 'speech'
        available = tts.getAvailableLanguages()
        if data['language'] not in available:
            print('TTS_REPLY:' + json.dumps({'ok': False, 'code': 'language_unavailable',
                                            'available_languages': available}))
            return 1
        tts.setLanguage(data['language'])
        tts.setParameter('speed', speed)
        tts.say(text.encode('utf-8') if sys.version_info[0] == 2 else text)
        print('TTS_REPLY:' + json.dumps({'ok': True}))
        return 0
    except Exception:
        print('TTS_REPLY:' + json.dumps({'ok': False, 'code': stage}))
        return 1
    finally:
        if session is not None:
            session.close()


if __name__ == '__main__':
    sys.exit(main())
