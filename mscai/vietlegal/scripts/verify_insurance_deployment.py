"""Real HTTP checks for insurance subject isolation and source-version notices."""
from pathlib import Path
import json
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
ROOT=Path(__file__).resolve().parents[1]

def verify():
    target=ROOT/'reports/insurance_routing_20261028/deployed_verification.json'
    if target.exists():raise ValueError('Preserve existing verification')
    report={'diagnostic_only':True,'independent_legal_gold':False,'questions':[]}
    with httpx.Client(base_url='http://127.0.0.1:5273/backend-api',trust_env=False,timeout=180) as c:
        def ask(q,filters=None):
            r=c.post('/api/v1/legal/chat',json={'message':q,'filters':filters or {}});r.raise_for_status()
            return r.json()['answer']
        for q,topic in [
            ('Người làm việc theo hợp đồng lao động thuộc diện phải đóng bảo hiểm xã hội nào?',2),
            ('Cong ty phai dong BHXH cho nhung ai?',2),
            ('Người lao động nộp hồ sơ hưởng trợ cấp thất nghiệp trong thời hạn bao lâu?',20),
            ('Doanh nghiep dong BHTN cho nguoi lao dong the nao?',20)]:
            a=ask(q);hits=list(a['evidence'].values())
            assert a['status']=='evidence_only' and hits
            assert all(str(r['metadata']['topic_number'])==str(topic) for r in hits)
            assert a['routing_policy']==('insurance_primary_subject_social' if topic==2 else 'insurance_primary_subject_unemployment')
            report['questions'].append({'question':q,'routing_policy':a['routing_policy'],
                'hits':[{'id':r['id'],'law_id':r['law_id'],'article':r['article']} for r in hits]})
        mixed=ask('BHXH và BHTN khác nhau như thế nào?')
        assert 'routing_policy' not in mixed and mixed['evidence']
        explicit=ask('Bảo hiểm xã hội được quy định thế nào?',{'law_id':'374/2025/NĐ-CP'})
        assert 'routing_policy' not in explicit and explicit['evidence']
        assert all(r['law_id']=='374/2025/NĐ-CP' for r in explicit['evidence'].values())
        a=ask('Doanh nghiệp kinh doanh dịch vụ việc làm phải ký quỹ bao nhiêu tiền?')
        old=[r for r in a['evidence'].values() if r['law_id']=='23/2021/NĐ-CP']
        assert old and all(r['metadata']['legal_status']['relationship_status']=='replacement_provision' for r in old)
        assert all(r['metadata']['legal_status']['current_validity']=='not_fully_verified' for r in a['evidence'].values())
        pubs=c.get('/api/v1/legal/publications');pubs.raise_for_status()
        amended=next(p for p in pubs.json()['publications'] if p['number']=='165/2025/NĐ-CP')
        assert amended['relationship_status']=='amendment_provision'
        report.update(mixed_intent_kept_broad=True,explicit_law_filter_preserved=True,
            old_source_replacement_notice=True,amended_publication_notice=True,
            status=c.get('/api/v1/legal/status').json())
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: 4 insurance queries, mixed intent, explicit law filter and source-version labels.')

if __name__=='__main__':verify()
