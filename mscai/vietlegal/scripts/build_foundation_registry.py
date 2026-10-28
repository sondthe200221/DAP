"""Extend, rather than overwrite, the prior legal review with source-bound proofs."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from vietlegal.legal_registry import load_registry
ROOT=Path(__file__).resolve().parents[1]

def build():
    rows=sum((read_official_laws(ROOT/p) for p in ['official/enterprise_laws.jsonl','official/legal_updates_20261027.jsonl','official/foundations_20261028.jsonl']),[])
    registry=load_registry(ROOT/'official/legal_registry.json',rows)
    sources=json.loads((ROOT/'official/foundation_sources_20261028.json').read_text(encoding='utf-8'))
    by={(r['law_id'],r['article']):r for r in rows}
    def proof(number,article,anchor=None):
        r=by[number,'Điều '+str(article)]
        if anchor and anchor not in r['content']:raise ValueError('Evidence anchor missing')
        return {'record_id':r['id'],'content_sha256':sha256(r['content'].encode()).hexdigest(),
                'source_url':r['source_url'],'article':r['article'],'anchor':anchor or r['content'][:100]}
    effects={'116/2025/QH15':44,'124/2025/QH15':44,'74/2025/QH15':54,'20/2023/QH15':52,'14/2022/QH15':66}
    for s in sources:
        doc={'number':s['number'],'publication_date':s['publication_date'],'title':s['name'],
             'effective_from':s['effective_from'],'effective_to':None,'source_url':s['source_url'],
             'date_evidence':proof(s['number'],effects[s['number']]) if s['number'] in effects else None,
             'date_scope':'general_with_possible_article_or_tax_period_exceptions' if s['effective_from'] else 'consolidation_has_no_independent_effective_date',
             'current_validity':'not_fully_verified','review_method':'ai_source_crosscheck_not_expert_certification',
             'checked_on':'2026-10-28','version_scope':'dated_publication_not_certified_latest'}
        if s['number']=='20/2023/QH15':
            doc['portal_discrepancy']={'portal_effective_date':'2023-06-22','article_effective_date':'2024-07-01',
                'page_sha256':s['source_page_sha256'],
                'note':'Thuộc tính trên trang Công báo ghi 22/06/2023; mốc 01/07/2024 được lấy từ khoản 1 Điều 52 của bản công bố, đã đối chiếu trang PDF.'}
        registry['documents'].append(doc)
    def relation(source,target,kind,article,anchor,when,note):
        row=by[source,'Điều '+str(article)]
        value={'source_number':source,'target_number':target,'kind':kind,'effective_from':when,
               'evidence':proof(source,article,anchor),'note':note}
        if 'VBHN' in source:value['source_publication_date']=row['metadata']['publication_date']
        registry['relations'].append(value)
    relation('116/2025/QH15','86/2015/QH13','repeals',44,'86/2015/QH13','2026-07-01','Đối chiếu Điều 45 về quy định chuyển tiếp; không coi luật cũ là nguồn hiện hành mặc định.')
    relation('116/2025/QH15','24/2018/QH14','repeals',44,'24/2018/QH14','2026-07-01','Nguồn cũ được giữ cho tra cứu lịch sử; đọc điều khoản chuyển tiếp.')
    relation('124/2025/QH15','74/2014/QH13','repeals_with_transitional_exceptions',44,'74/2014/QH13','2026-01-01','Khoản 2 Điều 44 có mốc 01/07/2026; Điều 45 có chuyển tiếp.')
    relation('74/2025/QH15','38/2013/QH13','repeals_with_transitional_exceptions',54,'38/2013/QH13','2026-01-01','Ngoại lệ tại khoản 1, 2, 3 Điều 55; không tự áp dụng một mốc cho mọi hồ sơ.')
    relation('20/2023/QH15','51/2005/QH11','repeals_with_transitional_exceptions',52,'51/2005/QH11','2024-07-01','Đọc Điều 53 về giao dịch, chứng thư và giấy phép chuyển tiếp.')
    relation('14/2022/QH15','07/2012/QH13','repeals',66,'07/2012/QH13','2023-03-01','Khoản 1 Điều 64 luật mới có mốc hiệu lực riêng theo khoản 2 Điều 66.')
    relation('14/2022/QH15','46/2010/QH12','amends',64,'46/2010/QH12',None,'Chỉ khoản 1 Điều 49. Mốc riêng phụ thuộc quy định có thẩm quyền theo Điều 66 khoản 2, chưa xác định ở đợt này.')
    relation('42/VBHN-VPQH','20/2023/QH15','amends',44,'20/2023/QH15','2025-07-01','Bằng chứng trong bản hợp nhất ngày 16/03/2026; Điều 44 sửa một phần Luật Giao dịch điện tử. Không tự hợp nhất vào nguồn gốc.')
    relation('100/VBHN-VPQH','47/2010/QH12','repeals_with_transitional_exceptions',209,'47/2010/QH12','2024-07-01','Bằng chứng trong bản hợp nhất ngày 22/04/2026; các ngoại lệ tại Điều 210 vẫn phải đối chiếu.')
    relation('86/VBHN-VPQH','17/2012/QH13','repeals_with_transitional_exceptions',85,'17/2012/QH13','2024-07-01','Bản hợp nhất ngày 27/03/2026; đọc các ngoại lệ tại Điều 86.')
    relation('53/VBHN-VPQH','60/2010/QH12','repeals_with_transitional_exceptions',110,'60/2010/QH12','2025-07-01','Bản hợp nhất ngày 23/03/2026; Điều 110 có mốc riêng, Điều 111 có chuyển tiếp.')
    relation('116/2025/QH15','20/2023/QH15','amends',43,'20/2023/QH15','2026-07-01','Khoản 8 Điều 43 thay thế/bãi bỏ một số cụm từ; đọc cùng sửa đổi của Luật Dữ liệu, không tự hợp nhất vào nguồn 2023.')
    relation('116/2025/QH15','67/2025/QH15','amends',43,'67/2025/QH15','2026-07-01','Khoản 9 Điều 43 thay cụm từ tại điểm b khoản 2 Điều 12; không gắn hết hiệu lực toàn bộ Luật Thuế thu nhập doanh nghiệp.')
    for doc in registry['documents']:
        underlying={'42/VBHN-VPQH':('60/2024/QH15','Luật Dữ liệu'),
                    '86/VBHN-VPQH':('28/2023/QH15','Luật Tài nguyên nước')}.get(doc['number'])
        if underlying:
            doc['version_cautions']=[{'amending_number':'116/2025/QH15','effective_from':'2026-07-01',
                'evidence':proof('116/2025/QH15',43,underlying[0]),
                'note':f"Bản hợp nhất này lập trước sửa đổi tại Điều 43 Luật 116/2025/QH15 đối với {underlying[1]} ({underlying[0]}). Chưa tích hợp sửa đổi này vào nội dung bản hợp nhất đang hiển thị; cần đọc cùng văn bản sửa đổi."}]
    registry['as_of']='2026-10-28'
    data=(json.dumps(registry,ensure_ascii=False,indent=2)+'\n').encode()
    target=ROOT/'official/legal_registry_20261028.json';target.write_bytes(data)
    target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),
        'documents':len(registry['documents']),'relations':len(registry['relations'])},indent=2)+'\n',encoding='utf-8')
    print(len(registry['documents']),'publication proofs;',len(registry['relations']),'relationships')

if __name__=='__main__':build()
