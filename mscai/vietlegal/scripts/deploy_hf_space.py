"""Publish a verified source-only bundle and private secrets to an existing ZeroGPU Space.

Never creates hardware or changes a compute plan. Write token is prompted, never saved.
"""
import argparse
import hashlib
import json
from pathlib import Path,PurePosixPath
import tempfile
import sys
import time
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.configure_cloud_free import COMMON_KEYS,validate,hidden_input


def unpack_verified(bundle,folder):
    from scripts.build_free_cloud_bundle import bundle_files
    with zipfile.ZipFile(bundle) as archive:
        names=archive.namelist()
        if len(set(names))!=len(names):raise ValueError('Duplicate archive names')
        manifest=json.loads(archive.read('SOURCE_MANIFEST.json'))
        if set(names)!=set(manifest)|{'SOURCE_MANIFEST.json'}:raise ValueError('Unexpected bundle files')
        local={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in bundle_files().items()}
        if manifest!=local:raise ValueError('Bundle differs from the reviewed local source; rebuild it')
        for name,digest in manifest.items():
            path=PurePosixPath(name)
            if path.is_absolute() or '..' in path.parts or '\\' in name:raise ValueError('Unsafe bundle path')
            data=archive.read(name)
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Bundle hash mismatch')
            output=folder.joinpath(*path.parts)
            output.parent.mkdir(parents=True,exist_ok=True);output.write_bytes(data)


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    p=argparse.ArgumentParser()
    p.add_argument('--bundle',type=Path,required=True)
    p.add_argument('--private-config',type=Path,default=root/'data/runtime/cloud-private/cloud-config.json')
    p.add_argument('--watch',action='store_true',help='Keep the write token in RAM for this deployment session only')
    a=p.parse_args()
    values=json.loads(a.private_config.read_text(encoding='utf-8'))
    validate(values)
    if not values.get('VIETLEGAL_HF_SPACE') or any(not values.get(k) for k in COMMON_KEYS):
        raise SystemExit('Complete HF Space/database/bucket settings privately before publishing')
    from huggingface_hub import HfApi,SpaceCard
    # Validate the exact source bundle and HF metadata BEFORE asking for a write token.
    with tempfile.TemporaryDirectory(prefix='hf-preflight-',dir=root/'data/runtime') as temporary:
        folder=Path(temporary).resolve()
        if not folder.is_relative_to((root/'data/runtime').resolve()):raise ValueError('Invalid preflight directory')
        unpack_verified(a.bundle,folder)
        SpaceCard((folder/'README.md').read_text(encoding='utf-8')).validate(repo_type='space')
    token=hidden_input('HF token WRITE de tu dong tai ma va Secrets len Space (chi dung lan nay, khong luu)',optional=False).strip()
    api=HfApi(token=token)
    name=values['VIETLEGAL_HF_SPACE']
    status_path=root/'data/runtime/cloud-hf-deploy-status.json'
    def status(stage,**detail):
        status_path.write_text(json.dumps({'space':name,'stage':stage,**detail},indent=2),encoding='utf-8')
    status('checking_space')
    try:
        info=api.space_info(name)
        if info.sdk!='gradio':raise ValueError('Existing Space is not Gradio')
        runtime=api.get_space_runtime(name)
        hardware=str(getattr(runtime.hardware,'value',runtime.hardware) or '')
        requested=str(getattr(runtime.requested_hardware,'value',runtime.requested_hardware) or '')
        if not any(h.startswith('zero-') for h in (hardware,requested)):
            raise ValueError('Select ZeroGPU Free manually; no compute plan will be changed by this script')
        with tempfile.TemporaryDirectory(prefix='hf-source-',dir=root/'data/runtime') as temporary:
            folder=Path(temporary)
            if not folder.resolve().is_relative_to((root/'data/runtime').resolve()):
                raise ValueError('Temporary upload directory escaped the workspace')
            unpack_verified(a.bundle,folder)
            status('uploading_secrets')
            for key in COMMON_KEYS:api.add_space_secret(name,key,values[key])
            status('uploading_source')
            api.upload_folder(folder_path=folder,repo_id=name,repo_type='space',
                              commit_message='Deploy verified VietLegal ZeroGPU demo worker')
        status('source_uploaded',gpu_acceptance_pending=True)
        print('Uploaded source and private secrets to https://huggingface.co/spaces/'+name)
        print('Wait for Running, then run cloud readiness and GPU acceptance. Deployment is not yet certified.')
        if a.watch:
            # Credentials remain only in this process for at most one hour. Local requests may
            # publish verified fixes to this same Space; never switch hardware or target repo.
            request_file=root/'data/runtime/hf-upload-request.json'
            seen=request_file.read_text() if request_file.exists() else ''
            deadline=time.monotonic()+3600
            while time.monotonic()<deadline:
                raw=request_file.read_text() if request_file.exists() else ''
                if raw and raw!=seen:
                    seen=raw;request=json.loads(raw)
                    if request.get('action')=='close':break
                    if request.get('action')=='upload':
                        with tempfile.TemporaryDirectory(prefix='hf-fix-',dir=root/'data/runtime') as temporary:
                            folder=Path(temporary).resolve()
                            if not folder.is_relative_to((root/'data/runtime').resolve()):raise ValueError('Invalid fix directory')
                            unpack_verified(Path(request['bundle']),folder)
                            SpaceCard((folder/'README.md').read_text(encoding='utf-8')).validate(repo_type='space')
                            status('uploading_verified_fix')
                            api.upload_folder(folder_path=folder,repo_id=name,repo_type='space',commit_message='Fix verified cloud demo worker')
                        status('source_uploaded',gpu_acceptance_pending=True,fix_id=request.get('id'))
                time.sleep(2)
            status('deployment_session_closed')
    except Exception as error:
        previous=json.loads(status_path.read_text())['stage']
        safe_message=str(error)
        for value in [token,*[str(v) for k,v in values.items() if 'KEY' in k or 'TOKEN' in k or 'SECRET' in k or k=='VIETLEGAL_DATABASE_URL']]:
            if value:safe_message=safe_message.replace(value,'[redacted]')
        status('failed',error_type=type(error).__name__,failed_stage=previous,
               local_validation_message=safe_message[:500] if isinstance(error,ValueError) else 'Provider error body omitted')
        print('HF deployment stopped:',type(error).__name__)
        print('Check the Space hardware/permissions/logs privately. No paid hardware was requested.')
        raise SystemExit(1)
