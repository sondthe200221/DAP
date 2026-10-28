"""Reproducible engineering acceptance for the dated legal-data release.

This gate does not certify exhaustive coverage or legal applicability.
"""
from collections import Counter
from hashlib import sha256
import argparse
import json
import re
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from vietlegal.api import load_snapshot
from vietlegal.cpu_dense import hash_file,snapshot_hash
from vietlegal.pipeline import eligible_evidence
from vietlegal.supplements import load_supplements
from vietlegal.temporal import assess_temporal,temporal_context
from vietlegal.law_identities import read_identities
from scripts.audit_legal_data import audit
from vietlegal.domains import DOMAINS,fold
ROOT=Path(__file__).resolve().parents[1]

def run():
    rows,cfg,manifest=load_snapshot()
    checks=[]
    def require(name,condition,details=None):
        checks.append({'check':name,'passed':bool(condition),'details':details})
        if not condition:raise ValueError('Release gate failed: '+name)
    require('original_dataset_hash',manifest['records_sha256']=='4250d11dda2f5a6355a24a7275203d769ebfb30335678e9e10fd890721c6acd4')
    require('original_dataset_retained',len(rows[:67382])==67382 and len({r['id'] for r in rows})==len(rows))
    require('main_and_eligible_counts',len(rows)==70428 and sum(map(eligible_evidence,rows))==70417)
    retired=[r for r in rows if r.get('metadata',{}).get('retrieval_status')=='superseded_extraction']
    by={r['id']:r for r in rows}
    require('two_extraction_repairs_preserve_originals',len(retired)==2 and all(
        not eligible_evidence(r) and by[r['metadata']['corrected_record_id']]['metadata']['source_correction']['original_content_sha256']==sha256(r['content'].encode()).hexdigest() for r in retired))
    supp,pubs,_=load_supplements(cfg,rows)
    counts=Counter(r['metadata']['content_kind'] for r in supp)
    require('separate_supplement_index',len(supp)==1746 and len(pubs)==39 and not ({r['id'] for r in supp}&by.keys()),dict(counts))
    require('supplement_parent_links',all(parent in by and eligible_evidence(by[parent]) for r in supp for parent in r['metadata'].get('parent_article_ids',[])))
    require('original_files_read',all(p['all_pinned_files_read'] for p in pubs))
    curated=[r for r in rows if r.get('metadata',{}).get('edition_info') and eligible_evidence(r)]
    editions={r['law_id']:r for r in curated}
    require('edition_page_identity_and_dates',len(curated)==3042 and len(editions)==39)
    require('no_false_applicability_certification',all(r['metadata']['legal_status']['current_validity']=='not_fully_verified' for r in curated))
    future=[number for number,r in editions.items() if any(o['code']=='edition_component_after' for o in assess_temporal(r,temporal_context('2026-10-28'))['observations'])]
    require('future_components_explicit',len(future)==7,future)
    notes=cfg['data_quality']['provision_source_notes']
    for r in rows:
        h=r.get('metadata',{}).get('provision_history')
        if not h:continue
        note=r['metadata']['source_note_text']
        for claim in ([h['primary_date_claim']] if h['primary_date_claim'] else [])+h['change_date_claims']:
            if note[claim['start']:claim['end']]!=claim['anchor']:raise ValueError('Broken source note offset')
    require('source_note_offsets_bound',notes['source_notes']==65531 and notes['independently_verified']==0,notes)
    inventory=audit(rows,read_identities(ROOT/'official/law_identities.json'),'2026-10-28')
    matched=sum(bool(r['publication_matches']) for a in inventory['areas'] for r in a['foundation_checklist'])
    require('bounded_foundation_inventory',len(inventory['areas'])==38 and matched==77,{'domains':38,'matched_checklist_titles':matched,'exhaustive':False})
    domain_inventory=[]
    labels={r['id']:fold(r.get('law_name','')+' '+r.get('metadata',{}).get('subject_title_vi','')) for r in rows if r.get('doc_type')=='law'}
    for domain in DOMAINS:
        groups={}
        for row in rows:
            m=row.get('metadata',{})
            if row.get('doc_type')!='law' or not eligible_evidence(row):continue
            named=any(fold(term) in labels[row['id']] for term in domain.terms+domain.required_subjects)
            subject_ok=not domain.required_subjects or any(fold(term) in labels[row['id']] for term in domain.required_subjects)
            if m.get('enterprise_domain')!=domain.key and not named and not (m.get('topic_number') in domain.topics and subject_ok):continue
            key=(row['law_id'],m.get('publication_date'),row['source'])
            if key not in groups:
                title=fold(row['law_name'])
                groups[key]={'number':row['law_id'],'publication_date':key[1],'source_url':row['source_url'],
                    'guidance_candidate':bool(re.search(r'/(?:NĐ-CP|TT-[\w-]+)$',row['law_id'])),
                    'sanctions_candidate':'xu phat' in title,'basis':'source_topic_subject_or_explicit_domain_or_literal_title_match_only',
                    'legal_completeness_verified':False}
        domain_inventory.append({'domain':domain.key,'label':domain.label,
            'guidance_candidates':sum(g['guidance_candidate'] for g in groups.values()),
            'sanctions_candidates':sum(g['sanctions_candidate'] for g in groups.values()),
            'publications':list(groups.values()),'complete':False})
    index=Path(cfg['retrieval']['cpu_dense']['index_path'])
    im=json.loads((index/'index_manifest.json').read_text(encoding='utf-8'))
    require('semantic_snapshot_binding',im['snapshot_sha256']==snapshot_hash(rows) and im['eligible_records']==70417 and im['inactive_prefix_passages']==73)
    require('semantic_file_hashes',all(hash_file(index/name)==digest for name,digest in im['files'].items()),{'passages':im['passages'],'training_performed':im['training_performed']})
    # Verify all pinned originals again, independently of the text loaders.
    cached={hash_file(p):p for p in (ROOT/'data/official').rglob('*') if p.suffix in {'.pdf','.docx'}}
    expected_files={file['sha256'] for publication in pubs for file in publication['files']}
    require('all_pinned_original_binaries_rechecked',bool(expected_files) and expected_files<=cached.keys(),
        {'unique_files':len(expected_files),'missing_hashes':sorted(expected_files-cached.keys())})
    return {'as_of':'2026-10-28','engineering_snapshot_gate':'passed','checks':checks,
        'legal_completeness_certified':False,'current_validity_certified':False,
        'limitations':['77 foundation titles are a bounded acquisition checklist, not all enterprise law.',
            'Original Phapdien notes are claims, not independently verified historical text.',
            'Supplement sections are not unique fillable forms; PDF notes remain inline.',
            'Local rules, treaties, sector-specific updates and independent legal review remain ongoing work.'],
        'original_binary_cache_files_rechecked':len(expected_files),'domain_guidance_sanctions_inventory':domain_inventory}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args();result=run()
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'gate':result['engineering_snapshot_gate'],'checks':len(result['checks']),
        'original_files':result['original_binary_cache_files_rechecked'],'report':str(args.report)}))
