"""Policy regressions using illustrative text, never live legal/model judgements."""
from types import SimpleNamespace
import pytest
from pydantic import ValidationError
from vietlegal.conversation import ConversationService,Draft,Review,render_reviewed_answer
from vietlegal.review_policy import publication_decision
from vietlegal.space_rpc import CloudCapacityError


def draft(*ids):
    return Draft(claims=[{'id':i,'text':f'Illustrative statement {i} with its conditions.',
                         'source_ids':['E1']} for i in ids],clarification='UNREVIEWED_NOTE')


def assessment(i,label='supported',depends=(),missing='',sources=None,passages=None):
    return {'claim_id':i,'label':label,'source_ids':['E1'] if sources is None else sources,
            'supporting_passages':['E1.P1'] if passages is None else passages,
            'reason':'Specific source assessment.','depends_on_claim_ids':list(depends),'missing_context':missing}


def review(*rows,complete=True,missing=()):
    return Review(claims=list(rows),answer_complete=complete,critical_missing=list(missing))


def test_supported_group_survives_an_unrelated_unconfirmed_group():
    d=draft(1,2,3,4)
    r=review(assessment(1),assessment(2,'needs_context',missing='Eligibility exception has not been established.'),
             assessment(3),assessment(4))
    status,text,published=render_reviewed_answer(d,r)
    assert status=='partial_answer' and published=={1,3,4}
    assert 'Illustrative statement 2' not in text
    assert all(f'Illustrative statement {i}' in text for i in (1,3,4))
    assert 'Eligibility exception' in text and 'UNREVIEWED_NOTE' not in text


@pytest.mark.parametrize('complete,missing',[(False,()),(True,('One branch is not covered.',))])
def test_incomplete_coverage_does_not_veto_self_contained_supported_answer(complete,missing):
    status,text,kept=render_reviewed_answer(draft(1),review(assessment(1),complete=complete,missing=missing))
    assert status=='partial_answer' and kept=={1} and 'Illustrative statement 1' in text


def test_complete_answer_is_published_with_checked_citation():
    status,text,kept=render_reviewed_answer(draft(1),review(assessment(1)))
    assert status=='answered' and kept=={1} and '[E1]' in text


def test_condition_is_not_removed_when_other_claim_depends_on_it():
    d=draft(1,2,3)
    r=review(assessment(1,depends=[2]),assessment(2,'needs_context',missing='Essential exception is not established.'),assessment(3))
    decision=publication_decision(d,r)
    assert decision['published_claim_ids']==[3]
    withheld={c['claim_id']:c['reason'] for c in decision['withheld_claims']}
    assert '2' in withheld[1] and 'Essential exception' in withheld[2]
    status,text,kept=render_reviewed_answer(d,r)
    assert status=='partial_answer' and kept=={3}
    assert 'Illustrative statement 1' not in text and 'Illustrative statement 2' not in text


def test_dependency_removal_is_transitive_even_when_reverse_draft_order():
    r=review(assessment(1,depends=[2]),assessment(2,depends=[3]),assessment(3,'contradicted'),assessment(4))
    assert publication_decision(draft(1,2,3,4),r)['published_claim_ids']==[4]


def test_supported_dependent_group_can_be_kept_together():
    r=review(assessment(1,depends=[2]),assessment(2))
    assert publication_decision(draft(1,2),r)['published_claim_ids']==[1,2]


@pytest.mark.parametrize('depends',[[1],[999]])
def test_invalid_dependency_never_approves_a_claim(depends):
    decision=publication_decision(draft(1,2),review(assessment(1,depends=depends),assessment(2)))
    assert decision['published_claim_ids']==[2] and decision['withheld_claims'][0]['reason']


def test_supported_label_cannot_override_missing_essential_condition():
    r=review(assessment(1,missing='Qualification still missing.'),assessment(2))
    assert publication_decision(draft(1,2),r)['published_claim_ids']==[2]


def test_all_claims_unsafe_has_a_reason_and_publishes_none():
    r=review(assessment(1,'unsupported'),assessment(2,depends=[1]))
    status,text,kept=render_reviewed_answer(draft(1,2),r)
    assert status=='needs_evidence' and not kept
    assert 'Specific source assessment.' in text and 'Illustrative statement' not in text


def test_review_completeness_is_normalized_when_model_flags_conflict():
    decision=publication_decision(draft(1,2),review(assessment(1),assessment(2,'needs_context')))
    assert decision['answer_complete'] is False and decision['published_claim_ids']==[1]


def test_missing_assessment_never_publishes_unreviewed_statement():
    assert publication_decision(draft(1,2),review(assessment(1)))['published_claim_ids']==[1]


