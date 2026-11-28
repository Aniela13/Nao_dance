import io
import json
import queue
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import server
from robot import Robot

class ConnectionTests(unittest.TestCase):
    def test_preparation_has_longer_deadline(self):
        for op, budget in [('prepare',90),('rest',90),('status',6)]:
            replies = queue.Queue()
            replies.put('NAO_REPLY:'+json.dumps({'ok':True,'state':{'ready':True}}))
            bridge = SimpleNamespace(stdin=io.StringIO())
            with patch.object(server,'bridge',bridge), patch.object(server,'bridge_replies',replies), patch.object(server,'bridge_fault',None), patch.object(server.time,'monotonic',side_effect=[100,101]):
                with patch.object(replies,'get',wraps=replies.get) as get:
                    self.assertTrue(server.rpc({'op':op})['ready'])
                    get.assert_called_once_with(timeout=budget-1)
    def test_timeout_does_not_consume_late_reply(self):
        replies = queue.Queue()
        bridge = SimpleNamespace(stdin=io.StringIO())
        with patch.object(server,'bridge',bridge), patch.object(server,'bridge_replies',replies), patch.object(server,'bridge_fault',None):
            with patch.object(replies,'get',side_effect=queue.Empty):
                with self.assertRaisesRegex(RuntimeError,'no respondió'):
                    server.rpc({'op':'prepare'})
            replies.put('NAO_REPLY:'+json.dumps({'ok':True,'state':{'ready':True}}))
            with self.assertRaisesRegex(RuntimeError,'no respondió'):
                server.rpc({'op':'status'})
            self.assertEqual(replies.qsize(),1)
            self.assertEqual(len(bridge.stdin.getvalue().splitlines()),1)
    def test_log_lines_cannot_hide_buffered_reply(self):
        replies = queue.Queue()
        line = 'NAO_REPLY:'+json.dumps({'ok':True,'state':{}})+'\n'
        server.read_bridge_output(SimpleNamespace(stdout=io.StringIO('SDK log\n'+line)),replies)
        self.assertEqual(replies.get_nowait(),line)
        self.assertIsNone(replies.get_nowait())
    def test_failed_preparation_clears_previous_ready_state(self):
        r = Robot()
        r.ready = True
        class Motion:
            def stopMove(self): pass
            def wakeUp(self): raise RuntimeError('postura fallida')
        r.motion = Motion()
        try:
            with self.assertRaisesRegex(RuntimeError,'postura fallida'):
                r.call({'op':'prepare'})
            self.assertFalse(r.ready)
        finally:
            r.running = False
