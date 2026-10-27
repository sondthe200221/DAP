"""Compare BM25, fresh CPU dense and RRF on known locked diagnostics."""
import json
from pathlib import Path
import socket
import sys
from time import perf_counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from eval.cpu_experiments import baseline_engine
from vietlegal.cpu_dense import CpuDenseRetriever,hash_file
from eval.run_enterprise_evaluation import run
ROOT=Path(__file__).resolve().parents[1]
PROFILES=[('bm25',60),('cpu_dense',60),('cpu_hybrid',60),('cpu_hybrid',10)]

if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--output-dir',type=Path,default=ROOT/'reports/cpu_retrieval')
 output_dir=parser.parse_args().output_dir.resolve();output_dir.mkdir(parents=True,exist_ok=True)
 started=perf_counter();engine=baseline_engine();startup=perf_counter()-started
 old=socket.socket.connect
 def deny(*_args,**_kwargs):raise AssertionError('Runtime attempted a network connection')
 socket.socket.connect=deny
 try:
  cpu=CpuDenseRetriever(engine.records,engine.config['retrieval']['cpu_dense'])
  cpu.search('Nghĩa vụ của người lao động khi thử việc',1,{'topic_number':20})
 finally:socket.socket.connect=old
 engine.cpu_dense=cpu;engine.config['retrieval']['candidate_k']=60
 results=[]
 for mode,rrf in PROFILES:
  key=mode+('-rrf'+str(rrf) if mode=='cpu_hybrid' else '')
  engine.mode=mode;engine.config['retrieval']['mode']=mode;engine.config['retrieval']['rrf_k']=rrf
  print('PROFILE',key,flush=True)
  for suite,tag in [('enterprise_68.v2.diagnostic.jsonl','main68'),('enterprise_followup20.v1.diagnostic.jsonl','followup20')]:
   output=output_dir/f'{key}-{tag}.json'
   run(ROOT/'eval'/suite,output,engine=engine)
   report=json.loads(output.read_text(encoding='utf-8'))
   results.append({'profile':key,'mode':mode,'rrf_k':rrf,'suite':tag,'report':str(output),
                   'summary':report['summary']})
 summary={'model_id':cpu.manifest['model_id'],'revision':cpu.manifest['revision'],'dimension':256,
  'passages':len(cpu.passages),'index_manifest_sha256':hash_file(Path(engine.config['retrieval']['cpu_dense']['index_path'])/'index_manifest.json'),
  'shared_bm25_startup_seconds':startup,'runtime_network_denied_test':'passed','profiles':results,
  'selection_gate':{'minimum_main_hits':36,'minimum_followup_hits':11,'main_positive_retention':.9,
                    'maximum_pipeline_p95_ms':2500,'must_preserve_negative_controls':True},
  'fresh22_not_used_for_profile_selection':True,'diagnostic_only':True}
 (output_dir/'comparison.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
 print('COMPARISON COMPLETE',flush=True)