def test_reviewer_must_supply_dependencies_and_missing_context():
    value=assessment(1);del value['depends_on_claim_ids']
    with pytest.raises(ValidationError):review(value)


def judge_with_response(monkeypatch,value):
    service=ConversationService(SimpleNamespace(config={}))
    service.gateway=SimpleNamespace(chat=lambda *a,**k:value)
    return service


@pytest.mark.parametrize('sources,passages',[
    (['E1'],['E999.P1']),(['E1'],['E2.P1']),(['E2'],['E2.P1']),(['E1','E2'],['E1.P1'])])
def test_passage_and_claim_citations_remain_strict(monkeypatch,sources,passages):
    d=draft(1)
    if sources==['E1','E2']:d.claims[0].source_ids=['E1','E2']
    r=review(assessment(1,sources=sources,passages=passages))
    service=judge_with_response(monkeypatch,r.model_dump())
    sources_map={i:{'source':'law','excerpt':'Illustrative source.'} for i in ['E1','E2']}
    checked=service.judge(d,sources_map,'General question')
    assert checked.claims[0].label=='unsupported'
    assert not publication_decision(d,checked)['published_claim_ids']


def test_only_verified_source_ids_are_printed(monkeypatch):
    d=draft(1);d.claims[0].source_ids=['E1','E2']
    r=review(assessment(1))
    service=judge_with_response(monkeypatch,r.model_dump())
    checked=service.judge(d,{'E1':{'source':'law','excerpt':'Illustrative source.'},
        'E2':{'source':'law','excerpt':'Other source.'}},'General question')
    status,text,kept=render_reviewed_answer(d,checked)
    assert status=='answered' and kept=={1} and '[E1]' in text and '[E2]' not in text


@pytest.mark.parametrize('failure', ['blocked','quota','invalid'])
def test_repair_cannot_discard_a_reviewed_partial(monkeypatch,failure):
    service=ConversationService(SimpleNamespace(config={}))
    first=draft(1,2);bad=draft(3)
    calls=[]
    def generate(*args):
        calls.append(1)
        if len(calls)==1:return first
        if failure=='quota':raise CloudCapacityError('PRIVATE_REMOTE_DATA')
        if failure=='invalid':raise ValueError('PRIVATE_PROMPT')
        return bad
    reviews=iter([review(assessment(1),assessment(2,'needs_context',missing='Essential condition missing.')),
                  review(assessment(3,'unsupported'))])
    monkeypatch.setattr(service,'draft',generate)
    monkeypatch.setattr(service,'judge',lambda *a:next(reviews))
    result,diagnostics=service.compose_answer('Question',[],{'E1':{}})
    assert len(calls)==2 and result['status']=='partial_answer'
    assert [c['id'] for c in result['verified_claims']]==[1]
    assert diagnostics['selected_round']==0 and diagnostics['rounds'][0]['draft']==first.model_dump()
    assert 'PRIVATE_' not in str(diagnostics)+str(result)
    assert 'UNREVIEWED_NOTE' not in str(result) and 'draft' not in result


def test_successful_repair_is_selected_and_both_rounds_are_retained(monkeypatch):
    service=ConversationService(SimpleNamespace(config={}))
    drafts=iter([draft(1),draft(2)])
    reviews=iter([review(assessment(1,'unsupported')),review(assessment(2))])
    monkeypatch.setattr(service,'draft',lambda *a:next(drafts))
    monkeypatch.setattr(service,'judge',lambda *a:next(reviews))
    result,diag=service.compose_answer('Question',[],{'E1':{}})
    assert result['status']=='answered' and diag['selected_round']==1 and len(diag['rounds'])==2
    assert result['verified_claims'][0]['id']==2


def test_no_repair_for_safe_but_incomplete_answer(monkeypatch):
    service=ConversationService(SimpleNamespace(config={}))
    calls=[]
    def generate(*a):calls.append(1);return draft(1)
    monkeypatch.setattr(service,'draft',generate)
    monkeypatch.setattr(service,'judge',lambda *a:review(assessment(1),complete=False))
    result,diag=service.compose_answer('Question',[],{'E1':{}})
    assert calls==[1] and result['status']=='partial_answer' and not result['repair_attempted']


def test_total_failure_still_propagates_capacity_error(monkeypatch):
    service=ConversationService(SimpleNamespace(config={}))
    calls=[]
    def generate(*a):
        calls.append(1)
        if len(calls)>1:raise CloudCapacityError('Quota unavailable')
        return draft(1)
    monkeypatch.setattr(service,'draft',generate)
    monkeypatch.setattr(service,'judge',lambda *a:review(assessment(1,'unsupported')))
    with pytest.raises(CloudCapacityError):service.compose_answer('Question',[],{'E1':{}})
    assert len(calls)==2
