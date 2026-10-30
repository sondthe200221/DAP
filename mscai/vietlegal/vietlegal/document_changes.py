"""Snapshot evidence timeline and bounded textual comparison, not legal consolidation."""
from difflib import SequenceMatcher
from hashlib import sha256
import re
from .documents import outline,safe_url


def history(library,document_id,record_id=None):
    doc=library.documents.get(document_id)
    if doc is None:raise KeyError('Document not found')
    if record_id and library.by_record.get(record_id)!=document_id:raise KeyError('Record not in document')
    events=[]
    def add(kind,date,label,proof=None,level='catalog_evidence'):
        proof=dict(proof or {})
        if 'source_url' in proof:proof['source_url']=safe_url(proof['source_url'])
        rid=proof.get('record_id');resolved=library.resolve(rid) if rid else None
        events.append({'kind':kind,'date':date or None,'label':label,'evidence':proof,
            'reader_reference':resolved,'review_level':level,'applicability_certified':False})
    add('publication',doc['publication_date'],'Ngày bản công bố',{'source_url':doc['source_url']})
    status=doc.get('legal_status') or {}
    if status.get('effective_from'):add('general_effective',status['effective_from'],'Mốc hiệu lực chung; cần đọc phạm vi riêng',status.get('date_evidence'))
    for caution in status.get('version_cautions',[]):
        add('version_caution',caution.get('effective_from'),caution['note'],caution.get('evidence'))
    for caution in status.get('applicability_notes',[]):
        add('applicability_note',None,caution['note'],caution.get('evidence'))
    for c in (doc.get('edition_info') or {}).get('components',[]):
        add('consolidation_component',c['effective_from'],'Thành phần hợp nhất: '+c['number'],
            {'source_url':doc['source_url'],'anchor':c['anchor'],'article':'Lời dẫn bản hợp nhất',
             'preface_sha256':doc['edition_info'].get('preface_sha256'),'file_sha256':doc['edition_info'].get('file_sha256')})
    seen=set()
    for r in status.get('relations_in',[])+status.get('relations_out',[]):
        key=(r['kind'],r.get('source_number'),r.get('target_number'),r.get('effective_from'),
             r.get('source_publication_date'),r.get('target_publication_date'),
             (r.get('evidence') or {}).get('record_id'),(r.get('evidence') or {}).get('anchor'))
        if key in seen:continue
        seen.add(key)
        add(r['kind'],r.get('effective_from'),f"{r.get('source_number','?')} → {r.get('target_number','?')}",r.get('evidence'))
    if record_id:
        row=library.records[record_id];m=row.get('metadata',{});h=m.get('provision_history') or {}
        for claim in ([h['primary_date_claim']] if h.get('primary_date_claim') else [])+h.get('change_date_claims',[]):
            add('source_note_claim',claim['date'],'Mốc trong ghi chú Pháp điển: '+claim['number'],
                {'source_url':row.get('source_url'),'anchor':claim['anchor'],'article':row.get('article'),
                 'record_id':record_id,'note_sha256':h.get('note_sha256')},h.get('review_level','source_note_only'))
        for rule in m.get('provision_date_rules',[]):
            add('provision_rule',rule.get('not_before'),rule.get('note') or 'Mốc riêng cần đọc phạm vi áp dụng',rule.get('evidence'))
    family=(doc.get('edition_info') or {}).get('family_id')
    editions=[{'id':d['id'],'number':d['number'],'title':d['title'],'publication_date':d['publication_date']}
        for d in library.documents.values() if family and (d.get('edition_info') or {}).get('family_id')==family]
    editions.sort(key=lambda d:(d['publication_date'] or '',d['id']))
    events.sort(key=lambda e:(e['date'] is None,e['date'] or '',e['kind'],e['label']))
    return {'document_id':document_id,'record_id':record_id,'events':events,'related_editions':editions,
        'scope':'available_snapshot_evidence_not_exhaustive_history','realtime':False,
        'note':'Ngày bản công bố, mốc thành phần và ghi chú nguồn có ý nghĩa khác nhau; chưa kết luận hiệu lực hoặc tính áp dụng. Không có sự kiện không đồng nghĩa không có sửa đổi.'}


def selection(library,document_id,record_id,anchor_id=None):
    row=library.section(document_id,record_id)
    if row is None:raise KeyError('Record not in document')
    text=row['content'];start=0;end=len(text);label=row['article_title']
    if anchor_id:
        anchors=outline(text);pos=next((i for i,a in enumerate(anchors) if a['id']==anchor_id),None)
        if pos is None:raise ValueError('Anchor is not present in this source version')
        anchor=anchors[pos];start=anchor['start'];label=anchor['label']
        after=[a for a in anchors[pos+1:] if anchor['kind']=='point' or a['kind']=='paragraph']
        end=after[0]['start'] if after else len(text)
    selected=text[start:end]
    if len(selected)>30000:raise ValueError('Nội dung quá dài; hãy chọn một đoạn đánh số để so sánh.')
    tokens=re.findall(r'\s+|\w+|[^\w\s]',selected)
    if len(tokens)>4000:raise ValueError('Nội dung có quá nhiều token; hãy chọn một đoạn đánh số ngắn hơn.')
    return {'document_id':document_id,'record_id':record_id,'anchor_id':anchor_id,'label':label,
        'source_url':row.get('source_url'),'content_sha256':row['content_sha256'],
        'start':start,'end':end,'selection_sha256':sha256(selected.encode()).hexdigest()},selected,tokens


def compare(library,left,right):
    a,atext,atokens=selection(library,**left);b,btext,btokens=selection(library,**right)
    changes=[]
    for kind,i,j,k,l in SequenceMatcher(None,atokens,btokens,autojunk=False).get_opcodes():
        changes.append({'kind':kind,'left_text':''.join(atokens[i:j]),'right_text':''.join(btokens[k:l])})
    if len(changes)>1500:raise ValueError('Quá nhiều khác biệt; hãy chọn đoạn ngắn hơn.')
    assert ''.join(c['left_text'] for c in changes)==atext
    assert ''.join(c['right_text'] for c in changes)==btext
    adoc=library.documents[a['document_id']];bdoc=library.documents[b['document_id']]
    family=(adoc.get('edition_info') or {}).get('family_id')
    return {'left':{**a,'number':adoc['number'],'publication_date':adoc['publication_date']},
        'right':{**b,'number':bdoc['number'],'publication_date':bdoc['publication_date']},'changes':changes,
        'identical_text':atext==btext,
        'same_non_whitespace_characters':re.sub(r'\s+','',atext)==re.sub(r'\s+','',btext),
        'same_catalog_family':bool(family and family==(bdoc.get('edition_info') or {}).get('family_id')),
        'mode':'textual_difference_only','legal_equivalence_verified':False,'legal_repeal_inferred':False,
        'note':'So sánh nguyên văn phần đã chọn. Khác chữ, trùng số điều hoặc không có đoạn tương ứng không tự chứng minh sửa đổi, tương đương hay bãi bỏ pháp lý.'}
