"""Separate retrieval of forms/annexes/editorial notes, never mixed into legal answers."""
import json
import re
from .db_assets import asset_path as Path
from .official import read_official_laws
from .legal_registry import load_registry,annotate_records
from .editions import read_editions,annotate_editions
from .retrieval import BM25Retriever
from .domains import fold

KINDS={'form','annex','editorial_note','attachment_index_entry'}

class SupplementRetriever:
    """Index the printed form heading, without changing the preserved source text."""
    def __init__(self,rows):
        self.by={r['id']:r for r in rows};views=[];self.headings={}
        for row in rows:
            headings=[line.strip() for line in row['content'].splitlines()[:16]
                if line.isupper() and sum(c.isalpha() for c in line)>8
                and not any(term in fold(line) for term in ('cong hoa','doc lap','mau so','so noi vu','to chuc dich vu'))]
            views.append({**row,'article_title':row['article_title']+' '+' '.join(headings)})
            self.headings[row['id']]=[' '.join(re.findall(r'\w+',fold(h))) for h in headings]
        self.searcher=BM25Retriever(views,'vietnamese')

    def search(self,question,top_k=5,filters=None):
        query=' '.join(re.findall(r'\w+',fold(question)))
        candidates=self.searcher.search(question,100,filters)
        # A complete printed heading is more specific than word overlap; this
        # preserves distinctions such as receiving vs not receiving a benefit.
        def exact_heading(row):
            return any(len(h.split())>=4 and (' '+h+' ') in (' '+query+' ')
                for h in self.headings[row['id']])
        candidates.sort(key=lambda r:not exact_heading(r))
        return [{**self.by[r['id']],'score':r['score'],'retrieval_source':r['retrieval_source']}
            for r in candidates[:top_k]]

def load_supplements(config,main_records):
    path=config.get('data',{}).get('supplement_records')
    if not path:return [],[],None
    rows=read_official_laws(path)
    if len({r['id'] for r in rows}|{r['id'] for r in main_records})!=len(rows)+len(main_records):raise ValueError('Duplicate supplement/main ID')
    for row in rows:
        m=row['metadata']
        if m.get('content_kind') not in KINDS or m.get('extraction_scope')!='supplement_text_not_fillable_layout_or_independent_legal_rule':
            raise ValueError('Invalid supplement extraction scope')
    registry=load_registry(config['data']['legal_registry'],main_records+rows)
    rows=annotate_records(rows,registry)
    catalog=read_editions(config['data']['edition_catalog'],config['data']['publication_audit'],main_records)
    rows=annotate_editions(rows,catalog)
    manifest=json.loads(Path(path).with_suffix('.manifest.json').read_text(encoding='utf-8'))
    return rows,manifest['publications'],SupplementRetriever(rows)
