"""Measure frozen enterprise diagnostic cases through raw and user-facing paths."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter
import statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_pipeline
from vietlegal.domains import fold
from vietlegal.evaluation import metrics,file_hash,normalize_question
from vietlegal.pipeline import eligible_evidence
from vietlegal.retrieval import read_records

ROOT=Path(__file__).resolve().parents[1]


def validate_suite(path,rows,records,corpus_path=None,allow_rebound_corpus=False):
 manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
 digest=file_hash(path)
 if manifest.get('rejected_before_evaluation'):raise ValueError('Rejected suite must not be evaluated')
 if path.with_suffix('.sha256').read_text().strip()!=digest or manifest['question_sha256']!=digest:raise ValueError('Frozen question hash changed')
 actual_corpus_hash=file_hash(Path(corpus_path) if corpus_path else ROOT/'data/processed/records.jsonl')
 rebound=manifest['corpus_sha256']!=actual_corpus_hash
 if rebound and not allow_rebound_corpus:raise ValueError('Corpus changed; results require an explicit reference-verified rebind')
 if manifest['official_laws_sha256']!=file_hash(ROOT/'official/enterprise_laws.jsonl'):raise ValueError('Supplemental corpus changed')
 known={r['id']:r for r in records};ids=set();questions=set()
 for case in rows:
  if case['id'] in ids:raise ValueError('Duplicate case ID')
  ids.add(case['id']);normalized=normalize_question(case['question'])
  if normalized in questions:raise ValueError('Duplicate question')
  questions.add(normalized)
  if set(case['relevant_ids'])!={r['id'] for r in case['references']}:raise ValueError('Reference IDs differ')
  for reference in case['references']:
   source=known.get(reference['id'])
   if source is None or not eligible_evidence(source):raise ValueError('Missing or blocked reference')
   from hashlib import sha256
   if sha256(source['content'].encode()).hexdigest()!=reference['content_sha256']:raise ValueError('Reference text changed')
   if reference['reference_excerpt'] not in source['content']:raise ValueError('Reference excerpt is not verbatim')
   if case.get('support_anchor') and fold(case['support_anchor']) not in fold(source['content']):raise ValueError('Supporting anchor absent')
 if rebound:
  return {**manifest,'evaluation_corpus_binding':{'original_dataset_sha256':manifest['corpus_sha256'],
    'records_sha256':actual_corpus_hash,'reference_hashes_verified':True,
    'equivalent_full_corpus_claimed':False,'frozen_questions_modified':False}}
 return manifest


def summarize(results):
 scored=[r for r in results if r['relevant_ids']]
 def group(rows):
  raw=[r for r in rows if r['raw'] is not None]
  return {'count':len(rows),'raw_hit_at_5':sum(r['raw']['recall']>0 for r in raw)/len(raw) if raw else None,
   'routed_hit_at_5':sum(r['routed']['recall']>0 for r in rows)/len(rows),
   'raw_anchor_recall_at_5':statistics.mean(r['raw']['recall'] for r in raw) if raw else None,
   'routed_anchor_recall_at_5':statistics.mean(r['routed']['recall'] for r in rows),
   'raw_mrr_at_5':statistics.mean(r['raw']['mrr'] for r in raw) if raw else None,
   'routed_mrr_at_5':statistics.mean(r['routed']['mrr'] for r in rows)}
 kinds={kind:group([r for r in scored if r['kind']==kind]) for kind in sorted({r['kind'] for r in scored})}
 checked_status=[r for r in results if r['expected_status'] is not None]
 negatives=[r for r in results if r['kind']=='negative_control']
 anchors=[r for r in scored if r.get('support_anchor')]
 latency=sorted(r['routed_latency_ms'] for r in results)
 return {'total_cases':len(results),'retrieval':group(scored),'by_kind':kinds,
 'scope_exact_match':sum(r['scope']==r['expected_scope'] for r in results)/len(results),
 'status_match':{'correct':sum(r['status']==r['expected_status'] for r in checked_status),'total':len(checked_status)},
 'negative_controls':{'correctly_rejected':sum(r['status']=='out_of_scope' for r in negatives),'total':len(negatives)},
 'presented_anchor':{'found':sum(r['presented_anchor'] for r in anchors),'total':len(anchors)},
 'latency_ms':{'routed_p50':statistics.median(latency),'routed_p95':latency[min(len(latency)-1,int(.95*len(latency)))],
 'raw_mean':statistics.mean(r['raw_latency_ms'] for r in results if r['raw_latency_ms'] is not None) if any(r['raw_latency_ms'] is not None for r in results) else None},
 'failures':dict(Counter(issue for r in results for issue in r['issues']))}


def run(path,output,engine=None,measure_raw=True,config_path=None,allow_rebound_corpus=False):
 path=Path(path).resolve();output=Path(output).resolve()
 if output.exists():raise FileExistsError('Result exists; choose a new --output to preserve the baseline')
 start=perf_counter();engine=engine or load_pipeline();startup=1000*(perf_counter()-start)
 cases=read_records(path);manifest=validate_suite(path,cases,engine.records,
  corpus_path=engine.config.get('data',{}).get('records'),allow_rebound_corpus=allow_rebound_corpus)
 results=[]
 for c in cases:
  start=perf_counter();raw=engine.search(c['question'],5,c['filters']) if measure_raw else [];raw_ms=1000*(perf_counter()-start) if measure_raw else None
  start=perf_counter();answer=engine.answer(c['question'],5,c['filters']);routed_ms=1000*(perf_counter()-start)
  hits=list(answer['evidence'].values());relevant=set(c['relevant_ids'])
  raw_metrics=metrics([r['id'] for r in raw],relevant) if relevant and measure_raw else None
  routed_metrics=metrics([r['id'] for r in hits],relevant) if relevant else None
  presented=any(r['id'] in relevant and fold(c.get('support_anchor','')) in fold(r['excerpt']) for r in hits) if c.get('support_anchor') else None
  issues=[]
  if answer['scope']!=c['scope']:issues.append('scope_mismatch')
  expected_status='answered' if c['expected_status']=='evidence_only' and engine.config.get('generation',{}).get('mode')=='ollama' else c['expected_status']
  if expected_status and answer['status']!=expected_status:issues.append('status_mismatch')
  if relevant and not routed_metrics['recall']:
   issues.append('routing_lost_anchor' if raw_metrics and raw_metrics['recall'] else 'anchor_not_in_top5')
  if relevant and routed_metrics['recall'] and presented is False:issues.append('support_anchor_not_in_excerpt')
  if c['kind']=='negative_control' and hits:issues.append('nonlegal_question_received_evidence')
  def concise(rows):return [{'id':r['id'],'title':r['article_title'],'law_name':r['law_name'],'source_url':r.get('source_url')} for r in rows]
  results.append({'id':c['id'],'question':c['question'],'kind':c['kind'],'expected_scope':c['scope'],'scope':answer['scope'],
   'expected_status':expected_status,'source_expected_status':c['expected_status'],'status':answer['status'],'filters':c['filters'],'relevant_ids':c['relevant_ids'],
   'references':c['references'],'support_anchor':c.get('support_anchor'),'raw':raw_metrics,'routed':routed_metrics,
   'presented_anchor':presented,'raw_hits':concise(raw),'routed_hits':concise(hits),
   'raw_latency_ms':raw_ms,'routed_latency_ms':routed_ms,'issues':issues,'missing_facts':c.get('missing_facts'),
   'answer':answer['answer'],'audit':answer['audit'],'retrieval_trace':answer.get('retrieval_trace'),
   'temporal_context':answer.get('temporal_context'),
   'evidence_excerpts':[{'id':r['id'],'excerpt':r['excerpt'],'is_excerpt':r.get('is_excerpt'),
     'legal_status':r.get('metadata',{}).get('legal_status'),
     'temporal_assessment':r.get('metadata',{}).get('temporal_assessment')} for r in hits]})
  # Preserve progress even if a later request fails or the process is interrupted.
  output.parent.mkdir(parents=True,exist_ok=True)
  with output.with_suffix('.progress.jsonl').open('a',encoding='utf-8') as progress:
   progress.write(json.dumps(results[-1],ensure_ascii=False)+'\n')
  print(c['id']+': '+(', '.join(issues) or 'checked'),flush=True)
 result={'suite':str(path.relative_to(ROOT)),'suite_manifest':manifest,'config_sha256':file_hash(config_path or ROOT/'config.yaml'),
  'retrieval_code_sha256':file_hash(ROOT/'vietlegal/retrieval.py'),'pipeline_code_sha256':file_hash(ROOT/'vietlegal/pipeline.py'),
  'domains_code_sha256':file_hash(ROOT/'vietlegal/domains.py'),'tokenizer':engine.config['retrieval'].get('tokenizer'),
  'retrieval_config':engine.config['retrieval'],
  'source_snapshot':{'official_laws':{str(p):file_hash(Path(p) if Path(p).is_absolute() else ROOT/p)
                      for p in engine.config.get('data',{}).get('official_laws',[])},
                     'legal_registry_sha256':file_hash(ROOT/engine.config['data']['legal_registry']) if engine.config.get('data',{}).get('legal_registry') else None,
                     'law_identities_sha256':file_hash(ROOT/engine.config['data']['law_identities']) if engine.config.get('data',{}).get('law_identities') else None},
  'record_count':len(engine.records),'mode':engine.mode,'startup_ms':startup,'raw_search_measured':measure_raw,'top_k':5,'independent_legal_gold':False,
  'diagnostic_only':True,'legal_validity_verified':False,'label_coverage':'Selected source anchors, not exhaustive relevant-document judgments',
  'summary':summarize(results),'results':results}
 output.parent.mkdir(parents=True,exist_ok=True)
 output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(result['summary'],ensure_ascii=False,indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--questions',type=Path,default=ROOT/'eval/enterprise_68.v2.diagnostic.jsonl')
 p.add_argument('--output',type=Path,default=ROOT/'reports/enterprise_evaluation_v2_latest.json')
 p.add_argument('--skip-raw',action='store_true',help='Measure the user-facing pipeline only; raw metrics remain null')
 a=p.parse_args();run(a.questions.resolve(),a.output.resolve(),measure_raw=not a.skip_raw)
