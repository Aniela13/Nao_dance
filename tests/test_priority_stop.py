import json
import socket
import threading
import time
import unittest
from unittest.mock import patch
import server
from robot import Robot

class StopTests(unittest.TestCase):
    def test_server_stop_bypasses_busy_command_lock(self):
        parent,child=socket.socketpair(type=socket.SOCK_DGRAM)
        def responder():
            self.assertEqual(child.recv(32),b'stop')
            child.send(json.dumps({'ok':True,'state':{'active':False,'action':'Detenido'}}).encode())
        t=threading.Thread(target=responder);t.start()
        held=threading.Event();release=threading.Event()
        def busy():
            with server.lock:
                held.set();release.wait(2)
        worker=threading.Thread(target=busy);worker.start();held.wait(1)
        try:
            with patch.object(server,'priority',parent):
                start=time.monotonic();s=server.command({'op':'stop'})
                self.assertLess(time.monotonic()-start,.5)
                self.assertFalse(s['active'])
        finally:
            release.set();worker.join();t.join();parent.close();child.close()
    def test_robot_stop_cancels_task_before_stopping_walk_without_lock(self):
        calls=[]
        class Motion:
            def killTask(self,task):calls.append(('cancel',task))
            def stopMove(self):calls.append('walk')
        r=Robot();r.motion=Motion();r.task=99;r.active=True
        held=threading.Event();release=threading.Event()
        def busy():
            with r.lock:held.set();release.wait(2)
        t=threading.Thread(target=busy);t.start();held.wait(1)
        try:
            r.stop()
            self.assertEqual(calls,[('cancel',99),'walk'])
            self.assertFalse(r.active)
        finally:r.running=False;release.set();t.join()
    def test_failure_not_claimed_as_stopped(self):
        class Broken:
            def killTask(self,task):raise RuntimeError('sin enlace')
            def stopMove(self):raise RuntimeError('sin enlace')
        r=Robot();r.motion=Broken();r.task=1
        try:
            with self.assertRaises(RuntimeError):r.stop()
            self.assertEqual(r.action,'Parada sin confirmar')
        finally:r.running=False
    def test_stop_during_task_submission_cancels_late_task(self):
        r=Robot();r.ready=True;calls=[]
        class Racing:
            post=None
            def __init__(self):self.post=self
            def getLimits(self,name):return [[-3,3,10,1]]
            def angleInterpolationWithSpeed(self,*args):
                r.stop();return 55
            def killTask(self,task):calls.append(task)
            def stopMove(self):pass
        r.motion=Racing()
        try:
            with self.assertRaisesRegex(ValueError,'cancelado'):
                r.call({'op':'joint','joint':'LShoulderPitch','value':40})
            self.assertIn(55,calls)
            self.assertFalse(r.active)
        finally:r.running=False
