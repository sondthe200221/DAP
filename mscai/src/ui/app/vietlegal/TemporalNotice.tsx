export type TemporalAssessment = {
  as_of: string; applicability_determined: boolean;
  observations: { code: string; note: string; date?: string | null; number?: string | null;
    evidence?: { source_url: string; article: string } | null }[];
};
export type TemporalContext = { as_of: string; review_cutoff?: string | null; beyond_review_cutoff: boolean; note: string; date_origin?: 'selected' | 'review_snapshot'; selection_policy?: string; ranking_changed?: boolean };
export function temporalExport(value?: TemporalAssessment) {
  if (!value) return "";
  return `\nĐối chiếu ngày tình huống: ${value.as_of}\n` + value.observations.map(item =>
    `- ${item.note}${item.date ? ` Mốc: ${item.date}.` : ""}${item.number ? ` Văn bản: ${item.number}.` : ""}`
    + (item.evidence ? ` ${item.evidence.article}: ${item.evidence.source_url}` : "")).join("\n") + "\n";
}
export default function TemporalNotice({ value }: { value?: TemporalAssessment }) {
  if (!value) return null;
  return <details style={{ margin:"12px 0", border:"1px solid #155e75", borderRadius:8, padding:12, color:"#cbd5e1", fontSize:12, lineHeight:1.7 }}>
    <summary style={{ cursor:"pointer", color:"#7dd3fc", fontWeight:600 }}>Đối chiếu ngày tình huống: {value.as_of} · chưa kết luận áp dụng</summary>
    <ul style={{ paddingLeft:20, marginBottom:0 }}>{value.observations.map((item,index) => <li key={index} style={{ marginBottom:8 }}>
      {item.note}{item.date && <> Mốc: <strong>{item.date}</strong>.</>}{item.number && <> Văn bản: {item.number}.</>}
      {item.evidence && <> <a href={item.evidence.source_url} target="_blank" rel="noopener noreferrer" style={{ color:"#7dd3fc" }}>{item.evidence.article} · chứng cứ ↗</a></>}
    </li>)}</ul>
  </details>;
}
