"""Signed, bounded Gradio RPC. No paid-provider fallback or automatic model retry."""
import hashlib
import hmac
import json
import os
import re
import threading
import time
from collections import OrderedDict
from functools import lru_cache
from uuid import uuid4

MAX_REQUEST_BYTES = 512 * 1024
OPERATIONS = {'generate', 'retrieve', 'embed', 'source_http', 'health'}


class CloudCapacityError(RuntimeError):
    """A free service is busy, unavailable, or has exhausted its quota."""


def secret():
    value = os.environ.get('VIETLEGAL_SPACE_SECRET', '')
    if len(value) < 32:
        raise ValueError('VIETLEGAL_SPACE_SECRET must contain at least 32 characters')
    return value


def pack(operation, payload, key=None, now=None):
    if operation not in OPERATIONS:
        raise ValueError('Unsupported Space operation')
    wire = json.dumps({'version': 1, 'operation': operation, 'payload': payload,
                       'time': int(time.time() if now is None else now), 'nonce': uuid4().hex},
                      ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    if len(wire.encode()) > MAX_REQUEST_BYTES:
        raise ValueError('Space request exceeds its budget')
    signature = hmac.new((key or secret()).encode(), wire.encode(), hashlib.sha256).hexdigest()
    return wire, signature


class Verifier:
    def __init__(self):
        self.seen = OrderedDict()
        self.lock = threading.Lock()

    def unpack(self, wire, signature, key=None, now=None):
        if not isinstance(wire, str) or len(wire.encode()) > MAX_REQUEST_BYTES:
            raise ValueError('Invalid request size')
        expected = hmac.new((key or secret()).encode(), wire.encode(), hashlib.sha256).hexdigest()
        if not isinstance(signature, str) or not hmac.compare_digest(signature, expected):
            raise PermissionError('Invalid request signature')
        envelope = json.loads(wire)
        clock = time.time() if now is None else now
        if (envelope.get('version') != 1 or envelope.get('operation') not in OPERATIONS
                or not isinstance(envelope.get('payload'), dict)
                or type(envelope.get('time')) is not int
                or abs(clock - envelope['time']) > 120
                or not re.fullmatch('[0-9a-f]{32}', str(envelope.get('nonce', '')))):
            raise ValueError('Invalid or expired request')
        with self.lock:
            while self.seen and next(iter(self.seen.values())) < clock - 240:
                self.seen.popitem(last=False)
            if envelope['nonce'] in self.seen:
                raise PermissionError('Replayed request')
            if len(self.seen) >= 10000:
                raise CloudCapacityError('Request budget exhausted')
            self.seen[envelope['nonce']] = clock
        return envelope['operation'], envelope['payload']


@lru_cache(maxsize=1)
def space_client():
    name = os.environ.get('VIETLEGAL_HF_SPACE', '')
    if not re.fullmatch(r'[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*', name):
        raise ValueError('VIETLEGAL_HF_SPACE must be an owner/space identifier')
    if not os.environ.get('VIETLEGAL_HF_TOKEN'):
        raise ValueError('Set a private HF read token; do not use the anonymous GPU quota')
    from gradio_client import Client
    return Client(name, token=os.environ['VIETLEGAL_HF_TOKEN'], verbose=False)


def call(operation, payload, timeout=180, client=None):
    wire, signature = pack(operation, payload)
    job = None
    try:
        job = (client or space_client()).submit(wire, signature, api_name='/rpc')
        response = job.result(timeout=min(max(timeout, 1), 300))
    except Exception as error:
        if job is not None:
            try:
                job.cancel()
            except Exception:
                pass
        # Remote exceptions can include prompts, signed payloads or URLs. Keep them private.
        raise CloudCapacityError('Dịch vụ Hugging Face đang bận, khởi động hoặc hết hạn mức. '
                                 'Hãy đợi rồi thử lại; hội thoại đã lưu được giữ lại.') from None
    if not isinstance(response, dict) or response.get('ok') is not True:
        code = response.get('code') if isinstance(response, dict) else 'invalid_response'
        if code == 'gpu_quota_exceeded':
            details = response.get('quota')
            details = details if isinstance(details, dict) else {}
            message = 'Hugging Face chưa cấp GPU vì lượt gọi chạm hạn mức ZeroGPU.'
            requested, remaining = details.get('requested_seconds'), details.get('remaining_seconds')
            if all(type(n) is int and 0 <= n <= 100000000 for n in (requested, remaining)):
                message += f' Yêu cầu {requested} giây, còn {remaining} giây.'
            retry = details.get('retry_in')
            if isinstance(retry, str) and re.fullmatch(r'(?:\d{1,3} days?, )?\d{1,3}:\d{2}:\d{2}(?:\.\d{1,6})?', retry):
                message += ' HF báo có thể thử lại sau ' + retry + '.'
            if details.get('authentication_required') is True:
                message += ' Cần kiểm tra xác thực HF token từ backend.'
            message += ' Hội thoại đã được lưu; thử lại liên tục không tăng hạn mức.'
            raise CloudCapacityError(message)
        if code == 'invalid_request':
            raise ValueError('Cloud service rejected the bounded request')
        raise CloudCapacityError('Dịch vụ Hugging Face chưa sẵn sàng. Hãy kiểm tra trạng thái Space và hạn mức GPU.')
    return response['result']
