"""Conservative, visible date preferences; never remove unknown or transitional sources."""
import re
from .temporal import assess_temporal

def prefer_sources(rows,top_k,context,explicit=False):
    graded=[]
    for index,row in enumerate(rows):
        assessment=assess_temporal(row,context);codes={f['code'] for f in assessment['observations']}
        late={'general_date_not_reached','publication_after_date','source_note_revision_after',
              'source_note_start_after','edition_component_after','provision_not_started'}
        replaced={'repeals_by_date','replaces_by_date','repeals_with_transitional_exceptions_by_date'}
        if codes & (late|replaced):priority=2;reason=sorted(codes & (late|replaced))
        elif ('general_date_reached' in codes or 'edition_components_reached' in codes) and not codes & {
                'amends_by_date','consolidation_amendment_by_date','provision_conditional','provision_clause_not_started'}:
            priority=0;reason=['reviewed_dates_reached_not_current_validity_certification']
        else:priority=1;reason=['unknown_or_partial_dates_kept_for_review']
        row={**row,'metadata':{**row.get('metadata',{}),'temporal_assessment':assessment,
            'source_preference':{'priority':priority,'reasons':reason,'applicability_certified':False}}}
        graded.append((priority,index,row))
    # A reached date does not establish legal validity. Do not promote an
    # unrelated reviewed source above a semantically stronger unknown source.
    ordered=graded if explicit else sorted(graded,key=lambda value:(value[0]==2,value[1]))
    if not explicit:
        # Prefer a newer dated edition only for the same family AND article,
        # within the same evidence tier. Never promote an unrelated article by date.
        groups={}
        for pos,(priority,_,row) in enumerate(ordered):
            edition=row.get('metadata',{}).get('edition_info')
            if edition:groups.setdefault((priority,edition['family_id'],row.get('article')),[]).append(pos)
        for positions in groups.values():
            values=sorted((ordered[p] for p in positions),key=lambda value:value[2]['metadata']['edition_info']['publication_date'],reverse=True)
            for pos,value in zip(positions,values):ordered[pos]=value
    selected=[r for _,_,r in ordered[:top_k]]
    changed=[r['id'] for r in selected]!=[r['id'] for r in rows[:top_k]]
    context.update(ranking_changed=changed,selection_policy='explicit_source_preserved' if explicit else 'prefer_evidenced_temporal_fit',
                   candidate_count=len(rows),unknown_sources_excluded=False,applicability_certified=False)
    for row in selected:row['metadata']['temporal_assessment']['ranking_changed']=changed
    return selected
