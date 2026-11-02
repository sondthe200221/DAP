from types import SimpleNamespace
import numpy as np
import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace
from tokenizers.processors import TemplateProcessing
from vietlegal.audit import audit_claims,extract_claims
from vietlegal.cpu_nli import CpuNliAuditor
from vietlegal.pipeline import Pipeline

ROW={'id':'source','law_id':'L','law_name':'Nguồn kiểm thử','article':'Điều 1','article_title':'Mức phạt',
     'source':'phapdien','doc_type':'law','metadata':{},'content':'Mức phạt hợp đồng không quá 8%.'}
EVIDENCE={'E1':{'excerpt':ROW['content']}}


class Auditor:
    def __init__(self,label='entailment',confidence=.95):self.label=label;self.confidence=confidence;self.calls=[]
    def predict(self,premise,claim):
        self.calls.append((premise,claim))
        return {'label':self.label,'confidence':self.confidence}


def pipeline(generator,auditor=None,**options):
    config={'retrieval':{'mode':'bm25','tokenizer':'regex','candidate_k':15},
            'generation':{'mode':'extractive','max_evidence_chars':1000},
            'classifier':{'enabled':False},'reranker':{'enabled':False},
            'nli':{'enabled':False,'policy':'enforce',**options}}
    p=Pipeline([ROW],config,generator=generator);p.nli=auditor
    p.search=lambda q,k,filters:[{**ROW,'score':1.}]
    return p


@pytest.mark.parametrize('answer',[
    'Không quá 8%. [E1]', 'Không quá 8%.\n\n[E1]', 'Không quá 8% [E1].',
    '1. Không quá 8% (E1).', '- Không quá 8% [E1].'])
def test_citation_attachment_does_not_create_a_fake_uncited_claim(answer):
    claims=extract_claims(answer)
    assert len(claims)==1 and claims[0]['source_ids']==['E1']


def test_sources_are_not_inherited_by_an_earlier_uncited_sentence():
    result=audit_claims('Bị phạt 80%. Không quá 8% [E1].',EVIDENCE,Auditor(),{'policy':'enforce'})
    assert result['decision']=='block' and result['claims'][0]['reason']=='uncited'


def test_unknown_source_never_reaches_nli_and_missing_sources_never_pass():
    model=Auditor()
    assert audit_claims('Câu trả lời [E2].',EVIDENCE,model,{'policy':'enforce'})['decision']=='block'
    assert not model.calls


@pytest.mark.parametrize('label,confidence',[('contradiction',.99),('neutral',.99),('entailment',.7)])
def test_enforced_l2_hides_rejected_draft_even_when_l1_passes(label,confidence):
    p=pipeline(lambda q,e:'Bị phạt 80% [E1].',Auditor(label,confidence))
    result=p.answer('Phạt hợp đồng thương mại?')
    assert result['status']=='grounding_blocked' and result['audit']['l1']['passed']
    assert '80%' not in result['answer']


def test_supported_answer_is_preserved_and_only_cited_excerpt_is_used():
    model=Auditor();p=pipeline(lambda q,e:'Không quá 8% [E1].',model)
    result=p.answer('Phạt hợp đồng thương mại?')
    assert result['status']=='answered' and result['audit']['l2']['decision']=='pass'
    assert model.calls==[(ROW['content'],'Không quá 8%')]


@pytest.mark.parametrize('confidence',[float('nan'),float('inf'),-1,2])
def test_invalid_nli_outputs_fail_closed(confidence):
    result=pipeline(lambda q,e:'Bản nháp [E1].',Auditor(confidence=confidence)).answer('Hợp đồng thương mại?')
    assert result['status']=='grounding_unavailable' and 'Bản nháp' not in result['answer']


def test_auditor_failure_and_absence_fail_closed_under_enforcement():
    class Broken:
        def predict(self,*args):raise RuntimeError('backend unavailable')
    for model in [None,Broken()]:
        result=pipeline(lambda q,e:'Bản nháp [E1].',model).answer('Hợp đồng thương mại?')
        assert result['status']=='grounding_unavailable' and 'Bản nháp' not in result['answer']


def test_claim_limit_cannot_pass_an_unchecked_tail():
    result=audit_claims('Một nhận định [E1].\nNhận định khác [E1].',EVIDENCE,Auditor(),{'policy':'enforce','max_claims':1})
    assert result['decision']=='block' and not result['coverage_complete'] and result['claim_count']==2


def test_repair_is_bounded_and_must_pass_both_gates():
    class Generator:
        def __init__(self):self.repairs=0
        def __call__(self,q,e):return 'Sai [E1].'
        def repair(self,q,e,a):self.repairs+=1;return 'Đúng [E1].'
    class Model:
        def predict(self,p,h):return {'label':'entailment' if 'Đúng' in h else 'contradiction','confidence':.99}
    generator=Generator();result=pipeline(generator,Model(),repair_attempts=1).answer('Hợp đồng thương mại?')
    assert result['status']=='answered' and result['answer']=='Đúng [E1].' and generator.repairs==1
    assert result['audit']['repair']['accepted'] and result['audit']['repair']['initial_l2']['decision']=='block'


