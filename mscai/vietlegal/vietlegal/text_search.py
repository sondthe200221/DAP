"""Model-free, source-scoped full-text search. The SQLite file is a derived cache."""
from collections import OrderedDict
from contextlib import closing
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import tempfile

from .domains import DOMAINS, fold

VERSION = 'source-text-v1'
WORD = re.compile(r'\w+', re.UNICODE)


def words(text):
    return WORD.findall(fold(text))


def article_key(value):
    # Preserve numeric components: Điều 1.1 must never collide with Điều 11.
    value=re.sub(r'^dieu(?=\d)', 'dieu ', fold(value).strip())
    return ' '.join(words(value))


def areas(row):
    """Metadata classification only; never infer applicable law from body text."""
    m = row.get('metadata', {})
    explicit = m.get('enterprise_domain')
    label = fold(row.get('law_name', '') + ' ' + m.get('subject_title_vi', ''))
    try:
        topic = int(m.get('topic_number'))
    except (ValueError, TypeError):
        topic = None
    return [d.key for d in DOMAINS if d.key == explicit or
            (row.get('doc_type') == 'law' and topic in d.topics and
             (not d.required_subjects or any(fold(t) in label for t in d.required_subjects)))]


def matched_ranges(text, query, mode):
    # Keep offsets bound to the original Unicode string, including decomposed marks.
    normalized, positions = [], []
    for i, char in enumerate(text):
        value = fold(char)
        normalized.append(value)
        positions.extend([i] * len(value))
    normalized = ''.join(normalized)
    tokens = list(WORD.finditer(normalized))
    requested = words(query)
    found = []
    if mode == 'phrase' and requested:
        n = len(requested)
        for i in range(len(tokens) - n + 1):
            if [t.group() for t in tokens[i:i+n]] == requested:
                found.append((tokens[i].start(), tokens[i+n-1].end()))
    else:
        found = [(t.start(), t.end()) for t in tokens if t.group() in set(requested)]
    merged = []
    for a, b in found:
        a, b = positions[a], positions[b] if b < len(positions) else len(text)
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


def snippet(text, query, mode, width=380):
    ranges = matched_ranges(text, query, mode)
    first = ranges[0][0] if ranges else 0
    start = max(0, first - 90)
    end = min(len(text), start + width)
    pieces, at = [], start
    for a, b in ranges:
        a, b = max(start, a), min(end, b)
        if a >= b:
            continue
        if a > at:
            pieces.append({'text': text[at:a], 'match': False})
        pieces.append({'text': text[a:b], 'match': True})
        at = b
    if at < end:
        pieces.append({'text': text[at:end], 'match': False})
    line = text.rfind('\n', 0, first) + 1
    return {'segments': pieces, 'start': start, 'end': end,
            'prefix_omitted': start > 0, 'suffix_omitted': end < len(text),
            'anchor': f'p-{line}', 'body_match': bool(ranges)}


