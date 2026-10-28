export type LegalRelation = {
  source_number: string; kind: string; note: string; effective_from?: string | null;
  source_publication_date?: string;
  evidence: { record_id: string; source_url: string; article: string };
};
export type LegalStatus = {
  review_status: string; effective_from?: string | null; checked_on?: string | null;
  note: string; date_scope: string; current_validity: string; relationship_status?: string;
  document_affected_by_repeal?: boolean; relations_in?: LegalRelation[];
};
export const RELATION_LABELS: Record<string, string> = {
  amends:"Sửa đổi", replaces:"Thay thế", repeals:"Quy định hết hiệu lực",
  repeals_with_transitional_exceptions:"Hết hiệu lực có ngoại lệ/chuyển tiếp", guides:"Hướng dẫn",
};
const LABELS: Record<string, string> = {
  replacement_provision:"Có quy định thay thế/hết hiệu lực · xem thời điểm và chuyển tiếp",
  amendment_provision:"Có sửa đổi · cần đọc cùng văn bản liên quan",
  guidance_linked:"Có văn bản hướng dẫn đã liên kết",
};
export function relationText(relation: LegalRelation) {
  return `${RELATION_LABELS[relation.kind] || "Văn bản liên quan"}: ${relation.source_number} · ${relation.evidence.article}`
    + (relation.source_publication_date ? ` · bản ngày ${relation.source_publication_date}` : "")
    + (relation.effective_from ? ` · mốc hiệu lực ${relation.effective_from}` : " · chưa xác định mốc áp dụng riêng");
}
export default function LegalStatusBadge({ status }: { status?: Pick<LegalStatus,"relationship_status"|"document_affected_by_repeal"|"relations_in"> }) {
  if (!status) return null;
  const kind = status.relationship_status || (status.document_affected_by_repeal ? "replacement_provision"
    : status.relations_in?.some(relation => relation.kind === "amends") ? "amendment_provision" : "");
  if (!LABELS[kind]) return null;
  const guidance = kind === "guidance_linked";
  return <p style={{ margin:"10px 0", padding:"7px 10px", borderRadius:6, border:`1px solid ${guidance ? "#155e75" : "#92400e"}`, background:guidance ? "#083344" : "#451a0333", color:guidance ? "#7dd3fc" : "#fcd34d", fontSize:12, lineHeight:1.6 }}>{LABELS[kind]}</p>;
}
