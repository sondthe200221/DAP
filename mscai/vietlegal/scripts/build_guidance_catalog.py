"""Freeze reviewed source-scope relationships and explicit article references offline."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from vietlegal.editions import mark_superseded_extractions
from vietlegal.legal_registry import load_registry,annotate_records
from vietlegal.guidance import digest,identity,read_guidance
ROOT=Path(__file__).resolve().parents[1]
NAMES=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')
# The seed is deliberately explicit: these references were read in the pinned
# headings/paragraphs, not inferred from article numbers or word similarity.
SEEDS=[
 ('320/2025/NĐ-CP','67/2025/QH15','Luật Thuế thu nhập',[(2,2,'Điều 2')]),
 ('20/2026/TT-BTC','320/2025/NĐ-CP','320/2025/NĐ-CP',[(5,8,'Điều 8'),(5,12,'Điều 12'),(6,12,'Điều 12'),(7,2,'Điều 2'),(7,3,'Điều 3'),(7,12,'Điều 12'),(8,20,'Điều 20'),(9,22,'Điều 22')]),
 ('165/2025/NĐ-CP','60/2024/QH15','Luật Dữ liệu',[]),
 ('318/2025/NĐ-CP','74/2025/QH15','Luật Việc làm',[]),
 ('352/2025/NĐ-CP','74/2025/QH15','Luật Việc làm',[]),
 ('374/2025/NĐ-CP','74/2025/QH15','Luật Việc làm',[(3,36,'Điều 36 và Điều 38'),(3,38,'Điều 36 và Điều 38'),(7,34,'Điều 34'),(8,41,'Điều 41')]),
 ('20/2026/TT-BTC','67/2025/QH15','Luật Thuế thu nhập doanh nghiệp',[(3,9,'Điều 9'),(4,4,'các điều 4, 13, 14 và 15'),(4,13,'các điều 4, 13, 14 và 15'),(4,14,'các điều 4, 13, 14 và 15'),(4,15,'các điều 4, 13, 14 và 15')]),
 ('356/2025/NĐ-CP','91/2025/QH15','Luật Bảo vệ dữ liệu cá nhân',[(5,4,'Điều 4'),(7,17,'Điều 17'),(17,20,'Điều 20'),(18,20,'Điều 20')]),
]


def build(output=None):
    path=Path(output or ROOT/'official/guidance_links_20261030.json')
    if path.exists():raise FileExistsError('Never overwrite a published guidance catalog')
    rows=mark_superseded_extractions(sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in NAMES),[]))
    registry=load_registry(ROOT/'official/legal_registry_release_20261028.json',rows);rows=annotate_records(rows,registry)
    by={(r['law_id'],r['article']):r for r in rows if r.get('metadata',{}).get('retrieval_status')!='superseded_extraction'}
    def proof(row,anchor):return {'record_id':row['id'],'article':row['article'],'content_sha256':digest(row['content']),'anchor':anchor,'source_url':row['source_url']}
    relationships=[]
    for source,target,marker,maps in SEEDS:
        scope=by[(source,'Điều 1')];primary=by.get((target,'Điều 1'));status=scope['metadata']['legal_status']
        original=any(r['kind']=='guides' and r['source_number']==source and r['target_number']==target for r in registry['relations'])
        rel={'id':digest(source+'|'+target+'|'+scope['metadata']['publication_date'])[:24],
            'source':identity(scope),'target':identity(primary) if primary else {'number':target,'publication_date':None,'source_url':None},
            'target_record_id':primary['id'] if primary else None,'target_title_anchor':marker,
            'origin':'registry_guides_relation' if original else 'scope_article_crosscheck',
            'evidence':proof(scope,scope['content']),'effective_from':status['effective_from'],'date_evidence':status['date_evidence'],'mappings':[]}
        for source_article,target_article,reference in maps:
            guide=by[(source,'Điều '+str(source_article))];law=by[(target,'Điều '+str(target_article))]
            # A reviewed heading or paragraph must contain both the explicit
            # reference and the named instrument, preserving the source bytes.
            lines=guide['content'].splitlines();anchor=next((line for line in lines if reference in line and marker in line),None)
            if not anchor:
                anchor='\n'.join(lines[:4])
                if reference not in anchor or marker not in anchor:raise ValueError(f'Cannot bind reviewed reference: {source} / {source_article}')
            rel['mappings'].append({'source_record_id':guide['id'],'target_record_id':law['id'],
                'target_content_sha256':digest(law['content']),'reference_text':reference,'evidence':proof(guide,anchor),
                'scope':'explicit_article_reference_not_full_article_equivalence'})
        relationships.append(rel)
    value={'schema_version':1,'as_of':'2026-10-30','applicability_certified':False,
        'review_level':'pinned_source_scope_and_explicit_reference_crosscheck_not_expert_certification','relationships':relationships}
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode();path.write_bytes(raw)
    count=sum(len(r['mappings']) for r in relationships)
    path.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(raw).hexdigest(),'relationships':len(relationships),'article_references':count},indent=2)+'\n',encoding='utf-8')
    read_guidance(path,rows);print(json.dumps({'relationships':len(relationships),'article_references':count}))
    return value


if __name__=='__main__':build()
