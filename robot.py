# Compatible with Python 2.7 (NAOqi) and Python 3 (demo).
from __future__ import print_function
from choreography import build_dance, build_greeting, validate_limits
import math
import threading
import time

# Conservative operator ranges; the robot's own limits further restrict these.
JOINTS = {}
for side in ('L', 'R'):
    JOINTS.update({side+'ShoulderPitch': (-30, 110, 80),
                  side+'ShoulderRoll': (5, 70, 10) if side == 'L' else (-70, -5, -10),
                  side+'ElbowYaw': (-90, 90, -60 if side == 'L' else 60),
                  side+'ElbowRoll': (-85, -5, -30) if side == 'L' else (5, 85, 30),
                  side+'WristYaw': (-90, 90, 0), side+'Hand': (0, 100, 0)})


def bounded(value, low, high):
    value = float(value)
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Valor fuera de rango: %s a %s' % (low, high))
    return value


class AsyncMotion(object):
    def __init__(self, service):
        self.service = service

    def angleInterpolation(self, *args):
        # NAOqi's pCall returns the robot task ID, cancellable with killTask.
        return self.service.pCall('angleInterpolation', *args)


    def angleInterpolationWithSpeed(self, *args):
        return self.service.pCall('angleInterpolationWithSpeed', *args)


class QiMotion(object):
    def __init__(self, service):
        self.service = service
        self.post = AsyncMotion(service)

    def __getattr__(self, name):
        return getattr(self.service, name)