class TextSearch:
    def __init__(self, library, cache_dir):
        self.library = library
        digest = sha256(VERSION.encode())
        self.entries = []
        for doc in library.documents.values():
            for item in doc['toc']:
                row = library.records[item['record_id']]
                entry = (row['id'], doc['id'], row.get('source', ''), row.get('doc_type', ''),
                         doc['publication_date'], article_key(row.get('article', '')), areas(row))
                self.entries.append(entry)
                digest.update(json.dumps([entry, item['content_sha256'], item['title'],
                                          row.get('law_name'), row.get('law_id')], ensure_ascii=False).encode())
        self.fingerprint = digest.hexdigest()
        cache_dir = Path(cache_dir)
        cache_dir.mkdir(parents=True, exist_ok=True)
        self.path = cache_dir / f'{VERSION}-{self.fingerprint}.sqlite3'
        if self.path.exists():
            with closing(self.connect()) as db:
                if db.execute('SELECT fingerprint FROM meta').fetchone()[0] != self.fingerprint:
                    raise ValueError('Text index snapshot mismatch')
                if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise ValueError('Text index damaged; rebuild the derived cache')
        else:
            self.build()

    def connect(self):
        return sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True)

    def build(self):
        with tempfile.NamedTemporaryFile(dir=self.path.parent, suffix='.sqlite3', delete=False) as f:
            staging = Path(f.name)
        try:
            with closing(sqlite3.connect(staging)) as db:
                db.executescript('''
                    CREATE TABLE meta(fingerprint TEXT);
                    CREATE TABLE entries(id TEXT,document_id TEXT,source TEXT,doc_type TEXT,published TEXT,article TEXT);
                    CREATE TABLE areas(entry_id INTEGER,area TEXT);
                    CREATE INDEX area_lookup ON areas(area,entry_id);
                    CREATE VIRTUAL TABLE text_index USING fts5(title,body,content='',tokenize='unicode61');
                ''')
                db.execute('INSERT INTO meta VALUES (?)', (self.fingerprint,))
                for i, entry in enumerate(self.entries, 1):
                    row = self.library.records[entry[0]]
                    db.execute('INSERT INTO entries(rowid,id,document_id,source,doc_type,published,article) VALUES (?,?,?,?,?,?,?)', (i, *entry[:6]))
                    db.executemany('INSERT INTO areas VALUES (?,?)', [(i, a) for a in entry[6]])
                    title = ' '.join(str(row.get(k) or '') for k in ('article', 'article_title', 'law_name', 'law_id'))
                    db.execute('INSERT INTO text_index(rowid,title,body) VALUES (?,?,?)', (i, fold(title), fold(row['content'])))
                db.execute("INSERT INTO text_index(text_index) VALUES ('optimize')")
                db.commit()
            staging.replace(self.path)
        finally:
            staging.unlink(missing_ok=True)

    def options(self):
        with closing(self.connect()) as db:
            sources = [r[0] for r in db.execute('SELECT DISTINCT source FROM entries ORDER BY source')]
            present = {r[0] for r in db.execute('SELECT DISTINCT area FROM areas')}
            known, unknown = db.execute('SELECT COUNT(published),COUNT(*)-COUNT(published) FROM entries').fetchone()
        return {'indexed_records': len(self.entries), 'sources': sources,
                'areas': [{'key': d.key, 'label': d.label} for d in DOMAINS if d.key in present],
                'dated_records': known, 'undated_records': unknown, 'snapshot': self.fingerprint,
                'note': 'Lĩnh vực theo metadata/chủ đề nguồn. Ngày lọc là ngày bản công bố đã biết, không phải ngày hiệu lực; nguồn chưa rõ ngày bị loại khi lọc ngày.'}

    def search(self, query='', mode='phrase', source=None, doc_type=None, area=None,
               published_from=None, published_to=None, article=None, document_id=None,
               offset=0, limit=10, section_offset=0):
        tokens = words(query)
        code = article_key(article or '')
        if not tokens and not code:
            raise ValueError('Nhập cụm từ hoặc mã điều cần tìm.')
        if article and article.strip() and not code:
            raise ValueError('Mã điều không hợp lệ.')
        if len(tokens) > 32:
            raise ValueError('Tối đa 32 từ trong một truy vấn.')
        if area and area not in {d.key for d in DOMAINS}:
            raise ValueError('Lĩnh vực không hợp lệ.')
        for value in (published_from, published_to):
            if value:
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
                    raise ValueError('Dùng ngày YYYY-MM-DD.')
                date.fromisoformat(value)
        if published_from and published_to and published_from > published_to:
            raise ValueError('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.')
        where, params = [], []
        if tokens:
            term = '"' + ' '.join(tokens) + '"' if mode == 'phrase' else ' AND '.join('"' + t + '"' for t in tokens)
            where.append('text_index MATCH ?'); params.append(term)
        for column, value in [('source', source), ('doc_type', doc_type), ('article', code or None), ('document_id', document_id)]:
            if value:
                where.append(f'e.{column}=?'); params.append(value)
        if published_from:
            where.append('e.published>=?'); params.append(published_from)
        if published_to:
            where.append('e.published<=?'); params.append(published_to)
        if area:
            where.append('EXISTS(SELECT 1 FROM areas a WHERE a.entry_id=e.rowid AND a.area=?)'); params.append(area)
        join = 'JOIN text_index ON text_index.rowid=e.rowid' if tokens else ''
        rank = 'bm25(text_index,3.0,1.0)' if tokens else '0'
        sql = f'SELECT e.id,e.document_id,{rank} AS score FROM entries e {join} WHERE ' + ' AND '.join(where) + ' ORDER BY score,e.document_id,e.id'
        with closing(self.connect()) as db:
            matches = db.execute(sql, params).fetchall()
        grouped = OrderedDict()
        for rid, did, _ in matches:
            grouped.setdefault(did, []).append(rid)
        results = []
        for did, ids in list(grouped.items())[offset:offset+limit]:
            doc = self.library.documents[did]
            per_group = 20 if document_id else 5
            start = section_offset if document_id else 0
            sections = []
            for rid in ids[start:start+per_group]:
                row = self.library.records[rid]
                sections.append({'record_id': rid, 'article': row.get('article'), 'title': row.get('article_title'),
                                 'snippet': snippet(row['content'], query, mode),
                                 'content_sha256': sha256(row['content'].encode()).hexdigest()})
            results.append({**{k: doc[k] for k in ('id','title','number','source','doc_type','publication_date','identity_scope')},
                            'matching_sections': len(ids), 'section_offset': start, 'section_limit': per_group, 'sections': sections})
        return {'query': query, 'mode': mode, 'total_groups': len(grouped), 'total_sections': len(matches),
                'offset': offset, 'limit': limit, 'results': results, 'snapshot': self.fingerprint,
                'note': 'Khớp từ có/không dấu, không phân biệt hoa thường. Cụm từ khớp các từ liên tiếp qua dấu câu/xuống dòng. Nhóm theo đúng nguồn/bản công bố, chưa chứng nhận hiệu lực hoặc đầy đủ toàn văn.'}
