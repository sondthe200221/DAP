"""Measure compact multilingual CPU cross-encoder over lexical and fused candidates."""
import json
from pathlib import Path
import socket,sys
from time import perf_counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from eval.cpu_experiments import baseline_engine
from vietlegal.cpu_dense import CpuDenseRetriever
from vietlegal.cpu_reranker import CpuCrossEncoder
from eval.run_enterprise_evaluation import run
ROOT=Path(__file__).resolve().parents[1]
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--output-dir',type=Path,default=ROOT/'reports/cpu_retrieval')
 output_dir=parser.parse_args().output_dir.resolve();output_dir.mkdir(parents=True,exist_ok=True)
 start=perf_counter();engine=baseline_engine();startup=perf_counter()-start
 original=socket.socket.connect
 socket.socket.connect=lambda *_a,**_kw:(_ for _ in ()).throw(AssertionError('Runtime network attempted'))
 try:
  engine.cpu_dense=CpuDenseRetriever(engine.records,engine.config['retrieval']['cpu_dense'])
  engine.cpu_reranker=CpuCrossEncoder(engine.config['retrieval']['cpu_reranker'])
 finally:socket.socket.connect=original
 engine.config['retrieval']['cpu_reranker']['enabled']=True
 engine.config['retrieval']['candidate_k']=60;engine.config['retrieval']['rrf_k']=10
 summaries=[]
 for mode in ('bm25','cpu_hybrid'):
  key=mode+'-minilm16';engine.mode=mode;engine.config['retrieval']['mode']=mode
  for suite,tag in [('enterprise_68.v2.diagnostic.jsonl','main68'),('enterprise_followup20.v1.diagnostic.jsonl','followup20')]:
   print('PROFILE',key,tag,flush=True)
   output=output_dir/f'{key}-{tag}.json'
   run(ROOT/'eval'/suite,output,engine=engine,measure_raw=False)
   report=json.loads(output.read_text(encoding='utf-8'))
   summaries.append({'profile':key,'mode':mode,'suite':tag,'summary':report['summary'],'report':str(output)})
 (output_dir/'reranker_comparison.json').write_text(json.dumps({'profiles':summaries,'shared_startup_seconds':startup,
  'runtime_network_denied_initialization':'passed','raw_search_measured':False,'fresh22_not_used_for_selection':True,
  'reranker_context_tokens':256,'reranker_candidates':16,'diagnostic_only':True},ensure_ascii=False,indent=2),encoding='utf-8')
 print('RERANKER COMPARISON COMPLETE',flush=True)
