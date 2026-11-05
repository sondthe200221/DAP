"""Environment configuration; local ignored secrets are optional in development."""
import json
import os
from pathlib import Path

def load_environment():
    override=os.environ.get('VIETLEGAL_PRIVATE_CONFIG_FILE')
    file=Path(override) if override else Path(__file__).resolve().parents[1]/'data/runtime/private-config.json'
    if override and not file.is_file():raise ValueError('Explicit private config does not exist')
    if file.exists():
        for key,value in json.loads(file.read_text(encoding='utf-8-sig')).items():
            os.environ.setdefault(key,str(value))
