import json
from hashlib import sha256
from pathlib import Path
import pytest
from eval.run_enterprise_evaluation import validate_suite,summarize
from vietlegal.evaluation import file_hash
from vietlegal.domains import DOMAINS

ROOT=Path(__file__).resolve().parents[1]


def test_frozen_suite_covers_catalog_and_is_not_expert_gold():
 path=ROOT/'eval/enterprise_68.v2.diagnostic.jsonl'
 rows=[json.loads(l) for l in path.read_text(encoding='utf-8').splitlines()]
 manifest=json.loads(path.with_suffix('.manifest.json').read_text(encoding='utf-8'))
 assert len(rows)==68
 assert {r['scope'] for r in rows if r['kind']=='natural'}=={d.key for d in DOMAINS}
 assert all(r['reviewed'] is False and r['reviewer'] is None for r in rows)
 assert manifest['question_sha256']==file_hash(path)==path.with_suffix('.sha256').read_text().strip()
 assert manifest['independent_expert_review'] is False
 assert sum(bool(r['relevant_ids']) for r in rows)==52
 assert sum(r['expected_status'] is None for r in rows)==4


def test_validation_rejects_changed_source_and_question_file(tmp_path,monkeypatch):
 import eval.run_enterprise_evaluation as module
 monkeypatch.setattr(module,'ROOT',tmp_path)
 for relative in ('data/processed/records.jsonl','official/enterprise_laws.jsonl'):
  p=tmp_path/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('source')
 source={'id':'r1','content':'Supported text','doc_type':'law'}
 case={'id':'q1','question':'A question?','relevant_ids':['r1'],
       'references':[{'id':'r1','content_sha256':sha256(source['content'].encode()).hexdigest(),'reference_excerpt':'Supported'}],
       'support_anchor':'Supported'}
 path=tmp_path/'questions.jsonl';path.write_text(json.dumps(case)+'\n')
 digest=file_hash(path);path.with_suffix('.sha256').write_text(digest)
 manifest={'question_sha256':digest,'corpus_sha256':file_hash(tmp_path/'data/processed/records.jsonl'),
           'official_laws_sha256':file_hash(tmp_path/'official/enterprise_laws.jsonl')}
 path.with_suffix('.manifest.json').write_text(json.dumps(manifest))
 assert validate_suite(path,[case],[source])==manifest
 imported=tmp_path/'imported.jsonl';imported.write_text('different serving snapshot bytes')
 with pytest.raises(ValueError,match='Corpus changed'):
  validate_suite(path,[case],[source],corpus_path=imported)
 rebound=validate_suite(path,[case],[source],corpus_path=imported,allow_rebound_corpus=True)
 assert validate_suite(path,[case],[source],corpus_path=str(imported),allow_rebound_corpus=True)==rebound
 assert rebound['evaluation_corpus_binding']['reference_hashes_verified'] is True
 assert rebound['evaluation_corpus_binding']['records_sha256']==file_hash(imported)
 with pytest.raises(ValueError,match='Reference text changed'):
  validate_suite(path,[case],[{**source,'content':'Changed text'}],corpus_path=imported,allow_rebound_corpus=True)
 with pytest.raises(ValueError,match='Reference text changed'):
  validate_suite(path,[case],[{**source,'content':'Changed text'}])
 path.write_text(path.read_text()+'\n')
 with pytest.raises(ValueError,match='hash changed'):validate_suite(path,[case],[source])


def test_summary_separates_controls_and_missing_facts_from_retrieval_denominator():
 def row(**extra):
  return {'relevant_ids':['r'],'raw':{'recall':1.,'mrr':.5},'routed':{'recall':0.,'mrr':0.},
   'kind':'natural','scope':'business','expected_scope':'business','status':'evidence_only',
   'expected_status':'evidence_only','support_anchor':'x','presented_anchor':False,
   'routed_latency_ms':2.,'raw_latency_ms':1.,'issues':['anchor_not_in_top5'],**extra}
 rows=[row(),row(relevant_ids=[],raw=None,routed=None,kind='negative_control',status='out_of_scope',expected_status='out_of_scope',support_anchor=None,issues=[]),
       row(relevant_ids=[],raw=None,routed=None,kind='insufficient_facts',expected_status=None,support_anchor=None,issues=[])]
 result=summarize(rows)
 assert result['retrieval']['count']==1
 assert result['retrieval']['raw_hit_at_5']==1 and result['retrieval']['routed_hit_at_5']==0
 assert result['status_match']=={'correct':2,'total':2}
 assert result['negative_controls']=={'correctly_rejected':1,'total':1}

def test_runner_does_not_overwrite_a_baseline(tmp_path):
 from eval.run_enterprise_evaluation import run
 result=tmp_path/'baseline.json';result.write_text('preserve me')
 with pytest.raises(FileExistsError,match='choose a new'):
  run(tmp_path/'unused_questions.jsonl',result)
 assert result.read_text()=='preserve me'
