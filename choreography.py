"""Original upper-body routines. Times follow BPM; no leg or balance commands."""
import math

NAMES = ['LShoulderPitch', 'RShoulderPitch', 'LShoulderRoll', 'RShoulderRoll',
         'LElbowYaw', 'RElbowYaw', 'LElbowRoll', 'RElbowRoll',
         'LWristYaw', 'RWristYaw', 'LHand', 'RHand', 'HeadYaw', 'HeadPitch']
HOME = [80,80,12,-12,-60,60,-30,30,0,0,.25,.25,0,0]
# Degrees except hands, which use 0..1. Each pose lasts two beats.
POSES = {
 'stadium': [
  [20,70,35,-20,-45,60,-65,30,-20,0,.9,.4,-12,-5],
  [70,20,20,-35,-60,45,-30,65,0,20,.4,.9,12,-5],
  [0,0,40,-40,-40,40,-50,50,-30,30,1,1,0,-8],
  [45,45,20,-20,-70,70,-80,80,20,-20,.4,.4,0,4],
  [15,65,60,-25,-30,60,-25,70,-30,20,1,.5,-18,-3],
  [65,15,25,-60,-60,30,-70,25,-20,30,.5,1,18,-3],
  [5,5,55,-55,-50,50,-55,55,-40,40,1,1,0,-6],
  [65,65,25,-25,-60,60,-65,65,0,0,.6,.6,0,3]],
 'fiesta': [
  [35,75,45,-20,-20,65,-60,35,-35,10,.8,.4,-15,2],
  [75,35,20,-45,-65,20,-35,60,-10,35,.4,.8,15,-4],
  [50,50,55,-55,-35,35,-75,75,35,-35,.8,.8,-12,2],
  [25,25,30,-30,-70,70,-40,40,-35,35,1,1,12,-4],
  [10,60,55,-25,-40,65,-65,35,-45,15,1,.4,-15,0],
  [60,10,25,-55,-65,40,-35,65,-15,45,.4,1,15,0],
  [35,35,60,-60,-25,25,-65,65,30,-30,.9,.9,0,-6],
  [70,70,20,-20,-65,65,-45,45,0,0,.3,.3,0,3]]}


def build_dance(routine='stadium', bpm=100, beats=64, intensity=.8, speed=1):
    if routine not in POSES:
        raise ValueError('Rutina desconocida')
    if not math.isfinite(bpm) or not 70 <= bpm <= 130:
        raise ValueError('El tempo debe estar entre 70 y 130 BPM')
    if beats not in (32,64,128):
        raise ValueError('Duracion invalida')
    if not math.isfinite(intensity) or not .4 <= intensity <= 1:
        raise ValueError('Intensidad fuera de rango')
    if speed not in (.5,.75,1):
        raise ValueError('Velocidad invalida')
    beat = 60/(bpm*speed)
    frames = [HOME]
    moments = [2.]  # Two-second lead-in, shared by the music player.
    for step in range(beats//2):
        pose = POSES[routine][step % 8]
        # Build energy across four eight-beat phrases instead of a static loop.
        phrase = (step//4) % 4
        scale = intensity * (.7,.85,1,.9)[phrase]
        frames.append([base+(target-base)*scale for base,target in zip(HOME,pose)])
        moments.append(2+(step+1)*2*beat)
    frames.append(HOME)
    moments.append(moments[-1]+2.)
    angles = [[frame[i] if name.endswith('Hand') else math.radians(frame[i])
               for frame in frames] for i,name in enumerate(NAMES)]
    return NAMES[:], angles, [moments[:] for _ in NAMES], moments[-1]


def validate_limits(names, angles, times, limits, current):
    for i,name in enumerate(names):
        low, high, vmax = limits[i][:3]
        previous, moment = current[i], 0
        for value, t in zip(angles[i],times[i]):
            if not low <= value <= high:
                raise ValueError('La rutina excede los limites de '+name)
            if abs(value-previous)/(t-moment) > vmax*.45:
                raise ValueError('Reduce tempo o intensidad para '+name)
            previous, moment = value,t


def build_greeting():
    """Right-hand greeting; preserve all joints outside the right arm."""
    names = ['RShoulderPitch', 'RShoulderRoll', 'RElbowYaw',
             'RElbowRoll', 'RWristYaw', 'RHand']
    # Degrees except hand opening. Return to sensed start in Robot.call.
    poses = [
        [35, -20, 70, 75, 0, 1],
        [35, -28, 70, 75, 25, 1],
        [35, -16, 70, 75, -20, 1],
        [35, -28, 70, 75, 25, 1],
        [35, -20, 70, 75, 0, 1],
    ]
    moments = [3., 4., 5., 6., 7.]
    angles = [[pose[i] if name.endswith('Hand') else math.radians(pose[i])
               for pose in poses] for i, name in enumerate(names)]
    return names, angles, [moments[:] for _ in names], 10.
