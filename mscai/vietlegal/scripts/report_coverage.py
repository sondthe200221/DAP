"""Compare serving coverage with the subject inventory actually present in the datasets."""
import argparse
import json
from pathlib import Path
import sys
import pyarrow.parquet as pq
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.domains import domain_coverage
from vietlegal.retrieval import read_records
from vietlegal.official import read_official_laws


def report(dataset_root,records_path,output,official=None):
    raw=[]
    root=dataset_root/'phapdien-moj-gov-vn'
    for path in sorted(root.glob('documents-*.parquet')):
        table=pq.read_table(path,columns=['topic_number','subject_title_vi','subject_title','content_text'])
        for row in table.to_pylist():
            if str(row.get('content_text') or '').strip():
                raw.append({'doc_type':'law','metadata':{k:v for k,v in row.items() if k!='content_text'}})
    rows=read_records(records_path)
    if official: rows+=read_official_laws(official)
    current=domain_coverage(rows); source=domain_coverage(raw)
    by_key={area['key']:area for area in source}
    areas=[]
    for area in current:
        available=by_key[area['key']]
        status='active' if area['available'] else 'not_imported' if available['available'] else 'source_gap'
        areas.append({'key':area['key'],'label':area['label'],'serving_records':area['record_count'],
                      'source_records':available['record_count'],'status':status,
                      'source_coverage':area['status'],'source_subjects':area['source_subjects'],
                      'required_subjects':available['required_subjects'],'note':area['note']})
    result={'records_file':str(records_path),'source_documents':len(raw),'areas':areas,
            'note':'Số nguồn nền có thể chồng lấn giữa các lĩnh vực. Đề mục thiếu không được suy ra là đã có chỉ từ văn bản dẫn chiếu.'}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    labels={'active':'Đã có nguồn','not_imported':'Có trong dataset, chưa nhập','source_gap':'Thiếu đề mục chuyên ngành'}
    lines=['# Độ phủ pháp lý doanh nghiệp','',result['note'],'',
           '| Lĩnh vực | Đang phục vụ | Nguồn nền trong dataset | Trạng thái |','|---|---:|---:|---|']
    lines.extend(f"| {a['label']} | {a['serving_records']} | {a['source_records']} | {labels[a['status']]} |" for a in areas)
    lines+=['','## Phạm vi chưa đầy đủ','']
    lines.extend(f"- **{a['label']}**: {a['note']} Đề mục đang có: {', '.join(a['source_subjects']) or 'không có'}." for a in areas if a['source_coverage']!='available')
    output.with_suffix('.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'active':sum(a['status']=='active' for a in areas),
                      'not_imported':sum(a['status']=='not_imported' for a in areas),
                      'source_gap':sum(a['status']=='source_gap' for a in areas)},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-root',type=Path,required=True)
    parser.add_argument('--records',type=Path,default=Path('data/processed/records.jsonl'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--official',type=Path)
    args=parser.parse_args(); report(args.dataset_root,args.records,args.output,args.official)
