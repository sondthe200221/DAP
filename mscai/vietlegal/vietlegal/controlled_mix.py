"""Scoped, reproducible source composition. No general applicability inference."""
from hashlib import sha256
import json
from .db_assets import asset_path as Path
from .temporal import checked_date
from .guidance import reference_articles

REVIEW='scoped_source_crosscheck_not_expert_legal_certification'
PROCEDURES={'unknown','received_since_amendment','pending_before_regular','pending_before_dissolution_or_suspension'}


def digest(text):return sha256(text.encode()).hexdigest()


def identity(row):return (row['law_id'],row['metadata'].get('publication_date'),row['source_url'])


def compose(base,operations,by):
    """Apply nonoverlapping offsets in one pinned base; retain every byte's origin."""
    segments=[];cursor=0
    def add(text,kind,row=None,start=None,end=None,operation=None):
        if text:segments.append({'text':text,'kind':kind,'record_id':row['id'] if row else None,
            'source_start':start,'source_end':end,'source_sha256':digest(row['content']) if row else None,'operation_id':operation})
    for op in sorted(operations,key=lambda o:(o['start'],o['end'],o['id'])):
        start,end=op['start'],op['end']
        if start<cursor:raise ValueError('Overlapping MIX changes')
        add(base['content'][cursor:start],'base',base,cursor,start)
        fragment=op.get('replacement_source')
        if fragment:
            source=by[fragment['record_id']]
            add(op['prefix'],'separator',operation=op['id'])
            add(source['content'][fragment['start']:fragment['end']],op['kind'],source,fragment['start'],fragment['end'],op['id'])
            add(op['suffix'],'separator',operation=op['id'])
        cursor=end
    add(base['content'][cursor:],'base',base,cursor,len(base['content']))
    return ''.join(s['text'] for s in segments),segments


