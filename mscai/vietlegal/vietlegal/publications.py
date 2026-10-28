"""Source library of pinned official publications; originals can include unindexed annexes."""
from hashlib import sha256
import re
from urllib.parse import urlparse

FILE_HOSTS={'g7.cdnchinhphu.vn','congbaocdn.chinhphu.vn','congbao.cdnchinhphu.vn',
            'datafiles.chinhphu.vn','congbao.chinhphu.vn'}

def official_url(value,hosts):
    try:
        p=urlparse(value)
        return p.scheme=='https' and p.hostname in hosts and not p.username and not p.password and p.port in (None,443)
    except (ValueError,TypeError):return False

def publication_library(records):
    groups={}
    for row in records:
        meta=row.get('metadata',{})
        if (meta.get('retrieval_status')=='superseded_extraction' or row.get('source')!='official_gazette_law' or meta.get('publication_scope')!='as_published_not_automatically_current'
                or not official_url(row.get('source_url'),{'congbao.chinhphu.vn'})):continue
        key=(row['law_id'],meta['publication_date'],row['source_url'])
        if key not in groups:
            files=meta.get('source_files') or [{'url':meta.get('source_file_url'),
                'sha256':meta.get('source_file_sha256'),'format':meta.get('source_format'),'part':1}]
            attachments=[{k:f[k] for k in ('url','sha256','format','part')} for f in files
                if official_url(f.get('url'),FILE_HOSTS) and f.get('format') in {'docx','pdf'}
                and re.fullmatch('[0-9a-f]{64}',f.get('sha256','')) and isinstance(f.get('part'),int)]
            status=meta.get('legal_status') or {}
            groups[key]={'id':sha256('|'.join(key).encode()).hexdigest()[:20],
                'number':row['law_id'],'title':row['law_name'],'publication_date':key[1],
                'source_url':key[2],'kind':'decree' if 'NĐ-CP' in key[0] else 'other',
                'article_count':0,'attachments':attachments,'sample_record_id':row['id'],
                'effective_from':status.get('effective_from'),'note':status.get('note','Chưa đối chiếu đầy đủ hiệu lực.'),
                'relationship_status':status.get('relationship_status','unverified'),
                'edition_info':meta.get('edition_info'),
                'current_validity':'not_fully_verified','annexes_indexed':False}
        groups[key]['article_count']+=1
    return sorted(groups.values(),key=lambda x:(x['publication_date'],x['number']),reverse=True)
