"""Close dated-publication review coverage and correct unsupported earlier cautions."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry
from scripts.build_official_supplements import ARTIFACTS
ROOT=Path(__file__).resolve().parents[1]

def build():
    target=ROOT/'official/legal_registry_release_20261028.json'
    if target.exists():raise FileExistsError('Release registry exists')
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in ARTIFACTS),[])
    registry=load_registry(ROOT/'official/legal_registry_guidance_20261028.json',rows)
    catalog=json.loads((ROOT/'official/edition_catalog_20261028.json').read_text(encoding='utf-8'))
    pages=json.loads((ROOT/'official/publication_page_audit_20261028.json').read_text(encoding='utf-8'))
    page_by={(p['number'],p['publication_date']):p for p in pages['publications']}
    known={(d['number'],d['publication_date']) for d in registry['documents']}
    def proof(number,article,anchor):
        row=next(r for r in rows if r['law_id']==number and r['article']=='Điều '+str(article))
        if anchor not in row['content']:raise ValueError('Missing article evidence')
        return {'record_id':row['id'],'content_sha256':sha256(row['content'].encode()).hexdigest(),
                'source_url':row['source_url'],'article':row['article'],'anchor':anchor}
    for e in catalog['editions']:
        key=(e['number'],e['publication_date']);p=page_by[key]
        if not (p['number_in_title'] and p['date_matches']):raise ValueError('Unreviewed publication identity')
        if key not in known:
            consolidated='VBHN' in e['number']
            if not consolidated and e['number']!='142/2025/QH15':raise ValueError('General effective date requires explicit review')
            registry['documents'].append({'number':e['number'],'publication_date':e['publication_date'],
                'title':next(r['law_name'] for r in rows if r['law_id']==e['number']),
                'effective_from':None if consolidated else '2026-03-01','effective_to':None,
                'source_url':e['source_url'],'date_evidence':None if consolidated else proof(e['number'],87,'01 tháng 3 năm 2026'),
                'date_scope':'consolidation_has_no_independent_effective_date' if consolidated else 'general_with_article_or_transition_exceptions',
                'current_validity':'not_fully_verified','review_method':'ai_source_crosscheck_not_expert_certification',
                'checked_on':'2026-10-28','publication_identity_evidence':{'page_sha256':p['page_sha256'],
                    'preface_sha256':e['preface_sha256'],'file_sha256':e['file_sha256']}})
    registry['review_corrections']=[]
    for doc in registry['documents']:
        if doc['number'] in {'42/VBHN-VPQH','86/VBHN-VPQH'}:
            e=next(e for e in catalog['editions'] if (e['number'],e['publication_date'])==(doc['number'],doc['publication_date']))
            component=next(c for c in e['components'] if c['number']=='116/2025/QH15')
            doc['version_cautions']=[c for c in doc.get('version_cautions',[]) if c['amending_number']!='116/2025/QH15']
            doc['version_review_note']='Lời dẫn bản hợp nhất đã liệt kê Luật 116/2025/QH15 với mốc 01/07/2026; không suy từ ngày lập trước mốc đó rằng sửa đổi chưa được tích hợp. Cần đối chiếu từng phần và thời điểm áp dụng.'
            registry['review_corrections'].append({'number':doc['number'],'publication_date':doc['publication_date'],
                'superseded_registry':'official/legal_registry_guidance_20261028.json','reason':'Earlier caution inferred absence of an amendment from its later effective date; pinned preface lists the amendment.',
                'source_url':e['source_url'],'file_sha256':e['file_sha256'],'preface_sha256':e['preface_sha256'],'anchor':component['anchor']})
        if doc['number']=='142/2025/QH15':
            doc['applicability_notes']=[{'note':'Điều 87 có mốc 01/07/2026 riêng cho khoản 3 Điều 38; Điều 88 có chuyển tiếp. Không dùng mốc chung thay cho các trường hợp này.',
                'evidence':proof('142/2025/QH15',87,'01 tháng 7 năm 2026')}]
    registry['relations'].append({'source_number':'142/2025/QH15','target_number':'51/2014/QH13',
        'kind':'repeals_with_transitional_exceptions','effective_from':'2026-03-01',
        'evidence':proof('142/2025/QH15',87,'51/2014/QH13'),'note':'Ngoại lệ tại điểm a, b khoản 1 Điều 88; đọc mốc riêng của khoản 3 Điều 38.'})
    registry['as_of']='2026-10-28'
    data=(json.dumps(registry,ensure_ascii=False,indent=2)+'\n').encode();target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),
        'documents':len(registry['documents']),'relations':len(registry['relations'])},indent=2)+'\n',encoding='utf-8')
    load_registry(target,rows)
    print(len(registry['documents']),'publications;',len(registry['relations']),'relationships; 2 corrected review cautions')

if __name__=='__main__':build()
