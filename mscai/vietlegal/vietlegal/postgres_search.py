"""Derived PostgreSQL full-text index; no local JSON or SQLite required."""
from collections import OrderedDict
from datetime import date
from hashlib import sha256
import re
from .database import connect,secure_tables,schema_lock
from .domains import DOMAINS,fold
from .text_search import words,article_key,areas,snippet

class PostgresTextSearch:
    def __init__(self,library,release_id):
        self.library=library;self.release=release_id
        digest=sha256()
        for r in library.records.values():digest.update((r['id']+r['content']).encode())
        self.fingerprint=digest.hexdigest()
        with connect() as db:
            schema_lock(db)
            db.execute('''CREATE TABLE IF NOT EXISTS vl_text_entries_v2 (
              release_id text,id text,document_id text,source text,doc_type text,published date,
              article text,areas text[],search tsvector NOT NULL,
              PRIMARY KEY(release_id,id))''')
            db.execute('CREATE INDEX IF NOT EXISTS vl_text_gin_v2 ON vl_text_entries_v2 USING gin(search)')
            secure_tables(db)
            count=db.execute('SELECT count(*) AS n FROM vl_text_entries_v2 WHERE release_id=%s',(release_id,)).fetchone()['n']
            expected=sum(len(d['toc']) for d in library.documents.values())
            if count!=expected:
                db.execute('DELETE FROM vl_text_entries_v2 WHERE release_id=%s',(release_id,))
                db.execute('''CREATE TEMP TABLE vl_text_staging (
                  release_id text,id text,document_id text,source text,doc_type text,published date,
                  article text,areas text[],title text,body text) ON COMMIT DROP''')
                with db.cursor().copy('COPY vl_text_staging FROM STDIN') as cp:
                    for doc in library.documents.values():
                        for item in doc['toc']:
                            r=library.records[item['record_id']]
                            title=' '.join(str(r.get(k) or '') for k in ('article','article_title','law_name','law_id'))
                            cp.write_row((release_id,r['id'],doc['id'],r.get('source',''),r.get('doc_type',''),
                                doc['publication_date'],article_key(r.get('article','')),areas(r),
                                ' '.join(words(title)),' '.join(words(r['content']))))
                db.execute("""INSERT INTO vl_text_entries_v2 SELECT release_id,id,document_id,source,doc_type,published,article,areas,
                    to_tsvector('simple'::regconfig,coalesce(title,'') || ' ' || coalesce(body,'')) FROM vl_text_staging""")
        self.count=expected

    def options(self):
        with connect() as db:
            sources=[r['source'] for r in db.execute('SELECT DISTINCT source FROM vl_text_entries_v2 WHERE release_id=%s ORDER BY source',(self.release,))]
            present={r['area'] for r in db.execute('SELECT DISTINCT unnest(areas) AS area FROM vl_text_entries_v2 WHERE release_id=%s',(self.release,))}
            n=db.execute('SELECT count(published) AS known,count(*)-count(published) AS unknown FROM vl_text_entries_v2 WHERE release_id=%s',(self.release,)).fetchone()
        return {'indexed_records':self.count,'sources':sources,'areas':[{'key':d.key,'label':d.label} for d in DOMAINS if d.key in present],
                'dated_records':n['known'],'undated_records':n['unknown'],'snapshot':self.fingerprint,
                'note':'Ngày lọc là ngày bản công bố, chưa xác nhận hiệu lực.'}

    def search(self,query='',mode='phrase',source=None,doc_type=None,area=None,published_from=None,published_to=None,
               article=None,document_id=None,offset=0,limit=10,section_offset=0):
        tokens=words(query);code=article_key(article or '')
        if not tokens and not code:raise ValueError('Nhập cụm từ hoặc mã điều cần tìm.')
        if article and not code:raise ValueError('Mã điều không hợp lệ.')
        if len(tokens)>32:raise ValueError('Tối đa 32 từ trong một truy vấn.')
        if mode not in {'phrase','all'}:raise ValueError('Cách khớp không hợp lệ.')
        if area and area not in {d.key for d in DOMAINS}:raise ValueError('Lĩnh vực không hợp lệ.')
        for value in (published_from,published_to):
            if value:
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):raise ValueError('Dùng ngày YYYY-MM-DD.')
                date.fromisoformat(value)
        if published_from and published_to and published_from>published_to:raise ValueError('Khoảng ngày không hợp lệ.')
        where=['release_id=%s'];params=[self.release]
        if tokens:
            fn='phraseto_tsquery' if mode=='phrase' else 'plainto_tsquery'
            where.append(f"search @@ {fn}('simple',%s)");params.append(' '.join(tokens))
        for column,value in [('source',source),('doc_type',doc_type),('article',code),('document_id',document_id)]:
            if value:where.append(column+'=%s');params.append(value)
        if area:where.append('%s=ANY(areas)');params.append(area)
        if published_from:where.append('published>=%s');params.append(published_from)
        if published_to:where.append('published<=%s');params.append(published_to)
        with connect() as db:
            matches=db.execute('SELECT id,document_id FROM vl_text_entries_v2 WHERE '+' AND '.join(where)+' ORDER BY document_id,id',params).fetchall()
        grouped=OrderedDict()
        for r in matches:grouped.setdefault(r['document_id'],[]).append(r['id'])
        results=[]
        for did,ids in list(grouped.items())[offset:offset+limit]:
            doc=self.library.documents[did];n=20 if document_id else 5;start=section_offset if document_id else 0;sections=[]
            for rid in ids[start:start+n]:
                row=self.library.records[rid]
                sections.append({'record_id':rid,'article':row.get('article'),'title':row.get('article_title'),
                                 'snippet':snippet(row['content'],query,mode),'content_sha256':sha256(row['content'].encode()).hexdigest()})
            results.append({**{k:doc[k] for k in ('id','title','number','source','doc_type','publication_date','identity_scope')},
                            'matching_sections':len(ids),'section_offset':start,'section_limit':n,'sections':sections})
        return {'query':query,'mode':mode,'total_groups':len(grouped),'total_sections':len(matches),'offset':offset,'limit':limit,
                'results':results,'snapshot':self.fingerprint,'note':'Khớp từ có/không dấu; chưa xác nhận hiệu lực pháp lý.'}
