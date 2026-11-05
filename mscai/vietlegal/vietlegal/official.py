"""Load curated statutory articles only after checking their provenance manifest."""
from hashlib import sha256
import json
from .db_assets import asset_path as Path
from urllib.parse import urlparse


def read_official_laws(path):
    path=Path(path)
    manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
    data=path.read_bytes()
    if sha256(data).hexdigest()!=manifest['records_sha256']:
        raise ValueError('Official laws manifest hash mismatch')
    rows=[json.loads(line) for line in data.decode('utf-8').splitlines() if line.strip()]
    sources={(s['number'],s['sha256'],s['source_url']) for s in manifest['sources']}
    if len(rows)!=manifest['records'] or len({r['id'] for r in rows})!=len(rows):
        raise ValueError('Official laws count or ID mismatch')
    for row in rows:
        metadata=row.get('metadata',{})
        if (row.get('source')!='official_gazette_law' or row.get('doc_type')!='law'
                or not row.get('content','').strip()
                or urlparse(row.get('source_url','')).hostname!='congbao.chinhphu.vn'
                or metadata.get('publication_scope')!='as_published_not_automatically_current'
                or (row.get('law_id'),metadata.get('source_file_sha256'),row.get('source_url')) not in sources):
            raise ValueError('Official law lacks approved publication provenance')
    return rows
