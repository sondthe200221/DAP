"""Cold-start with all legacy corpus/catalog/index file reads forbidden."""
from pathlib import Path
import json
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    blocked=[(root/'official').resolve(),(root/'data/imported-70428-20261029').resolve(),(root/'data/bge-m3-full-20261029').resolve()]
    original=Path.open
    def guarded(self,*a,**k):
        path=self.resolve()
        if any(path.is_relative_to(p) for p in blocked):raise AssertionError('Legacy file read attempted: '+str(path))
        return original(self,*a,**k)
    Path.open=guarded
    os.environ['VIETLEGAL_CONFIG']=str(root/'config.upgrade.yaml')
    from vietlegal.api import load_pipeline
    from vietlegal.guidance import read_guidance
    from vietlegal.controlled_mix import read_mix_catalog
    from vietlegal.provision_annotations import load_annotations
    from vietlegal.official import read_official_laws
    from vietlegal.documents import DocumentLibrary
    p=load_pipeline();cfg=p.config
    notes=read_official_laws(cfg['data']['supplement_records'])
    annotations=load_annotations(cfg['data']['provision_annotations'],p.records,notes)
    guidance=read_guidance(cfg['data']['guidance_links'],p.records)
    mix=read_mix_catalog(cfg['data']['controlled_mix'],p.records)
    library=DocumentLibrary(p.records,annotations,guidance,mix)
    result={'passed':True,'records':len(p.records),'passages':len(p.cpu_dense.passages),'supplements':len(p.supplements),
            'mix_scopes':len(library.mix.scopes()['scopes']),'legacy_corpus_catalog_index_reads':'forbidden during cold startup'}
    Path.open=original
    out=root/'reports/upgrade/database-only.json';out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
