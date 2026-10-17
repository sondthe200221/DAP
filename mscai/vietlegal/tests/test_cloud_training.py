from pathlib import Path
import pytest
from training.cloud_support import resolve_resume, safe_extract
import zipfile


def test_resume_requires_real_checkpoint_and_preserves_existing_output(tmp_path):
    output=tmp_path/'model'; output.mkdir()
    with pytest.raises(ValueError): resolve_resume(output,False)
    with pytest.raises(ValueError): resolve_resume(output,True)
    checkpoint=output/'checkpoint-10'; checkpoint.mkdir()
    (checkpoint/'trainer_state.json').write_text('{}')
    assert resolve_resume(output,True)==str(checkpoint)
    assert resolve_resume(tmp_path/'new',False) is None


def test_archive_cannot_escape_workspace(tmp_path):
    archive=tmp_path/'bad.zip'
    with zipfile.ZipFile(archive,'w') as z: z.writestr('../outside.txt','bad')
    with pytest.raises(ValueError): safe_extract(archive,tmp_path/'workspace')
    assert not (tmp_path/'outside.txt').exists()