def read_mix_catalog(path,records):
    path=Path(path);raw=path.read_bytes();m=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'));v=json.loads(raw)
    if sha256(raw).hexdigest()!=m['sha256'] or len(v['entries'])!=m['entries']:raise ValueError('MIX catalog integrity mismatch')
    if v.get('schema_version')!=1 or v.get('review_level')!=REVIEW or v.get('applicability_certified') is not False:
        raise ValueError('Unsupported MIX certification')
    by={r['id']:r for r in records};reviewed=set();seen=set();ops=0
    def source(p):
        row=by.get(p['record_id'])
        if (not row or row.get('source')!='official_gazette_law' or row.get('doc_type')!='law'
            or row.get('metadata',{}).get('retrieval_status')=='superseded_extraction'
            or digest(row['content'])!=p['content_sha256'] or row['source_url']!=p['source_url']
            or row['article']!=p['article'] or not p['anchor'] or p['anchor'] not in row['content']):
            raise ValueError('MIX evidence drift')
        return row
    for field in ('reviewed_through','base_effective_from','amendment_effective_from'):
        if not checked_date(v[field]):raise ValueError('Invalid MIX date')
    if v['base_effective_from']>v['amendment_effective_from'] or v['amendment_effective_from']>v['reviewed_through']:
        raise ValueError('MIX review interval mismatch')
    for field,number in [('base_date_evidence',v['base_number']),('amendment_date_evidence',v['amendment_number'])]:
        row=source(v[field]);status=row['metadata'].get('legal_status') or {}
        date_field='base_effective_from' if field.startswith('base_') else 'amendment_effective_from'
        if row['law_id']!=number or status.get('effective_from')!=v[date_field] or status.get('date_evidence')!=v[field]:
            raise ValueError('MIX effective date not bound to registry evidence')
    amendment_identity=identity(source(v['amendment_date_evidence']));base_identity=identity(source(v['base_date_evidence']))
    for p in v['reviewed_amendment_articles']:
        row=source(p)
        if identity(row)!=amendment_identity or row['id'] in reviewed:raise ValueError('MIX reviewed amendment identity mismatch')
        reviewed.add(row['id'])
    expected={r['id'] for r in records if r.get('source')=='official_gazette_law' and identity(r)==amendment_identity
              and r.get('metadata',{}).get('retrieval_status')!='superseded_extraction'}
    if reviewed!=expected:raise ValueError('MIX amendment review inventory incomplete')
    for p in v['transition_evidence']:
        if source(p)['id'] not in reviewed:raise ValueError('Unreviewed MIX transition source')
    if {p['article'] for p in v['transition_evidence']}!={'Điều 20','Điều 21'}:raise ValueError('MIX transition review incomplete')
    if identity(source(v['base_condition_evidence']))!=base_identity:raise ValueError('MIX base condition publication mismatch')
    for entry in v['entries']:
        base=source(entry['base']);rid=base['id']
        if rid in seen or identity(base)!=base_identity:raise ValueError('Duplicate or foreign MIX base')
        seen.add(rid);previous=-1;ids=set();insertions=set()
        for op in sorted(entry['operations'],key=lambda o:(o['start'],o['end'],o['id'])):
            ops+=1;start,end=op['start'],op['end'];proof=source(op['evidence'])
            if (op['id'] in ids or not isinstance(start,int) or not isinstance(end,int) or not 0<=start<=end<=len(base['content'])
                or start<previous or op['before']!=base['content'][start:end] or proof['id'] not in reviewed
                or op['directive'] not in op['evidence']['anchor'] or base['article'] not in reference_articles(op['evidence']['anchor'])
                or op['kind'] not in {'replacement','insertion','repeal'}
                or op.get('prefix') not in {'','\n'} or op.get('suffix') not in {'','\n'}):
                raise ValueError('MIX operation target or instruction drift')
            if op['kind']=='insertion':
                if start!=end or start in insertions or start!=len(base['content']) or op['prefix']!='\n' or op['suffix']!='':raise ValueError('Ambiguous MIX insertion')
                insertions.add(start)
            elif start==end:raise ValueError('Empty MIX replacement/removal')
            if op['kind']=='replacement' and (op['prefix']!='' or op['suffix']!=('\n' if op['before'].endswith('\n') else '')):
                raise ValueError('Unreviewed MIX formatting')
            if start and start<len(base['content']) and base['content'][start-1]!='\n':raise ValueError('MIX scope must start at a reviewed line boundary')
            if end<len(base['content']) and base['content'][end-1:end]!='\n':raise ValueError('MIX scope must end at a reviewed line boundary')
            fragment=op.get('replacement_source')
            if op['kind']=='repeal':
                if fragment is not None or start!=0 or end!=len(base['content']) or op['prefix'] or op['suffix']:raise ValueError('Unsupported partial MIX repeal')
            else:
                new=by.get((fragment or {}).get('record_id'));a=(fragment or {}).get('start');b=(fragment or {}).get('end')
                if (not new or new['id']!=proof['id'] or not isinstance(a,int) or not isinstance(b,int)
                    or not 0<=a<b<=len(new['content']) or fragment.get('content_sha256')!=digest(new['content'])
                    or new['content'][a:b] not in op['evidence']['anchor']):raise ValueError('MIX replacement is not an exact amendment excerpt')
                boundary=fragment.get('boundary_review') or {}
                if a==0 or new['content'][a-1]!='“':raise ValueError('MIX quotation opening missing')
                if boundary.get('basis')=='closing_quotation':
                    if b>=len(new['content']) or new['content'][b] not in {'”','"'}:raise ValueError('MIX quotation closing missing')
                elif boundary.get('basis')=='pinned_docx_next_article_heading':
                    following=[r for r in records if r.get('source')=='official_gazette_law' and identity(r)==identity(new)
                        and r['metadata'].get('source_position_start')==new['metadata']['source_position_end']+1
                        and r['article_title']==boundary.get('next_heading')]
                    if b!=len(new['content']) or len(following)!=1 or boundary.get('file_sha256') not in {f['sha256'] for f in new['metadata'].get('source_files',[])}:
                        raise ValueError('MIX unclosed quotation lacks reviewed next-heading boundary')
                else:raise ValueError('Unreviewed MIX quotation boundary')
            ids.add(op['id']);previous=end
        content,_=compose(base,entry['operations'],by)
        if digest(content)!=entry['result_sha256']:raise ValueError('MIX expected output drift')
    if ops!=m['operations']:raise ValueError('MIX operation count mismatch')
    return v


