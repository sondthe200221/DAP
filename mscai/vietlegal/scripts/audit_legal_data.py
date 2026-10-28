"""Inventory all publications and gaps across 38 enterprise legal domains."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
import re
from pathlib import Path
import sys
import argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot
from vietlegal.domains import DOMAINS,fold
from vietlegal.law_identities import read_identities,matches_identity
ROOT=Path(__file__).resolve().parents[1]

# Acquisition checklist, not an assertion that these are the latest/current versions.
FOUNDATIONS={
 'bankruptcy':['Luật Phục hồi, phá sản'], 'ip':['Luật Sở hữu trí tuệ'], 'land':['Luật Đất đai'],
 'bidding':['Luật Đấu thầu'], 'investment':['Luật Đầu tư','Luật Đầu tư theo phương thức đối tác công tư'],
 'real_estate':['Luật Kinh doanh bất động sản','Luật Nhà ở'], 'construction':['Luật Xây dựng'],
 'environment_permits':['Luật Bảo vệ môi trường'], 'social_insurance':['Luật Bảo hiểm xã hội','Luật Việc làm'],
 'fire_safety':['Luật Phòng cháy, chữa cháy và cứu nạn, cứu hộ'], 'road_transport':['Luật Đường bộ'],
 'personal_data':['Luật Bảo vệ dữ liệu cá nhân','Luật Dữ liệu'],
 'tax':['Luật Quản lý thuế','Luật Thuế giá trị gia tăng','Luật Thuế thu nhập doanh nghiệp','Luật Thuế thu nhập cá nhân','Luật Thuế xuất khẩu, thuế nhập khẩu'],
 'labor':['Bộ luật Lao động','Luật An toàn, vệ sinh lao động'], 'accounting':['Luật Kế toán','Luật Kiểm toán độc lập'],
 'insurance':['Luật Bảo hiểm y tế','Luật Kinh doanh bảo hiểm'], 'customs':['Luật Hải quan','Luật Quản lý ngoại thương'],
 'banking':['Luật Các tổ chức tín dụng','Luật Ngân hàng Nhà nước','Pháp lệnh Ngoại hối'],
 'digital':['Luật Giao dịch điện tử','Luật An ninh mạng'],
 'technology':['Luật Chuyển giao công nghệ','Luật Chất lượng sản phẩm, hàng hóa','Luật Tiêu chuẩn và quy chuẩn kỹ thuật'],
 'dispute':['Bộ luật Tố tụng dân sự','Luật Trọng tài thương mại','Luật Hòa giải, đối thoại tại Tòa án'],
 'enforcement':['Luật Thi hành án dân sự'], 'criminal':['Bộ luật Hình sự','Luật Phòng, chống rửa tiền'],
 'complaints':['Luật Khiếu nại','Luật Tố cáo','Luật Phòng, chống tham nhũng'],
 'administrative':['Luật Xử lý vi phạm hành chính'], 'civil':['Bộ luật Dân sự'],
 'transport':['Bộ luật Hàng hải','Luật Hàng không dân dụng Việt Nam','Luật Giao thông đường thủy nội địa'],
 'industry':['Luật Điện lực','Luật Dầu khí','Luật Sử dụng năng lượng tiết kiệm và hiệu quả'],
 'agriculture':['Luật Lâm nghiệp','Luật Thủy sản','Luật Chăn nuôi','Luật Trồng trọt'],
 'resources':['Luật Tài nguyên nước','Luật Địa chất và khoáng sản','Luật Đa dạng sinh học'],
 'health':['Luật An toàn thực phẩm','Luật Dược'], 'advertising_tourism':['Luật Quảng cáo','Luật Du lịch'],
 'education':['Luật Giáo dục','Luật Giáo dục nghề nghiệp'], 'statistics':['Luật Thống kê'],
 'public_assets':['Luật Quản lý, sử dụng tài sản công','Luật Quản lý nợ công'],
 'immigration':['Luật Nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại Việt Nam'],
 'business':['Luật Doanh nghiệp','Luật Hợp tác xã'],
 'commerce':['Luật Thương mại','Luật Cạnh tranh','Luật Bảo vệ quyền lợi người tiêu dùng','Luật Chứng khoán'],
}

def publication_key(row):
    metadata=row.get('metadata',{})
    # No consolidation of a reused VBHN number without its dated publication identity.
    return (row.get('law_id',''),metadata.get('publication_date') or '',row.get('source',''))

def audit(records,identities=(),as_of='2026-10-27'):
    laws=[r for r in records if r.get('doc_type')=='law' and r.get('metadata',{}).get('retrieval_status')!='superseded_extraction'];groups=defaultdict(list);hashes=defaultdict(list)
    for row in laws:
        groups[publication_key(row)].append(row)
        hashes[sha256(' '.join(row['content'].split()).encode()).hexdigest()].append(row['id'])
    documents=[]
    for (number,published,source),rows in sorted(groups.items()):
        statuses=Counter(r.get('metadata',{}).get('legal_status',{}).get('review_status','unverified') for r in rows)
        proofs=[{'title':i['title'],'matching_record_count':sum(matches_identity(r,i) for r in rows),
                 'identity_proof':i} for i in identities if i['number']==number and any(matches_identity(r,i) for r in rows)]
        documents.append({'number':number,'publication_date':published or None,'source':source,
            'records':len(rows),'title_sample':rows[0]['law_name'],'source_url':rows[0].get('source_url'),
            'subjects':sorted({r.get('metadata',{}).get('subject_title_vi','') for r in rows}- {''}),
            'review_counts':dict(statuses),'current_validity':'not_fully_verified','canonical_title_proofs':proofs})
    areas=[]
    for domain in DOMAINS:
        requirements=[]
        for name in FOUNDATIONS[domain.key]:
            term=fold(name)
            found=[d for d in documents if (term in fold(d['title_sample']) or any(term in fold(p['title']) for p in d['canonical_title_proofs'])) and
                   (re.search(r'/QH\d+$|/L-CTN$|/PL-UBTVQH\d+$',d['number']) or
                    ('VBHN' in d['number'] and not any(t in fold(d['title_sample']) for t in ('nghi dinh','thong tu'))))]
            requirements.append({'title':name,'publication_matches':[{'number':d['number'],'publication_date':d['publication_date'],
                                    'source':d['source'],'records':sum(p['matching_record_count'] for p in d['canonical_title_proofs'] if term in fold(p['title']))
                                        if any(term in fold(p['title']) for p in d['canonical_title_proofs']) else d['records'],
                                    'match_basis':'official_number_title_proof' if any(term in fold(p['title']) for p in d['canonical_title_proofs']) else 'source_title_text'} for d in found],
                'status':'text_present_version_unverified' if found else 'not_found_by_title_requires_review'})
        direct=[r for r in laws if r.get('metadata',{}).get('enterprise_domain')==domain.key]
        missing=[r['title'] for r in requirements if not r['publication_matches']]
        areas.append({'key':domain.key,'label':domain.label,'foundation_checklist':requirements,
            'missing_title_matches':missing,'official_supplement_records':len(direct),
            'official_supplement_publications':len({publication_key(r) for r in direct}),
            'current_completeness':'not_verified','next_actions':
                ([f'Tìm và đối chiếu văn bản nền: {name}' for name in missing] or ['Đối chiếu phiên bản và điều khoản sửa đổi của văn bản nền đã có'])+
                ['Kiểm kê nghị định, thông tư hướng dẫn và văn bản xử phạt chuyên ngành',
                 'Kiểm tra thủ tục, biểu mẫu, phụ lục và các mốc chuyển tiếp theo thời điểm']})
    duplicate_groups=[{'content_sha256':digest,'record_ids':ids} for digest,ids in hashes.items() if len(ids)>1]
    return {'as_of':as_of,'records':len(records),'law_records':len(laws),'publication_groups':len(documents),
        'publication_identity_note':'Nhóm theo số hiệu, ngày công bố khi có, nguồn. VBHN thiếu ngày chưa được gộp khác nguồn; không phải tổng số văn bản duy nhất đã xác minh.',
        'documents':documents,'areas':areas,'exact_whitespace_normalized_duplicate_groups':duplicate_groups,
        'duplicates_removed':0,'duplicate_note':'Không tự xóa vì điều giống chữ có thể thuộc các văn bản khác nhau; đợt bổ sung không trùng số hiệu với corpus cũ.',
        'fully_verified_current_domains':0,'checklist_scope':'bounded_foundation_checklist_not_exhaustive',
        'limitations':['Khớp tên văn bản là tín hiệu kiểm kê, không chứng minh toàn văn hoặc hiệu lực.',
                      'Không có kết quả khớp cần kiểm tra biến thể tên/số hiệu trước khi kết luận thiếu.',
                      'Chưa kiểm kê đầy đủ phụ lục, biểu mẫu, văn bản địa phương, điều ước và quy định ngành có điều kiện.',
                      'Checklist an ninh mạng dùng Luật 116/2025/QH15; Điều 44 quy định Luật An toàn thông tin mạng 86/2015/QH13 và Luật An ninh mạng 24/2018/QH14 hết hiệu lực. Các bản cũ vẫn có giá trị tra cứu lịch sử.']}

def main(output=None):
    records,config,_=load_snapshot()
    identities=read_identities(ROOT/'official/law_identities.json')
    result=audit(records,identities,config.get('data_quality',{}).get('as_of','2026-10-28'))
    root=Path(output or ROOT/'reports/legal_data_20261028');root.mkdir(parents=True,exist_ok=True)
    (root/'inventory.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# Kiểm kê và thiếu hụt dữ liệu pháp lý — '+result['as_of'],'',
        f"{len(result['areas'])} lĩnh vực; {result['law_records']:,} bản ghi luật; {result['publication_groups']:,} nhóm công bố theo số hiệu/ngày/nguồn.",
        '**Chưa lĩnh vực nào được chứng nhận đầy đủ và hiện hành.** Có nguồn không đồng nghĩa đủ luật, hướng dẫn, sửa đổi hoặc phụ lục.',
        '', '| Lĩnh vực | Văn bản nền có khớp tên | Bổ sung chính thức (điều / công bố) | Cần tìm hoặc đối chiếu |',
        '|---|---:|---:|---|']
    for area in result['areas']:
        matched=sum(bool(r['publication_matches']) for r in area['foundation_checklist'])
        missing='; '.join(area['missing_title_matches']) or 'Phiên bản mới, hướng dẫn, sửa đổi, xử phạt, biểu mẫu và hiệu lực'
        lines.append(f"| {area['label']} | {matched}/{len(area['foundation_checklist'])} | {area['official_supplement_records']} / {area['official_supplement_publications']} | {missing} |")
    lines+=['','## Danh sách công việc theo lĩnh vực','']
    for area in result['areas']:
        lines+=['### '+area['label'],'']+['- '+s for s in area['next_actions']]+['']
    lines+=['## Giới hạn và trùng lặp','']+['- '+s for s in result['limitations']]
    lines+=['- '+result['duplicate_note'],f"- Có {len(result['exact_whitespace_normalized_duplicate_groups'])} nhóm nội dung trùng nguyên văn sau chuẩn hóa khoảng trắng; chưa tự xóa."]
    (root/'COVERAGE_GAPS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (root/'quality_summary.json').write_text(json.dumps(config.get('data_quality'),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('records','law_records','publication_groups','fully_verified_current_domains')}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path)
    main(parser.parse_args().output_dir)
