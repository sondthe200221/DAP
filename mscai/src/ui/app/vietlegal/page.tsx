"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import SourceWorkspace, {SourceTarget} from "./SourceWorkspace";
import "./source-workspace.css";
import OfficialPublications from "./OfficialPublications";
import LegalStatusBadge, { LegalStatus, relationText } from "./LegalStatusBadge";
import TemporalNotice, { TemporalAssessment, TemporalContext, temporalExport } from "./TemporalNotice";
import CorpusSearch from "./CorpusSearch";
import SupplementSearch from './SupplementSearch';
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
  metadata?: { content_scope?: string; topic_number?: number | string; subject_title_vi?: string; legal_status?: LegalStatus; temporal_assessment?: TemporalAssessment };
};

type CoverageArea = { key: string; label: string; status: string; available: boolean; record_count: number; note: string; source_subjects: string[] };

type Answer = { 
  answer: string; 
  status: string; 
  evidence: Record<string, Evidence>; 
  audit: { 
    l1?: { passed: boolean; cited?: string[]; invalid?: string[] }; 
    l2?: { status: string; warning?: string; confidence?: number | null; claims?: { claim: string; label: string; confidence: number | null }[] } 
  }; 
  timings_ms: Record<string, number>;
  coverage?: CoverageArea;
  temporal_context?: TemporalContext;
};

const SUGGESTIONS = [
  { label: "Quyền cổ đông phổ thông", query: "Cổ đông phổ thông của công ty cổ phần có quyền gì?" },
  { label: "Mức phạt vi phạm hợp đồng (Đ.301)", query: "Mức phạt vi phạm hợp đồng thương mại tối đa là bao nhiêu?" },
  { label: "Án lệ 44/2021/AL", query: "Nội dung và ý nghĩa của Án lệ 44/2021/AL?" },
  { label: "Hồ sơ thành lập công ty TNHH", query: "Hồ sơ đăng ký thành lập công ty TNHH gồm những gì?" },
  { label: "Miễn trách nhiệm do bất khả kháng", query: "Bên bán được miễn trách nhiệm giao hàng trễ trong trường hợp nào?" }
];

type HistoryEntry = { id: string; question: string; answer: Answer; date: string; asOf?: string; preferByDate?: boolean };
const HISTORY_KEY = "vietlegal.history.v1";
const STATUS_LABELS: Record<string, string> = {
  evidence_only: "Chế độ tra cứu: đang hiển thị đoạn nguồn, chưa có mô hình tổng hợp câu trả lời.",
  no_evidence: "Chưa tìm thấy căn cứ. Thử bỏ bộ lọc hoặc bổ sung số hiệu, nội dung cần tra cứu.",
  model_unavailable: "Mô hình trả lời chưa sẵn sàng. Bạn vẫn có thể đọc các nguồn bên dưới.",
  citation_blocked: "Câu trả lời có mã trích dẫn không hợp lệ đã bị ẩn. Hãy kiểm tra trực tiếp các nguồn.",
};
const STAGES: Record<string, string> = { scope: "Đã xác định phạm vi", retrieval: "Đã tra cứu nguồn — đang chuẩn bị kết quả", generation: "Đã chuẩn bị câu trả lời", audit: "Đã kiểm tra mã trích dẫn" };

