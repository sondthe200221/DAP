import contextlib
import io
import unittest
from vietlegal.space_worker import SpaceWorker
from vietlegal.space_rpc import pack

KEY = 'diagnostic-test-key-at-least-32-characters'

class FailureDiagnostics(unittest.TestCase):
    def test_generation_error_logs_location_without_private_text(self):
        def generate(payload):
            raise ValueError('PRIVATE_PROMPT password=DO_NOT_LEAK')
        worker = SpaceWorker(lambda: None, generate, key=KEY)
        payload = {'messages': [{'role': 'user', 'content': 'PRIVATE_PROMPT'}],
                   'schema': None, 'max_tokens': 100, 'num_ctx': 8192}
        wire, signature = pack('generate', payload, key=KEY)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = worker.handle(wire, signature)
        self.assertEqual(result, {'ok': False, 'code': 'invalid_request'})
        self.assertIn('operation=generate type=ValueError origin=generate:', output.getvalue())
        self.assertNotIn('PRIVATE_PROMPT', output.getvalue())
        self.assertNotIn('DO_NOT_LEAK', output.getvalue())
        self.assertNotIn(KEY, output.getvalue())

    def test_invalid_signature_does_not_reach_model(self):
        called = []
        worker = SpaceWorker(lambda: None, lambda value: called.append(value), key=KEY)
        wire, signature = pack('generate', {}, key=KEY)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = worker.handle(wire, 'invalid-signature')
        self.assertEqual(result['code'], 'invalid_request')
        self.assertEqual(called, [])
        self.assertIn('operation=unverified', output.getvalue())
        self.assertNotIn(wire, output.getvalue())

    def test_success_remains_unchanged(self):
        worker = SpaceWorker(lambda: None, lambda value: {'content': 'ok'}, key=KEY)
        wire, signature = pack('generate', {'messages': [{'role': 'user', 'content': 'hello'}],
            'max_tokens': 100, 'num_ctx': 8192}, key=KEY)
        self.assertEqual(worker.handle(wire, signature), {'ok': True, 'result': {'content': 'ok'}})