class ControlledMix:
    def __init__(self,library,catalog=None):self.library=library;self.catalog=catalog;self.entries={e['base']['record_id']:e for e in (catalog or {}).get('entries',[])}

    def scopes(self):
        lib=self.library
        return {'reviewed_through':(self.catalog or {}).get('reviewed_through'),'review_level':REVIEW,
            'scopes':[{'reference':lib.resolve(rid),'article':lib.records[rid]['article'],'title':lib.records[rid]['article_title'],
                'number':lib.records[rid]['law_id'],'operations':len(e['operations'])} for rid,e in self.entries.items()],
            'applicability_certified':False}

    def render(self,document_id,record_id,as_of,procedure='unknown'):
        lib=self.library
        if lib.by_record.get(record_id)!=document_id:raise KeyError('MIX source is not in document')
        if not checked_date(as_of) or procedure not in PROCEDURES:raise ValueError('Invalid MIX date or procedure')
        entry=self.entries.get(record_id);v=self.catalog;row=lib.records[record_id]
        result={'document_id':document_id,'record_id':record_id,'as_of':as_of,'procedure':procedure,'review_level':REVIEW,
            'applicability_certified':False,'complete_legal_history_verified':False,'content':None,'segments':[],'changes':[],
            'scope_title':row['article_title'],'base_reference':lib.resolve(record_id),'reviewed_through':(v or {}).get('reviewed_through'),
            'notice':'MIX thử nghiệm chỉ ghép phần đã đối chiếu trong tập nguồn này. Không phải văn bản hợp nhất chính thức hoặc kết luận quy định áp dụng cho hồ sơ.'}
        def blocked(status,note):return {**result,'status':status,'note':note}
        if not entry:return blocked('unsupported','Mục này chưa có mapping MIX được đối chiếu. Chọn phạm vi thử nghiệm hoặc đọc nguyên văn; không tự ghép theo số điều hay chú thích.')
        def proof(p):return {**p,'reader_reference':lib.resolve(p['record_id'])}
        result.update(base_number=v['base_number'],amendment_number=v['amendment_number'],base_effective_from=v['base_effective_from'],
            amendment_effective_from=v['amendment_effective_from'],
            date_evidence=[proof(v['base_date_evidence']),proof(v['amendment_date_evidence'])],
            transition_evidence=[proof(p) for p in v['transition_evidence']],base_condition_evidence=proof(v['base_condition_evidence']))
        if as_of>v['reviewed_through']:return blocked('beyond_review_cutoff','Ngày đã chọn sau mốc đối chiếu của bản MIX; chưa dựng nội dung vì có thể thiếu thay đổi phát sinh sau đó.')
        if as_of<v['base_effective_from']:return blocked('before_base_effective','Ngày đã chọn trước mốc hiệu lực bản nền; chưa có nguồn lịch sử đủ để dựng MIX.')
        if as_of<v['amendment_effective_from'] and procedure=='received_since_amendment':
            return blocked('case_date_conflict','Nhóm hồ sơ tiếp nhận từ mốc sửa đổi không khớp ngày đối chiếu trước mốc đó. Hãy kiểm tra lại ngày và nhóm hồ sơ.')
        reviewed={p['record_id'] for p in v['reviewed_amendment_articles']}
        status=row.get('metadata',{}).get('legal_status') or {}
        if any(not checked_date(c.get('effective_from')) or c['effective_from']<=as_of for c in status.get('version_cautions',[])):
            return blocked('unreviewed_relation','Có cảnh báo phiên bản chưa được ghép trong mapping MIX; cần đối chiếu trước khi dựng nội dung.')
        for rel in status.get('relations_in',[]):
            if rel['kind'] not in {'amends','repeals','replaces','repeals_with_transitional_exceptions'}:continue
            when=checked_date(rel.get('effective_from'))
            if when and when>as_of:continue
            if (rel['kind']!='amends' or rel['source_number']!=v['amendment_number'] or when!=v['amendment_effective_from']
                or (rel.get('evidence') or {}).get('record_id') not in reviewed):
                return blocked('unreviewed_relation','Có quan hệ thay đổi chưa nằm trong mapping MIX; cần đối chiếu trước khi dựng nội dung.')
        apply=as_of>=v['amendment_effective_from']
        if apply and procedure=='unknown':return blocked('needs_transition_context','Chọn nhóm hồ sơ để đối chiếu Điều 20: hồ sơ còn chờ trước mốc có nhánh chuyển tiếp khác. Chưa dựng bản MIX khi thiếu thông tin này.')
        if apply and procedure=='pending_before_regular':apply=False;state='transitional_base_draft';note='Giữ bản nền cho nhánh hồ sơ doanh nghiệp nhận trước mốc, còn chờ và không phải giải thể/tạm ngừng, theo khoản 2 Điều 20. Đây là nhánh do người dùng chọn, chưa xác minh hồ sơ.'
        elif apply:state='mixed_draft';note='Đã ghép các thay đổi trong phạm vi thử nghiệm theo mốc và nhóm hồ sơ đã chọn. Phải đọc điều kiện riêng và chuyển tiếp bên dưới.'
        else:state='base_draft';note='Chưa tới mốc sửa đổi trong tập nguồn; hiển thị nội dung bản nền trong phạm vi thử nghiệm.'
        operations=entry['operations'] if apply else []
        content,segments=compose(row,operations,lib.records)
        for segment in segments:
            segment['reference']=lib.resolve(segment['record_id']) if segment['record_id'] else None
            r=lib.records.get(segment['record_id']);segment['source_label']=f"{r['law_id']} · {r['article']}" if r else 'Dấu xuống dòng khi trình bày'
        changes=[]
        for op in entry['operations']:
            fragment=op.get('replacement_source');source=lib.records[fragment['record_id']] if fragment else None
            changes.append({'id':op['id'],'kind':op['kind'],'scope':op['scope'],'applied':apply,'before':op['before'],
                'after':source['content'][fragment['start']:fragment['end']] if fragment else '', 'evidence':proof(op['evidence'])})
        result.update(status='repealed_draft' if apply and content=='' else state,note=note,content=content,content_sha256=digest(content),segments=segments,changes=changes)
        return result
