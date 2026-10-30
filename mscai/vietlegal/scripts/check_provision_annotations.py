"""Verify every deployed inline instruction and its source text through the UI proxy."""
from collections import Counter
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from vietlegal.provision_annotations import digest
from vietlegal.editions import mark_superseded_extractions
ROOT=Path(__file__).resolve().parents[1]


def check(base='http://127.0.0.1:5273/backend-api'):
    checks=0;actions=Counter();samples={};cited_links=0
    def require(name,ok):
        nonlocal checks
        if not ok:raise ValueError('Inline annotation acceptance: '+name)
        checks+=1
    names=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')
    rows=mark_superseded_extractions(sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in names),[]));by={r['id']:r for r in rows}
    notes={r['id']:r for r in read_official_laws(ROOT/'official/supplements_20261028.jsonl')}
    catalog=json.loads((ROOT/'official/provision_annotations_20261030.json').read_text(encoding='utf-8'))
    expected={a['id']:a for a in catalog['annotations']};seen=set();sections=0;publications=0
    with httpx.Client(base_url=base,trust_env=False,timeout=180) as c:
        path='/api/v1/legal/documents'
        def get(url):r=c.get(url);r.raise_for_status();return r.json()
        docs=get(path+'?source=official_gazette_law&limit=50')['results']
        require('39_publications',len(docs)==39)
        for d in docs:
            doc=get(path+'/'+d['id']);toc=[t for t in doc['toc'] if t.get('change_count')]
            require('toc_annotation_count_'+d['id'],sum(t.get('change_count',0) for t in doc['toc'])==doc['change_annotation_count'])
            require('toc_annotated_sections_'+d['id'],len(toc)==doc['annotated_section_count'])
            publications+=bool(toc)
            for t in toc:
                s=get(f"{path}/{d['id']}/sections/{t['record_id']}");sections+=1
                require('original_bytes_'+s['id'],s['content']==by[s['id']]['content'] and s['content_sha256']==digest(s['content']))
                require('section_annotation_count_'+s['id'],len(s['provision_annotations'])==t['change_count'])
                for a in s['provision_annotations']:
                    e=expected[a['id']];proof=notes[a['evidence']['record_id']]
                    require('target_span_'+a['id'],a['record_id']==s['id'] and s['content'][a['start']:a['end']]==a['anchor']==e['anchor'] and a['content_sha256']==digest(s['content']))
                    require('exact_note_'+a['id'],a['evidence']['text']==proof['content'] and a['evidence']['content_sha256']==digest(proof['content']) and a['evidence']['source_url']==proof['source_url'])
                    require('claim_'+a['id'],all(a[k]==e[k] for k in ['action','action_label','claimed_scope','citation','effective_from','publication_number','publication_date']) and not a['applicability_certified'])
                    seen.add(a['id']);actions[a['action']]+=1
                    sample={'document_id':d['id'],'record_id':s['id'],'annotation_id':a['id'],'publication':d['number'],
                        'article':t['article'],'effective_from':a['effective_from'],'action':a['action']}
                    samples.setdefault(a['action'],sample)
                    if a['amending_reference']:
                        cited_links+=1;ref=a['amending_reference'];r=get(f"{path}/{ref['document_id']}/sections/{ref['record_id']}")
                        require('cited_article_'+a['id'],r['law_id']==a['amending_number'] and r['article']==a['amending_article'])
                        samples.setdefault('cited_article',sample)
                    if s['id']=='e59fae2e44731173333588ac1c518f73':samples['future_addition']=sample
        require('all_catalog_instructions_served_once',seen==set(expected))
        require('602_annotated_articles',sections==602)
        require('17_annotated_publications',publications==17)
        require('direct_cited_articles_available',cited_links>0)
        # An identical article number in another publication must not inherit tags.
        old=get(path+'/by-record/856da7f54a0c070556440cf38436f9e8')
        old_section=get(f"{path}/{old['document_id']}/sections/{old['record_id']}")
        require('old_edition_does_not_inherit_future_addition',not any(a['amending_number']=='23/2026/QH16' for a in old_section['provision_annotations']))
        require('future_addition_kept',samples['future_addition']['effective_from']=='2026-12-01')
    return {'transport':'production Next.js proxy','checks_passed':checks,'annotations_verified':len(seen),
        'annotated_articles':sections,'annotated_publications':publications,'actions':dict(actions),
        'direct_cited_article_links':cited_links,'samples':samples,'source_text_modified':False,
        'review_level':catalog['review_level'],'applicability_certified':False,'automatic_consolidation':False}


if __name__=='__main__':
    value=check();out=ROOT/'reports/inline_instructions_20261030';out.mkdir(parents=True,exist_ok=True)
    (out/'deployed_verification.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k!='samples'},ensure_ascii=False))
