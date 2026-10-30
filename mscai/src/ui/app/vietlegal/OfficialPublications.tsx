"use client";

import { useEffect, useState } from "react";
import LegalStatusBadge from "./LegalStatusBadge";

type Publication = {
  id: string; number: string; title: string; publication_date: string; source_url: string;
  article_count: number; kind: string; effective_from: string | null; note: string; relationship_status?: string; sample_record_id?:string;
  edition_info?: { components: { number: string; effective_from: string }[]; family_id: string };
  supplement_counts?: Record<string,number>;
  attachments: { url: string; sha256: string; format: string; part: number }[];
};
const fold = (value: string) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
const date = (value: string) => value.split("-").reverse().join("/");

export default function OfficialPublications({onRead}:{onRead?:(recordId:string,trigger?:HTMLElement)=>void}) {
  const [reviewAsOf,setReviewAsOf]=useState('2026-10-28');
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<Publication[] | null>(null);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!open || rows) return;
    const controller = new AbortController();
    setError("");
    fetch("/backend-api/api/v1/legal/publications", { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error();
      const value = await response.json();
      if (!Array.isArray(value.publications)) throw new Error();
      setReviewAsOf(value.review_as_of);setRows(value.publications);
    }).catch(cause => { if (cause.name !== "AbortError") setError("Chưa tải được danh mục nguồn. Vui lòng thử lại."); });
    return () => controller.abort();
  }, [open, rows, attempt]);
  const filtered = (rows || []).filter(row => (!kind || row.kind === kind) && fold(`${row.number} ${row.title}`).includes(fold(query.trim())));

  return <details onToggle={event => { if (event.target === event.currentTarget) setOpen(event.currentTarget.open); }} style={{ marginBottom:18, padding:16, border:"1px solid #334155", borderRadius:10, color:"#cbd5e1", fontSize:13 }}>
    <summary style={{ cursor:"pointer", fontWeight:600 }}>Văn bản gốc và phụ lục/biểu mẫu{rows ? ` · ${rows.length} bản công bố` : ""}</summary>
    <p style={{ color:"#94a3b8", lineHeight:1.7 }}>Danh mục bản công bố chính thức và các phiên bản theo ngày. Phụ lục, biểu mẫu và chú thích có mục tra cứu riêng bên dưới; mở tệp gốc để dùng đúng bố cục. Ngày văn bản không xác nhận toàn bộ nội dung còn hiệu lực.</p>
    {error ? <div role="alert">{error} <button className="vl-button" onClick={() => setAttempt(value => value + 1)}>Thử lại</button></div>
      : !rows ? <p role="status">Đang tải danh mục nguồn…</p> : <>
        <div style={{ display:"flex", gap:10, flexWrap:"wrap", marginBottom:12 }}>
          <input aria-label="Tìm văn bản gốc theo tên hoặc số hiệu" value={query} onChange={event => setQuery(event.target.value)} placeholder="Tìm số hiệu, dữ liệu, việc làm…" style={{ flex:"1 1 220px", padding:10, color:"#f1f5f9", background:"#090d16", border:"1px solid #475569", borderRadius:8 }} />
          <select aria-label="Loại văn bản trong danh mục gốc" value={kind} onChange={event => setKind(event.target.value)} style={{ padding:10, background:"#090d16", color:"#f1f5f9", border:"1px solid #475569", borderRadius:8 }}>
            <option value="">Tất cả loại văn bản</option><option value="decree">Nghị định</option><option value="other">Luật, bản hợp nhất và văn bản khác</option>
          </select>
        </div>
        <p role="status" style={{ color:"#94a3b8" }}>{filtered.length} bản công bố phù hợp</p>
        <div style={{ display:"grid", gap:12, maxHeight:480, overflowY:"auto", paddingRight:5 }}>
          {filtered.map(row => <article key={row.id} style={{ background:"#111827", border:"1px solid #334155", borderRadius:8, padding:14 }}>
            <strong style={{ color:"#e2e8f0" }}>{row.number} · {row.title}</strong>
            <LegalStatusBadge status={row} />
            {row.edition_info?.components.some(component=>component.effective_from>reviewAsOf)&&<p style={{color:'#fcd34d',lineHeight:1.7}}>Lời dẫn có thành phần với mốc sau ngày rà soát {date(reviewAsOf)}; cần đối chiếu từng phần.</p>}
            <p style={{ color:"#94a3b8", margin:"8px 0", lineHeight:1.6 }}>Ngày văn bản: {date(row.publication_date)} · {row.article_count} điều đã nhập<br />Mốc hiệu lực chung: {row.effective_from ? date(row.effective_from) : row.number.includes("VBHN") ? "bản hợp nhất không có mốc độc lập" : "chưa đối chiếu"}</p>
            <details style={{ marginBottom:10, lineHeight:1.7 }}>
              <summary style={{ color:"#fcd34d", cursor:"pointer" }}>Lưu ý hiệu lực và chuyển tiếp</summary>
              <p>{row.note}</p>
            </details>
            {!!row.edition_info?.components.length&&<details style={{marginBottom:10,lineHeight:1.7}}><summary style={{cursor:'pointer',color:'#7dd3fc'}}>Thành phần hợp nhất theo lời dẫn</summary><ul style={{paddingLeft:20}}>{row.edition_info.components.map((component,index)=><li key={index}>{component.number} · mốc {component.effective_from}</li>)}</ul></details>}
            {row.supplement_counts&&<p style={{color:'#94a3b8',lineHeight:1.7}}>Đã trích: {row.supplement_counts.form||0} mục biểu mẫu, {row.supplement_counts.annex||0} mục phụ lục, {row.supplement_counts.editorial_note||0} chú thích; các mục lục/phần dẫn được lưu riêng.</p>}
            <div style={{ display:"flex", flexWrap:"wrap", gap:12, lineHeight:1.8 }}>
              {row.sample_record_id&&(onRead?<button className="vl-button" onClick={event=>onRead(row.sample_record_id!,event.currentTarget)}>Đọc và kiểm tra nguồn →</button>:<a href={`/vietlegal/documents?record=${encodeURIComponent(row.sample_record_id)}`} style={{color:'#6ee7b7'}}>Đọc trong thư viện →</a>)}
              <a href={row.source_url} target="_blank" rel="noopener noreferrer" style={{ color:"#7dd3fc" }}>Trang Công báo ↗</a>
              {row.attachments.map(file => <a key={`${file.part}-${file.sha256}`} href={file.url} target="_blank" rel="noopener noreferrer" style={{ color:"#6ee7b7" }}>Mở bản gốc {file.format.toUpperCase()}{row.attachments.length > 1 ? ` · phần ${file.part}` : ""} ↗</a>)}
            </div>
          </article>)}
          {filtered.length === 0 && <p>Không tìm thấy trong danh mục này. Thử tên khác hoặc bỏ bộ lọc.</p>}
        </div>
      </>}
  </details>;
}
