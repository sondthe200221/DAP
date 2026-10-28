"""Verify the serving production proxy against frozen source evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

def run():
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in
        ('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')),[])
    samples={r['law_id']:r for r in rows};checks=[];observations=[]
    def require(name,condition):
        checks.append({'check':name,'passed':bool(condition)})
        if not condition:raise ValueError('HTTP gate failed: '+name)
    with httpx.Client(base_url='http://127.0.0.1:5273/backend-api',trust_env=False,timeout=180) as c:
        def get(path):
            r=c.get(path);r.raise_for_status();return r.json()
        def answer(question,**kwargs):
            started=time.perf_counter();r=c.post('/api/v1/legal/chat',json={'message':question,**kwargs});r.raise_for_status()
            value=r.json()['answer'];observations.append({'question':question,'request':kwargs,'status':value['status'],
                'temporal_context':value.get('temporal_context'),'evidence':[{k:r.get(k) for k in ('id','law_id','article')}|
                    {'observations':r.get('metadata',{}).get('temporal_assessment',{}).get('observations',[])} for r in value['evidence'].values()],
                'elapsed_ms':round((time.perf_counter()-started)*1000,2)})
            require('archived_extractions_absent_'+str(len(observations)),all(r['id'] not in {'0081d9579be635089f87012347b369da','ed5650a378196ac7671f5cba00f62686'} for r in value['evidence'].values()))
            return value
        status=get('/api/v1/legal/status')
        require('serving_counts',status['record_count']==70428 and status['searchable_record_count']==70417 and status['supplement_record_count']==1746)
        require('cpu_only_extracts',status['retrieval_mode']=='cpu_hybrid' and status['generation_mode']=='extractive')
        require('semantic_passages',status['semantic_index']['passages']==196152)
        publications=get('/api/v1/legal/publications')
        require('publication_library',len(publications['publications'])==39 and sum(p['article_count'] for p in publications['publications'])==3042)
        for number,row in samples.items():
            actual=get('/api/v1/legal/records/'+row['id'])
            require('source_content_'+number,sha256(actual['content'].encode()).digest()==sha256(row['content'].encode()).digest())
        for number in ('42/VBHN-VPQH','86/VBHN-VPQH'):
            row=get('/api/v1/legal/records/'+samples[number]['id'])
            require('corrected_preface_review_'+number,not row['metadata']['legal_status']['version_cautions'])
        r=c.post('/api/v1/legal/supplements/search',json={'query':'Đơn đề nghị hưởng trợ cấp thất nghiệp','law_id':'374/2025/NĐ-CP'})
        r.raise_for_status();forms=r.json()
        require('exact_form_heading',forms['results'][0]['article_title'].startswith('Mẫu số 10 ·'))
        supplement=next(json.loads(line) for line in (ROOT/'official/supplements_20261028.jsonl').read_text(encoding='utf-8').splitlines() if json.loads(line)['id']==forms['results'][0]['id'])
        require('full_form_original_text',get('/api/v1/legal/records/'+supplement['id'])['content']==supplement['content'])
        for question in ('Khai khống thuế bị phạt như thế nào?','Doanh nghiệp sa thải người lao động khi nào?',
                         'Điều kiện kinh doanh dịch vụ dữ liệu là gì?','Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?'):
            value=answer(question)
            require('default_snapshot_'+str(len(observations)),value['temporal_context']['date_origin']=='review_snapshot')
        plain=answer('Khai khống thuế bị phạt như thế nào?',prefer_by_date=False)
        require('opt_out',plain['temporal_context']['ranking_changed'] is False and 'selection_policy' not in plain['temporal_context'])
        for number,title in [('143/2026/VBHN-LQ-VPQH','Luật Các tổ chức tín dụng'),('150/2026/VBHN-LQ-VPQH','Luật Tài nguyên nước')]:
            value=answer('Điều 1 '+title,filters={'law_id':number},as_of='2026-10-28',prefer_by_date=True)
            require('explicit_source_preserved_'+number,value['temporal_context']['selection_policy']=='explicit_source_preserved' and bool(value['evidence']) and all(r['law_id']==number for r in value['evidence'].values()))
            require('future_component_notice_'+number,any(o['code']=='edition_component_after' for r in value['evidence'].values() for o in r['metadata']['temporal_assessment']['observations']))
        for when,expected in [('2026-06-30',True),('2026-07-01',False)]:
            value=answer('Mức hỗ trợ đóng bảo hiểm xã hội tự nguyện Điều 5 Nghị định 318/2025/NĐ-CP',filters={'law_id':'318/2025/NĐ-CP'},as_of=when,top_k=20)
            selected=[r for r in value['evidence'].values() if r['article']=='Điều 5']
            require('article_date_boundary_'+when,bool(selected) and any(o['code']=='provision_not_started' for o in selected[0]['metadata']['temporal_assessment']['observations'])==expected)
        require('invalid_date_rejected',c.post('/api/v1/legal/chat',json={'message':'tra cứu thuế','as_of':'2026-02-30'}).status_code==422)
        require('empty_supplement_kinds_rejected',c.post('/api/v1/legal/supplements/search',json={'query':'mẫu','kinds':[]}).status_code==422)
    return {'transport':'production Next.js proxy','checks':checks,'observations':observations,
        'status':status,'forms_sample':forms,'legal_accuracy_certified':False}

if __name__=='__main__':
    value=run();target=ROOT/'reports/priority3_release_20261028/deployed_verification.json'
    target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'checks_passed':len(value['checks']),'observations':len(value['observations'])}))
