"""Title identity proofs support inventory only, never certify a source's contents."""
from hashlib import sha256
import json
from .db_assets import asset_path as Path
import re
from urllib.parse import urlparse
from .domains import fold

def read_identities(path):
    path=Path(path);data=path.read_bytes()
    manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    value=json.loads(data)['identities']
    if sha256(data).hexdigest()!=manifest['sha256'] or len(value)!=manifest['identities']:
        raise ValueError('Law identity proof manifest mismatch')
    if len({r['number'] for r in value})!=len(value):raise ValueError('Ambiguous law number identity')
    for item in value:
        if (urlparse(item['source_url']).scheme!='https' or urlparse(item['source_url']).hostname not in {'congbao.chinhphu.vn','vanban.chinhphu.vn'}
            or item['number'] not in item['heading'] or fold(item['title']) not in fold(item['heading'])
            or item.get('document_kind') not in {'law','ordinance'}
            or item.get('scope')!='number_title_only_not_content_or_validity_verification'):
            raise ValueError('Invalid official identity proof')
    return value

def matches_identity(row,identity):
    if row.get('doc_type')!='law' or row.get('law_id')!=identity['number']:return False
    note=row.get('metadata',{}).get('source_note_text') or row.get('law_name','')
    # The same number/year/issuer can identify a law and a resolution. Require
    # the original source note to identify the law kind, not a mere cross-reference.
    kind=r'phap lenh' if identity.get('document_kind')=='ordinance' else r'(?:bo luat|luat)'
    pattern=r'\b'+kind+r'\s+(?:so\s+)?'+re.escape(fold(identity['number']))+r'(?!\w)'
    return bool(re.search(pattern,fold(note)))

def annotate_identities(records,identities):
    by={i['number']:i for i in identities};result=[]
    for row in records:
        identity=by.get(row.get('law_id'))
        if identity and matches_identity(row,identity):
            metadata={**row.get('metadata',{}),'law_identity':identity}
            if metadata.get('legal_status'):
                metadata['legal_status']={**metadata['legal_status'],
                    'note':metadata['legal_status']['note']+' Tên văn bản đã đối chiếu: '+identity['title']+'.'}
                if identity.get('portal_heading_kind_conflict'):
                    metadata['legal_status']['note']+=' Nhãn loại văn bản trên cổng không nhất quán; cần kiểm tra bản công bố gốc.'
            row={**row,'metadata':metadata}
        result.append(row)
    return result
