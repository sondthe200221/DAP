import io
import json
from hashlib import sha256
from pathlib import Path
import zipfile
import pytest
import yaml
from vietlegal.data_bundle import backup,restore,verify,compare,cpu_config,safe_name


def fixture(tmp_path):
    root=tmp_path/'profile';root.mkdir();(root/'official').mkdir();(root/'data').mkdir()
    raw=b'{"id":"a","content":"source"}\n'
    (root/'data/records.jsonl').write_bytes(raw)
    (root/'data/corpus_manifest.json').write_text(json.dumps({'records_sha256':sha256(raw).hexdigest(),'count':1}))
    (root/'official/catalog.json').write_text('{}')
    (root/'official/catalog.manifest.json').write_text('{"sha256":"proof"}')
    cfg={'data':{'records':'data/records.jsonl','manifest':'data/corpus_manifest.json','official_laws':[],
                 'legal_registry':'official/catalog.json'},'retrieval':{'mode':'cpu_hybrid','cpu_reranker':{'enabled':True}},
         'generation':{'mode':'ollama'},'classifier':{'enabled':True},'reranker':{'enabled':True},'nli':{'enabled':True}}
    path=root/'config.yaml';path.write_text(yaml.safe_dump(cfg))
    return path


def test_backup_restore_is_portable_cpu_only_and_non_overwriting(tmp_path):
    config=fixture(tmp_path);before=config.read_bytes();out=tmp_path/'data.zip'
    result=backup(config,out);info=verify(out,result['sha256'])
    assert 'official/catalog.manifest.json' in info['files']
    restored=tmp_path/'fresh';r=restore(out,restored,result['sha256'])
    cfg=yaml.safe_load(Path(r['config']).read_text())
    assert cfg==cpu_config(cfg) and (restored/cfg['data']['records']).read_bytes()==b'{"id":"a","content":"source"}\n'
    assert not r['activated'] and config.read_bytes()==before
    with pytest.raises(FileExistsError):restore(out,restored)
    with pytest.raises(FileExistsError):backup(config,out)
    assert compare(out,out)['requires_review'] is False


def test_diff_reports_changed_bytes_and_removed_ids_without_activation(tmp_path):
    config=fixture(tmp_path);a=tmp_path/'a.zip';backup(config,a)
    raw=b'{"id":"b","content":"new"}\n'
    (config.parent/'data/records.jsonl').write_bytes(raw)
    (config.parent/'data/corpus_manifest.json').write_text(json.dumps({'records_sha256':sha256(raw).hexdigest(),'count':1}))
    b=tmp_path/'b.zip';backup(config,b)
    result=compare(a,b)
    assert result['added']==result['removed']==1 and result['requires_review']
    assert not result['automatically_activated'] and result['removed_ids_sample']==['a']


def test_corruption_external_hash_and_no_partial_restore(tmp_path):
    config=fixture(tmp_path);archive=tmp_path/'a.zip';backup(config,archive)
    with pytest.raises(ValueError,match='external hash'):verify(archive,'wrong')
    broken=tmp_path/'bad.zip'
    with zipfile.ZipFile(archive) as src,zipfile.ZipFile(broken,'w') as dst:
        for name in src.namelist():dst.writestr(name,b'changed' if name=='official/catalog.json' else src.read(name))
    target=tmp_path/'restore'
    with pytest.raises(ValueError,match='Corrupt'):restore(broken,target)
    assert not target.exists()


@pytest.mark.parametrize('name',['../escape','/absolute','C:/escape','a\\escape','a/../escape','CON.txt','a/trailing.'])
def test_unsafe_archive_paths_are_rejected_before_extract(tmp_path,name):
    with pytest.raises(ValueError,match='Unsafe'):safe_name(name)
    archive=tmp_path/'evil.zip'
    with zipfile.ZipFile(archive,'w') as z:z.writestr(name,'bad')
    with pytest.raises(ValueError):restore(archive,tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_bundle_refuses_inconsistent_corpus_and_external_paths(tmp_path):
    config=fixture(tmp_path)
    (config.parent/'data/records.jsonl').write_text('changed')
    with pytest.raises((ValueError,json.JSONDecodeError)):backup(config,tmp_path/'bad.zip')
    assert not (tmp_path/'bad.zip').exists()
    cfg=yaml.safe_load(config.read_text());cfg['data']['records']='../outside.jsonl';config.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError,match='outside'):backup(config,tmp_path/'outside.zip')


def test_restore_rechecks_bytes_if_archive_changes_after_verification(tmp_path,monkeypatch):
    import vietlegal.data_bundle as module
    config=fixture(tmp_path);archive=tmp_path/'a.zip';backup(config,archive)
    original=module.verify
    def swap(path,expected):
        info=original(path,expected)
        with zipfile.ZipFile(path) as z:entries={name:z.read(name) for name in z.namelist()}
        entries['official/catalog.json']=b'changed during restore'
        with zipfile.ZipFile(path,'w') as z:
            for name,content in entries.items():z.writestr(name,content)
        return info
    monkeypatch.setattr(module,'verify',swap)
    with pytest.raises(ValueError,match='changed while restoring'):restore(archive,tmp_path/'new')
    assert not (tmp_path/'new').exists()
