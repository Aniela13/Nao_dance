# Run only with the Python interpreter matching your installed NAOqi SDK.
from __future__ import print_function
import json
import sys
import socket
import threading
import os
from robot import Robot
robot = None
priority = socket.socket(fileno=int(os.environ['NAO_STOP_FD'])) if 'NAO_STOP_FD' in os.environ else None

def priority_loop():
    while True:
        raw = priority.recv(4096)
        if not raw:
            return
        try:
            if robot is None:
                raise ValueError('Robot desconectado')
            robot.stop()
            response = {'ok': True, 'state': robot.state()}
        except Exception as exc:
            response = {'ok': False, 'error': str(exc)}
        priority.send(json.dumps(response).encode())

if priority:
    worker = threading.Thread(target=priority_loop, daemon=True)
    worker.start()
for line in sys.stdin:
    try:
        request = json.loads(line)
        if request['op'] == 'connect':
            if robot:
                robot.stop()
                robot.running = False
            robot = Robot(request['ip'])
            result = robot.call({'op': 'status'})
        else:
            if robot is None:
                raise ValueError('Robot desconectado')
            result = robot.call(request)
        response = {'ok': True, 'state': result}
    except Exception as exc:
        response = {'ok': False, 'error': str(exc)}
    print('NAO_REPLY:' + json.dumps(response))
    sys.stdout.flush()
if robot:
    robot.stop()
