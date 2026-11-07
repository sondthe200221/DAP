"""Bounded model calls with explicit endpoint allowlist and structured output."""
import json
import os
from urllib.parse import urlparse
import httpx
from functools import lru_cache
from time import perf_counter

@lru_cache(maxsize=1)
def qwen_tokenizer():
    from pathlib import Path
    from hashlib import sha256
    from tokenizers import Tokenizer
    root=Path(os.environ.get('VIETLEGAL_QWEN_TOKENIZER',str(Path(__file__).resolve().parents[1]/'models/qwen_tokenizer')))
    manifest=json.loads((root/'artifact_manifest.json').read_text(encoding='utf-8'))
    if sha256((root/'tokenizer.json').read_bytes()).hexdigest()!=manifest['sha256']:
        raise ValueError('Qwen tokenizer hash mismatch')
    return Tokenizer.from_file(str(root/'tokenizer.json'))

def token_count(text):return len(qwen_tokenizer().encode(text,add_special_tokens=False).ids)

def allowed_service_url(url,kind='model'):
    parsed=urlparse(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Service URL must not contain embedded credentials/query')
    local={'127.0.0.1','localhost','::1','ollama','qdrant','model'}
    allowed=set(os.environ.get('VIETLEGAL_SERVICE_HOSTS','').split(','))
    if parsed.hostname in local and parsed.scheme in {'http','https'}:return
    if parsed.scheme=='https' and parsed.hostname in allowed:return
    raise ValueError('Service hostname is not explicitly allowed: '+str(parsed.hostname))

class ModelGateway:
    def __init__(self,config):self.config=config;self.call_metrics=[]
    def fits(self,messages,role='generation',max_tokens=None):
        cfg=self.config.get(role,self.config.get('generation',self.config))
        text=''.join('<|im_start|>'+m['role']+'\n'+m['content']+'<|im_end|>\n' for m in messages)+'<|im_start|>assistant\n'
        return token_count(text)+(max_tokens or cfg.get('num_predict',1400))+256<=cfg.get('num_ctx',8192)
    def chat(self,messages,schema=None,role='generation',max_tokens=None):
        started=perf_counter()
        cfg=self.config.get(role,self.config.get('generation',self.config))
        metric={'role':role,'provider':cfg.get('mode','ollama'),
                'max_output_tokens':max_tokens or cfg.get('num_predict',1400)}
        try:
            value=self._chat(messages,schema,role,max_tokens)
        except Exception:
            metric['status']='failed'
            raise
        else:
            metric['status']='ok'
            return value
        finally:
            # Metadata only: never persist prompts, private documents or credentials here.
            metric['elapsed_ms']=round((perf_counter()-started)*1000)
            self.call_metrics.append(metric)

    def _chat(self,messages,schema=None,role='generation',max_tokens=None):
        cfg=self.config.get(role,self.config.get('generation',self.config))
        if cfg.get('mode')=='hf_space':
            from .space_rpc import call
            if not self.fits(messages,role,max_tokens):
                raise ValueError('Context exceeds verified model budget')
            result=call('generate',{'messages':messages,'schema':schema,
                'max_tokens':max_tokens or cfg.get('num_predict',1400),
                'num_ctx':cfg.get('num_ctx',8192)},timeout=cfg.get('timeout_seconds',180))
            if (result.get('model')!='Qwen/Qwen2.5-7B-Instruct' or
                result.get('revision')!='a09a35458c702b33eeacc393d103063234e8bc28'):
                raise ValueError('Cloud Qwen identity does not match the pinned profile')
            if result.get('finish_reason')!='stop':raise ValueError('Incomplete Space model output')
            text=result['content']
            trace=os.environ.get('VIETLEGAL_MODEL_TRACE_DIR')
            if trace:
                from pathlib import Path
                from uuid import uuid4
                directory=Path(trace);directory.mkdir(parents=True,exist_ok=True)
                (directory/(role+'-'+uuid4().hex+'.json')).write_text(json.dumps(
                    {'role':role,'done_reason':result.get('finish_reason'),'output_tokens':result.get('output_tokens'),
                     'content':text},ensure_ascii=False,indent=2),encoding='utf-8')
            if not isinstance(text,str) or not text.strip():raise ValueError('Empty Space result')
            return json.loads(text) if schema else text
        url=os.environ.get('VIETLEGAL_MODEL_URL',cfg.get('base_url','http://127.0.0.1:11434'))
        allowed_service_url(url)
        headers={}
        key=os.environ.get('VIETLEGAL_MODEL_API_KEY')
        if key:headers['Authorization']='Bearer '+key
        if not self.fits(messages,role,max_tokens):
            raise ValueError('Context exceeds verified model budget; no source was silently truncated')
        payload={'model':cfg['model'],'messages':messages,'stream':False,
                 'options':{'temperature':0,'num_ctx':cfg.get('num_ctx',8192),
                            'num_predict':max_tokens or cfg.get('num_predict',1400)}}
        if schema:payload['format']=schema
        with httpx.Client(trust_env=False,follow_redirects=False,timeout=cfg.get('timeout_seconds',180)) as c:
            response=c.post(url.rstrip('/')+'/api/chat',json=payload,headers=headers)
            response.raise_for_status();result=response.json();text=result['message']['content']
        trace=os.environ.get('VIETLEGAL_MODEL_TRACE_DIR')
        if trace:
            # Opt-in local diagnostics can contain private source text. Never enable on a public service.
            from pathlib import Path
            from uuid import uuid4
            directory=Path(trace);directory.mkdir(parents=True,exist_ok=True)
            (directory/(role+'-'+uuid4().hex+'.json')).write_text(json.dumps(
                {'role':role,'done_reason':result.get('done_reason'),'output_tokens':result.get('eval_count'),
                 'content':text},ensure_ascii=False,indent=2),encoding='utf-8')
        if result.get('done_reason')=='length':raise ValueError('Model output exceeded token budget: '+role)
        if not text.strip():raise ValueError('Empty model result')
        return json.loads(text) if schema else text
