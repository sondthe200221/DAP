"""Check the actual serving corpus, publication metadata and customs routing."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

def verify():
    rows=read_official_laws(ROOT/'official/foundations_20261028.jsonl')
    report={'base_url':'http://127.0.0.1:5273','diagnostic_only':True,'independent_legal_gold':False,
            'publication_filter_searches':[],'natural_questions':[]}
    with httpx.Client(base_url=report['base_url'],timeout=180,trust_env=False) as client:
        def get(path):
            response=client.get('/backend-api'+path);response.raise_for_status();return response.json()
        def ask(question,filters=None):
            response=client.post('/backend-api/api/v1/legal/chat',json={'message':question,'filters':filters or {}})
            response.raise_for_status();return response.json()['answer']
        status=get('/api/v1/legal/status');quality=get('/api/v1/legal/data-quality')
        assert status['record_count']==69878 and status['searchable_record_count']==69869
        assert status['semantic_index']['passages']==194885 and status['retrieval_mode']=='cpu_hybrid'
        assert quality['reviewed_publications']==21 and quality['evidenced_relationships']==25
        assert quality['identity_proofs']==24 and quality['fully_verified_current_records']==0
        for row in rows:
            actual=get('/api/v1/legal/records/'+row['id'])
            assert sha256(actual['content'].encode()).hexdigest()==sha256(row['content'].encode()).hexdigest()
            assert actual['metadata']['legal_status']['current_validity']=='not_fully_verified'
        labels={'banking':'Ngân hàng','personal_data':'Dữ liệu cá nhân','digital':'Giao dịch điện tử',
                'education':'Giáo dục','social_insurance':'BHXH','resources':'Tài nguyên','criminal':'Rửa tiền'}
        for number in sorted({r['law_id'] for r in rows}):
            row=next(r for r in rows if r['law_id']==number)
            answer=ask(labels[row['metadata']['enterprise_domain']]+': '+row['law_name']+' quy định những gì?',{'law_id':number})
            assert answer['status']=='evidence_only' and answer['evidence'],number
            assert all(r['law_id']==number for r in answer['evidence'].values())
            report['publication_filter_searches'].append({'law_id':number,'status':answer['status'],
                'ids':[r['id'] for r in answer['evidence'].values()]})
        for question,scope in [
            ('Doanh nghiệp kinh doanh dịch vụ môi giới dữ liệu cần điều kiện gì?','personal_data'),
            ('Công ty kinh doanh dịch vụ việc làm cần giấy phép gì?','social_insurance'),
            ('Doanh nghiệp khai thác nước dưới đất có phải xin giấy phép không?','resources'),
            ('Doanh nghiep khai hai quan bang giay hay dien tu theo nguyen tac nao?','customs')]:
            answer=ask(question);hits=list(answer['evidence'].values())
            assert answer['scope']==scope and answer['status']=='evidence_only' and hits,(question,answer['status'])
            if scope=='customs':
                assert any(r['law_id']=='54/2014/QH13' and r['article']=='Điều 26.2.LQ.29' for r in hits)
                assert all(str(r['metadata']['topic_number'])=='26' for r in hits)
            report['natural_questions'].append({'question':question,'scope':scope,
                'hits':[{'id':r['id'],'law_id':r['law_id'],'article':r['article']} for r in hits],
                'routing_policy':answer.get('routing_policy')})
        effect=next(r for r in rows if r['law_id']=='20/2023/QH15' and r['article']=='Điều 52')
        legal=get('/api/v1/legal/records/'+effect['id'])['metadata']['legal_status']
        assert legal['effective_from']=='2024-07-01' and '22/06/2023' in legal['note']
        report.update(status=status,data_quality=quality,article_roundtrips=len(rows),
                      portal_date_disagreement_displayed=True)
    path=ROOT/'reports/legal_data_20261028/deployed_verification.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS:',len(rows),'unchanged source articles; 9 publication-filter searches; 4 routing scenarios.')

if __name__=='__main__':verify()
