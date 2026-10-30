"""A source-scoped reader catalog; never assert assembled text is complete/current."""
from hashlib import sha256
import re
from .domains import fold
from .pipeline import eligible_evidence


def safe_url(value):
    from urllib.parse import urlparse
    try:
        parsed=urlparse(value) if isinstance(value,str) else None
        return value if parsed and parsed.scheme in {'http','https'} and parsed.hostname and not (parsed.username or parsed.password) else None
    except ValueError:return None


def publication_key(row):
    m=row.get('metadata',{})
    if row.get('doc_type')!='law':return ('single',row['id'])
    number=row.get('law_id','').strip()
    if row.get('source')=='official_gazette_law':
        return ('publication',number,m.get('publication_date'),row.get('source_url'))
    # Phapdien collections may repeat an article across subjects. Undated VBHN
    # and unknown identities cannot establish one edition and stay separate.
    if not number or 'VBHN' in number.upper() or not re.search(r'\b(?:19|20)\d{2}\b',number):return ('single',row['id'])
    note=fold(m.get('source_note_text') or row.get('law_name',''))
    at=note.find(fold(number))
    kind=re.search(r'(bo luat|luat|phap lenh|nghi quyet|nghi dinh|thong tu|quyet dinh)(?:\s+so)?\s*$',note[:at]) if at>=0 else None
    if not kind:return ('single',row['id'])
    return ('collection',row.get('source'),number,kind[1],m.get('publication_date'),m.get('subject_id') or m.get('subject_title_vi'))


def article_number(row):
    match=re.fullmatch(r'Điều\s+(\d+)([a-zđ]?)',row.get('article',''),re.I)
    if not match:
        match=re.match(r'\(?\s*Điều\s+(\d+)([a-zđ]?)(?=\s|[.,)])',row.get('metadata',{}).get('source_note_text',''),re.I)
    return (int(match[1]),match[2].lower()) if match else None


def outline(content):
    """Layout anchors, not independently certified legal clause identities."""
    result=[];offset=0
    for line in content.splitlines(keepends=True):
        stripped=line.strip();kind=None
        if re.match(r'^\d+\.\s+\S',stripped):kind='paragraph'
        elif re.match(r'^[a-zđ]\)\s+\S',stripped,re.I):kind='point'
        if kind:
            result.append({'id':f'p-{offset}','kind':kind,'label':stripped[:140],
                'start':offset,'end':offset+len(line.rstrip('\r\n')),'basis':'source_line_layout'})
        offset+=len(line)
    return result


