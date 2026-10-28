"""Check selected-date facts through the serving proxy without inferring applicability."""
from pathlib import Path
import json
import httpx
ROOT=Path(__file__).resolve().parents[1]

def verify(output=None):
    target=Path(output or ROOT/'reports/temporal_20261028/deployed_verification.json')
    if target.exists():raise FileExistsError('Preserve previous verification')
    report={'diagnostic_only':True,'legal_applicability_certified':False,'checks':[]}
    with httpx.Client(base_url='http://127.0.0.1:5273/backend-api',trust_env=False,timeout=180) as c:
        def ask(q,as_of=None,filters=None):
            r=c.post('/api/v1/legal/chat',json={'message':q,'filters':filters or {},'as_of':as_of})
            r.raise_for_status();return r.json()['answer']
        def codes(row):return {f['code'] for f in row['metadata']['temporal_assessment']['observations']}
        q='Doanh nghiệp kinh doanh dịch vụ việc làm phải ký quỹ bao nhiêu tiền?'
        before=ask(q,'2025-12-31');after=ask(q,'2026-01-01');default=ask(q)
        for a in (before,after):
            assert [r['id'] for r in a['evidence'].values()]==[r['id'] for r in default['evidence'].values()]
            assert [r['excerpt'] for r in a['evidence'].values()]==[r['excerpt'] for r in default['evidence'].values()]
            assert a['temporal_context']['ranking_changed'] is False
        assert 'temporal_context' not in default
        assert all('temporal_assessment' not in r['metadata'] for r in default['evidence'].values())
        for a,code in ((before,'repeals_after'),(after,'repeals_by_date')):
            old=next(r for r in a['evidence'].values() if r['law_id']=='23/2021/NĐ-CP')
            assert code in codes(old)
        report['checks'].append({'name':'replacement_boundary_same_sources','before':before,'after':after})
        retro=ask('Thuế thu nhập doanh nghiệp tại Nghị định 141 quy định gì?','2026-02-01',{'law_id':'141/2026/NĐ-CP'})
        assert retro['evidence'] and all({'publication_after_date','general_date_reached'}<=codes(r) for r in retro['evidence'].values())
        report['checks'].append({'name':'publication_and_retroactive_general_date_distinct','answer':retro})
        for when,code in [('2026-06-30','consolidation_amendment_after'),('2026-07-01','consolidation_amendment_by_date')]:
            water=ask('Luật Tài nguyên nước quy định gì?',when,{'law_id':'86/VBHN-VPQH'})
            assert water['evidence'] and all({code,'consolidation_no_independent_date'}<=codes(r) for r in water['evidence'].values())
            report['checks'].append({'name':'consolidation_amendment_'+when,'answer':water})
        future=ask('Đăng ký lao động có thủ tục gì?','2027-01-01',{'law_id':'318/2025/NĐ-CP'})
        assert future['temporal_context']['beyond_review_cutoff'] is True
        assert future['evidence'] and all({'article_specific_dates_require_review','beyond_review_cutoff'}<=codes(r) for r in future['evidence'].values())
        report['checks'].append({'name':'staged_dates_and_review_cutoff','answer':future})
        stream=c.post('/api/v1/legal/chat/stream',json={'message':q,'as_of':'2025-12-31'})
        stream.raise_for_status()
        assert 'event: done' in stream.text
        result=json.loads(next(line[6:] for line in stream.text.splitlines() if line.startswith('data: ') and '"answer"' in line))
        assert result['answer']['temporal_context']==before['temporal_context']
        for invalid in ('2026-02-30','20260101','2026-01-01T00:00:00Z',123,True):
            assert c.post('/api/v1/legal/chat',json={'message':q,'as_of':invalid}).status_code==422
        report.update(sse_selected_date=True,invalid_dates_rejected=True,
            status=c.get('/api/v1/legal/status').json())
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: date boundaries, retroactive/consolidated sources, cutoff, unchanged ranking, SSE and date validation.')

if __name__=='__main__':verify()
