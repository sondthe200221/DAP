"""Extend the frozen registry with four decrees and article-bound applicability notes."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry
ROOT=Path(__file__).resolve().parents[1]

def build():
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in (
        'enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028')),[])
    registry=load_registry(ROOT/'official/legal_registry_20261028.json',rows)
    sources=json.loads((ROOT/'official/guidance_sources_20261028.json').read_text(encoding='utf-8'))
    by={(r['law_id'],r['article']):r for r in rows}
    def proof(number,article,anchor):
        r=by[number,'Điều '+str(article)]
        if anchor not in r['content']:raise ValueError('Missing source anchor')
        return {'record_id':r['id'],'content_sha256':sha256(r['content'].encode()).hexdigest(),
                'source_url':r['source_url'],'article':r['article'],'anchor':anchor}
    effects={'165/2025/NĐ-CP':33,'318/2025/NĐ-CP':25,'352/2025/NĐ-CP':27,'374/2025/NĐ-CP':45}
    for s in sources:
        evidence=proof(s['number'],effects[s['number']],'hiệu lực thi hành từ ngày')
        doc={'number':s['number'],'publication_date':s['publication_date'],'title':s['name'],
             'effective_from':s['effective_from'],'effective_to':None,'source_url':s['source_url'],
             'date_evidence':evidence,'date_scope':'general_with_possible_article_or_procedure_exceptions',
             'current_validity':'not_fully_verified','review_method':'ai_source_crosscheck_not_expert_certification',
             'checked_on':'2026-10-28','version_scope':'dated_publication_not_certified_latest'}
        if s['number']=='318/2025/NĐ-CP':
            doc['applicability_notes']=[{'evidence':proof(s['number'],25,'01 tháng 01 năm 2027'),
                'note':'Điều 25 có mốc áp dụng riêng: hồ sơ/trình tự tại Điều 5, Điều 7 cho người thuộc diện BHXH bắt buộc từ 01/07/2026; tại Điều 6, Điều 7 cho người đang có việc làm ngoài diện bảo hiểm bắt buộc và người thất nghiệp từ 01/01/2027. Cần đối chiếu đúng đối tượng và thời điểm.'}]
        registry['documents'].append(doc)
    def relation(source,target,kind,article,anchor,note,when='2026-01-01'):
        registry['relations'].append({'source_number':source,'target_number':target,'kind':kind,
            'effective_from':when,'evidence':proof(source,article,anchor),'note':note})
    relation('165/2025/NĐ-CP','60/2024/QH15','guides',1,'Luật Dữ liệu',
             'Phạm vi các điều, khoản được hướng dẫn tại Điều 1; bản 165 chưa tự tích hợp sửa đổi bởi Nghị định 356.', '2025-07-01')
    for number in ('318/2025/NĐ-CP','352/2025/NĐ-CP','374/2025/NĐ-CP'):
        relation(number,'74/2025/QH15','guides',1,'Luật Việc làm','Đọc phạm vi hướng dẫn tại Điều 1 và các điều khoản chuyển tiếp, mốc áp dụng riêng.')
    relation('352/2025/NĐ-CP','23/2021/NĐ-CP','repeals',27,'23/2021/NĐ-CP','Điều 28 cho phép một số giấy phép, hồ sơ và tổ chức tiếp tục theo điều kiện chuyển tiếp.')
    for number in ('28/2015/NĐ-CP','61/2020/NĐ-CP'):
        relation('374/2025/NĐ-CP',number,'repeals',45,number,'Đối chiếu Điều 43 về chuyển tiếp khi giải quyết hồ sơ bảo hiểm thất nghiệp.')
    relation('356/2025/NĐ-CP','165/2025/NĐ-CP','amends',42,'165/2025/NĐ-CP','Khoản 3 Điều 42 sửa khoản 2 Điều 16; nội dung bản 165 gốc chưa tự hợp nhất.')
    registry['as_of']='2026-10-28'
    target=ROOT/'official/legal_registry_guidance_20261028.json'
    data=(json.dumps(registry,ensure_ascii=False,indent=2)+'\n').encode();target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),
        'documents':len(registry['documents']),'relations':len(registry['relations'])},indent=2)+'\n',encoding='utf-8')
    load_registry(target,rows)
    print(len(registry['documents']),'publication proofs;',len(registry['relations']),'relationships')

if __name__=='__main__':build()
