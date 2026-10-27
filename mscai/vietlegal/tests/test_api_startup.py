from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import sleep
from fastapi.testclient import TestClient
from vietlegal import api
from test_pipeline import ROWS, config
from vietlegal.pipeline import Pipeline


def test_concurrent_first_requests_load_the_corpus_once(monkeypatch):
    calls=[]; lock=Lock()
    pipeline=Pipeline(ROWS,config())
    def load():
        with lock: calls.append(1)
        sleep(.05)
        return pipeline
    monkeypatch.setattr(api,'load_pipeline',load)
    with TestClient(api.create_app()) as client:
        with ThreadPoolExecutor(max_workers=6) as pool:
            responses=list(pool.map(lambda _:client.get('/health'),range(6)))
    assert len(calls)==1
    assert all(response.status_code==200 for response in responses)
