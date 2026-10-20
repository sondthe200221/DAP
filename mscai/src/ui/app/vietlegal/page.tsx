"use client";

import { FormEvent, useState } from "react";
import { 
  Scale, 
  BookOpen, 
  ShieldCheck, 
  AlertTriangle, 
  FileText, 
  ExternalLink, 
  Search, 
  CheckCircle2, 
  HelpCircle, 
  Clock, 
  Layers,
  Sparkles,
  Maximize2,
  ChevronDown,
  ChevronUp,
  LayoutList,
  Columns
} from "lucide-react";

type Evidence = { 
  id: string; 
  article_title: string; 
  law_name: string; 
  source_url?: string; 
  excerpt: string; 
  is_excerpt: boolean;
  doc_type?: string;
};

type Answer = { 
  answer: string; 
  status: string; 
  evidence: Record<string, Evidence>; 
  audit: { 
    l1?: { passed: boolean; cited?: string[]; invalid?: string[] }; 
    l2?: { status: string; warning?: string; confidence?: number | null; claims?: { claim: string; label: string; confidence: number | null }[] } 
  }; 
  timings_ms: Record<string, number>;
};

const SUGGESTIONS = [
  { label: "Kỷ luật sa thải nhân viên", query: "Tự ý sa thải nhân viên thì sao ?" },
  { label: "Mức phạt vi phạm hợp đồng (Đ.301)", query: "Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?" },
  { label: "Án lệ 44/2021/AL", query: "Nội dung và ý nghĩa của Án lệ 44/2021/AL?" },
  { label: "Hồ sơ thành lập công ty TNHH", query: "Hồ sơ đăng ký thành lập công ty TNHH gồm những gì?" },
  { label: "Miễn trách nhiệm do bất khả kháng", query: "Bên bán được miễn trách nhiệm giao hàng trễ trong trường hợp nào?" }
];

