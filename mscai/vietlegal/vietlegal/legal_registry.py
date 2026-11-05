"""Evidence-linked publication dates and relationships, without current-law inference."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from .db_assets import asset_path as Path
from urllib.parse import urlparse


def load_registry(path,records):
    path=Path(path);data=path.read_bytes()
    manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    if sha256(data).hexdigest()!=manifest['sha256']:raise ValueError('Legal registry hash mismatch')
    value=json.loads(data);known={r['id']:r for r in records}
    if len(value['documents'])!=manifest['documents'] or len(value['relations'])!=manifest['relations']:
        raise ValueError('Legal registry count mismatch')
    identities=set()
    for doc in value['documents']:
        key=(doc['number'],doc['publication_date'])
        if key in identities:raise ValueError('Duplicate legal publication identity')
        identities.add(key)
        for field in ('publication_date','effective_from','effective_to'):
            if doc.get(field):date.fromisoformat(doc[field])
        if doc['current_validity']!='not_fully_verified':raise ValueError('Unsupported current-law certification')
        if doc.get('date_evidence') and known.get(doc['date_evidence']['record_id'],{}).get('law_id')!=doc['number']:
            raise ValueError('Legal registry date evidence identity mismatch')
        for caution in doc.get('version_cautions',[]):
            date.fromisoformat(caution['effective_from'])
            if known.get(caution['evidence']['record_id'],{}).get('law_id')!=caution['amending_number']:
                raise ValueError('Legal registry version caution evidence identity mismatch')
        for caution in doc.get('applicability_notes',[]):
            if known.get(caution['evidence']['record_id'],{}).get('law_id')!=doc['number']:
                raise ValueError('Legal registry applicability evidence identity mismatch')
    for relation in value['relations']:
        if relation['kind'] not in {'repeals','replaces','repeals_with_transitional_exceptions','amends','guides'}:
            raise ValueError('Unsupported legal relationship')
        if relation.get('effective_from'):date.fromisoformat(relation['effective_from'])
        if known.get(relation['evidence']['record_id'],{}).get('law_id')!=relation['source_number']:
            raise ValueError('Legal registry relationship evidence identity mismatch')
        source=known.get(relation['evidence']['record_id'],{})
        if 'VBHN' in relation['source_number'] and (not relation.get('source_publication_date') or
                relation['source_publication_date']!=source.get('metadata',{}).get('publication_date')):
            raise ValueError('Consolidated relationship requires dated publication identity')
        if 'VBHN' in relation['target_number'] and not relation.get('target_publication_date'):
            raise ValueError('Consolidated relationship target requires publication date')
    for proof in ([d['date_evidence'] for d in value['documents'] if d.get('date_evidence')]+
                  [c['evidence'] for d in value['documents'] for c in d.get('applicability_notes',[])]+
                  [c['evidence'] for d in value['documents'] for c in d.get('version_cautions',[])]+
                  [r['evidence'] for r in value['relations']]):
        row=known.get(proof['record_id'])
        if (not row or row.get('source')!='official_gazette_law'
                or sha256(row['content'].encode()).hexdigest()!=proof['content_sha256']
                or proof['anchor'] not in row['content'] or proof['source_url']!=row['source_url']
                or urlparse(proof['source_url']).hostname!='congbao.chinhphu.vn'):
            raise ValueError('Legal registry evidence mismatch')
    return value


def publication_status(row,registry):
    if row.get('doc_type')!='law':return None
    number=row.get('law_id');published=row.get('metadata',{}).get('publication_date')
    documents=[d for d in registry['documents'] if d['number']==number and (not published or d['publication_date']==published)]
    # Reused consolidated-document numbers cannot be resolved without a publication date.
    doc=documents[0] if len(documents)==1 and ('VBHN' not in str(number) or published) else None
    incoming=[r for r in registry['relations'] if r['target_number']==number and
              ('VBHN' not in str(number) or doc and r.get('target_publication_date')==published)]
    outgoing=[r for r in registry['relations'] if r['source_number']==number and
              ('VBHN' not in str(number) or doc and r.get('source_publication_date')==published)]
    affected=any(r['kind'] in {'repeals','replaces','repeals_with_transitional_exceptions'} for r in incoming)
    relationship=('replacement_provision' if affected else
                  'amendment_provision' if any(r['kind']=='amends' for r in incoming) or doc and doc.get('version_cautions') else
                  'guidance_linked' if any(r['kind']=='guides' for r in incoming) else
                  'dates_crosschecked' if doc else 'unverified')
    note=('Có văn bản quy định thay thế/hết hiệu lực; cần đối chiếu thời điểm và chuyển tiếp. Nguồn này được giữ để tra cứu lịch sử.' if affected else
          'Có văn bản sửa đổi; đọc cùng điều khoản liên quan, chưa tự hợp nhất.' if any(r['kind']=='amends' for r in incoming) else
          'Đã đối chiếu mốc hiệu lực công bố; chưa xác minh đầy đủ sửa đổi và điều kiện áp dụng.' if doc else
          'Chưa đối chiếu đầy đủ hiệu lực và lịch sử sửa đổi từ nguồn chính thức.')
    if doc and doc.get('portal_discrepancy'):note+=' '+doc['portal_discrepancy']['note']
    if doc and doc.get('version_review_note'):note+=' '+doc['version_review_note']
    if doc:
        for caution in doc.get('version_cautions',[]):note+=' '+caution['note']
        for caution in doc.get('applicability_notes',[]):note+=' '+caution['note']
    return {'review_status':'publication_date_crosschecked' if doc else 'relationship_crosschecked' if incoming or outgoing else 'unverified',
            'relationship_status':relationship,
            'current_validity':'not_fully_verified','effective_from':doc['effective_from'] if doc else None,
            'effective_to':doc.get('effective_to') if doc else None,'publication_date':doc['publication_date'] if doc else published,
            'date_scope':doc['date_scope'] if doc else 'unknown','date_evidence':doc.get('date_evidence') if doc else None,
            'version_cautions':doc.get('version_cautions',[]) if doc else [],
            'applicability_notes':doc.get('applicability_notes',[]) if doc else [],
            'document_affected_by_repeal':affected,'relations_in':incoming,'relations_out':outgoing,
            'checked_on':registry['as_of'] if doc or incoming or outgoing else None,'note':note}


def annotate_records(records,registry):
    return [{**r,'metadata':{**r.get('metadata',{}),'legal_status':publication_status(r,registry)}}
            if r.get('doc_type')=='law' else r for r in records]


def registry_summary(records,registry):
    counts=Counter(r.get('metadata',{}).get('legal_status',{}).get('review_status','unverified')
                   for r in records if r.get('doc_type')=='law')
    return {'as_of':registry['as_of'],'reviewed_publications':len(registry['documents']),
            'evidenced_relationships':len(registry['relations']),'statutory_records_by_review':dict(counts),
            'fully_verified_current_records':0,'completeness':registry['completeness'],'note':registry['note']}