@pytest.mark.parametrize('repair',['Sai lần hai [E1].','Không có nguồn [E999].'])
def test_repair_cannot_bypass_citations_or_grounding(repair):
    class Generator:
        def __call__(self,q,e):return 'Sai [E1].'
        def repair(self,q,e,a):return repair
    result=pipeline(Generator(),Auditor('contradiction'),repair_attempts=1).answer('Hợp đồng thương mại?')
    assert result['status']=='grounding_blocked' and repair not in result['answer']


def small_model():
    m=CpuNliAuditor.__new__(CpuNliAuditor)
    tokenizer=Tokenizer(WordLevel({'[UNK]':0,'[CLS]':1,'[SEP]':2,'word':3,'claim':4},unk_token='[UNK]'))
    tokenizer.pre_tokenizer=Whitespace()
    tokenizer.post_processor=TemplateProcessing(single='[CLS] $A [SEP]',pair='[CLS] $A [SEP] $B:1 [SEP]:1',special_tokens=[('[CLS]',1),('[SEP]',2)])
    m.tokenizer=tokenizer;m.max_tokens=128;m.max_claim_tokens=32;m.max_windows=8;m.overlap=16
    m.entailment_threshold=.8;m.contradiction_threshold=.8
    m.inputs=['input_ids','attention_mask'];m.labels=['entailment','neutral','contradiction']
    return m


def test_windowing_keeps_the_end_of_the_premise_without_truncation():
    m=small_model();premise='word '*320+'tail'
    pairs,reason=m._pairs(premise,'claim')
    assert reason is None and len(pairs)>1 and all(len(p.ids)<=128 for p in pairs)
    assert any('tail' in premise[a:b] for a,b in m.tokenizer.encode(premise,add_special_tokens=False).offsets[-1:])
    # Every original word, including the final unknown token, is present in a window.
    total=sum(len(p.ids)-4 for p in pairs)-m.overlap*(len(pairs)-1)
    assert total==321


def test_long_claim_and_source_budget_overflow_make_no_inference():
    m=small_model()
    class Never:
        def run(self,*args):raise AssertionError('over-budget input was evaluated')
    m.session=Never()
    assert m.predict('word','claim '*40)['reason']=='claim_too_long'
    assert m.predict_with_budget('word '*400,'claim',1)['reason']=='source_window_budget_exceeded'


def test_a_contradictory_source_window_vetoes_a_supported_window():
    m=small_model()
    class Session:
        calls=0
        def run(self,*args):
            self.calls+=1
            return [np.array([[10.,0.,0.] if self.calls==1 else [0.,0.,10.]],dtype=np.float32)]
    m.session=Session()
    result=m.predict('word '*180,'claim')
    assert result['label']=='contradiction' and result['evaluated_pairs']==2


def test_unpinned_artifact_is_rejected_before_model_loading(tmp_path):
    (tmp_path/'artifact_manifest.json').write_text('{}')
    with pytest.raises(ValueError,match='Unpinned'):
        CpuNliAuditor({'model_path':str(tmp_path),'artifact_sha256':'wrong'})


def test_conditional_branches_do_not_swap_actors_or_guess_pronouns():
    premise='Nếu bên A từ chối việc ký hợp đồng thì bên B giữ tiền; nếu bên B từ chối ký hợp đồng thì bên B trả tiền, trừ trường hợp có thỏa thuận khác.'
    selected,reason,aligned=CpuNliAuditor.conditional_view(premise,'Nếu bên A từ chối ký hợp đồng thì bên B trả tiền.')
    assert aligned and reason is None and 'bên B giữ tiền' in selected and 'trừ trường hợp' in selected
    assert 'bên B từ chối' not in selected
    assert CpuNliAuditor.conditional_view(premise,'Nếu bạn từ chối ký hợp đồng thì được hoàn tiền.')[1]=='conditional_subject_unresolved'


def test_conditional_alignment_preserves_negation_and_numbers():
    premise='Nếu không nộp đủ 2 bộ thì trả lại hồ sơ; nếu nộp đủ 2 bộ thì nhận hồ sơ.'
    assert CpuNliAuditor.conditional_view(premise,'Nếu nộp đủ 3 bộ thì nhận hồ sơ.')[1]=='conditional_subject_unresolved'
    view,reason,_=CpuNliAuditor.conditional_view(premise,'Nếu không nộp đủ 2 bộ thì nhận hồ sơ.')
    assert reason is None and 'thì trả lại hồ sơ' in view and 'không nộp' in view


def test_exception_cannot_be_replaced_with_a_contractual_agreement():
    model=small_model()
    class Never:
        def run(self,*args):raise AssertionError('unpreserved exception reached inference')
    model.session=Never()
    premise='Mức phạt không quá 8%, trừ trường hợp quy định tại Điều 266 của Luật này.'
    assert model.predict(premise,'Mức phạt không quá 8%, trừ trường hợp có thỏa thuận khác.')['reason']=='exception_not_preserved'
    assert model.predict(premise,'Mức phạt tối đa là 8%.')['reason']=='exception_omitted'