class DocumentLibrary:
    def __init__(self,records,annotations=None,guidance=None,mix=None):
        self.records={r['id']:r for r in records};self.documents={};self.by_record={};self._search={}
        self.annotations=annotations or {}
        groups={}
        for row in records:
            if eligible_evidence(row):groups.setdefault(publication_key(row),[]).append(row)
        for key,rows in groups.items():
            identity=sha256(repr(key).encode()).hexdigest()[:24]
            rows=sorted(rows,key=lambda r:(article_number(r) or (10**9,''),r.get('metadata',{}).get('source_position_start') or 0,r['id']))
            first=rows[0];m=first.get('metadata',{});official=key[0]=='publication'
            title=(m.get('law_identity') or {}).get('title') or first.get('law_name') or first.get('law_id') or 'Nguồn chưa định danh'
            if not official and first.get('doc_type')=='law' and title.startswith('('):
                title=f"{first['law_id']} · {m.get('subject_title_vi') or 'Các điều đã nhập'}"
            files=m.get('source_files') or ([{'url':m.get('source_file_url'),'format':m.get('source_format'),'sha256':m.get('source_file_sha256'),'part':1}] if m.get('source_file_url') else [])
            files=[{**f,'url':safe_url(f.get('url'))} for f in files if safe_url(f.get('url'))]
            status=m.get('legal_status')
            if status:
                status={**status,**{field:[{**r,'evidence':{**(r.get('evidence') or {}),
                    'source_url':safe_url((r.get('evidence') or {}).get('source_url'))}} for r in status.get(field,[])]
                    for field in ('relations_in','relations_out')}}
            doc={'id':identity,'number':first.get('law_id',''),'title':title,'source':first.get('source'),
                'doc_type':first.get('doc_type'),'publication_date':m.get('publication_date'),
                'source_url':safe_url(first.get('source_url')),'source_files':files,'section_count':len(rows),
                'identity_scope':'dated_official_publication' if official else 'single_source_record' if key[0]=='single' else 'source_subject_collection_not_verified_edition',
                'completeness':'not_certified','current_validity':'not_fully_verified',
                'reading_note':'Nội dung chính đã nhập theo bản công bố; phụ lục, biểu mẫu và chú thích tra riêng. Chưa chứng nhận toàn văn hoặc hiệu lực.' if official else
                    'Các bản ghi hiện có trong cùng nguồn/đề mục; chưa xác nhận đủ toàn văn hoặc cùng phiên bản. Không tự ghép với nguồn khác.',
                'legal_status':status,'edition_info':m.get('edition_info'),
                'change_annotation_count':sum(len(self.annotations.get(r['id'],[])) for r in rows),
                'annotated_section_count':sum(bool(self.annotations.get(r['id'])) for r in rows),
                'toc':[{'record_id':r['id'],'article':r.get('article'),'title':r.get('article_title') or r.get('article',''),
                    'change_count':len(self.annotations.get(r['id'],[])),
                    'chapter':r.get('metadata',{}).get('chapter_title') or None,'content_sha256':sha256(r['content'].encode()).hexdigest()} for r in rows]}
            nums={article_number(r)[0] for r in rows if article_number(r)}
            doc['numbering_gaps']=[n for n in range(1,min(max(nums,default=0),2000)+1) if n not in nums] if official else []
            doc['numbering_note']='Khoảng số điều chỉ là tín hiệu kiểm tra; không tự kết luận thiếu hoặc bãi bỏ.'
            self.documents[identity]=doc
            self._search[identity]=fold(' '.join([doc['number'],title,*[r.get('law_name','') for r in rows]]))
            for r in rows:self.by_record[r['id']]=identity
        from .guidance import GuidanceIndex
        self.guidance=GuidanceIndex(self,guidance)
        from .controlled_mix import ControlledMix
        self.mix=ControlledMix(self,mix)

    def search(self,query='',source=None,doc_type=None,offset=0,limit=20):
        q=fold(query.strip());terms=q.split()
        hits=[d for i,d in self.documents.items() if (not source or d['source']==source)
            and (not doc_type or d['doc_type']==doc_type) and all(t in self._search[i] for t in terms)]
        hits.sort(key=lambda d:(0 if q and fold(d['number'])==q else 1,
            0 if d['identity_scope']=='dated_official_publication' else 1,d['number'],d['publication_date'] or '',d['id']))
        return {'total':len(hits),'offset':offset,'limit':limit,'results':[
            {k:v for k,v in d.items() if k not in {'toc','legal_status','edition_info','source_files'}} for d in hits[offset:offset+limit]],
            'note':'Kết quả là nhóm nguồn phục vụ đọc; không phải tổng số văn bản duy nhất đã xác minh.'}

    def resolve(self,record_id):
        row=self.records.get(record_id)
        if not row:return None
        corrected=row.get('metadata',{}).get('corrected_record_id')
        target=corrected or record_id
        document_id=self.by_record.get(target)
        return {'document_id':document_id,'record_id':target,'corrected_from':record_id if corrected else None} if document_id else None

    def section(self,document_id,record_id):
        if self.by_record.get(record_id)!=document_id:return None
        row=self.records[record_id]
        annotations=[{**a,'evidence':{**a['evidence'],'source_url':safe_url(a['evidence'].get('source_url'))},
            'amending_reference':self.resolve(a['amending_record_id']) if a.get('amending_record_id') else None}
            for a in self.annotations.get(record_id,[])]
        return {**row,'document_id':document_id,'source_url':safe_url(row.get('source_url')),
            'content_sha256':sha256(row['content'].encode()).hexdigest(),'outline':outline(row['content']),
            'provision_annotations':annotations,
            'annotation_note':'Chỉ dẫn theo chú thích gắn trong bản công bố, không xác nhận độc lập hiệu lực hoặc đầy đủ lịch sử. Chưa có nhãn không có nghĩa không bị sửa đổi.'}
