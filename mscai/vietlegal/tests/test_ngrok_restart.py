import json
from types import SimpleNamespace
from scripts import ngrok_demo as demo


def test_missing_pid_is_not_a_running_agent():
    assert not demo.recorded_agent_running({'state':'active','pid':0})


def test_reboot_record_does_not_block_a_new_demo(monkeypatch,tmp_path):
    state=tmp_path/'status.json';state.write_text(json.dumps({'state':'active','pid':123}))
    monkeypatch.setattr(demo,'STATE',state)
    monkeypatch.setattr(demo,'readiness',lambda:('ngrok',tmp_path/'agent.yml'))
    monkeypatch.setattr(demo,'recorded_agent_running',lambda s:False)
    class ReachedPreparation(Exception):pass
    def prepare():raise ReachedPreparation()
    monkeypatch.setattr(demo,'prepare_policy',prepare)
    import pytest
    with pytest.raises(ReachedPreparation):demo.start()


def test_live_agent_is_not_duplicated(monkeypatch,tmp_path):
    state=tmp_path/'status.json';state.write_text(json.dumps({'state':'active','pid':123}))
    monkeypatch.setattr(demo,'STATE',state)
    monkeypatch.setattr(demo,'readiness',lambda:('ngrok',tmp_path/'agent.yml'))
    monkeypatch.setattr(demo,'recorded_agent_running',lambda s:True)
    import pytest
    with pytest.raises(RuntimeError,match='van dang chay'):demo.start()