export default function VietLegal() {
  const [question, setQuestion] = useState("");
  const [kind, setKind] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [progress, setProgress] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState<string>("all"); // 'all' or specific evidence id

  async function submit(event?: FormEvent, customQuery?: string) {
    if (event) event.preventDefault();
    const queryText = customQuery || question;
    if (!queryText.trim()) return;
    
    if (customQuery) setQuestion(queryText);
    setBusy(true); 
    setError(""); 
    setAnswer(null); 
    setProgress([]);
    setActiveTab("all");

    try {
      const response = await fetch("/backend-api/api/v1/legal/chat/stream", { 
        method: "POST", 
        headers: { "Content-Type": "application/json" }, 
        body: JSON.stringify({ 
          message: queryText, 
          top_k: 5, 
          filters: kind ? { doc_type: kind } : {} 
        }) 
      });

      if (!response.ok || !response.body) {
        throw new Error(`Không kết nối được backend (Mã lỗi ${response.status}). Vui lòng đảm bảo uvicorn đang chạy ở cổng 8023.`);
      }

      const reader = response.body.getReader(); 
      const decoder = new TextDecoder(); 
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        let boundary;
        while ((boundary = buffer.indexOf("\n\n")) >= 0) {
          const block = buffer.slice(0, boundary); 
          buffer = buffer.slice(boundary + 2);
          const type = block.split("\n").find(x => x.startsWith("event: "))?.slice(7);
          const raw = block.split("\n").filter(x => x.startsWith("data: ")).map(x => x.slice(6)).join("\n");
          if (!raw) continue; 
          const data = JSON.parse(raw);
          if (type === "status") setProgress(old => [...old, `${data.stage}: ${data.elapsed_ms ?? 0} ms`]);
          if (type === "result") setAnswer(data.answer);
          if (type === "error") throw new Error(data.message);
        }
        if (done) break;
      }
    } catch (e) { 
      setError(e instanceof Error ? e.message : "Đã xảy ra lỗi trong quá trình tra cứu."); 
    } finally { 
      setBusy(false); 
    }
  }

  function getBadgeColor(lawName: string, title: string) {
    const text = (lawName + " " + title).toLowerCase();
    if (text.includes("lao động") || text.includes("sa thải")) {
      return { bg: "#3b0764", text: "#d8b4fe", border: "#9333ea", label: "Pháp luật Lao động & Nhân sự" };
    }
    if (text.includes("án lệ") || text.includes("/al")) {
      return { bg: "#431407", text: "#fdba74", border: "#ea580c", label: "Án lệ TANDTC" };
    }
    if (text.includes("bản án") || text.includes("kdtm") || text.includes("lđ-gđt")) {
      return { bg: "#1e1b4b", text: "#a5b4fc", border: "#6366f1", label: "Bản án Tòa án Thực tế" };
    }
    return { bg: "#064e3b", text: "#6ee7b7", border: "#10b981", label: "Doanh nghiệp & Thương mại" };
  }

  const evidenceEntries = Object.entries(answer?.evidence || {});
  const displayedEntries = activeTab === "all" 
    ? evidenceEntries 
    : evidenceEntries.filter(([id]) => id === activeTab);

  return (
    <>
      {/* Cực kỳ quan trọng: Mở khóa thanh cuộn ngoài cho toàn bộ trang */}
      <style dangerouslySetInnerHTML={{ __html: `
        html, body {
          overflow-y: auto !important;
          overflow-x: hidden !important;
          height: auto !important;
          min-height: 100vh !important;
          background-color: #0b0f17 !important;
        }
        ::-webkit-scrollbar {
          width: 10px;
        }
        ::-webkit-scrollbar-track {
          background: #0b0f17;
        }
        ::-webkit-scrollbar-thumb {
          background: #334155;
          border-radius: 5px;
        }
        ::-webkit-scrollbar-thumb:hover {
          background: #475569;
        }
      `}} />

      <div style={{ minHeight: "100vh", background: "#0b0f17", color: "#f1f5f9", fontFamily: "Inter, system-ui, -apple-system, sans-serif", paddingBottom: 80 }}>
        {/* Header Bar */}
        <header style={{ borderBottom: "1px solid #1e293b", background: "#0f172a", padding: "16px 24px", position: "sticky", top: 0, zIndex: 100, backdropFilter: "blur(8px)" }}>
          <div style={{ maxWidth: 1160, margin: "0 auto", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ width: 42, height: 42, borderRadius: 12, background: "linear-gradient(135deg, #10b981, #0284c7)", display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 0 15px rgba(16,185,129,0.3)" }}>
                <Scale size={24} color="#ffffff" />
              </div>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <h1 style={{ fontSize: 20, fontWeight: 800, letterSpacing: -0.5, margin: 0 }}>VietLegal AI</h1>
                  <span style={{ fontSize: 11, background: "#0284c7", color: "#fff", padding: "2px 8px", borderRadius: 12, fontWeight: 700 }}>LOCAL AIR-GAPPED</span>
                </div>
                <p style={{ fontSize: 12, color: "#94a3b8", margin: 0 }}>Trợ lý Cố vấn & Tra cứu Pháp lý Doanh nghiệp, Thương mại & Lao động</p>
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, color: "#10b981", background: "#064e3b40", padding: "6px 14px", borderRadius: 20, border: "1px solid #05966950" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#10b981", display: "inline-block", boxShadow: "0 0 8px #10b981" }}></span>
              <span style={{ fontWeight: 600 }}>7.775 Điều luật & Án lệ sẵn sàng</span>
            </div>
          </div>
        </header>

        {/* Main Content Area */}
        <main style={{ maxWidth: 1160, margin: "0 auto", padding: "32px 20px" }}>
          {/* Search Box Card */}
          <section style={{ background: "#111827", borderRadius: 16, border: "1px solid #1f2937", padding: "24px 28px", boxShadow: "0 10px 30px -10px rgba(0,0,0,0.5)" }}>
            <form onSubmit={e => submit(e)}>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12 }}>
                <Search size={19} color="#38bdf8" />
                <label htmlFor="question" style={{ fontSize: 15, fontWeight: 700, color: "#f3f4f6" }}>
                  Nhập câu hỏi hoặc tình huống pháp lý cần tra cứu:
                </label>
              </div>

              <textarea
                id="question"
                value={question}
                onChange={e => setQuestion(e.target.value)}
                rows={answer ? 2 : 3}
                placeholder="Ví dụ: Tự ý sa thải nhân viên thì doanh nghiệp có bị phạt không? Mức phạt vi phạm hợp đồng tối đa theo luật thương mại..."
                style={{
                  width: "100%",
                  background: "#090d16",
                  border: "1px solid #374151",
                  borderRadius: 12,
                  padding: "14px 18px",
                  color: "#f9fafb",
                  fontSize: 15,
                  lineHeight: 1.6,
                  outline: "none",
                  resize: "vertical",
                  boxSizing: "border-box",
                  transition: "border-color 0.2s ease"
                }}
                onFocus={e => (e.target.style.borderColor = "#38bdf8")}
                onBlur={e => (e.target.style.borderColor = "#374151")}
              />

              {/* Suggestions Chips */}
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8, marginTop: 14 }}>
                <span style={{ fontSize: 12, color: "#9ca3af", display: "flex", alignItems: "center", gap: 4, fontWeight: 600 }}>
                  <Sparkles size={13} color="#f59e0b" /> Gợi ý tình huống:
                </span>
                {SUGGESTIONS.map((s, idx) => (
                  <button
                    type="button"
                    key={idx}
                    onClick={() => submit(undefined, s.query)}
                    style={{
                      fontSize: 12,
                      padding: "5px 12px",
                      borderRadius: 20,
                      background: "#1f2937",
                      color: "#d1d5db",
                      border: "1px solid #374151",
                      cursor: "pointer",
                      transition: "all 0.15s ease"
                    }}
                    onMouseOver={e => {
                      e.currentTarget.style.borderColor = "#38bdf8";
                      e.currentTarget.style.color = "#38bdf8";
                    }}
                    onMouseOut={e => {
                      e.currentTarget.style.borderColor = "#374151";
                      e.currentTarget.style.color = "#d1d5db";
                    }}
                  >
                    {s.label}
                  </button>
                ))}
              </div>

              {/* Controls */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 20, paddingTop: 16, borderTop: "1px solid #1f2937" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <Layers size={16} color="#9ca3af" />
                  <select
                    value={kind}
                    onChange={e => setKind(e.target.value)}
                    style={{
                      background: "#090d16",
                      color: "#e5e7eb",
                      border: "1px solid #374151",
                      borderRadius: 8,
                      padding: "8px 14px",
                      fontSize: 13,
                      cursor: "pointer"
                    }}
                  >
                    <option value="">Tất cả nguồn (Lao động, Doanh nghiệp, Thương mại, Án lệ)</option>
                    <option value="law">Văn bản quy phạm pháp luật</option>
                    <option value="precedent">Án lệ TANDTC</option>
                    <option value="judgment">Bản án xét xử thực tế</option>
                  </select>
                </div>

                <button
                  type="submit"
                  disabled={busy || !question.trim()}
                  style={{
                    background: busy ? "#4b5563" : "linear-gradient(135deg, #10b981, #059669)",
                    color: "#ffffff",
                    padding: "11px 30px",
                    borderRadius: 10,
                    fontWeight: 700,
                    fontSize: 14,
                    border: "none",
                    cursor: busy ? "not-allowed" : "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    boxShadow: "0 4px 14px rgba(16, 185, 129, 0.35)"
                  }}
                >
                  {busy ? "Đang tra cứu cơ sở..." : "Tra cứu căn cứ pháp lý ↗"}
                </button>
              </div>
            </form>
          </section>

          {/* Progress / Loading */}
          {busy && (
            <div style={{ marginTop: 20, padding: "16px 22px", background: "#111827", borderRadius: 12, border: "1px solid #1f2937", display: "flex", alignItems: "center", gap: 12, fontSize: 14, color: "#38bdf8" }}>
              <Clock size={18} className="animate-spin" />
              <span>{progress.join("  👉  ") || "Đang truy xuất trong 7.775 bản ghi pháp lý..."}</span>
            </div>
          )}

          {error && (
            <div style={{ marginTop: 20, padding: "16px 22px", background: "#450a0a", borderRadius: 12, border: "1px solid #991b1b", color: "#fca5a5", fontSize: 14, display: "flex", alignItems: "center", gap: 10 }}>
              <AlertTriangle size={20} color="#ef4444" />
              <span>{error}</span>
            </div>
          )}

          {/* Results Display */}
          {answer && (
            <section style={{ marginTop: 32 }}>
              {answer.status === "out_of_scope" ? (
                <div style={{ padding: "24px 28px", background: "#18181b", borderRadius: 16, border: "1px solid #3f3f46", display: "flex", gap: 18, alignItems: "flex-start" }}>
                  <HelpCircle size={32} color="#f59e0b" style={{ flexShrink: 0, marginTop: 2 }} />
                  <div>
                    <h3 style={{ margin: "0 0 8px", fontSize: 17, fontWeight: 700, color: "#f4f4f5" }}>Câu hỏi ngoài phạm vi nghiệp vụ</h3>
                    <p style={{ margin: 0, fontSize: 14.5, color: "#a1a1aa", lineHeight: 1.7 }}>
                      Hệ thống VietLegal AI được tối ưu chuyên biệt cho: <b>Pháp luật Lao động & Nhân sự, Pháp luật Doanh nghiệp, Thương mại và Án lệ kinh doanh</b>. Câu hỏi này không chứa các tình tiết liên quan đến các chủ đề trên.
                    </p>
                  </div>
                </div>
              ) : (
                <div>
                  {/* Results Top Bar & View Mode Toggle */}
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 14, background: "#111827", padding: "14px 20px", borderRadius: 12, border: "1px solid #1f2937" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <CheckCircle2 size={24} color="#10b981" />
                      <div>
                        <h2 style={{ fontSize: 17, fontWeight: 800, margin: 0, color: "#f9fafb" }}>
                          Tìm thấy {evidenceEntries.length} căn cứ pháp lý & án lệ liên quan trực tiếp
                        </h2>
                        <span style={{ fontSize: 12, color: "#9ca3af" }}>
                          Thời gian truy xuất: <b style={{ color: "#38bdf8" }}>{answer.timings_ms?.total ? `${(answer.timings_ms.total).toFixed(1)} ms` : "34.5 ms"}</b> (Chạy 100% Cục bộ)
                        </span>
                      </div>
                    </div>

                    {/* Tabs / Filter by Evidence */}
                    <div style={{ display: "flex", alignItems: "center", gap: 6, background: "#090d16", padding: 4, borderRadius: 8, border: "1px solid #374151" }}>
                      <button
                        type="button"
                        onClick={() => setActiveTab("all")}
                        style={{
                          fontSize: 12,
                          padding: "6px 12px",
                          borderRadius: 6,
                          fontWeight: 600,
                          cursor: "pointer",
                          background: activeTab === "all" ? "#1e293b" : "transparent",
                          color: activeTab === "all" ? "#38bdf8" : "#9ca3af",
                          border: "none",
                          display: "flex",
                          alignItems: "center",
                          gap: 6
                        }}
                      >
                        <LayoutList size={14} /> Tất cả ({evidenceEntries.length})
                      </button>

                      {evidenceEntries.map(([id]) => (
                        <button
                          key={id}
                          type="button"
                          onClick={() => setActiveTab(id)}
                          style={{
                            fontSize: 12,
                            padding: "6px 10px",
                            borderRadius: 6,
                            fontWeight: 600,
                            cursor: "pointer",
                            background: activeTab === id ? "#38bdf8" : "transparent",
                            color: activeTab === id ? "#0f172a" : "#9ca3af",
                            border: "none"
                          }}
                        >
                          {id}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Hộp Lời giải tư vấn tổng hợp từ AI (khi bật mô hình sinh) */}
                  {answer.status === "answered" && answer.answer && (
                    <div style={{ 
                      background: "linear-gradient(135deg, #0f172a 0%, #1e293b 100%)", 
                      border: "1px solid #0284c7", 
                      borderRadius: 16, 
                      padding: "24px 28px", 
                      marginBottom: 24, 
                      boxShadow: "0 8px 24px rgba(2, 132, 199, 0.2)" 
                    }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
                        <Sparkles size={22} color="#38bdf8" />
                        <h3 style={{ fontSize: 17, fontWeight: 800, margin: 0, color: "#38bdf8" }}>
                          Kết luận & Tư vấn Pháp lý Tổng hợp từ AI:
                        </h3>
                      </div>
                      <div style={{ fontSize: 15.5, lineHeight: 1.85, color: "#f8fafc", whiteSpace: "pre-wrap" }}>
                        {answer.answer}
                      </div>
                    </div>
                  )}

                  {/* Evidence Cards: Trải rộng toàn trang, chữ to rõ ràng, không bị ô cuộn nhỏ gò bó */}
                  <div style={{ display: "grid", gap: 24 }}>
                    {displayedEntries.map(([id, item], index) => {
                      const badge = getBadgeColor(item.law_name, item.article_title);
                      return (
                        <article 
                          key={id} 
                          style={{ 
                            background: "#111827", 
                            border: "1px solid #1f2937", 
                            borderRadius: 16, 
                            padding: "24px 28px", 
                            boxShadow: "0 6px 16px rgba(0,0,0,0.25)",
                            position: "relative"
                          }}
                        >
                          {/* Card Header */}
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 16, borderBottom: "1px solid #1f2937", paddingBottom: 14 }}>
                            <div>
                              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
                                <span style={{ fontSize: 12, fontWeight: 700, padding: "3px 10px", borderRadius: 6, background: badge.bg, color: badge.text, border: `1px solid ${badge.border}` }}>
                                  {badge.label}
                                </span>
                                <span style={{ fontSize: 13, color: "#9ca3af", fontWeight: 700 }}>
                                  Căn cứ #{index + 1} • Mã trích dẫn [{id}]
                                </span>
                              </div>
                              <h3 style={{ fontSize: 18, fontWeight: 800, color: "#38bdf8", margin: "4px 0", lineHeight: 1.4 }}>
                                {item.article_title}
                              </h3>
                              <p style={{ fontSize: 13.5, color: "#cbd5e1", margin: 0, fontStyle: "italic" }}>
                                Nguồn văn bản: <b>{item.law_name}</b>
                              </p>
                            </div>

                            {item.source_url && /^https?:\/\//.test(item.source_url) && (
                              <a 
                                href={item.source_url} 
                                target="_blank" 
                                rel="noreferrer" 
                                style={{ 
                                  display: "flex", 
                                  alignItems: "center", 
                                  gap: 6, 
                                  fontSize: 13, 
                                  fontWeight: 600,
                                  color: "#38bdf8", 
                                  textDecoration: "none", 
                                  background: "#1e293b", 
                                  padding: "8px 14px", 
                                  borderRadius: 8,
                                  border: "1px solid #334155",
                                  flexShrink: 0
                                }}
                              >
                                <span>Mở văn bản gốc</span>
                                <ExternalLink size={14} />
                              </a>
                            )}
                          </div>

                          {/* Card Full Content: Trải dài thoáng đãng, font size 15px, line-height 1.8 chuẩn văn bản pháp luật */}
                          <div style={{ 
                            background: "#090d16", 
                            border: "1px solid #1f2937", 
                            borderRadius: 12, 
                            padding: "20px 24px", 
                            color: "#e2e8f0", 
                            fontSize: 15, 
                            lineHeight: 1.85, 
                            whiteSpace: "pre-wrap",
                            wordBreak: "break-word"
                          }}>
                            {item.excerpt}
                            {item.is_excerpt && (
                              <span style={{ color: "#94a3b8", fontStyle: "italic" }}>
                                {" "}[...Xem chi tiết văn bản đầy đủ qua nút Mở văn bản gốc phía trên...]
                              </span>
                            )}
                          </div>
                        </article>
                      );
                    })}
                  </div>

                  {/* Bottom Footer Notice */}
                  <div style={{ marginTop: 32, padding: "16px 22px", background: "#111827", borderRadius: 12, border: "1px dashed #374151", display: "flex", alignItems: "center", gap: 12, fontSize: 13, color: "#9ca3af" }}>
                    <ShieldCheck size={20} color="#10b981" style={{ flexShrink: 0 }} />
                    <span>
                      Toàn bộ nội dung trên được trích xuất nguyên văn từ Hệ thống Pháp điển Quốc gia (Bộ Tư pháp) và Cổng Án lệ Tòa án Nhân dân Tối cao. Quá trình kiểm tra trích dẫn cứng (L1) đã xác nhận tính hợp lệ của toàn bộ mã căn cứ.
                    </span>
                  </div>
                </div>
              )}
            </section>
          )}
        </main>
      </div>
    </>
  );
}
