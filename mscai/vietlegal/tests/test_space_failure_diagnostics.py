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


class QuotaDiagnostics(unittest.TestCase):
    def quota_error(self, module='gradio.exceptions'):
        error = type('Error', (ValueError,), {'__module__': module})('PRIVATE_SECRET')
        error.title = 'ZeroGPU quota exceeded'
        error.message = 'You have exceeded your free ZeroGPU quota (60s requested vs. 12s left). Try again in 1:02:03. PRIVATE_SECRET'
        return error

    def run_worker(self, error):
        def generate(payload): raise error
        worker = SpaceWorker(lambda: None, generate, key=KEY)
        wire, sig = pack('generate', {'messages': [{'role':'user','content':'hello'}], 'max_tokens':100,'num_ctx':8192}, key=KEY)
        output=io.StringIO()
        with contextlib.redirect_stdout(output): result=worker.handle(wire,sig)
        return result,output.getvalue()

    def test_quota_metadata_is_whitelisted(self):
        result,log=self.run_worker(self.quota_error())
        self.assertEqual(result['code'],'gpu_quota_exceeded')
        self.assertEqual(result['quota']['requested_seconds'],60)
        self.assertEqual(result['quota']['remaining_seconds'],12)
        self.assertEqual(result['quota']['retry_in'],'1:02:03')
        self.assertEqual(result['quota']['tier'],'free')
        self.assertNotIn('PRIVATE_SECRET',str(result)+log)

    def test_authentication_hint_is_preserved(self):
        error=self.quota_error();error.message+=' Authenticate with a Hugging Face token for more quota'
        result,_=self.run_worker(error)
        self.assertTrue(result['quota']['authentication_required'])

    def test_application_value_error_is_not_quota(self):
        result,_=self.run_worker(self.quota_error('my_application'))
        self.assertEqual(result['code'],'invalid_request')

    def test_client_does_not_retry_or_expose_remote_data(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        from vietlegal.space_rpc import call,CloudCapacityError
        response={'ok':False,'code':'gpu_quota_exceeded','quota':{'requested_seconds':60,'remaining_seconds':12,'retry_in':'1:02:03','private':'PRIVATE_SECRET'}}
        calls=[]
        def submit(*args,**kwargs):
            calls.append(1);return SimpleNamespace(result=lambda **kw:response)
        with patch.dict('os.environ',{'VIETLEGAL_SPACE_SECRET':KEY}):
            with self.assertRaises(CloudCapacityError) as raised:call('generate',{},client=SimpleNamespace(submit=submit))
        self.assertIn('60',str(raised.exception));self.assertIn('12',str(raised.exception))
        self.assertNotIn('PRIVATE_SECRET',str(raised.exception));self.assertEqual(len(calls),1)
