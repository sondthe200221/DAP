"""Heavy HF worker behind authenticated Gradio RPC; testable without a GPU."""
import asyncio
import traceback
import json
import re
from functools import cached_property
from time import perf_counter
from urllib.parse import unquote
import httpx
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from .space_rpc import Verifier, CloudCapacityError

SOURCE_POSTS = {'/api/v1/legal/documents/compare', '/api/v1/legal/supplements/search'}


def source_request_allowed(method, path):
    # Do not let ASGI URL normalization escape the source API namespace.
    decoded = unquote(path)
    if (decoded != path or any(part in {'.', '..'} for part in path.split('/'))
            or any(ch in path for ch in ('?', '#', '\\', '\x00')) or len(path) > 1000):
        return False
    return ((method == 'GET' and path.startswith('/api/v1/legal/'))
            or (method == 'POST' and path in SOURCE_POSTS))


def gpu_quota_response(error):
    """Recognize scheduler errors by trusted class/title; return no exception text."""
    if not type(error).__module__.startswith(('gradio.', 'spaces.zero.')):
        return None
    if getattr(error, 'title', None) not in {'ZeroGPU quota exceeded', 'ZeroGPU pending credits exceeded'}:
        return None
    message = str(getattr(error, 'message', ''))
    details = {'tier': 'pro' if 'Pro ZeroGPU quota' in message else
               'free' if 'free ZeroGPU quota' in message else 'unspecified',
               'authentication_required': 'Authenticate with a Hugging Face token' in message,
               'pending_tasks': error.title == 'ZeroGPU pending credits exceeded'}
    match = re.search(r'\((\d{1,8})s requested vs\. (\d{1,8})s left\)', message)
    if match:
        details.update(requested_seconds=int(match[1]), remaining_seconds=int(match[2]))
    wait = re.search(r'Try again in ((?:\d{1,3} days?, )?\d{1,3}:\d{2}:\d{2}(?:\.\d{1,6})?)\.', message)
    if wait:
        details['retry_in'] = wait[1]
    print('Space GPU quota: ' + json.dumps(details, sort_keys=True), flush=True)
    return {'ok': False, 'code': 'gpu_quota_exceeded', 'quota': details}


class RetrievalRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=1, max_length=3000)
    top_k: int = Field(default=5, ge=1, le=20)
    filters: dict[str, str | int | bool | list[str | int | bool]] = Field(default_factory=dict)
    force_legal: StrictBool = False


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    messages: list[dict[str, str]] = Field(min_length=1, max_length=40)
    output_schema: dict | None = Field(default=None, alias='schema')
    max_tokens: int = Field(ge=1, le=1800)
    num_ctx: int = Field(ge=1024, le=8192)


class SpaceWorker:
    def __init__(self, load_engine, generate, *, key=None):
        self.load_engine = load_engine
        self.generate = generate
        self.key = key
        self.verifier = Verifier()

    @cached_property
    def pipeline(self):
        return self.load_engine()

    @cached_property
    def source_app(self):
        from .api import create_app
        return create_app(self.pipeline)

    def dispatch(self, operation, payload):
        if operation == 'health':
            return {'status': 'awake', 'retrieval_loaded': 'pipeline' in self.__dict__}
        if operation == 'generate':
            value = GenerationRequest.model_validate(payload)
            if any(set(m) != {'role', 'content'} or m['role'] not in {'system', 'user', 'assistant'}
                   for m in value.messages):
                raise ValueError('Invalid chat message')
            return self.generate(value.model_dump(by_alias=True))
        if operation == 'retrieve':
            value = RetrievalRequest.model_validate(payload)
            allowed = {'source', 'doc_type', 'law_id', 'topic_number', 'category', 'is_precedent'}
            if set(value.filters) - allowed:
                raise ValueError('Invalid metadata filter')
            started=perf_counter()
            cold='pipeline' not in self.__dict__
            pipeline=self.pipeline
            loaded=perf_counter()
            result=pipeline.answer(value.question, value.top_k, value.filters,
                                   retrieve_only=True, force_legal=value.force_legal)
            result.setdefault('retrieval_trace',{})['worker_timings_ms']={
                'cold_pipeline':cold,'pipeline_load':round((loaded-started)*1000),
                'answer':round((perf_counter()-loaded)*1000)}
            return result
        if operation == 'embed':
            question = payload.get('question')
            if not isinstance(question, str) or not 1 <= len(question) <= 6000:
                raise ValueError('Invalid embedding request')
            vector = np.asarray(next(self.pipeline.cpu_dense.model.query_embed(question)), dtype=np.float32)
            if vector.shape != (1024,) or not np.isfinite(vector).all():
                raise ValueError('Invalid embedding result')
            return {'vector': vector.tolist()}
        if operation == 'source_http':
            method, path = payload.get('method'), payload.get('path', '')
            if not isinstance(path, str) or not source_request_allowed(method, path):
                raise ValueError('Unsupported source API request')
            query, body = payload.get('query', ''), payload.get('body', '')
            if (not isinstance(query, str) or not isinstance(body, str)
                    or len(query) > 12000 or len(body.encode()) > 32000):
                raise ValueError('Source API request too large')

            async def invoke():
                transport = httpx.ASGITransport(app=self.source_app)
                async with httpx.AsyncClient(transport=transport, base_url='http://source-worker') as client:
                    response = await client.request(method, path + ('?' + query if query else ''),
                                                    content=body, headers={'Content-Type': 'application/json'})
                result = response.json()
                if path == '/api/v1/legal/status' and response.status_code == 200:
                    result.update(generation_mode='hf_space', generation_model='Qwen/Qwen2.5-7B-Instruct')
                return {'status': response.status_code, 'body': result}

            return asyncio.run(invoke())
        raise ValueError('Unsupported operation')

    def handle(self, wire, signature):
        operation = 'unverified'
        try:
            operation, payload = self.verifier.unpack(wire, signature, key=self.key)
            return {'ok': True, 'result': self.dispatch(operation, payload)}
        except (ValueError, PermissionError) as error:
            quota = gpu_quota_response(error) if operation == 'generate' else None
            if quota is not None:
                return quota
            # Exception text and tracebacks can contain prompts, DSNs or signed payloads.
            # Emit only code locations and the exception class, never message/locals.
            frames = traceback.extract_tb(error.__traceback__)
            frame = frames[-1] if frames else None
            location = (frame.name + ':' + str(frame.lineno)) if frame else 'unknown'
            print('Space worker rejected: operation=' + operation +
                  ' type=' + type(error).__name__ + ' origin=' + location, flush=True)
            return {'ok': False, 'code': 'invalid_request'}
        except CloudCapacityError:
            return {'ok': False, 'code': 'capacity'}
        except Exception as error:
            quota = gpu_quota_response(error) if operation == 'generate' else None
            if quota is not None:
                return quota
            # Never send prompt/DSN/key text in a public Gradio exception.
            print('Space worker failure:', type(error).__name__, flush=True)
            return {'ok': False, 'code': 'unavailable'}
