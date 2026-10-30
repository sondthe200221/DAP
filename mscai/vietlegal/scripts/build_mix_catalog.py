"""Freeze four reviewed source-composition scopes, never infer edits from a diff."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.official import read_official_laws
from vietlegal.editions import mark_superseded_extractions
from vietlegal.legal_registry import load_registry,annotate_records
from vietlegal.controlled_mix import REVIEW,compose,digest,read_mix_catalog
from scripts.import_official_laws import docx_lines
ROOT=Path(__file__).resolve().parents[1]
NAMES=('enterprise_laws','legal_updates_20261027','foundations_20261028','guidance_20261028','versions_20261028','article_corrections_20261028')


def build(output=None):
    path=Path(output or ROOT/'official/controlled_mix_20261030.json')
    if path.exists():raise FileExistsError('Never overwrite a released MIX catalog')
    rows=mark_superseded_extractions(sum((read_official_laws(ROOT/f'official/{n}.jsonl') for n in NAMES),[]))
    registry=load_registry(ROOT/'official/legal_registry_release_20261028.json',rows)
    rows=annotate_records(rows,registry)
    by={r['id']:r for r in rows};lookup={(r['law_id'],r['article']):r for r in rows if r['metadata'].get('retrieval_status')!='superseded_extraction'}
    def base(n):return lookup[('168/2025/NĐ-CP','Điều '+str(n))]
    def amendment(n):return lookup[('296/2026/NĐ-CP','Điều '+str(n))]
    def proof(r,anchor=None):return {'record_id':r['id'],'content_sha256':digest(r['content']),'article':r['article'],'source_url':r['source_url'],'anchor':r['content'] if anchor is None else anchor}
    def paragraph(r,n):
        m=re.search(r'^'+str(n)+r'\. ',r['content'],re.M)
        if not m:raise ValueError('Reviewed base clause missing')
        following=re.search(r'^\d+\. ',r['content'][m.end():],re.M)
        return m.start(),m.end()+following.start() if following else len(r['content'])
    def quote(r,opening,last=False,next_heading=None):
        needle='“'+opening;start=r['content'].index(needle)+1
        end=max(r['content'].rfind('”'),r['content'].rfind('"')) if last else r['content'].index('”',start)
        boundary={'basis':'closing_quotation'}
        if end<=start:
            # The original DOCX omits the closing quotation mark at Article 2.
            # An explicit reviewed next-heading boundary is required, never a
            # general fallback to EOF for malformed quotations.
            if not next_heading:raise ValueError('Reviewed amendment quote missing')
            m=r['metadata'];file_hash=m['source_files'][0]['sha256'];position=m['source_position_end']%100000
            cached=next((p for p in (ROOT/'data/official').rglob('*.docx') if sha256(p.read_bytes()).hexdigest()==file_hash),None)
            if not cached:raise ValueError('Original DOCX required to review unclosed quotation')
            lines={pos:text.strip() for text,pos in docx_lines(cached.read_bytes())}
            if lines[position]!=r['content'].splitlines()[-1] or lines[position+1]!=next_heading:
                raise ValueError('Unclosed quotation boundary not confirmed in original XML')
            end=len(r['content']);boundary={'basis':'pinned_docx_next_article_heading','file_sha256':file_hash,'next_heading':next_heading}
        return {'record_id':r['id'],'content_sha256':digest(r['content']),'start':start,'end':end,'boundary_review':boundary}
    def op(b,s,start,end,kind,scope,directive,fragment=None,prefix='',suffix=''):
        return {'id':digest(f'{b["id"]}|{s["id"]}|{start}|{end}|{scope}')[:24],'kind':kind,'scope':scope,'start':start,'end':end,
            'before':b['content'][start:end],'evidence':proof(s),'directive':directive,'replacement_source':fragment,'prefix':prefix,'suffix':suffix}
    entries=[]
    b=base(4);s=amendment(1);a,z=paragraph(b,1)
    operations=[op(b,s,a,z,'replacement','Khoản 1 Điều 4','Sửa đổi, bổ sung khoản 1',quote(s,'1.'),suffix='\n'),
        op(b,s,len(b['content']),len(b['content']),'insertion','Khoản 7 và 8 Điều 4','Bổ sung khoản 7 và khoản 8 vào sau khoản 6',quote(s,'7.',last=True),prefix='\n')]
    entries.append({'base':proof(b),'operations':operations})
    b=base(12);s=amendment(2);a,z=paragraph(b,5)
    entries.append({'base':proof(b),'operations':[op(b,s,a,z,'replacement','Khoản 5 Điều 12','Sửa đổi, bổ sung khoản 5 Điều 12',quote(s,'5.',last=True,next_heading=amendment(3)['article_title']))]})
    b=base(17);s=amendment(3)
    entries.append({'base':proof(b),'operations':[op(b,s,0,len(b['content']),'replacement','Toàn bộ Điều 17','Sửa đổi, bổ sung Điều 17',quote(s,'Điều 17.',last=True))]})
    b=base(37);s=amendment(19)
    entries.append({'base':proof(b),'operations':[op(b,s,0,len(b['content']),'repeal','Toàn bộ Điều 37','Bãi bỏ Điều 37')]})
    for e in entries:e['result_sha256']=digest(compose(by[e['base']['record_id']],e['operations'],by)[0])
    value={'schema_version':1,'review_level':REVIEW,'applicability_certified':False,'catalog_built_on':'2026-10-30','reviewed_through':registry['as_of'],
        'base_number':'168/2025/NĐ-CP','amendment_number':'296/2026/NĐ-CP','base_effective_from':'2025-07-01','amendment_effective_from':'2026-07-23',
        'base_date_evidence':base(124)['metadata']['legal_status']['date_evidence'],
        'amendment_date_evidence':amendment(22)['metadata']['legal_status']['date_evidence'],
        'base_condition_evidence':proof(base(124)),
        'transition_evidence':[proof(amendment(20)),proof(amendment(21))],
        'reviewed_amendment_articles':[proof(amendment(i)) for i in range(1,23)],'entries':entries}
    raw=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode();path.write_bytes(raw)
    path.with_suffix('.manifest.json').write_text(json.dumps({'sha256':sha256(raw).hexdigest(),'entries':len(entries),'operations':sum(len(e['operations']) for e in entries)},indent=2)+'\n',encoding='utf-8')
    read_mix_catalog(path,rows);print(json.dumps({'scopes':len(entries),'operations':5,'amendment_articles_reviewed':22}))
    return value


if __name__=='__main__':build()
