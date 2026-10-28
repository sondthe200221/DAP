"""Pin only article/clause dates explicitly named in verified commencement provisions."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from scripts.build_official_supplements import ARTIFACTS
ROOT=Path(__file__).resolve().parents[1]

def build():
    target=ROOT/'official/provision_rules_20261028.json'
    if target.exists():raise FileExistsError('Provision rules already pinned')
    rows=sum((read_official_laws(ROOT/f'official/{name}.jsonl') for name in ARTIFACTS),[])
    def make(number,article,scope,when,proof_article,anchor,note):
        parent=next(r for r in rows if r['law_id']==number and r['article']=='Điều '+str(proof_article))
        subject=next(r for r in rows if r['law_id']==number and r['article']=='Điều '+str(article))
        if anchor not in parent['content']:raise ValueError('Missing commencement anchor')
        return {'number':number,'article_number':str(article),'scope':scope,'not_before':when,'note':note,
            'target_title':subject['article_title'],'evidence':{'record_id':parent['id'],
                'content_sha256':sha256(parent['content'].encode()).hexdigest(),'source_url':parent['source_url'],
                'article':parent['article'],'anchor':anchor}}
    rules=[make('318/2025/NĐ-CP',5,'whole_article','2026-07-01',25,
        '01 tháng 7 năm 2026','Hồ sơ/trình tự đối với nhóm BHXH bắt buộc tại Điều 5 có mốc riêng theo khoản 2 Điều 25.'),
        make('318/2025/NĐ-CP',6,'whole_article','2027-01-01',25,
        '01 tháng 01 năm 2027','Hồ sơ/trình tự tại Điều 6 cho nhóm ngoài diện bảo hiểm bắt buộc/người thất nghiệp có mốc riêng theo khoản 3 Điều 25.'),
        make('318/2025/NĐ-CP',7,'depends_on_person_category',None,25,
        '01 tháng 01 năm 2027','Điều 7 được viện dẫn cho hai nhóm với mốc 01/07/2026 và 01/01/2027; chưa tự chọn nhóm đối tượng.'),
        make('142/2025/QH15',38,'clause_3_only','2026-07-01',87,
        '01 tháng 7 năm 2026','Chỉ khoản 3 Điều 38 có mốc riêng; không coi toàn bộ Điều 38 chưa áp dụng trước mốc này.')]
    data=(json.dumps({'as_of':'2026-10-28','rules':rules,'applicability_certified':False},ensure_ascii=False,indent=2)+'\n').encode()
    target.write_bytes(data);target.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(data).hexdigest(),'rules':len(rules)},indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':build()
