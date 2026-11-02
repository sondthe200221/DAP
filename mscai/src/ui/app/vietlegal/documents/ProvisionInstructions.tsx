"use client";

export type ProvisionAnnotation={
 id:string;record_id:string;start:number;end:number;action:string;action_label:string;claimed_scope:string;
 effective_from:string;amending_number:string;amending_article:string;citation:string;
 publication_number:string;publication_date:string;content_sha256:string;
 evidence:{record_id:string;text:string;source_url:string|null;footnote_label:string;content_sha256:string};
 amending_reference:{document_id:string;record_id:string}|null;
};
const labels:Record<string,string>={amended:'Sửa đổi, bổ sung',added:'Bổ sung',repealed:'Bãi bỏ',phrase_replaced:'Thay cụm từ'};

export default function ProvisionInstruction({annotation:a,documentId,asOf,onCompare}:{annotation:ProvisionAnnotation;documentId:string;asOf:string;onCompare:()=>void}){
 const comparable=/^\d{4}-\d{2}-\d{2}$/.test(asOf);
 const future=comparable&&a.effective_from>asOf;
 const timing=!comparable?'Chưa chọn ngày đối chiếu mốc':future?'Chưa tới mốc ghi trong chú thích':'Đã tới mốc ghi trong chú thích; cần xem điều kiện áp dụng';
 return <details id={'change-'+a.id} className={'provision-instruction instruction-'+a.action}>
  <summary>
   <span className="instruction-kind">{a.action_label||labels[a.action]||'Chỉ dẫn thay đổi'} · {a.claimed_scope}</span>
   <span>{a.amending_number} · mốc {a.effective_from}</span>
   <small className={future?'instruction-future':''}>{timing}</small>
  </summary>
  <div className="instruction-detail">
   <p><strong>Theo chú thích bản công bố</strong> {a.publication_number}, ngày {a.publication_date}. Nhãn gắn tại đoạn có chú thích; chưa xác minh độc lập toàn bộ phạm vi tác động hoặc hiệu lực.</p>
   <p>Điều khoản được dẫn: <strong>{a.citation}</strong>.</p>
   <blockquote>{a.evidence.text}</blockquote>
   <p>{a.evidence.source_url&&<a href={a.evidence.source_url} target="_blank" rel="noopener noreferrer">Đối chiếu bản công bố gốc ↗</a>}</p>
   <p><a href={`/vietlegal/documents?document=${documentId}&record=${encodeURIComponent(a.record_id)}#change-${a.id}`} target="_blank" rel="noopener noreferrer">Liên kết tới chỉ dẫn này ↗</a></p>
   {a.amending_reference?<p><a href={`/vietlegal/documents?document=${a.amending_reference.document_id}&record=${encodeURIComponent(a.amending_reference.record_id)}`} target="_blank" rel="noopener noreferrer">Đọc điều khoản tác động · {a.amending_article} ↗</a></p>:<p className="reader-muted">Chưa có một nguồn đọc duy nhất cho điều khoản tác động trong thư viện. Hãy đối chiếu số hiệu và điều khoản trên bản gốc.</p>}
   <button onClick={onCompare}>Chọn bản để so sánh mục này</button>
   <details className="instruction-proof"><summary>Thông tin đối chiếu nguồn</summary><p>{a.evidence.footnote_label} · Mã lưu trữ {a.evidence.record_id}</p><p>Mã đối chiếu chú thích: {a.evidence.content_sha256}</p><p>Mã đối chiếu mục được gắn: {a.content_sha256}</p></details>
  </div>
 </details>;
}
