"""Choose source-checked claims without treating incomplete coverage as a veto."""

POLICY_VERSION='claim_dependencies_v2'


def publication_decision(draft,review):
    """A supported claim may be published only with all its essential context."""
    claims={c.id:c for c in draft.claims}
    assessments={a.claim_id:a for a in review.claims}
    withheld={}
    for claim in draft.claims:
        a=assessments.get(claim.id)
        if a is None:
            withheld[claim.id]='Nhận định này chưa được kiểm chứng.'
        elif a.label!='supported':
            withheld[claim.id]=a.missing_context.strip() or a.reason.strip() or 'Chưa có đoạn nguồn xác nhận nhận định này.'
        elif a.missing_context.strip():
            withheld[claim.id]='Điều kiện thiết yếu còn thiếu: '+a.missing_context.strip()
        elif claim.id in a.depends_on_claim_ids or not set(a.depends_on_claim_ids)<=set(claims):
            withheld[claim.id]='Bộ kiểm chứng chưa xác định hợp lệ các nhận định phải đi kèm ý này.'
    # Compute dependency closure; an exception withheld later in draft order must
    # also withhold every statement whose meaning depends on that exception.
    while True:
        changed=False
        for claim in draft.claims:
            if claim.id in withheld:continue
            missing=[i for i in assessments[claim.id].depends_on_claim_ids if i in withheld]
            if missing:
                withheld[claim.id]='Ý này cần đi kèm ý '+', '.join(map(str,missing))+' để giữ đủ điều kiện/ngoại lệ; các ý đó chưa được xác nhận.'
                changed=True
        if not changed:break
    published=[c.id for c in draft.claims if c.id not in withheld]
    complete=bool(published) and not withheld and review.answer_complete and not review.critical_missing
    return {'policy_version':POLICY_VERSION,'answer_complete':bool(complete),
            'published_claim_ids':published,
            'withheld_claims':[{'claim_id':c.id,'reason':withheld[c.id]} for c in draft.claims if c.id in withheld],
            'coverage_missing':review.critical_missing}


def render_reviewed_answer(draft,review):
    decision=publication_decision(draft,review)
    accepted=set(decision['published_claim_ids'])
    assessments={a.claim_id:a for a in review.claims}
    # Print only citations actually accepted by the source check, not every
    # citation the draft happened to attach to the sentence.
    answer='\n\n'.join(c.text+' '+' '.join('['+i+']' for i in assessments[c.id].source_ids)
                         for c in draft.claims if c.id in accepted)
    if decision['answer_complete']:return 'answered',answer,accepted
    limits=list(dict.fromkeys(review.critical_missing+[r['reason'] for r in decision['withheld_claims']]))
    if accepted:
        answer+='\n\nGiới hạn của phần trả lời: '+('; '.join(limits) or 'Các nguồn hiện có chưa bao quát toàn bộ câu hỏi.')
        return 'partial_answer',answer,accepted
    answer='Chưa thể công bố câu trả lời tổng hợp từ các nguồn đã tìm được.'
    answer+='\nLý do: '+('; '.join(limits) or 'Chưa có nhận định nào được xác nhận đủ nguồn và điều kiện để trình bày.')
    return 'needs_evidence',answer,accepted
