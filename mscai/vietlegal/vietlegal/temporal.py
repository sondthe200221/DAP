"""Compare selected dates with evidenced metadata, without certifying applicability."""
from datetime import date
import re


def checked_date(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):return None
    try:return date.fromisoformat(value).isoformat()
    except ValueError:return None


def temporal_context(as_of,review_cutoff=None):
    selected=checked_date(as_of)
    cutoff=checked_date(review_cutoff) if review_cutoff else None
    if selected is None or review_cutoff and cutoff is None:raise ValueError('Expected an ISO calendar date')
    return {'as_of':selected,'review_cutoff':cutoff,
            'beyond_review_cutoff':bool(cutoff and selected>cutoff),
            'mode':'evidenced_metadata_comparison_only','ranking_changed':False,
            'note':'Đối chiếu ngày và quan hệ đã có chứng cứ; chưa xác định đầy đủ hiệu lực từng điều, chuyển tiếp hoặc pháp luật áp dụng cho hồ sơ. Thứ tự tìm kiếm chưa được điều chỉnh theo ngày.'}


def assess_temporal(row,context):
    selected=context['as_of'];status=row.get('metadata',{}).get('legal_status') or {}
    facts=[]
    def add(code,note,when=None,number=None,evidence=None):
        facts.append({'code':code,'note':note,'date':when,'number':number,'evidence':evidence})
    if row.get('doc_type')!='law':
        add('non_statutory_source','Ngày tình huống không tự xác định giá trị áp dụng của bản án hoặc án lệ; cần đọc phạm vi và diễn biến vụ việc.')
    else:
        published=checked_date(status.get('publication_date') or row.get('metadata',{}).get('publication_date'))
        if published and published>selected:
            add('publication_after_date','Bản công bố/lập sau ngày đã chọn. Với bản hợp nhất hoặc quy định hồi tố, cần đối chiếu văn bản và điều khoản gốc; không suy ra toàn bộ nội dung chưa áp dụng.',published)
        start=checked_date(status.get('effective_from'))
        if start:
            add('general_date_not_reached' if start>selected else 'general_date_reached',
                'Chưa tới mốc hiệu lực chung đã đối chiếu; cần kiểm tra quy định có mốc riêng.' if start>selected else
                'Đã tới mốc hiệu lực chung được đối chiếu; điều này chưa chứng minh từng điều áp dụng hoặc văn bản còn hiệu lực đầy đủ.',
                start,evidence=status.get('date_evidence'))
        elif 'VBHN' in str(row.get('law_id')):
            add('consolidation_no_independent_date','Bản hợp nhất không có mốc hiệu lực độc lập; phải đọc mốc của các văn bản cấu thành.')
        else:
            add('general_date_unknown','Chưa có mốc hiệu lực chung được đối chiếu cho nguồn này.')
        for relation in status.get('relations_in',[]):
            when=checked_date(relation.get('effective_from'));kind=relation['kind']
            timing='unknown' if not when else 'after' if when>selected else 'by_date'
            label={'amends':'sửa đổi','guides':'hướng dẫn','repeals':'quy định hết hiệu lực',
                   'replaces':'thay thế','repeals_with_transitional_exceptions':'hết hiệu lực có ngoại lệ/chuyển tiếp'}.get(kind,'liên quan')
            note=(f'Có văn bản {label} với mốc sau ngày đã chọn; không dùng quan hệ này để suy ra tình trạng của nguồn tại ngày trước đó.' if timing=='after' else
                  f'Có văn bản {label} với mốc không muộn hơn ngày đã chọn; cần đối chiếu điều bị tác động và chuyển tiếp.' if timing=='by_date' else
                  f'Có quan hệ {label} nhưng chưa xác định mốc áp dụng riêng.')
            add(f'{kind}_{timing}',note,when,relation['source_number'],relation.get('evidence'))
        for caution in status.get('version_cautions',[]):
            when=checked_date(caution.get('effective_from'))
            add('consolidation_amendment_unknown' if not when else 'consolidation_amendment_after' if when>selected else 'consolidation_amendment_by_date',
                'Bản hợp nhất chưa tích hợp sửa đổi được liên kết nhưng chưa có mốc hợp lệ để đối chiếu.' if not when else
                'Bản hợp nhất chưa tích hợp sửa đổi với mốc sau ngày đã chọn; cần đọc bản gốc và quy định chuyển tiếp.' if when>selected else
                'Bản hợp nhất chưa tích hợp sửa đổi với mốc không muộn hơn ngày đã chọn; cần đọc cùng điều khoản sửa đổi.',
                when,caution['amending_number'],caution.get('evidence'))
        for caution in status.get('applicability_notes',[]):
            add('article_specific_dates_require_review','Nguồn có mốc áp dụng riêng theo điều/đối tượng; chưa tự phân loại hồ sơ. '+caution['note'],evidence=caution.get('evidence'))
        history=row.get('metadata',{}).get('provision_history') or {}
        primary=history.get('primary_date_claim')
        if primary:
            add('source_note_start_after' if primary['date']>selected else 'source_note_start_reached',
                'Mốc của điều được trích từ ghi chú Pháp điển; chưa đối chiếu độc lập với bản công bố gốc.',
                primary['date'],primary['number'],{'source_url':history['source_url'],'article':row.get('article'),'anchor':primary['anchor']})
        for change in history.get('change_date_claims',[]):
            add('source_note_revision_after' if change['date']>selected else 'source_note_revision_by_date',
                'Ghi chú Pháp điển nêu sửa đổi/phiên bản sau ngày đã chọn; nội dung lịch sử trước sửa đổi chưa được dựng lại.' if change['date']>selected else
                'Ghi chú Pháp điển nêu văn bản thay đổi có mốc không muộn hơn ngày đã chọn; cần đọc đúng phần bị tác động. Chưa đối chiếu độc lập.',
                change['date'],change['number'],{'source_url':history['source_url'],'article':row.get('article'),'anchor':change['anchor']})
        edition=row.get('metadata',{}).get('edition_info') or {}
        components=edition.get('components',[])
        for component in components:
            if component['effective_from']>selected:
                add('edition_component_after','Lời dẫn bản hợp nhất có thành phần với mốc sau ngày đối chiếu; chưa coi toàn bộ bản hợp nhất đã áp dụng tại ngày này.',
                    component['effective_from'],component['number'],{'source_url':row.get('source_url'),'article':'Lời dẫn bản hợp nhất','anchor':component['anchor']})
        if components and edition.get('component_date_parse_complete') and all(c['effective_from']<=selected for c in components):
            add('edition_components_reached','Đã tới các mốc thành phần trích được từ lời dẫn; chưa xác minh đầy đủ hiệu lực, chuyển tiếp hoặc sửa đổi ngoài bản này.')
        for rule in row.get('metadata',{}).get('provision_date_rules',[]):
            when=rule.get('not_before')
            code=('provision_conditional' if not when else 'provision_not_started' if when>selected and rule['scope']=='whole_article' else
                  'provision_clause_not_started' if when>selected else 'provision_date_reached')
            add(code,rule['note'],when,rule['number'],rule['evidence'])
    if context['beyond_review_cutoff']:
        add('beyond_review_cutoff','Ngày đã chọn sau mốc rà soát dữ liệu; chưa kiểm tra đầy đủ các văn bản phát sinh sau đó.',context['review_cutoff'])
    return {'as_of':selected,'current_validity':'not_fully_verified','observations':facts,
            'applicability_determined':False,'ranking_changed':False}
