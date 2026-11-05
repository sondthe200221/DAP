"""One real, bounded GPU generation acceptance call through the signed Gradio API."""
import json
import os
from pathlib import Path
import sys
from time import perf_counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

if __name__=='__main__':
    values=json.loads((ROOT/'data/runtime/cloud-private/cloud-config.json').read_text(encoding='utf-8'))
    os.environ.update({k:str(v) for k,v in values.items() if k.startswith('VIETLEGAL_')})
    from vietlegal.space_rpc import call
    start=perf_counter()
    try:
        awake=call('health',{},timeout=300)
        value=call('generate',{'messages':[{'role':'system','content':'Trả lời bằng JSON theo schema.'},
            {'role':'user','content':'Trả về đối tượng JSON với san_sang bằng true để xác nhận dịch vụ chạy được.'}],
            'schema':{'type':'object','properties':{'san_sang':{'type':'boolean'}},
                      'required':['san_sang'],'additionalProperties':False},
            'num_ctx':8192,'max_tokens':80},timeout=300)
        report={'passed':value.get('model')=='Qwen/Qwen2.5-7B-Instruct' and
                    value.get('revision')=='a09a35458c702b33eeacc393d103063234e8bc28' and
                    value.get('finish_reason')=='stop' and json.loads(value['content'])=={'san_sang':True},
                'real_huggingface_generation':True,'model':value.get('model'),'revision':value.get('revision'),
                'elapsed_seconds':round(perf_counter()-start,2),'output_tokens':value.get('output_tokens'),
                'result':json.loads(value['content']),'gpu_policy':'ZeroGPU decorated function; no CPU or paid fallback'}
    except Exception as error:
        report={'passed':False,'error_type':type(error).__name__,'real_huggingface_generation':False,
                'elapsed_seconds':round(perf_counter()-start,2),'error_details_omitted':True}
    (ROOT/'reports/upgrade/cloud-hf-model.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    if not report['passed']:raise SystemExit(1)
