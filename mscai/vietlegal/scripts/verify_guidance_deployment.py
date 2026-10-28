"""Check the serving proxy, original files and article provenance for the guidance batch."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

def verify():
    rows=read_official_laws(ROOT/'official/guidance_20261028.jsonl')
    report={'base_url':'http://127.0.0.1:5273','diagnostic_only':True,'independent_legal_gold':False,
            'publication_filter_searches':[],'natural_questions':[]}
    target=ROOT/'reports/legal_guidance_20261028/deployed_verification.json'
    if target.exists():raise ValueError('Preserve previous verification')
    with httpx.Client(base_url=report['base_url'],timeout=180,trust_env=False) as client:
        def get(path):
            r=client.get('/backend-api'+path);r.raise_for_status();return r.json()
        def ask(question,filters=None):
            r=client.post('/backend-api/api/v1/legal/chat',json={'message':question,'filters':filters or {}})
            r.raise_for_status();return r.json()['answer']
        status=get('/api/v1/legal/status');quality=get('/api/v1/legal/data-quality')
        assert status['record_count']==70012 and status['searchable_record_count']==70003
        assert status['semantic_index']['passages']==195211
        assert quality['reviewed_publications']==25 and quality['evidenced_relationships']==33
        assert quality['fully_verified_current_records']==0
        publications=get('/api/v1/legal/publications')['publications']
        assert len(publications)==36 and sum(p['article_count'] for p in publications)==2628
        for row in rows:
            actual=get('/api/v1/legal/records/'+row['id'])
            assert sha256(actual['content'].encode()).hexdigest()==sha256(row['content'].encode()).hexdigest()
            assert actual['metadata']['legal_status']['current_validity']=='not_fully_verified'
            publication=next(p for p in publications if p['number']==row['law_id'])
            assert publication['attachments']==row['metadata']['source_files']
        for number in sorted({r['law_id'] for r in rows}):
            row=next(r for r in rows if r['law_id']==number)
            question=('Dữ liệu: ' if number.startswith('165/') else 'Việc làm: ')+row['law_name']+' quy định những gì?'
            answer=ask(question,{'law_id':number})
            assert answer['status']=='evidence_only' and answer['evidence'],number
            assert all(r['law_id']==number for r in answer['evidence'].values())
            report['publication_filter_searches'].append({'number':number,'status':answer['status'],
                'record_ids':[r['id'] for r in answer['evidence'].values()]})
        for question,expected in [
            ('Doanh nghiệp kinh doanh dịch vụ việc làm phải ký quỹ bao nhiêu tiền?','352/2025/NĐ-CP'),
            ('Người lao động nộp hồ sơ hưởng trợ cấp thất nghiệp trong thời hạn bao lâu?','374/2025/NĐ-CP'),
            ('Hồ sơ đăng ký lao động gồm những thông tin gì?','318/2025/NĐ-CP'),
            ('Chuyển dữ liệu cốt lõi xuyên biên giới phải đánh giá rủi ro như thế nào?','165/2025/NĐ-CP')]:
            answer=ask(question);hits=list(answer['evidence'].values())
            assert answer['status']=='evidence_only' and hits,(question,answer['status'])
            report['natural_questions'].append({'question':question,'scope':answer['scope'],
                'new_publication_in_top5':any(r['law_id']==expected for r in hits),'expected_new_publication':expected,
                'hits':[{'id':r['id'],'law_id':r['law_id'],'article':r['article']} for r in hits]})
        registration=next(p for p in publications if p['number']=='318/2025/NĐ-CP')
        assert '01/01/2027' in registration['note']
        data=next(p for p in publications if p['number']=='165/2025/NĐ-CP')
        assert 'chưa tự hợp nhất' in data['note']
        report.update(status=status,data_quality=quality,article_roundtrips=len(rows),
                      source_library_publications=len(publications),staged_application_note=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS:',len(rows),'article roundtrips; 4 filtered lookups; 36 original-source publications.')
    print('Natural new-publication retrieval:',sum(q['new_publication_in_top5'] for q in report['natural_questions']),'/ 4 diagnostic examples')

if __name__=='__main__':verify()
