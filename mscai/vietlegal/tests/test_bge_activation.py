import json
from types import SimpleNamespace
import pytest
from scripts import activate_bge_when_ready as deploy


def test_failed_candidate_never_changes_config_or_stops_current_app(tmp_path,monkeypatch):
    monkeypatch.setattr(deploy,'ROOT',tmp_path)
    (tmp_path/'config.yaml').write_text('original configuration')
    index=tmp_path/'data/bge-m3-full-20261029/index_manifest.json'
    index.parent.mkdir(parents=True);index.write_text('{}')
    candidate=SimpleNamespace(pid=123)
    monkeypatch.setattr(deploy.subprocess,'Popen',lambda *a,**kw:candidate)
    monkeypatch.setattr(deploy,'wait_http',lambda *a,**kw:None)
    closed=[];monkeypatch.setattr(deploy,'stop_owned',lambda p:closed.append(p))
    def forbidden(*args,**kwargs):raise AssertionError('Existing launcher must not be touched')
    monkeypatch.setattr(deploy.subprocess,'run',forbidden)
    class Client:
        def __init__(self,*a,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,*args):return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'record_count':1})
    monkeypatch.setattr(deploy.httpx,'Client',Client)
    with pytest.raises(ValueError,match='validation failed'):deploy.main(999)
    assert (tmp_path/'config.yaml').read_text()=='original configuration'
    assert closed==[candidate]
    assert json.loads((tmp_path/'data/runtime/bge-activation.json').read_text())['status']=='failed'
