"""Verified source catalogs can be read from PostgreSQL, without disk JSON caches."""
from hashlib import sha256
from pathlib import Path
from functools import lru_cache
from .database import connect

@lru_cache(maxsize=128)
def asset_bytes(release, name):
    with connect() as db:
        row=db.execute('SELECT content,sha256 FROM vl_assets WHERE release_id=%s AND name=%s',
                       (release,name)).fetchone()
    if not row: raise FileNotFoundError('Database asset missing: '+name)
    value=bytes(row['content'])
    if sha256(value).hexdigest()!=row['sha256']: raise ValueError('Database asset checksum mismatch')
    return value

class Asset:
    def __init__(self, value):
        self.value=str(value)
        self.release,self.name=self.value.removeprefix('pgasset://').split('/',1)
    def read_bytes(self): return asset_bytes(self.release,self.name)
    def read_text(self,encoding='utf-8'): return self.read_bytes().decode(encoding)
    def with_suffix(self,suffix):
        return Asset('pgasset://'+self.release+'/'+str(Path(self.name).with_suffix(suffix)).replace('\\','/'))
    def __str__(self): return self.value

def asset_path(value):
    if isinstance(value,Asset): return value
    return Asset(value) if str(value).startswith('pgasset://') else Path(value)
