"""Verify published updates, provenance and temporal warnings through the real API."""
import json
from hashlib import sha256
from pathlib import Path
import sys
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

def verify():
    result={'base_url':'http://127.0.0.1:5273','documents':[],'diagnostic_only':True,'legal_correctness_verified':False}
    updates=read_official_laws(ROOT/'official/legal_updates_20261027.jsonl')
    with httpx.Client(base_url=result['base_url'],trust_env=False,timeout=180) as client:
        def get(path):
            response=client.get('/backend-api'+path);response.raise_for_status();return response.json()
        status=get('/api/v1/legal/status');quality=get('/api/v1/legal/data-quality')
        assert status['record_count']==69154 and status['searchable_record_count']==69145
        assert status['semantic_index']['passages']==193375
        assert status['retrieval_mode']=='cpu_hybrid' and status['generation_mode']=='extractive'
        assert quality['reviewed_publications']==12 and quality['evidenced_relationships']==12
        assert quality['fully_verified_current_records']==0
        # Every imported article is accessible unchanged, with the legal-status overlay.
        for row in updates:
            actual=get('/api/v1/legal/records/'+row['id'])
            assert sha256(actual['content'].encode()).hexdigest()==sha256(row['content'].encode()).hexdigest()
            assert actual['metadata']['legal_status']['current_validity']=='not_fully_verified'
        for number in sorted({r['law_id'] for r in updates}):
            row=next(r for r in updates if r['law_id']==number)
            label={'tax':'Thuế','business':'Doanh nghiệp','personal_data':'Dữ liệu cá nhân'}[row['metadata']['enterprise_domain']]
            response=client.post('/backend-api/api/v1/legal/chat',json={
                'message':label+': '+row['law_name']+' quy định những gì?', 'filters':{'law_id':number}})
            response.raise_for_status();answer=response.json()['answer']
            assert answer['status']=='evidence_only' and answer['evidence'],number
            assert all(r['law_id']==number and r['metadata']['legal_status']['review_status']=='publication_date_crosschecked'
                       for r in answer['evidence'].values()),number
            result['documents'].append({'number':number,'status':answer['status'],
                'sources':[{'id':r['id'],'article':r['article']} for r in answer['evidence'].values()]})
        old=json.loads((ROOT/'data/processed/records.jsonl').read_text(encoding='utf-8').splitlines()[0])
        actual=get('/api/v1/legal/records/'+old['id'])
        assert actual['metadata']['legal_status']['review_status']=='unverified'
        result.update(status=status,data_quality=quality,unchanged_article_roundtrips=len(updates))
    (ROOT/'reports/legal_data/deployed_verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Verified actual UI proxy/API:',len(updates),'articles,',len(result['documents']),'publication-filter searches.')

if __name__=='__main__':verify()