class Robot(object):
    def __init__(self, ip=None):
        self.lock = threading.RLock()
        self.motion = self.posture = None
        self.ready = False
        self.action = 'Conectado'
        self.task = None
        self.deadline = 0
        self.last = time.time()
        self.active = False
        self.session = None
        self.version = None
        self.dance_duration = 0
        self.epoch = 0
        self.joint_values = {name: spec[2] for name, spec in JOINTS.items()}
        if ip:
            import qi
            self.session = qi.Session()
            try:
                self.session.connect('tcp://' + ip + ':9559', _async=True).value(5000)
                self.motion = QiMotion(self.session.service('ALMotion'))
                self.posture = self.session.service('ALRobotPosture')
                self.version = self.session.service('ALSystem').systemVersion()
                self.motion.getRobotConfig()  # Read-only connectivity check.
            except Exception:
                self.session.close()
                raise
        self.running = True
        thread = threading.Thread(target=self.watch)
        thread.daemon = True
        thread.start()

    def state(self):
        return {'ready': self.ready, 'action': self.action, 'active': self.active,
                'mode': 'real' if self.motion else 'demo', 'version': self.version,
                'dance_duration': self.dance_duration, 'joints': None}

    def stop(self):
        # Also called by the priority channel, without waiting for call()/watch().
        self.epoch += 1
        task, self.task = self.task, None
        self.deadline = 0
        self.active = False
        self.action = 'Deteniendo'
        failures = []
        if self.motion:
            if task is not None:
                try:
                    self.motion.killTask(task)
                except Exception as exc:
                    failures.append(str(exc))
            try:
                self.motion.stopMove()
            except Exception as exc:
                failures.append(str(exc))
        if failures:
            self.ready = False
            self.action = 'Parada sin confirmar'
            raise RuntimeError('; '.join(failures))
        self.action = 'Detenido'

    def check_stop(self, epoch):
        if epoch != self.epoch:
            self.stop()
            raise ValueError('Movimiento cancelado por PARAR')

    def watch(self):
        while self.running:
            time.sleep(.1)
            with self.lock:
                try:
                    if self.active and time.time() - self.last > .8:
                        self.stop()
                        self.action = 'Parada por falta de control'
                    if self.deadline and time.time() > self.deadline:
                        self.stop()
                    elif self.task is not None and self.motion and not self.motion.isRunning(self.task):
                        self.task = None
                        self.deadline = 0
                        self.active = False
                        self.action = 'Movimiento finalizado'
                except Exception as exc:
                    self.ready = False
                    self.action = 'Error de enlace: ' + str(exc)

    def call(self, data):
        with self.lock:
            op = data.get('op')
            epoch = self.epoch
            if op == 'heartbeat':
                self.last = time.time()
                if self.active and not self.deadline and not data.get('holding', False):
                    self.stop()
            elif op == 'stop':
                self.stop()
            elif op == 'prepare':
                self.ready = False
                self.stop()
                epoch = self.epoch
                self.action = 'Preparando'
                if self.motion:
                    self.motion.wakeUp()
                    self.check_stop(epoch)
                    if not self.posture.goToPosture('StandInit', .3):
                        raise ValueError('No se pudo alcanzar StandInit')
                    self.check_stop(epoch)
                    self.motion.moveInit()
                    self.check_stop(epoch)
                self.ready = True
                self.action = 'Listo'
            elif op == 'rest':
                self.stop()
                self.ready = False
                if self.motion:
                    self.motion.rest()
                self.action = 'En descanso'
            elif op == 'joints':
                if self.motion:
                    names = list(JOINTS)
                    values = self.motion.getAngles(names, True)
                    self.joint_values = {name: value * (100 if name.endswith('Hand') else 180/math.pi)
                                         for name, value in zip(names, values)}
            elif op == 'joint':
                if not self.ready:
                    raise ValueError('Primero pulsa Preparar')
                if self.active:
                    raise ValueError('Deten el movimiento actual antes de ajustar el brazo')
                name = data.get('joint')
                if name not in JOINTS:
                    raise ValueError('Articulacion no permitida')
                low, high, _ = JOINTS[name]
                value = bounded(data.get('value'), low, high)
                speed = bounded(data.get('speed', 10), 5, 30)/100
                target = value / (100 if name.endswith('Hand') else 180/math.pi)
                if self.motion:
                    limits = self.motion.getLimits(name)[0]
                    if not limits[0] <= target <= limits[1]:
                        raise ValueError('Objetivo fuera del limite fisico del robot')
                    self.check_stop(epoch)
                    self.task = self.motion.post.angleInterpolationWithSpeed(name, target, speed)
                    self.check_stop(epoch)
                self.joint_values[name] = value
                self.active = True
                self.last = time.time()
                self.deadline = time.time() + (30 if self.motion else 1)
                self.action = 'Moviendo ' + name
            elif op in ('move', 'dance', 'greet'):
                if not self.ready:
                    raise ValueError('Primero pulsa Preparar')
                if op == 'move':
                    if self.deadline:
                        raise ValueError('Deten brazos o baile antes de caminar')
                    speed = bounded(data.get('speed', 20), 5, 40)/100
                    directions = {'forward': (speed,0,0), 'back': (-.75*speed,0,0),
                                  'left': (0,0,speed), 'right': (0,0,-speed)}
                    if data.get('direction') not in directions:
                        raise ValueError('Direccion invalida')
                    if self.motion:
                        self.check_stop(epoch)
                        self.motion.moveToward(*directions[data['direction']])
                        self.check_stop(epoch)
                    self.action = 'Caminando: ' + data['direction']
                else:
                    self.stop()
                    epoch = self.epoch
                    if op == 'greet':
                        names, angles, times, duration = build_greeting()
                        current = self.motion.getAngles(names, True) if self.motion else [
                            math.radians(v) for v in (80, -12, 60, 30, 0)] + [.25]
                        for values, moments, initial in zip(angles, times, current):
                            values.append(initial)
                            moments.append(duration)
                    else:
                        names, angles, times, duration = build_dance(
                            routine=data.get('routine', 'stadium'),
                            bpm=float(data.get('bpm', 100)), beats=int(data.get('beats', 64)),
                            intensity=float(data.get('intensity', .8)), speed=float(data.get('speed', 1)))
                    if self.motion:
                        validate_limits(names, angles, times, [self.motion.getLimits(name)[0] for name in names],
                                        self.motion.getAngles(names, True))
                        self.check_stop(epoch)
                        self.task = self.motion.post.angleInterpolation(names, angles, times, True)
                        self.check_stop(epoch)
                    self.deadline = time.time() + duration
                    self.dance_duration = duration
                    self.action = 'Saludando' if op == 'greet' else 'Bailando · ' + data.get('routine', 'stadium')
                self.active = True
                self.last = time.time()
            elif op != 'status':
                raise ValueError('Operacion desconocida')
            if op in ('prepare', 'move', 'joint', 'dance', 'greet'):
                self.check_stop(epoch)
            return {'ready': self.ready, 'action': self.action, 'active': self.active,
                    'mode': 'real' if self.motion else 'demo', 'version': self.version,
                    'dance_duration': self.dance_duration,
                    'joints': dict(self.joint_values) if op == 'joints' else None}
