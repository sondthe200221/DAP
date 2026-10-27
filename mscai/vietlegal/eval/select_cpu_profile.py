"""Select on known diagnostics, then run the frozen fresh set once without tuning."""
import json,socket,sys
from pathlib import Path
from time import perf_counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from eval.cpu_experiments import baseline_engine
from vietlegal.cpu_dense import CpuDenseRetriever,hash_file
from vietlegal.cpu_reranker import CpuCrossEncoder
from eval.run_enterprise_evaluation import run
ROOT=Path(__file__).resolve().parents[1];REPORTS=ROOT/'reports/cpu_retrieval'
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--output-dir',type=Path,default=ROOT/'reports/cpu_retrieval')
 output_dir=parser.parse_args().output_dir.resolve();output_dir.mkdir(parents=True,exist_ok=True)
 REPORTS=output_dir
 base=json.loads((REPORTS/'bm25-main68.json').read_text(encoding='utf-8'))
 retained={c['id'] for c in base['results'] if c['relevant_ids'] and c['routed']['recall']}
 profiles=['bm25','cpu_dense','cpu_hybrid-rrf60','cpu_hybrid-rrf10','bm25-minilm16','cpu_hybrid-minilm16'];scores=[]
 for profile in profiles:
  a=json.loads((REPORTS/f'{profile}-main68.json').read_text(encoding='utf-8'));b=json.loads((REPORTS/f'{profile}-followup20.json').read_text(encoding='utf-8'))
  now={c['id'] for c in a['results'] if c['relevant_ids'] and c['routed']['recall']}
  main=a['summary']['retrieval'];follow=b['summary']['retrieval']
  reasons=[]
  if len(now)<36:reasons.append('main hit count below baseline')
  if round(follow['routed_hit_at_5']*12)<11:reasons.append('followup hit count below baseline')
  if len(retained&now)/len(retained)<.9:reasons.append('lost more than 10% baseline positives')
  if main['routed_mrr_at_5']<base['summary']['retrieval']['routed_mrr_at_5']:reasons.append('main MRR below baseline')
  if max(a['summary']['latency_ms']['routed_p95'],b['summary']['latency_ms']['routed_p95'])>2500:reasons.append('p95 exceeds 2.5 seconds')
  if any(r['status']!=r['expected_status'] for report in (a,b) for r in report['results'] if r['kind'] in ('negative_control','empty_filter','absent_reference')):reasons.append('control failed')
  score={'profile':profile,'main_hits':len(now),'followup_hits':round(follow['routed_hit_at_5']*12),
    'main_mrr':main['routed_mrr_at_5'],'followup_mrr':follow['routed_mrr_at_5'],
    'positive_retention':len(retained&now)/len(retained),'lost_ids':sorted(retained-now),
    'p95_ms':max(a['summary']['latency_ms']['routed_p95'],b['summary']['latency_ms']['routed_p95']),
    'eligible':not reasons,'rejection_reasons':reasons}
  scores.append(score)
 eligible=[s for s in scores if s['eligible']]
 eligible.sort(key=lambda s:(-(s['main_hits']+s['followup_hits']),-(52*s['main_mrr']+12*s['followup_mrr']),s['p95_ms']))
 winner=eligible[0]['profile']
 selection={'selected_profile':winner,'profiles':scores,'fresh_evaluation_not_yet_run':True,
  'fresh_question_sha256':hash_file(ROOT/'eval/enterprise_cpu_fresh22.v1.diagnostic.jsonl'),
  'fresh_acceptance_gate':{'no_drop_in_selected_anchor_hits':True,'negative_and_empty_filter_controls_must_pass':True},
  'training_performed':False,'independent_expert_gold':False}
 path=REPORTS/'profile_selection_before_fresh.json'
 if path.exists():raise FileExistsError('Selection already frozen')
 path.write_text(json.dumps(selection,ensure_ascii=False,indent=2),encoding='utf-8')
 print('SELECTED BEFORE FRESH',winner,flush=True)
 if winner!='cpu_hybrid-minilm16':raise RuntimeError('Unexpected selected profile; review configuration mapping without inspecting fresh labels')
 engine=baseline_engine();engine.config['retrieval']['candidate_k']=60;engine.config['retrieval']['rrf_k']=10
 old=socket.socket.connect;socket.socket.connect=lambda *_a,**_kw:(_ for _ in ()).throw(AssertionError('Runtime network attempted'))
 try:
  engine.cpu_dense=CpuDenseRetriever(engine.records,engine.config['retrieval']['cpu_dense'])
  reranker=CpuCrossEncoder(engine.config['retrieval']['cpu_reranker'])
  engine.mode='bm25';engine.config['retrieval']['mode']='bm25';engine.cpu_reranker=None
  run(ROOT/'eval/enterprise_cpu_fresh22.v1.diagnostic.jsonl',REPORTS/'bm25-fresh22.json',engine=engine,measure_raw=False)
  engine.mode='cpu_hybrid';engine.config['retrieval']['mode']='cpu_hybrid';engine.cpu_reranker=reranker
  engine.config['retrieval']['cpu_reranker']['enabled']=True
  run(ROOT/'eval/enterprise_cpu_fresh22.v1.diagnostic.jsonl',REPORTS/'selected-fresh22.json',engine=engine,measure_raw=False)
 finally:socket.socket.connect=old
 before=json.loads((REPORTS/'bm25-fresh22.json').read_text(encoding='utf-8'));after=json.loads((REPORTS/'selected-fresh22.json').read_text(encoding='utf-8'))
 controls=all(r['status']==r['expected_status'] for r in after['results'] if r['kind'] in ('negative_control','empty_filter'))
 accepted=after['summary']['retrieval']['routed_hit_at_5']>=before['summary']['retrieval']['routed_hit_at_5'] and controls
 decision={'selected_profile':winner,'accepted':accepted,'fresh_before':before['summary'],'fresh_after':after['summary'],
  'selection_sha256':hash_file(path),'runtime_network_denied_through_fresh_evaluation':True,
  'fresh_used_for_parameter_tuning':False,'diagnostic_only':True}
 (REPORTS/'deployment_gate.json').write_text(json.dumps(decision,ensure_ascii=False,indent=2),encoding='utf-8')
 print('FRESH DEPLOYMENT GATE',accepted,flush=True)