export default function VietLegal() {
  const [searchMode,setSearchMode]=useState('situation');
  const [textSearchVisited,setTextSearchVisited]=useState(false);
  const [question, setQuestion] = useState("");
  const [kind, setKind] = useState("");
  const [asOf, setAsOf] = useState("");
  const [preferByDate, setPreferByDate] = useState(false);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [resultQuestion, setResultQuestion] = useState("");
  const [progress, setProgress] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState<string>("all"); // 'all' or specific evidence id
  const [runtime, setRuntime] = useState<{ searchable_record_count: number; generation_mode: string; scope: string[]; coverage?: CoverageArea[] } | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [notice, setNotice] = useState("");
  const [readerTarget,setReaderTarget]=useState<SourceTarget|null>(null);
  const readerSequence=useRef(0);
  const readerTrigger=useRef<HTMLElement|null>(null);
  const workspaceBackground=useRef<HTMLDivElement>(null);
  function openSource(recordId:string,trigger?:HTMLElement,anchor?:string,find?:string,useAnswerDate=true){
    if(trigger&&!trigger.closest('.source-workspace')){
      readerTrigger.current=trigger;
      requestAnimationFrame(()=>trigger.isConnected&&trigger.scrollIntoView({block:'center'}));
    }
    setReaderTarget({recordId,key:++readerSequence.current,anchor,find,asOf:useAnswerDate&&answer?.temporal_context?.date_origin==='selected'?answer.temporal_context.as_of:undefined});
  }
  function closeSource(){setReaderTarget(null);requestAnimationFrame(()=>readerTrigger.current?.isConnected&&readerTrigger.current.focus({preventScroll:true}));}
  const requestRef = useRef<AbortController | null>(null);

  useEffect(() => {
    try {
      const rows = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
      if (Array.isArray(rows)) setHistory(rows.filter(row => typeof row?.id === "string" && typeof row?.question === "string"
        && typeof row?.answer?.status === "string" && typeof row?.answer?.answer === "string"
        && row?.answer?.evidence && Object.values(row.answer.evidence).every((value: any) =>
          typeof value?.id === "string" && typeof value?.excerpt === "string" && typeof value?.article_title === "string"
          && typeof value?.law_name === "string")).slice(0, 20));
    } catch { setNotice("Không đọc được lịch sử trong trình duyệt."); }
    const controller = new AbortController();
    fetch("/backend-api/api/v1/legal/status", { signal: controller.signal }).then(async response => {
      if (response.ok) setRuntime(await response.json());
    }).catch(() => {});
    return () => { controller.abort(); requestRef.current?.abort(); };
  }, []);

  function saveHistory(rows: HistoryEntry[]) {
    setHistory(rows);
    try { localStorage.setItem(HISTORY_KEY, JSON.stringify(rows)); }
    catch { setNotice("Bộ nhớ trình duyệt đầy hoặc bị chặn; lịch sử mới chưa được lưu."); }
  }

  function outputText() {
    if (!answer) return "";
    return `# VietLegal — kết quả tra cứu\n\n${resultQuestion}\n\n${STATUS_LABELS[answer.status] || answer.status}\n\n`
      + (answer.temporal_context ? `${answer.temporal_context.date_origin === 'review_snapshot' ? 'Ngày đối chiếu của snapshot' : 'Ngày tình huống đã chọn'}: ${answer.temporal_context.as_of}\nMốc rà soát dữ liệu: ${answer.temporal_context.review_cutoff || 'chưa xác định'}\n${answer.temporal_context.note}\n\n` : "")
      + (answer.status === "answered" ? answer.answer + "\n\n" : "")
      + Object.entries(answer.evidence).map(([id, item]) => `## [${id}] ${item.article_title}\n${item.law_name}\n${item.source_url || ""}\n${item.metadata?.legal_status ? `\nHiệu lực: ${item.metadata.legal_status.note}\nMốc hiệu lực chung đã đối chiếu: ${item.metadata.legal_status.effective_from || 'chưa xác định / bản hợp nhất'}\n${(item.metadata.legal_status.relations_in || []).map(relation => `${relationText(relation)}\n${relation.evidence.source_url}\n${relation.note}`).join('\n\n')}\n` : ''}${temporalExport(item.metadata?.temporal_assessment)}\n${item.excerpt}`).join("\n\n");
  }

  async function copyResult() {
    try { await navigator.clipboard.writeText(outputText()); setNotice("Đã sao chép kết quả kèm nguồn."); }
    catch { setNotice("Trình duyệt không cho phép sao chép. Bạn có thể tải tệp kết quả."); }
  }

  function exportResult() {
    const url = URL.createObjectURL(new Blob([outputText()], { type: "text/markdown;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = "vietlegal-tra-cuu.md"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function submit(event?: FormEvent, customQuery?: string) {
    if (event) event.preventDefault();
    const queryText = customQuery || question;
    const requestDate = asOf;
    const requestPreference = preferByDate;
    if (!queryText.trim() || requestRef.current) return;
    const controller = new AbortController(); requestRef.current = controller;
    let resultReceived = false;
    setNotice(""); setReaderTarget(null);
    
    if (customQuery) setQuestion(queryText);
    setBusy(true); 
    setError(""); 
    setAnswer(null); 
    setProgress([]);
    setActiveTab("all");

    try {
      const response = await fetch("/backend-api/api/v1/legal/chat/stream", { 
        method: "POST", 
        signal: controller.signal,
        headers: { "Content-Type": "application/json" }, 
        body: JSON.stringify({ 
          message: queryText, 
          top_k: 5, 
          filters: kind ? { doc_type: kind } : {},
          as_of: requestDate || null,
          prefer_by_date: requestPreference
        }) 
      });

      if (!response.ok || !response.body) {
        setRuntime(null);
        throw new Error("Dịch vụ tra cứu chưa sẵn sàng. Hãy kiểm tra cửa sổ đang chạy ứng dụng và thử lại.");
      }
      if (!runtime) fetch('/backend-api/api/v1/legal/status').then(async response => {
        if (response.ok) setRuntime(await response.json());
      }).catch(() => {});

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
          if (type === "status") setProgress([STAGES[data.stage] || "Đang xử lý…"]);
          if (type === "result") {
            resultReceived = true;
            const answer: Answer = { answer: data.answer.status === "evidence_only" ? "" : data.answer.answer,
              status: data.answer.status, audit: data.answer.audit, timings_ms: data.answer.timings_ms, coverage: data.answer.coverage, temporal_context: data.answer.temporal_context,
              evidence: Object.fromEntries(Object.entries(data.answer.evidence as Record<string, Evidence>).map(([id, row]) => [id, {
              id: row.id, article_title: row.article_title, law_name: row.law_name, source_url: row.source_url,
              excerpt: row.excerpt, is_excerpt: row.is_excerpt, doc_type: row.doc_type,
              metadata: { content_scope: row.metadata?.content_scope, topic_number: row.metadata?.topic_number, subject_title_vi: row.metadata?.subject_title_vi, legal_status: row.metadata?.legal_status, temporal_assessment: row.metadata?.temporal_assessment },
            }])) };
            setAnswer(answer); setResultQuestion(queryText);
            saveHistory([{ id: crypto.randomUUID(), question: queryText, answer, asOf: requestDate, preferByDate: requestPreference, date: new Date().toISOString() }, ...history].slice(0, 20));
          }
          if (type === "error") throw new Error(data.message);
        }
        if (done) break;
      }
      if (!resultReceived) throw new Error("Kết nối kết thúc trước khi có kết quả. Vui lòng thử lại.");
    } catch (e) { 
      if (controller.signal.aborted) setNotice("Đã dừng chờ kết quả.");
      else if (e instanceof TypeError) { setRuntime(null); setError('Mất kết nối tới dịch vụ tra cứu. Hãy khởi động lại ứng dụng rồi bấm Thử lại.'); }
      else setError(e instanceof Error ? e.message : "Đã xảy ra lỗi trong quá trình tra cứu.");
    } finally { 
      requestRef.current = null;
      setBusy(false); 
    }
  }

  function getBadgeColor(lawName: string, title: string, topicNumber?: number | string, subjectTitle?: string) {
    if (subjectTitle) return { bg:'#172554',text:'#bfdbfe',border:'#3b82f6',label:subjectTitle };
    const text = (lawName + " " + title).toLowerCase();
    const topic=String(topicNumber ?? title.match(/Điều\s+(\d+)\./i)?.[1] ?? '');
    const topicLabels: Record<string,string> = { '1':'An ninh & xuất nhập cảnh','2':'Bảo hiểm','3':'Công nghệ & an toàn thông tin',
      '4':'Bổ trợ tư pháp','9':'Dân sự & bảo đảm nghĩa vụ','11':'Đất đai','12':'Doanh nghiệp & hợp tác xã','13':'Giáo dục','14':'Vận tải',
      '16':'Hình sự','17':'Kế toán & kiểm toán','18':'Khiếu nại & tố cáo','19':'Công nghệ & tiêu chuẩn',
      '20':'Lao động','21':'Môi trường & đa dạng sinh học','22':'Ngân hàng & ngoại hối','24':'Nông nghiệp',
      '26':'Hải quan & tài chính','27':'Tài nguyên','28':'Tài sản công','29':'Sở hữu trí tuệ','30':'Thi hành án','31':'Thống kê',
      '32':'Thông tin & xuất bản','33':'Thuế, phí & lệ phí','34':'Thương mại & cạnh tranh','37':'Tố tụng & trọng tài',
      '39':'Xử phạt hành chính & trật tự','41':'Quảng cáo & du lịch','43':'Kiến trúc','45':'Y tế & an toàn thực phẩm' };
    if (topicLabels[topic]) return { bg:'#172554',text:'#bfdbfe',border:'#3b82f6',label:topicLabels[topic] };
    if (text.includes('thuế') || text.includes('lệ phí') || /điều\s+33\./i.test(title)) {
      return { bg:'#172554', text:'#bfdbfe', border:'#3b82f6', label:'Thuế, phí & lệ phí' };
    }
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
        html { overflow-x: clip !important; }
        body { overflow: visible !important; }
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
        .vl-button { background:#1e293b; color:#cbd5e1; border:1px solid #475569; border-radius:7px; padding:7px 12px; cursor:pointer; font-size:12px; }
        button:disabled { opacity:.55; cursor:not-allowed !important; }
        .vl-source { scroll-margin-top:100px; }
        .vl-source:target { outline:2px solid #38bdf8; }
        @media(max-width:700px) { .vl-header { flex-wrap:wrap; gap:14px; } .vl-controls { flex-wrap:wrap; gap:12px; } .vl-source-header { flex-wrap:wrap; } .vl-source { padding:18px !important; } }
      `}} />

      <div className={readerTarget?"vl-app vl-app--reading":"vl-app"} style={{ minHeight: "100vh", background: "#0b0f17", color: "#f1f5f9", fontFamily: "Inter, system-ui, -apple-system, sans-serif", paddingBottom: 80 }}>
        <div ref={workspaceBackground}>
        {/* Header Bar */}
        <header style={{ borderBottom: "1px solid #1e293b", background: "#0f172a", padding: "16px 24px", position: "sticky", top: 0, zIndex: 100, backdropFilter: "blur(8px)" }}>
          <div className="vl-header" style={{ maxWidth: 1160, margin: "0 auto", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              <div style={{ width: 42, height: 42, borderRadius: 12, background: "linear-gradient(135deg, #10b981, #0284c7)", display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 0 15px rgba(16,185,129,0.3)" }}>
                <Scale size={24} color="#ffffff" />
              </div>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <h1 style={{ fontSize: 20, fontWeight: 800, letterSpacing: -0.5, margin: 0 }}>VietLegal AI</h1>
                  <span style={{ fontSize: 11, background: "#0284c7", color: "#fff", padding: "2px 8px", borderRadius: 12, fontWeight: 700 }}>TRA CỨU LOCAL</span>
                </div>
                <p style={{ fontSize: 12, color: "#94a3b8", margin: 0 }}>Pháp lý doanh nghiệp và các lĩnh vực liên quan</p>
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, color: "#10b981", background: "#064e3b40", padding: "6px 14px", borderRadius: 20, border: "1px solid #05966950" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#10b981", display: "inline-block", boxShadow: "0 0 8px #10b981" }}></span>
              <span style={{ fontWeight: 600 }}>{runtime ? `${runtime.searchable_record_count.toLocaleString("vi-VN")} nguồn có thể tra cứu` : "Chưa xác nhận kết nối dữ liệu"}</span>
            </div>
          </div>
        </header>

        {/* Main Content Area */}
        <main className="vl-query-main" style={{ maxWidth: 1160, margin: "0 auto", padding: "32px 20px" }}>
          <details style={{ marginBottom:18, color:'#94a3b8', fontSize:13 }}>
            <summary style={{ cursor:'pointer' }}>Lịch sử tra cứu ({history.length}) — lưu trên trình duyệt này</summary>
            <div style={{ display:'grid', gap:8, marginTop:12, maxHeight:230, overflowY:'auto' }}>
              {history.map(entry => <button className="vl-button" style={{ textAlign:'left' }} disabled={busy} key={entry.id} onClick={() => {
                setSearchMode('situation');setQuestion(entry.question); setAsOf(entry.asOf !== undefined ? entry.asOf : entry.answer.temporal_context?.date_origin === 'review_snapshot' ? '' : entry.answer.temporal_context?.as_of || ''); setPreferByDate(entry.preferByDate ?? false); setResultQuestion(entry.question); setAnswer(entry.answer); setActiveTab('all'); setError(''); setNotice('Đây là kết quả đã lưu; bấm Tra cứu để cập nhật theo dữ liệu hiện tại.'); setReaderTarget(null);
              }}>{entry.question}{entry.answer.temporal_context?.date_origin === 'review_snapshot' ? <span style={{ color:'#94a3b8' }}> · Snapshot {entry.answer.temporal_context.as_of}</span> : (entry.asOf || entry.answer.temporal_context?.as_of) && <span style={{ color:'#7dd3fc' }}> · Ngày tình huống: {entry.asOf || entry.answer.temporal_context?.as_of}</span>}</button>)}
              {history.length === 0 && <p>Chưa có lượt tra cứu. Tối đa 20 lượt gần nhất được lưu tại đây.</p>}
            </div>
            {history.length > 0 && <button className="vl-button" style={{ marginTop:10 }} disabled={busy} onClick={() => { saveHistory([]); setNotice('Đã xóa lịch sử trên trình duyệt này.'); }}>Xóa lịch sử</button>}
          </details>
          {runtime?.coverage && <details style={{ marginBottom:18, padding:16, border:'1px solid #334155', borderRadius:10, color:'#cbd5e1', fontSize:13 }}>
            <summary style={{ cursor:'pointer', fontWeight:600 }}>Độ phủ lĩnh vực: {runtime.coverage.filter(area => area.available).length} nhóm có nguồn · đang rà soát độ đầy đủ và hiệu lực</summary>
            <p style={{ color:'#94a3b8', lineHeight:1.7 }}>Có nguồn không có nghĩa mọi quy định đều đầy đủ hoặc còn hiệu lực. Một văn bản có thể hỗ trợ nhiều lĩnh vực; số lượng giữa các nhóm không cộng trực tiếp với nhau.</p>
            <div style={{ display:'grid', gridTemplateColumns:'repeat(auto-fit, minmax(240px,1fr))', gap:10, maxHeight:430, overflowY:'auto' }}>
              {runtime.coverage.map(area => <div key={area.key} style={{ background:'#111827', border:'1px solid #334155', borderRadius:8, padding:12 }}>
                <strong>{area.label}</strong>
                <p style={{ margin:'7px 0', color:area.available ? '#6ee7b7' : '#fcd34d' }}>{area.status === 'missing' ? 'Chưa có đề mục chuyên ngành' : area.status === 'partial' ? 'Nguồn một phần' : 'Có nguồn'}{area.available ? ` · ${area.record_count.toLocaleString('vi-VN')} bản ghi nền` : ''}</p>
                {area.note && <p style={{ margin:0, color:'#94a3b8', lineHeight:1.6 }}>{area.note}</p>}
              </div>)}
            </div>
          </details>}
          <p style={{marginBottom:16}}><a href="/vietlegal/documents" style={{color:'#6ee7b7'}}>Mở thư viện và đọc văn bản theo mục lục →</a></p>
          <OfficialPublications onRead={openSource} />
          <SupplementSearch />
          {/* Search Box Card */}
          <section style={{ background: "#111827", borderRadius: 16, border: "1px solid #1f2937", padding: "24px 28px", boxShadow: "0 10px 30px -10px rgba(0,0,0,0.5)" }}>
            <nav className="vl-search-modes" aria-label="Cách tra cứu"><button aria-pressed={searchMode==='situation'} onClick={()=>{setSearchMode('situation');setReaderTarget(null);}}>Hỏi tình huống pháp lý</button><button aria-pressed={searchMode==='text'} onClick={()=>{setTextSearchVisited(true);setSearchMode('text');setReaderTarget(null);}}>Tìm trong văn bản</button></nav>
            {textSearchVisited&&<div hidden={searchMode!=='text'}><CorpusSearch onOpen={(record,trigger,anchor,find)=>openSource(record,trigger,anchor,find,false)} onSearch={()=>setReaderTarget(null)}/></div>}
            <form hidden={searchMode!=='situation'} onSubmit={e => submit(e)}>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12 }}>
                <Search size={19} color="#38bdf8" />
                <label htmlFor="question" style={{ fontSize: 15, fontWeight: 700, color: "#f3f4f6" }}>
                  Nhập câu hỏi hoặc tình huống pháp lý cần tra cứu:
                </label>
              </div>

              <textarea
                id="question"
                maxLength={4000}
                value={question}
                onChange={e => setQuestion(e.target.value)}
                rows={answer ? 2 : 3}
                placeholder="Ví dụ: Mức phạt vi phạm hợp đồng thương mại được tính trên giá trị nào?"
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
                {[...SUGGESTIONS, ...(runtime?.scope.includes('labor') ? [{ label: 'Kỷ luật sa thải', query: 'Doanh nghiệp sa thải người lao động khi nào?' }] : [])].map((s, idx) => (
                  <button
                    type="button"
                    key={idx}
                    disabled={busy}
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

              <div style={{ marginTop:18, color:"#cbd5e1", fontSize:13 }}>
                <label htmlFor="as-of" style={{ marginRight:12 }}>Ngày của tình huống (tùy chọn)</label>
                <input id="as-of" type="date" disabled={busy} value={asOf} onInput={event => setAsOf(event.currentTarget.value)} onChange={event => setAsOf(event.target.value)} style={{ background:"#090d16", color:"#e5e7eb", colorScheme:"dark", border:"1px solid #475569", borderRadius:8, padding:8 }} />
                {asOf && <button type="button" className="vl-button" disabled={busy} style={{ marginLeft:10 }} onClick={() => setAsOf("")}>Bỏ ngày</button>}
                <label style={{ display:'block', marginTop:10 }}><input type="checkbox" checked={preferByDate} disabled={busy} onChange={event => setPreferByDate(event.target.checked)} /> Ưu tiên nguồn theo các mốc đã đối chiếu</label>
                <p style={{ color:"#94a3b8", lineHeight:1.6, marginBottom:0 }}>Để trống ngày sẽ dùng mốc rà soát snapshot khi ưu tiên nguồn. Giữ nguồn chưa rõ ngày và chuyển tiếp để kiểm tra; chưa tự kết luận luật áp dụng.</p>
              </div>
              {/* Controls */}
              <div className="vl-controls" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 20, paddingTop: 16, borderTop: "1px solid #1f2937" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <Layers size={16} color="#9ca3af" />
                  <select
                    aria-label="Lọc nguồn"
                    disabled={busy}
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
                    <option value="">Tất cả nguồn</option>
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
              <span role="status">{progress.join(" · ") || "Đang tìm các nguồn liên quan…"}</span>
              <button className="vl-button" onClick={() => requestRef.current?.abort()}>Dừng chờ</button>
            </div>
          )}

          {error && (
            <div style={{ marginTop: 20, padding: "16px 22px", background: "#450a0a", borderRadius: 12, border: "1px solid #991b1b", color: "#fca5a5", fontSize: 14, display: "flex", alignItems: "center", gap: 10 }}>
              <AlertTriangle size={20} color="#ef4444" />
              <span role="alert">{error}</span>
              <button className="vl-button" disabled={busy} onClick={() => submit()}>Thử lại</button>
            </div>
          )}

          {notice && <p role="status" style={{ color:'#fcd34d', fontSize:13 }}>{notice}</p>}

          {/* Results Display */}
          {answer && searchMode==='situation' && (
            <section style={{ marginTop: 32 }}>
              <div style={{ display:'flex', flexWrap:'wrap', gap:10, alignItems:'center', marginBottom:16 }}>
                <span style={{ flex:1, color:'#94a3b8', fontSize:13 }}>Kết quả cho: {resultQuestion}</span>
                <button className="vl-button" onClick={copyResult}>Sao chép kèm nguồn</button>
                <button className="vl-button" onClick={exportResult}>Tải kết quả</button>
              </div>
              {STATUS_LABELS[answer.status] && <div role="status" style={{ padding:16, marginBottom:18, border:'1px solid #475569', borderRadius:10, background:'#1e293b', color:'#cbd5e1', lineHeight:1.7 }}>{answer.status === 'no_evidence' ? answer.answer || STATUS_LABELS[answer.status] : STATUS_LABELS[answer.status]}</div>}
              {answer.temporal_context && <div style={{ padding:16, marginBottom:18, border:"1px solid #155e75", borderRadius:10, color:"#cbd5e1", lineHeight:1.7, fontSize:13 }}>
                <strong>{answer.temporal_context.date_origin === 'review_snapshot' ? 'Ngày đối chiếu snapshot' : 'Ngày tình huống'}: {answer.temporal_context.as_of}</strong>
                <p style={{ margin:'5px 0' }}>Mốc rà soát dữ liệu: {answer.temporal_context.review_cutoff || 'chưa xác định'}.</p>
                <p style={{ margin:"5px 0" }}>{answer.temporal_context.note}</p>
                {answer.temporal_context.beyond_review_cutoff && <p style={{ color:"#fcd34d", margin:"5px 0" }}>Ngày đã chọn sau mốc rà soát {answer.temporal_context.review_cutoff}; dữ liệu chưa kiểm tra đầy đủ thay đổi phát sinh sau mốc này.</p>}
              </div>}
              {answer.coverage?.status === 'partial' && <p style={{ color:'#fcd34d', fontSize:13, lineHeight:1.7 }}>Phạm vi nguồn {answer.coverage.label}: {answer.coverage.note}</p>}
              {answer.status === "out_of_scope" ? (
                <div style={{ padding: "24px 28px", background: "#18181b", borderRadius: 16, border: "1px solid #3f3f46", display: "flex", gap: 18, alignItems: "flex-start" }}>
                  <HelpCircle size={32} color="#f59e0b" style={{ flexShrink: 0, marginTop: 2 }} />
                  <div>
                    <h3 style={{ margin: "0 0 8px", fontSize: 17, fontWeight: 700, color: "#f4f4f5" }}>Câu hỏi ngoài phạm vi nghiệp vụ</h3>
                    <p style={{ margin: 0, fontSize: 14.5, color: "#a1a1aa", lineHeight: 1.7 }}>
                      {answer.answer || 'Vui lòng bổ sung tình huống pháp lý liên quan đến doanh nghiệp. Bạn có thể xem các nhóm nguồn trong mục Độ phủ lĩnh vực.'}
                    </p>
                  </div>
                </div>
              ) : (
                <div>
                  {/* Results Top Bar & View Mode Toggle */}
                  {evidenceEntries.length > 0 && <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 14, background: "#111827", padding: "14px 20px", borderRadius: 12, border: "1px solid #1f2937" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                      <BookOpen size={24} color="#38bdf8" />
                      <div>
                        <h2 style={{ fontSize: 17, fontWeight: 800, margin: 0, color: "#f9fafb" }}>
                          {evidenceEntries.length} nguồn tìm được — cần đối chiếu với tình huống
                        </h2>
                        <span style={{ fontSize: 12, color: "#9ca3af" }}>
                          Thời gian xử lý: <b style={{ color: "#38bdf8" }}>{typeof answer.timings_ms?.total === 'number' ? `${(answer.timings_ms.total / 1000).toFixed(2)} giây` : "Chưa có số đo"}</b>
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
                  </div>}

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
                          Câu trả lời tổng hợp có dẫn nguồn
                        </h3>
                      </div>
                      <div style={{ fontSize: 15.5, lineHeight: 1.85, color: "#f8fafc", whiteSpace: "pre-wrap" }}>
                        {answer.answer.split(/(\[E\d+\])/g).map((part,index) => /^\[E\d+\]$/.test(part) && answer.evidence[part.slice(1,-1)]
                          ? <a key={index} href={`/vietlegal/documents?record=${encodeURIComponent(answer.evidence[part.slice(1,-1)].id)}`} target="_blank" rel="noopener noreferrer" onClick={event=>{if(!event.ctrlKey&&!event.metaKey&&!event.shiftKey&&!event.altKey){event.preventDefault();openSource(answer.evidence[part.slice(1,-1)].id,event.currentTarget);}}} title="Đọc và kiểm tra nguồn ngay tại đây" style={{ color:'#38bdf8' }}>{part}</a> : <span key={index}>{part}</span>)}
                      </div>
                    </div>
                  )}

                  {/* Evidence Cards: Trải rộng toàn trang, chữ to rõ ràng, không bị ô cuộn nhỏ gò bó */}
                  <div style={{ display: "grid", gap: 24 }}>
                    {displayedEntries.map(([id, item], index) => {
                      const badge = getBadgeColor(item.law_name, item.article_title, item.metadata?.topic_number, item.metadata?.subject_title_vi);
                      return (
                        <article 
                          id={`source-${id}`}
                          className="vl-source"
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
                          <div className="vl-source-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 16, borderBottom: "1px solid #1f2937", paddingBottom: 14 }}>
                            <div>
                              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
                                <span style={{ fontSize: 12, fontWeight: 700, padding: "3px 10px", borderRadius: 6, background: badge.bg, color: badge.text, border: `1px solid ${badge.border}` }}>
                                  {badge.label}
                                </span>
                                <span style={{ fontSize: 13, color: "#9ca3af", fontWeight: 700 }}>
                                  Căn cứ #{index + 1} • Mã trích dẫn <button className="vl-citation" aria-controls="source-workspace" onClick={event=>openSource(item.id,event.currentTarget)} title="Đọc và kiểm tra nguồn">[{id}]</button>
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

                          <p><button className="vl-button vl-read-source" aria-controls="source-workspace" aria-expanded={readerTarget?.recordId===item.id} onClick={event=>openSource(item.id,event.currentTarget)}>Đọc và kiểm tra nguồn →</button></p>
                          <LegalStatusBadge status={item.metadata?.legal_status} />
                          <TemporalNotice value={item.metadata?.temporal_assessment} />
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
                                {" "}[...Bấm Đọc và kiểm tra nguồn để xem toàn bộ mục đã nhập...]
                              </span>
                            )}
                          </div>
                          {item.metadata?.legal_status && <div style={{ marginTop:12, padding:12, border:'1px solid #665323', borderRadius:8, color:'#fcd34d', fontSize:12, lineHeight:1.7 }}>
                            <strong>Hiệu lực và lịch sử văn bản</strong>
                            <p style={{ margin:'4px 0' }}>{item.metadata.legal_status.note}</p>
                            {item.metadata.legal_status.effective_from && <p style={{ margin:'4px 0' }}>Mốc hiệu lực chung đã đối chiếu: {item.metadata.legal_status.effective_from}. Cần đọc quy định riêng và chuyển tiếp.</p>}
                            {item.metadata.legal_status.date_scope === 'consolidation_has_no_independent_effective_date' && <p style={{ margin:'4px 0' }}>Bản hợp nhất không có ngày hiệu lực độc lập; ngày hợp nhất không phải ngày bắt đầu áp dụng mọi điều.</p>}
                            {(item.metadata.legal_status.relations_in || []).map((relation, index) => <p key={index} style={{ margin:'4px 0' }}>
                              <a href={relation.evidence.source_url} target="_blank" rel="noopener noreferrer" style={{ color:'#7dd3fc' }}>{relationText(relation)}</a>. {relation.note}
                            </p>)}
                          </div>}
                          {item.metadata?.content_scope === 'published_precedent_excerpt_only' && <p style={{ color:'#fcd34d', fontSize:12 }}>Đây là phần nội dung được chọn làm án lệ, không phải toàn văn bản án nguồn.</p>}
                        </article>
                      );
                    })}
                  </div>

                  {/* Bottom Footer Notice */}
                  {evidenceEntries.length > 0 && <div style={{ marginTop: 32, padding: "16px 22px", background: "#111827", borderRadius: 12, border: "1px dashed #374151", display: "flex", alignItems: "center", gap: 12, fontSize: 13, color: "#9ca3af" }}>
                    <ShieldCheck size={20} color="#10b981" style={{ flexShrink: 0 }} />
                    <span>
                      {answer.audit?.l1?.passed ? 'Mã trích dẫn khớp với nguồn trong lượt tra cứu này. ' : 'Chưa xác nhận được mã trích dẫn của câu trả lời. '}
                      Mã trích dẫn hợp lệ không chứng minh kết luận đúng hoặc văn bản còn hiệu lực. Hãy đối chiếu nguồn trước khi áp dụng.
                    </span>
                  </div>}
                </div>
              )}
            </section>
          )}
        </main>
        </div>
        {readerTarget&&<SourceWorkspace target={readerTarget} evidence={Object.entries(answer?.evidence||{}).map(([label,item])=>({label,recordId:item.id,title:item.article_title}))} background={workspaceBackground} onOpen={openSource} onClose={closeSource}/>}
      </div>
    </>
  );
}
