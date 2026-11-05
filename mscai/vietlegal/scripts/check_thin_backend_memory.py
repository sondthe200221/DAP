"""Measure the light backend with its real tokenizer in an environment without GPU libraries."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

if __name__=='__main__':
    import vietlegal.cloud_api
    from vietlegal.model_gateway import token_count
    count=token_count('Cổ đông phổ thông của công ty cổ phần có quyền gì?')
    if os.name=='nt':
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD),
                       *[(k,ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage',
                         'QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage',
                         'PagefileUsage','PeakPagefileUsage')]]
        info=Counters();info.cb=ctypes.sizeof(info)
        get=ctypes.windll.kernel32.GetCurrentProcess;get.restype=wintypes.HANDLE
        query=ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
        query.restype=wintypes.BOOL
        if not query(get(),ctypes.byref(info),info.cb):raise OSError('Memory query failed')
        peak=info.PeakWorkingSetSize
    else:
        import resource
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    missing={name:importlib.util.find_spec(name) is None for name in ('torch','onnxruntime','fastembed')}
    report={'platform':sys.platform,'tokenizer_executed':count>0,'peak_import_and_tokenizer_bytes':peak,
            'under_512_mib_at_this_stage':peak<512*1024*1024,'gpu_library_absent':missing,
            'not_a_linux_container_or_full_load_test':True}
    out=Path(__file__).resolve().parents[1]/'reports/upgrade/thin-memory.json'
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))
    if not all(missing.values()) or peak>=512*1024*1024:raise SystemExit(1)
