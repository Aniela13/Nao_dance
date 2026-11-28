import time
import unittest
from robot import Robot

class ControlTests(unittest.TestCase):
    def setUp(self):
        self.r = Robot()
    def tearDown(self):
        self.r.running = False
    def test_requires_prepare(self):
        with self.assertRaises(ValueError):
            self.r.call({'op':'move','direction':'forward'})
    def test_release_and_watchdog(self):
        self.r.call({'op':'prepare'})
        self.r.call({'op':'move','direction':'forward'})
        self.r.last = time.time()-2
        time.sleep(.2)
        self.assertFalse(self.r.active)
    def test_dance_excludes_walk_and_stops(self):
        self.r.call({'op':'prepare'})
        self.r.call({'op':'dance','speed':.5})
        with self.assertRaises(ValueError):
            self.r.call({'op':'move','direction':'forward'})
        self.r.call({'op':'stop'})
        self.assertFalse(self.r.active)
        self.assertEqual(self.r.deadline,0)
    def test_limits(self):
        self.r.call({'op':'prepare'})
        with self.assertRaises(ValueError):
            self.r.call({'op':'dance','speed':4})
        with self.assertRaises(ValueError):
            self.r.call({'op':'move','direction':'fly'})

if __name__ == '__main__':
    unittest.main()

class FakeMotion:
    def __init__(self):
        self.calls = []
        self.post = self
    def getLimits(self, names):
        return [[0,1,8,1] if names.endswith('Hand') else [-3,3,10,1]]
    def getAngles(self, names, sensors):
        return [0 for _ in names]
    def isRunning(self, task):
        return True
    def stopMove(self):
        self.calls.append('stop')
    def angleInterpolation(self, *args):
        self.calls.append(('dance', args))
        return 42
    def killTask(self, task):
        self.calls.append(('cancel', task))

class SDKContractTests(unittest.TestCase):
    def test_cancel_uses_task_id(self):
        r = Robot()
        r.motion = FakeMotion()
        r.ready = True
        try:
            r.call({'op':'dance','speed':.5})
            self.assertEqual(r.task,42)
            r.call({'op':'stop'})
            self.assertIn(('cancel',42),r.motion.calls)
        finally:
            r.running = False
    def test_release_heartbeat_stops_walk(self):
        r = Robot()
        try:
            r.call({'op':'prepare'})
            r.call({'op':'move','direction':'forward'})
            r.call({'op':'heartbeat','holding':False})
            self.assertFalse(r.active)
        finally:
            r.running = False

class ArmMotion(FakeMotion):
    def getLimits(self, name):
        return [[0,1,1,1]] if name.endswith('Hand') else [[-2.1,2.1,2,1]]
    def angleInterpolationWithSpeed(self, *args):
        self.calls.append(('joint', args))
        return 43
    def moveToward(self, *args):
        self.calls.append(('walk', args))
    def isRunning(self, task):
        return True
    def getAngles(self, names, sensors):
        return [0.5 for name in names]

class ArmAndSpeedTests(unittest.TestCase):
    def setUp(self):
        self.r = Robot()
        self.r.motion = ArmMotion()
        self.r.ready = True
    def tearDown(self):
        self.r.running = False
    def test_walk_speed(self):
        self.r.call({'op':'move','direction':'forward','speed':35})
        self.assertIn(('walk',(.35,0,0)),self.r.motion.calls)
        with self.assertRaises(ValueError):
            self.r.call({'op':'move','direction':'forward','speed':float('nan')})
    def test_hand_opening_and_cancel(self):
        self.r.call({'op':'joint','joint':'LHand','value':60,'speed':15})
        self.assertIn(('joint',('LHand',.6,.15)),self.r.motion.calls)
        self.r.call({'op':'heartbeat','holding':False})
        self.assertTrue(self.r.active)
        self.r.call({'op':'stop'})
        self.assertIn(('cancel',43),self.r.motion.calls)
    def test_degrees_and_limits(self):
        import math
        self.r.call({'op':'joint','joint':'RShoulderPitch','value':90,'speed':10})
        target=self.r.motion.calls[-1][1][1]
        self.assertAlmostEqual(target, math.pi/2)
        self.r.stop()
        for data in ({'joint':'HeadYaw','value':0}, {'joint':'LHand','value':101},
                     {'joint':'LHand','value':20,'speed':90}, {'joint':'LHand','value':float('nan')}):
            with self.assertRaises(ValueError):
                self.r.call(dict(op='joint',**data))
    def test_motion_exclusion(self):
        self.r.call({'op':'move','direction':'left'})
        with self.assertRaises(ValueError):
            self.r.call({'op':'joint','joint':'LHand','value':100})
        self.r.stop()
        self.r.call({'op':'joint','joint':'LHand','value':100})
        with self.assertRaises(ValueError):
            self.r.call({'op':'move','direction':'forward'})
    def test_read_joints_is_read_only(self):
        s=self.r.call({'op':'joints'})
        self.assertEqual(s['joints']['LHand'],50)
        self.assertEqual(self.r.motion.calls,[])

class GreetingTests(unittest.TestCase):
    def test_greeting_returns_to_sensed_pose_and_can_be_stopped(self):
        r = Robot()
        r.motion = ArmMotion()
        try:
            with self.assertRaises(ValueError):
                r.call({'op':'greet'})
            r.ready = True
            state = r.call({'op':'greet'})
            self.assertEqual(state['action'], 'Saludando')
            names, angles, times, absolute = r.motion.calls[-1][1]
            self.assertTrue(all(name.startswith('R') for name in names))
            self.assertEqual(len(names), 6)
            self.assertTrue(absolute)
            for values, moments in zip(angles, times):
                self.assertEqual(values[-1], .5)
                self.assertEqual(moments[-1], 10)
                self.assertTrue(all(b > a for a,b in zip(moments,moments[1:])))
            with self.assertRaises(ValueError):
                r.call({'op':'move','direction':'forward'})
            r.call({'op':'stop'})
            self.assertIn(('cancel',42), r.motion.calls)
            self.assertFalse(r.active)
        finally:
            r.running = False
