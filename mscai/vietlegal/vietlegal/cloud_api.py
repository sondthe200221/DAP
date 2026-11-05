"""Render Free API: accounts/conversations on PG; large indexes/models stay on HF."""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from functools import lru_cache
import numpy as np
import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from .database import connect, initialize
from .space_rpc import call, CloudCapacityError
from .space_worker import source_request_allowed

ROOT = Path(__file__).resolve().parents[1]


class RemoteEncoder:
    def query_embed(self, question):
        result = call('embed', {'question': question})
        vector = np.asarray(result['vector'], dtype=np.float32)
        if (vector.shape != (1024,) or not np.isfinite(vector).all()
                or not np.isclose(np.linalg.norm(vector), 1, atol=1e-4)):
            raise ValueError('Invalid remote BGE vector')
        yield vector


class RemotePipeline:
    def __init__(self, config):
        self.config = config
        self.cpu_dense = SimpleNamespace(model=RemoteEncoder())

    def answer(self, question, top_k=5, filters=None, retrieve_only=False, force_legal=False):
        if not retrieve_only:
            raise ValueError('Cloud retrieval service cannot bypass conversation review')
        return call('retrieve', {'question': question, 'top_k': top_k, 'filters': filters or {},
                                 'force_legal': force_legal})

    def wake_worker(self):
        try:
            call('health', {}, timeout=300)
        except CloudCapacityError:
            # Upload/job is already durable; do not turn a saved upload into an HTTP failure.
            pass


@lru_cache(maxsize=1)
def engine():
    config = yaml.safe_load(Path(os.environ.get('VIETLEGAL_CONFIG', ROOT/'config.cloud-free.yaml')).read_text(encoding='utf-8'))
    # Fetch release config/manifest only. NEVER load vl_records or build BM25 in this process.
    with connect() as db:
        release = db.execute("SELECT config,manifest FROM vl_releases WHERE id=%s AND state='active'",
                             (config['data']['release_id'],)).fetchone()
    if not release:
        raise ValueError('Activate a verified cloud release before starting the demo')
    config['data'] = {**release['config']['data'], **config['data']}
    return RemotePipeline(config)


def create_app():
    @asynccontextmanager
    async def lifespan(app):
        # Database schema work is independent of model/Space availability.
        initialize()
        yield

    app = FastAPI(title='VietLegal cloud demo API', lifespan=lifespan)

    @app.get('/healthz')
    def health():
        return {'status': 'ok', 'profile': 'render-free-gateway', 'model_loaded_locally': False}

    @app.api_route('/api/v1/legal/{path:path}', methods=['GET', 'POST'])
    async def source_proxy(path: str, request: Request):
        route = '/api/v1/legal/' + path
        if not source_request_allowed(request.method, route):
            raise HTTPException(405)
        raw = await request.body()
        if len(raw) > 32000:
            raise HTTPException(413)
        try:
            value = await asyncio.to_thread(call, 'source_http', {
                'method': request.method, 'path': route,
                'query': request.url.query, 'body': raw.decode('utf-8')})
        except CloudCapacityError as error:
            raise HTTPException(503, str(error), headers={'Retry-After': '60'})
        return JSONResponse(value['body'], status_code=value['status'])

    from .conversation_api import router
    app.include_router(router(engine))
    return app


app = create_app()
