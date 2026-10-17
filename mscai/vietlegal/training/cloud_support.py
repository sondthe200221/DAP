"""Small platform-neutral guards for cloud notebook jobs."""
from pathlib import Path
import zipfile


def resolve_resume(output, resume):
    output=Path(output)
    if not output.exists():
        if resume: raise ValueError('Cannot resume: output directory does not exist')
        return None
    if not resume: raise ValueError('Output exists; use --resume or choose a new directory')
    checkpoints=[p for p in output.glob('checkpoint-*') if p.name[11:].isdigit()
                 and (p/'trainer_state.json').is_file()]
    if not checkpoints: raise ValueError('No saved Trainer checkpoint to resume')
    return str(max(checkpoints,key=lambda p:int(p.name[11:])))


def safe_extract(archive,destination):
    destination=Path(destination).resolve()
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            target=(destination/item.filename).resolve()
            if not target.is_relative_to(destination): raise ValueError('Archive path escapes workspace')
            if (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Archive symlinks are not supported')
        z.extractall(destination)
