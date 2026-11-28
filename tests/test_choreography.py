import math
import unittest
from choreography import build_dance, validate_limits

class DanceTests(unittest.TestCase):
    def test_phrases_duration_and_no_legs(self):
        for routine in ('stadium','fiesta'):
            names, angles, times, duration=build_dance(routine,bpm=100,beats=64)
            self.assertEqual(len(names),14)
            self.assertFalse(any(any(x in name for x in ('Hip','Knee','Ankle')) for name in names))
            self.assertAlmostEqual(duration,42.4)
            for name,values,ts in zip(names,angles,times):
                self.assertEqual(len(values),len(ts))
                self.assertTrue(all(b>a for a,b in zip(ts,ts[1:])))
                self.assertEqual(ts[-1],duration)
                self.assertGreater(len(set(values)),3)
                if name.endswith('Hand'):self.assertTrue(all(0<=v<=1 for v in values))
    def test_speed_scales_music_timeline(self):
        slow=build_dance(speed=.5)[3]
        fast=build_dance(speed=1)[3]
        self.assertAlmostEqual(slow-4,2*(fast-4))
    def test_invalid_inputs(self):
        for kwargs in ({'bpm':float('nan')},{'bpm':200},{'intensity':2},{'beats':0},{'routine':'other'},{'speed':4}):
            with self.assertRaises(ValueError):build_dance(**kwargs)
    def test_hardware_limit_and_speed_rejections(self):
        names,angles,times,_=build_dance()
        limits=[[-3,3,10,1] for n in names]
        validate_limits(names,angles,times,limits,[0]*len(names))
        limits[0]=[0,.01,10,1]
        with self.assertRaises(ValueError):validate_limits(names,angles,times,limits,[0]*len(names))
        limits[0]=[-3,3,.001,1]
        with self.assertRaises(ValueError):validate_limits(names,angles,times,limits,[0]*len(names))
