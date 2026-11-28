#!/usr/bin/env python3
import argparse
import atexit
import ipaddress
import json
import os
from pathlib import Path
import secrets
import queue
import subprocess
import threading
import time
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from robot import Robot

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(32)
lock = threading.RLock()
robot = None
bridge = None
priority = None
priority_lock = threading.Lock()
bridge_fault = None
bridge_replies = None

def read_bridge_output(process, replies):
    # A dedicated reader drains TextIO buffering as well as SDK log lines.
    try:
        for line in process.stdout:
            if line.startswith('NAO_REPLY:'):
                replies.put(line)
    finally:
        replies.put(None)

def rpc(data):
    global bridge_fault
    if bridge_fault:
        raise RuntimeError(bridge_fault)
    # Preparing/resting involve blocking robot posture transitions.
    timeout = 90 if data.get('op') in ('prepare', 'rest') else 6
    deadline = time.monotonic() + timeout
    bridge.stdin.write(json.dumps(data) + '\n')
    bridge.stdin.flush()
    while True:
        remaining = max(0, deadline - time.monotonic())
        try:
            line = bridge_replies.get(timeout=remaining)
        except queue.Empty:
            # Quarantine late replies; the independent stop channel stays usable.
            bridge_fault = 'El SDK no respondió en %s s. Pulsa PARAR y vuelve a conectar.' % timeout
            raise RuntimeError(bridge_fault)
        if line is None:
            bridge_fault = 'El puente NAOqi se ha cerrado. Vuelve a conectar.'
            raise RuntimeError(bridge_fault)
        if line.startswith('NAO_REPLY:'):
            reply = json.loads(line[len('NAO_REPLY:'):])
            if not reply['ok']:
                raise RuntimeError(reply['error'])
            return reply['state']

def command(data):
    global robot, bridge, priority, bridge_fault, bridge_replies
    if data.get('op') == 'stop':
        if priority:
            with priority_lock:
                priority.send(b'stop')
                priority.settimeout(4)
                reply = json.loads(priority.recv(4096))
                if not reply['ok']:
                    raise RuntimeError(reply['error'])
                return reply['state']
        if robot:
            robot.stop()
            return robot.state()
        raise ValueError('Robot desconectado')
    with lock:
        op = data.get('op')
        if op == 'connect':
            mode = data.get('mode')
            if mode not in ('demo', 'real'):
                raise ValueError('Modo invalido')
            if robot:
                robot.stop()
                robot.running = False
                robot = None
            if bridge:
                try:
                    if priority:
                        with priority_lock:
                            priority.send(b'stop')
                            priority.settimeout(4)
                            reply = json.loads(priority.recv(4096))
                            if not reply['ok']:
                                raise RuntimeError(reply['error'])
                    elif not bridge_fault:
                        rpc({'op': 'stop'})
                finally:
                    bridge.stdin.close()
                    bridge = None
                    if priority:
                        priority.close()
                        priority = None
            bridge_fault = None
            if mode == 'demo':
                robot = Robot()
            else:
                ip = str(ipaddress.IPv4Address(data.get('ip', '')))
                python = os.environ.get('NAO_PYTHON', str(ROOT/'.venv/bin/python'))
                priority, child = socket.socketpair(type=socket.SOCK_DGRAM)
                env = dict(os.environ, NAO_STOP_FD=str(child.fileno()))
                bridge = subprocess.Popen([python, '-u', str(ROOT/'bridge.py')],
                    pass_fds=(child.fileno(),), env=env,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, cwd=ROOT)
                child.close()
                bridge_replies = queue.Queue()
                threading.Thread(target=read_bridge_output, args=(bridge, bridge_replies), daemon=True).start()
                return rpc({'op': 'connect', 'ip': ip})
            return robot.call({'op': 'status'})
        if bridge:
            return rpc(data)
        if robot:
            return robot.call(data)
        raise ValueError('Conecta primero el modo demo o el robot')

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload, content='application/json'):
        raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type', content)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == '/':
            page = (ROOT/'web/index.html').read_text().replace('__TOKEN__', TOKEN)
            self.reply(200, page.encode(), 'text/html; charset=utf-8')
        else:
            self.reply(404, {'error': 'No encontrado'})

    def do_POST(self):
        if self.path != '/api' or self.headers.get('X-Control-Token') != TOKEN:
            return self.reply(403, {'error': 'Acceso denegado'})
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size < 4096:
                raise ValueError('Solicitud invalida')
            data = json.loads(self.rfile.read(size))
            self.reply(200, {'ok': True, 'state': command(data)})
        except Exception as exc:
            self.reply(400, {'ok': False, 'error': str(exc)})

    def log_message(self, *args):
        pass

def cleanup():
    try:
        if bridge:
            bridge.stdin.close()  # EOF stops the bridge; its watchdog is also independent.
        if robot:
            robot.stop()
    except Exception:
        pass

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    atexit.register(cleanup)
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print('NAO Studio: http://127.0.0.1:%s' % args.port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
