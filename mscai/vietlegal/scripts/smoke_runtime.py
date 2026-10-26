import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from vietlegal.api import create_app,load_pipeline

if __name__=='__main__':
    engine=load_pipeline()
    with TestClient(create_app(engine)) as client:
        health=client.get('/health'); health.raise_for_status()
        cases=[]
        for question in ['Mức phạt vi phạm hợp đồng thương mại là bao nhiêu?', 'Doanh nghiệp đăng ký thành lập công ty thế nào?', 'Tra cứu Án lệ 44/2021/AL', 'Án lệ 67/2023/AL có nội dung được công bố nào?', 'Thời tiết ngày mai?']:
            response=client.post('/api/v1/legal/chat',json={'message':question,'top_k':5})
            response.raise_for_status(); answer=response.json()['answer']
            cases.append({'question':question,'status':answer['status'], 'timings_ms':answer['timings_ms'],
                          'sources':[{'id':e['id'],'title':e['article_title']} for e in answer['evidence'].values()], 'audit':answer['audit']})
    out={'health':health.json(),'cases':cases,'legal_correctness_verified':False}
    Path('reports/runtime_smoke.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(out,ensure_ascii=False,indent=2))
