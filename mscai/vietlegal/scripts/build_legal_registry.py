"""Create an evidence-linked legal publication registry; never certify current law."""
import json
from hashlib import sha256
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
ROOT=Path(__file__).resolve().parents[1]

def build():
    sources=json.loads((ROOT/'official/legal_update_sources.json').read_text(encoding='utf-8'))
    rows=read_official_laws(ROOT/'official/legal_updates_20261027.jsonl')+read_official_laws(ROOT/'official/enterprise_laws.jsonl')
    by={(r['law_id'],r['article']):r for r in rows}
    def evidence(number,article,anchor=None):
        row=by[number,'Điều '+str(article)]
        if anchor and anchor not in row['content']:raise ValueError('Relationship evidence missing')
        return {'record_id':row['id'],'content_sha256':sha256(row['content'].encode()).hexdigest(),
                'source_url':row['source_url'],'article':row['article'],'anchor':anchor or row['content'][:100]}
    relations=[]
    def relation(source,target,kind,article,anchor,note,effective=None):
        relations.append({'source_number':source,'target_number':target,'kind':kind,
                          'effective_from':effective,'evidence':evidence(source,article,anchor),'note':note})
    relation('108/2025/QH15','38/2019/QH14','repeals_with_transitional_exceptions',52,'38/2019/QH14',
             'Ngoại lệ khoản 1, 3 Điều 53; Điều 51 luật cũ có mốc riêng 01/01/2026. Không loại bỏ nguồn lịch sử.','2026-07-01')
    relation('356/2025/NĐ-CP','13/2023/NĐ-CP','repeals',42,'13/2023/NĐ-CP',
             'Điều 42 khoản 2 quy định hết hiệu lực; cần đọc cùng điều khoản chuyển tiếp của luật.','2026-01-01')
    relation('168/2025/NĐ-CP','01/2021/NĐ-CP','replaces',124,'01/2021/NĐ-CP',
             'Có các quy định chuyển tiếp tại Điều 117–123.','2025-07-01')
    relation('168/2025/NĐ-CP','122/2020/NĐ-CP','replaces',124,'122/2020/',
             'Số hiệu trong PDF ngắt dòng; đối chiếu Điều 124.','2025-07-01')
    relation('168/2025/NĐ-CP','31/2021/NĐ-CP','amends',124,'31/2021/NĐ-CP',
             'Chỉ điểm a khoản 2 Điều 66; không gắn hết hiệu lực toàn văn.','2025-07-01')
    relation('76/2025/QH15','59/2020/QH14','amends',1,'Luật Doanh nghiệp',
             'Luật sửa đổi riêng; chưa tự hợp nhất điều khoản vào văn bản gốc.','2025-07-01')
    relation('296/2026/NĐ-CP','168/2025/NĐ-CP','amends',1,'Điều 4',
             'Đọc toàn bộ 22 điều của văn bản sửa đổi; không coi bản 168 là bản hợp nhất mới.','2026-07-23')
    relation('67/2025/QH15','14/2008/QH12','repeals',19,'14/2008/QH12',
             'Điều 20 có quy định chuyển tiếp về ưu đãi; kỳ tính thuế có thể khác ngày hiệu lực.','2025-10-01')
    relation('320/2025/NĐ-CP','67/2025/QH15','guides',1,'Điều 2',
             'Phạm vi điều khoản được hướng dẫn ghi tại Điều 1.','2025-12-15')
    relation('20/2026/TT-BTC','320/2025/NĐ-CP','guides',1,'320/2025/NĐ-CP',
             'Chỉ phạm vi hướng dẫn của thông tư.','2026-03-12')
    relation('141/2026/NĐ-CP','320/2025/NĐ-CP','amends',2,'320/2025/NĐ-CP',
             'Mốc áp dụng hồi tố và chuyển tiếp theo Điều 3–4.','2026-01-01')
    relation('141/2026/NĐ-CP','68/2026/NĐ-CP','amends',1,'68/2026/NĐ-CP',
             'Văn bản 68 chưa nhập bổ sung ở đợt này.','2026-01-01')
    effect_articles={'108/2025/QH15':52,'356/2025/NĐ-CP':42,'168/2025/NĐ-CP':124,
                     '296/2026/NĐ-CP':22,'76/2025/QH15':2,'67/2025/QH15':19,
                     '320/2025/NĐ-CP':25,'20/2026/TT-BTC':10,'141/2026/NĐ-CP':3}
    documents=[]
    for s in sources:
        documents.append({'number':s['number'],'publication_date':s['publication_date'],'title':s['name'],
            'effective_from':s['effective_from'],'effective_to':None,'source_url':s['source_url'],
            'date_evidence':evidence(s['number'],effect_articles[s['number']]) if s['number'] in effect_articles else None,
            'date_scope':'general_with_possible_article_or_tax_period_exceptions' if s['effective_from'] else 'consolidation_has_no_independent_effective_date',
            'current_validity':'not_fully_verified','review_method':'ai_source_crosscheck_not_expert_certification',
            'checked_on':'2026-10-27'})
    documents.append({'number':'91/2025/QH15','publication_date':'2025-06-26','title':'Luật Bảo vệ dữ liệu cá nhân',
        'effective_from':'2026-01-01','effective_to':None,'source_url':by['91/2025/QH15','Điều 38']['source_url'],
        'date_evidence':evidence('91/2025/QH15',38),'date_scope':'general_with_transitional_provisions',
        'current_validity':'not_fully_verified','review_method':'ai_source_crosscheck_not_expert_certification','checked_on':'2026-10-27'})
    registry={'schema_version':1,'as_of':'2026-10-27','documents':documents,'relations':relations,
              'completeness':'bounded_review_not_exhaustive','legal_validity_verified':False,
              'note':'Ngày hiệu lực được đối chiếu không đồng nghĩa xác minh toàn bộ sửa đổi hoặc tính áp dụng theo tình huống. Không suy ra quan hệ từ ngày ban hành hoặc số hiệu.'}
    data=(json.dumps(registry,ensure_ascii=False,indent=2)+'\n').encode()
    target=ROOT/'official/legal_registry.json';target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),
        'documents':len(documents),'relations':len(relations)},indent=2)+'\n',encoding='utf-8')
    print('Registry:',len(documents),'publications,',len(relations),'evidenced relations')

if __name__=='__main__':build()
