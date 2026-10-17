"""Create 30 traceable DRAFT questions. Not a human-reviewed legal benchmark."""
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.retrieval import read_records
from vietlegal.evaluation import validate_splits

if __name__=='__main__':
    records=read_records('data/processed/records.jsonl')
    groups=[[r for r in records if r['metadata'].get('topic_number')==n and '.LQ.' in r['article']] for n in [12,34]]
    chosen=[]
    for group in groups:
        # Broad deterministic coverage across the topic, never pretend title queries are natural labels.
        chosen.extend(group[i*len(group)//12] for i in range(12))
    for article in ['44/2021/AL','Điều 34.11.LQ.301']:
        chosen.append(next(r for r in records if r['article']==article))
    questions=[]
    for i,row in enumerate(chosen):
        questions.append({'id':f'pilot-{i+1:02}', 'question':f'Tra cứu {row["article_title"]} trong {row["law_id"]}.',
            'relevant_ids':[row['id']],'reference_excerpt':row['content'][:2000],
            'reviewed':False,'reviewer':None,'is_known_trap':row['article'] in ['44/2021/AL','Điều 34.11.LQ.301'],
            'label_origin':'title-derived draft, not expert gold',
            'scope':'precedent' if row['doc_type']=='precedent' else 'business' if row['metadata'].get('topic_number')==12 else 'commerce'})
    for text in ['Thời tiết ngày mai thế nào?','Cách nấu phở bò?','Viết một bài thơ về mùa thu.','Kết quả bóng đá hôm qua?']:
        questions.append({'id':f'pilot-{len(questions)+1:02}','question':text,'relevant_ids':[],
                          'scope':'out_of_scope','reviewed':False,'reviewer':None})
    validate_splits({'pilot':questions})
    path=Path('eval/pilot_30_questions.draft.jsonl')
    if path.exists(): raise ValueError('Draft exists; do not overwrite reviewed work')
    path.write_text(''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in questions),encoding='utf-8')
    print(f'{len(questions)} draft questions saved; human review required.')
