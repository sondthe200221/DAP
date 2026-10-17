"use client";

import { FormEvent, useState } from "react";

type Evidence = { id: string; article_title: string; law_name: string; source_url?: string; excerpt: string; is_excerpt: boolean };
type Answer = { answer: string; status: string; evidence: Record<string, Evidence>; audit: { l1?: { passed: boolean }; l2?: { status: string; warning?: string; claims?: { claim: string; label: string; confidence: number | null }[] } }; timings_ms: Record<string, number> };
const labels: Record<string, string> = { evidence_only: "Đoạn trích nguồn", answered: "Câu trả lời có trích dẫn", out_of_scope: "Ngoài phạm vi", no_evidence: "Chưa tìm thấy căn cứ", citation_blocked: "Trích dẫn không hợp lệ — đã chặn", model_unavailable: "Mô hình local chưa sẵn sàng" };

export default function VietLegal() {
  const [question, setQuestion] = useState("");
  const [kind, setKind] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [progress, setProgress] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setAnswer(null); setProgress([]);
    try {
      const response = await fetch("/backend-api/api/v1/legal/chat/stream", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: question, top_k: 5, filters: kind ? { doc_type: kind } : {} }) });
      if (!response.ok || !response.body) throw new Error(`Không kết nối được backend (${response.status}).`);
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary;
        while ((boundary = buffer.indexOf("\n\n")) >= 0) {
          const block = buffer.slice(0, boundary); buffer = buffer.slice(boundary + 2);
          const type = block.split("\n").find(x => x.startsWith("event: "))?.slice(7);
          const raw = block.split("\n").filter(x => x.startsWith("data: ")).map(x => x.slice(6)).join("\n");
          if (!raw) continue; const data = JSON.parse(raw);
          if (type === "status") setProgress(old => [...old, `${data.stage}: ${data.elapsed_ms ?? 0} ms`]);
          if (type === "result") setAnswer(data.answer);
          if (type === "error") throw new Error(data.message);
        }
        if (done) break;
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Không xử lý được câu hỏi."); }
    finally { setBusy(false); }
  }
  return <main style={{ maxWidth: 1120, margin: "0 auto", padding: "48px 24px", color: "#e7edf4", minHeight: "100vh", background: "#101820" }}>
    <p style={{ color: "#68d5b5", letterSpacing: 3 }}>VIETLEGAL / TRA CỨU LOCAL</p>
    <h1 style={{ fontSize: 38, margin: "12px 0" }}>Đọc căn cứ. Hiểu rõ nguồn.</h1>
    <p>Doanh nghiệp, thương mại và án lệ từ hai bộ dữ liệu đã cung cấp.</p>
    <form onSubmit={submit} style={{ marginTop: 28, display: "grid", gap: 12 }}>
      <label htmlFor="question">Nội dung cần tra cứu</label>
      <textarea id="question" value={question} maxLength={4000} onChange={e => setQuestion(e.target.value)} required rows={4} placeholder="Mức phạt vi phạm hợp đồng thương mại được quy định thế nào?" style={{ background: "#1b2936", color: "white", border: "1px solid #577080", borderRadius: 12, padding: 18, font: "inherit" }} />
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
        <select aria-label="Loại tài liệu" value={kind} onChange={e => setKind(e.target.value)} style={{ color: "#101820", padding: 10 }}>
          <option value="">Tất cả nguồn</option>
          <option value="law">Điều pháp điển</option>
          <option value="precedent">Dữ liệu gắn nhãn án lệ</option>
          <option value="judgment">Bản án</option>
        </select>
        <button disabled={busy || !question.trim()} style={{ background: "#68d5b5", color: "#101820", padding: "10px 24px", borderRadius: 8, fontWeight: 700 }}>{busy ? "Đang tra cứu…" : "Tra cứu căn cứ"}</button>
      </div>
    </form>
    <p role="status" style={{ color: "#a7b9c8" }}>{progress.join(" · ")}</p>
    {error && <p role="alert" style={{ color: "#ffb4a9" }}>{error}</p>}
    {answer && <section aria-live="polite" style={{ marginTop: 30 }}>
      <h2>{labels[answer.status] || answer.status}</h2>
      <p style={{ whiteSpace: "pre-wrap", lineHeight: 1.8 }}>{answer.answer}</p>
      <p style={{ color: "#d7bf8a" }}>{answer.audit.l2?.warning || (answer.audit.l2 ? `NLI: ${answer.audit.l2.status}` : "Chưa có đánh giá hỗ trợ ngữ nghĩa.")}</p>
      {answer.audit.l2?.claims?.map((c, i) => <p key={i}>{c.label} {c.confidence == null ? "" : `${(100 * c.confidence).toFixed(1)}%`} — {c.claim}</p>)}
      <h2>Nguồn tìm được</h2>
      <div style={{ display: "grid", gap: 14 }}>{Object.entries(answer.evidence).map(([id, item]) => <article key={id} style={{ padding: 20, border: "1px solid #405462", borderRadius: 12, background: "#182430" }}>
        <h3>[{id}] {item.article_title}</h3><p style={{ color: "#a7b9c8" }}>{item.law_name}</p>
        <p style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>{item.excerpt}{item.is_excerpt ? " […]" : ""}</p>
        {item.source_url && /^https?:\/\//.test(item.source_url) && <a href={item.source_url} target="_blank" rel="noreferrer" style={{ color: "#68d5b5" }}>Mở văn bản nguồn ↗</a>}
      </article>)}</div>
      <p style={{ color: "#a7b9c8", marginTop: 24 }}>Đây là tra cứu trên bản chụp dữ liệu. Kết quả chưa xác nhận hiệu lực hiện tại của văn bản; nhãn án lệ cần đối chiếu nguồn chính thức.</p>
    </section>}
  </main>;
}
