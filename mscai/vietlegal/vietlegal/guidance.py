"""Evidence-backed guidance relationships, distinct from whole-article applicability."""
from hashlib import sha256
import json
from .db_assets import asset_path as Path
import re
from datetime import date


def digest(text):return sha256(text.encode()).hexdigest()


def identity(row):
    return {'number':row['law_id'],'publication_date':row['metadata'].get('publication_date'),'source_url':row['source_url']}


def reference_articles(text):
    """Explicit article references only; never expand a guessed range or clause number."""
    values=set()
    for m in re.finditer(r'\b(?:Điều|các điều)\s+(\d+[a-zđ]?(?:(?:\s*,\s*|\s+và\s+)\d+[a-zđ]?)*)',text,re.I):
        values.update('Điều '+n.lower() for n in re.findall(r'\d+[a-zđ]?',m[1],re.I))
    return values


def read_guidance(path,records):
    path=Path(path);raw=path.read_bytes();manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    value=json.loads(raw)
    if sha256(raw).hexdigest()!=manifest['sha256'] or len(value['relationships'])!=manifest['relationships']:
        raise ValueError('Guidance catalog integrity mismatch')
    if (value.get('schema_version')!=1 or value.get('applicability_certified') is not False
        or value.get('review_level')!='pinned_source_scope_and_explicit_reference_crosscheck_not_expert_certification'):
        raise ValueError('Unsupported guidance review scope')
    by={r['id']:r for r in records};seen=set();mapping_count=0
    def proof(p,number,allow_repaired_date=False):
        row=by.get(p['record_id'])
        if (not row or row.get('source')!='official_gazette_law' or row.get('doc_type')!='law'
            or row.get('metadata',{}).get('retrieval_status')=='superseded_extraction' and not allow_repaired_date
            or row['law_id']!=number or digest(row['content'])!=p['content_sha256']
            or p['source_url']!=row['source_url'] or p['article']!=row['article']
            or not p['anchor'] or p['anchor'] not in row['content']):
            raise ValueError('Guidance evidence drift')
        if row.get('metadata',{}).get('retrieval_status')=='superseded_extraction':
            corrected=by.get(row['metadata'].get('corrected_record_id'))
            if (not corrected or corrected.get('metadata',{}).get('retrieval_status')=='superseded_extraction'
                or identity(corrected)!=identity(row) or p['anchor'] not in corrected['content']):
                raise ValueError('Date evidence missing from corrected source')
        return row
    for rel in value['relationships']:
        key=(rel['source']['number'],rel['source']['publication_date'],rel['target']['number'],rel['target'].get('publication_date'))
        if key in seen:raise ValueError('Duplicate guidance relationship')
        seen.add(key)
        source=proof(rel['evidence'],rel['source']['number'])
        if identity(source)!=rel['source'] or source['article']!='Điều 1':raise ValueError('Guidance source publication mismatch')
        if rel['target_title_anchor'] not in rel['evidence']['anchor']:raise ValueError('Guidance target marker missing')
        target=None
        if rel.get('target_record_id'):
            target=by.get(rel['target_record_id'])
            if (not target or target.get('source')!='official_gazette_law' or identity(target)!=rel['target']
                or target.get('metadata',{}).get('retrieval_status')=='superseded_extraction'
                or rel['target_title_anchor'] not in (target['law_name']+' '+target['law_id'])):raise ValueError('Guidance target identity drift')
        elif rel['target'].get('publication_date') or rel['origin']!='registry_guides_relation':
            raise ValueError('Unbound guidance target')
        if rel['origin']=='registry_guides_relation':
            relations=(source.get('metadata',{}).get('legal_status') or {}).get('relations_out',[])
            if not any(r['kind']=='guides' and r['source_number']==rel['source']['number'] and r['target_number']==rel['target']['number'] for r in relations):
                raise ValueError('Guidance registry relationship missing')
        elif rel['origin']!='scope_article_crosscheck':raise ValueError('Unknown guidance review origin')
        date.fromisoformat(rel['effective_from'])
        dated=proof(rel['date_evidence'],rel['source']['number'],allow_repaired_date=True)
        status=source.get('metadata',{}).get('legal_status') or {}
        if identity(dated)!=rel['source'] or status.get('effective_from')!=rel['effective_from'] or status.get('date_evidence')!=rel['date_evidence']:
            raise ValueError('Guidance date evidence drift')
        seen_pairs=set()
        for m in rel['mappings']:
            guide=proof(m['evidence'],rel['source']['number']);law=by.get(m['target_record_id'])
            pair=(m['source_record_id'],m['target_record_id'])
            if (pair in seen_pairs or m['source_record_id']!=guide['id'] or identity(guide)!=rel['source']
                or not law or law.get('source')!='official_gazette_law' or law.get('metadata',{}).get('retrieval_status')=='superseded_extraction'
                or identity(law)!=rel['target'] or digest(law['content'])!=m['target_content_sha256']
                or m['reference_text'] not in m['evidence']['anchor'] or law['article'] not in reference_articles(m['reference_text'])
                or rel['target_title_anchor'] not in m['evidence']['anchor']
                or m['scope']!='explicit_article_reference_not_full_article_equivalence'):
                raise ValueError('Guidance article reference drift')
            seen_pairs.add(pair);mapping_count+=1
    if mapping_count!=manifest['article_references']:raise ValueError('Guidance mapping count mismatch')
    return value


class GuidanceIndex:
    def __init__(self,library,catalog=None):
        self.library=library;self.relationships=(catalog or {}).get('relationships',[])

    def for_document(self,document_id,record_id=None):
        lib=self.library;doc=lib.documents.get(document_id)
        if doc is None or record_id and lib.by_record.get(record_id)!=document_id:raise KeyError('Document or section not found')
        def exact(d,i):return d['source']=='official_gazette_law' and all(d[k]==i[v] for k,v in [('number','number'),('publication_date','publication_date'),('source_url','source_url')])
        def summary(d,match):return {k:d[k] for k in ['id','number','title','publication_date','source_url']}|{'edition_match':match}
        def proof(p):return {**p,'reader_reference':lib.resolve(p['record_id'])}
        items=[]
        for rel in self.relationships:
            source=rel['source'];target=rel['target'];family=(doc.get('edition_info') or {}).get('family_id')
            if exact(doc,source):direction='guided_instrument';binding='exact_publication';other=target
            elif exact(doc,target):direction='incoming_guidance';binding='exact_publication';other=source
            elif (doc['source']=='official_gazette_law' and 'VBHN' in doc['number'] and family==target['number']
                  and doc['edition_info'].get('publication_date')==doc['publication_date']):
                direction='incoming_guidance';binding='base_instrument_only';other=source
            elif doc['doc_type']=='law' and doc['source']=='phapdien' and doc['number']==target['number']:
                direction='incoming_guidance';binding='number_only_unverified_edition';other=source
            else:continue
            candidates=[summary(d,'exact_publication') for d in lib.documents.values() if exact(d,other)]
            if not candidates:
                candidates=[summary(d,'base_instrument_only') for d in lib.documents.values()
                    if d['source']=='official_gazette_law' and 'VBHN' in d['number']
                    and (d.get('edition_info') or {}).get('family_id')==other['number']
                    and d['edition_info'].get('publication_date')==d['publication_date']]
            matched=[]
            if record_id and binding=='exact_publication':
                for m in rel['mappings']:
                    current=m['target_record_id'] if direction=='incoming_guidance' else m['source_record_id']
                    rid=m['source_record_id'] if direction=='incoming_guidance' else m['target_record_id']
                    ref=lib.resolve(rid)
                    if current==record_id and ref:
                        row=lib.records[ref['record_id']]
                        matched.append({'reference':ref,'article':row['article'],'title':row['article_title'],
                            'evidence':proof(m['evidence']),'scope':m['scope']})
            source_status=(lib.records[rel['evidence']['record_id']].get('metadata',{}).get('legal_status') or {})
            items.append({'id':rel['id'],'direction':direction,'edition_match':binding,
                'source_number':source['number'],'target_number':target['number'],
                'scope_level':'article_reference' if matched else 'document_relation',
                'matched_sections':matched,'other_documents':candidates,'evidence':proof(rel['evidence']),
                'effective_from':rel['effective_from'],'date_evidence':proof(rel['date_evidence']),
                'version_note':source_status.get('note'),'applicability_certified':False})
        items.sort(key=lambda i:(i['scope_level']!='article_reference',i['source_number'],i['target_number'],i['id']))
        return {'document_id':document_id,'record_id':record_id,'items':items,'realtime':False,
            'note':'Quan hệ theo chứng cứ đã nhập, chưa đầy đủ toàn bộ văn bản hướng dẫn. Viện dẫn tới một điều không chứng minh hướng dẫn toàn bộ điều hoặc đủ điều kiện áp dụng.'}
