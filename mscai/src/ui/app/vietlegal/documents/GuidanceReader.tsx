"use client";
import {useEffect,useRef,useState} from 'react';

type Toc={record_id:string;title:string};
type Doc={id:string;number:string;title:string;publication_date:string|null;source_url?:string|null;toc:Toc[]};
type Ref={document_id:string;record_id:string;corrected_from?:string|null};
type Proof={article:string;anchor:string;source_url:string;content_sha256:string;reader_reference:Ref|null};
type Match={reference:Ref;article:string;title:string;evidence:Proof};
type Item={id:string;direction:string;edition_match:string;source_number:string;target_number:string;scope_level:string;
 matched_sections:Match[];other_documents:(Omit<Doc,'toc'>&{edition_match:string})[];evidence:Proof;date_evidence:Proof;
 effective_from:string;version_note:string|null};
type Links={items:Item[];note:string};
type Section={id:string;article:string;article_title:string;content:string;content_sha256:string;source_url:string|null;metadata?:{legal_status?:{note:string};provision_date_rules?:{note:string;not_before:string|null}[]}};
type Choice={documentId:string;recordId:string;relationId:string};
const API='/backend-api/api/v1/legal/documents';
const link=(ref:Ref)=>`/vietlegal/documents?document=${ref.document_id}&record=${encodeURIComponent(ref.record_id)}`;
async function read(url:string,signal:AbortSignal){const r=await fetch(url,{signal});if(!r.ok)throw new Error(r.status===404?'Không tìm thấy văn bản hoặc mục tương ứng.':'Chưa tải được dữ liệu hướng dẫn. Hãy thử lại.');return r.json();}
function Evidence({proof,label}:{proof:Proof;label:string}){
 return <details className="guidance-evidence"><summary>{label} · {proof.article}</summary><blockquote>{proof.anchor}</blockquote>
  <p>{proof.reader_reference&&<a href={link(proof.reader_reference)} target="_blank" rel="noopener noreferrer">Đọc điều dẫn chứng ↗</a>} · <a href={proof.source_url} target="_blank" rel="noopener noreferrer">Trang nguồn ↗</a></p>
  {proof.reader_reference?.corrected_from&&<p className="reader-muted">Liên kết đọc mở bản nhập đã sửa ranh giới; trích dẫn và mã đối chiếu giữ theo bản gốc đã kiểm tra.</p>}
  <p className="guidance-hash">Mã đối chiếu chứng cứ: {proof.content_sha256}</p>
 </details>;
}
function Text({section,documentId}:{section:Section;documentId:string}){
 return <><h4>{section.article}</h4><p><a href={link({document_id:documentId,record_id:section.id})} target="_blank" rel="noopener noreferrer">Mở mục trong thư viện ↗</a>{section.source_url&&<> · <a href={section.source_url} target="_blank" rel="noopener noreferrer">Bản gốc ↗</a></>}</p>
  {section.metadata?.legal_status?.note&&<p className="reader-muted">{section.metadata.legal_status.note}</p>}
  {section.metadata?.provision_date_rules?.map((rule,i)=><p className="reader-warning" key={i}>{rule.note}{rule.not_before?' Mốc riêng: '+rule.not_before:''}</p>)}
  <pre className="guidance-source-text">{section.content}</pre><details><summary>Thông tin đối chiếu văn bản</summary><p className="guidance-hash">Mã đối chiếu: {section.content_sha256}</p></details></>;
}
export default function GuidanceReader({document,initialRecord,initialAsOf}:{document:Doc;initialRecord:string;initialAsOf?:string}){
 const [left,setLeft]=useState(initialRecord||document.toc[0]?.record_id||'');
 const [leftSection,setLeftSection]=useState<Section|null>(null);const [leftError,setLeftError]=useState('');
 const [links,setLinks]=useState<Links|null>(null);const [error,setError]=useState('');const [retry,setRetry]=useState(0);
 const [choice,setChoice]=useState<Choice|null>(null);const [rightDoc,setRightDoc]=useState<Doc|null>(null);
 const [rightSection,setRightSection]=useState<Section|null>(null);const [rightError,setRightError]=useState('');
 const [asOf,setAsOf]=useState('');const [onlyDirect,setOnlyDirect]=useState(false);
 const reading=useRef<HTMLDivElement>(null);
 useEffect(()=>{const d=new Date();setAsOf(initialAsOf||`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`);},[initialAsOf]);
 useEffect(()=>{const c=new AbortController();setLinks(null);setError('');setChoice(null);
  read(`${API}/${document.id}/guidance?record_id=${encodeURIComponent(left)}`,c.signal).then(v=>{if(!c.signal.aborted)setLinks(v);}).catch(e=>{if(!c.signal.aborted)setError(e.message);});return()=>c.abort();
 },[document.id,left,retry]);
 useEffect(()=>{const c=new AbortController();setLeftSection(null);setLeftError('');
  read(`${API}/${document.id}/sections/${encodeURIComponent(left)}`,c.signal).then(v=>{if(!c.signal.aborted)setLeftSection(v);}).catch(e=>{if(!c.signal.aborted)setLeftError(e.message);});return()=>c.abort();
 },[document.id,left,retry]);
 useEffect(()=>{setRightDoc(null);if(!choice)return;const c=new AbortController();setRightError('');
  read(`${API}/${choice.documentId}`,c.signal).then(v=>{if(!c.signal.aborted)setRightDoc(v);}).catch(e=>{if(!c.signal.aborted)setRightError(e.message);});return()=>c.abort();
 },[choice?.documentId,retry]);
 useEffect(()=>{setRightSection(null);setRightError('');if(!choice?.recordId)return;const c=new AbortController();
  read(`${API}/${choice.documentId}/sections/${encodeURIComponent(choice.recordId)}`,c.signal).then(v=>{if(!c.signal.aborted)setRightSection(v);}).catch(e=>{if(!c.signal.aborted)setRightError(e.message);});return()=>c.abort();
 },[choice,retry]);
 useEffect(()=>{if(rightDoc&&rightSection)reading.current?.scrollIntoView({block:'start',behavior:'smooth'});},[rightDoc,rightSection]);
 const active=links?.items.find(i=>i.id===choice?.relationId);
 const direct=active?.matched_sections.some(m=>m.reference.document_id===choice?.documentId&&m.reference.record_id===choice?.recordId);
 function openDocument(item:Item,id:string){const proof=item.evidence.reader_reference;setChoice({documentId:id,recordId:proof?.document_id===id?proof.record_id:'',relationId:item.id});}
 return <section className="reader-panel guidance-reader" aria-label="Chỉ dẫn hướng dẫn thi hành">
  <h3 id="guidance-links">Hướng dẫn thi hành · đọc song song</h3>
  <p>Chọn mục bên trái để xem quan hệ và các điều có viện dẫn trực tiếp. Hai phần nguồn được giữ nguyên văn.</p>
  <div className="guidance-toolbar"><label className="guidance-select">Mục bên đang đọc<select value={left} onChange={e=>setLeft(e.target.value)}>{document.toc.map(t=><option key={t.record_id} value={t.record_id}>{t.title}</option>)}</select></label><label>Ngày đối chiếu mốc chung<input type="date" value={asOf} onInput={e=>setAsOf(e.currentTarget.value)} onChange={e=>setAsOf(e.target.value)}/></label><button aria-pressed={onlyDirect} onClick={()=>setOnlyDirect(v=>!v)}>Chỉ liên kết tới mục đang đọc</button></div>
  {error?<p role="alert">{error} <button onClick={()=>setRetry(v=>v+1)}>Tải lại hướng dẫn</button></p>:!links?<p role="status">Đang tải quan hệ hướng dẫn…</p>:<>
   <p className="reader-warning">{links.note}</p>
   {!links.items.length&&<p role="status">Chưa có quan hệ hướng dẫn đủ chứng cứ cho nguồn này trong danh mục hiện có. Không đồng nghĩa văn bản không có hướng dẫn.</p>}
   {!!links.items.length&&<div className="guidance-cards">{links.items.filter(i=>!onlyDirect||i.scope_level==='article_reference').map(item=><article key={item.id} className="guidance-card">
    <h4>{item.direction==='incoming_guidance'?'Văn bản hướng dẫn':'Văn bản được hướng dẫn'} · {item.direction==='incoming_guidance'?item.source_number:item.target_number}</h4>
    <span className="reader-badge">{item.scope_level==='article_reference'?'Có viện dẫn tới mục đang đọc':'Quan hệ cấp văn bản'}</span>
    {item.scope_level!=='article_reference'&&<p className="reader-muted">Chưa xác định liên kết điều cụ thể với mục đang đọc.</p>}
    {item.edition_match!=='exact_publication'&&<p className="reader-warning">{item.edition_match==='base_instrument_only'?'Quan hệ đối với luật gốc; chưa đối chiếu riêng cho bản hợp nhất đang mở.':'Quan hệ theo số hiệu; chưa xác nhận phiên bản của nhóm nguồn Pháp điển.'}</p>}
    <p>Mốc chung của văn bản hướng dẫn: <strong>{item.effective_from}</strong>{asOf&&/^\d{4}-\d{2}-\d{2}$/.test(asOf)?(item.effective_from>asOf?' · Chưa tới mốc theo ngày đã chọn.':' · Đã tới mốc; cần xem ngoại lệ và chuyển tiếp.'):' · Chưa chọn ngày đối chiếu.'}</p>
    {item.version_note&&<p className="reader-muted">{item.version_note}</p>}
    <div className="guidance-actions">{item.matched_sections.map(m=><button key={m.reference.document_id+m.reference.record_id} aria-pressed={choice?.recordId===m.reference.record_id&&choice?.relationId===item.id} onClick={()=>setChoice({documentId:m.reference.document_id,recordId:m.reference.record_id,relationId:item.id})}>Đọc song song · {m.title}</button>)}</div>
    {item.matched_sections.map((m,i)=><Evidence key={i} proof={m.evidence} label={'Chứng cứ viện dẫn '+m.article}/>)}
    <Evidence proof={item.evidence} label="Phạm vi quan hệ hướng dẫn"/><Evidence proof={item.date_evidence} label="Chứng cứ mốc chung"/>
    <div className="guidance-actions">{item.other_documents.map(d=><button key={d.id} onClick={()=>openDocument(item,d.id)}>{item.direction==='incoming_guidance'?'Đọc phạm vi hướng dẫn':'Chọn điều để đọc cùng'} · {d.number} · {d.publication_date||'chưa rõ ngày'}{d.edition_match!=='exact_publication'?' · bản hợp nhất cùng luật gốc':''}</button>)}</div>
    {!item.other_documents.length&&<p className="reader-muted">Chưa có bản đọc xác định được duy nhất trong thư viện. Đối chiếu phạm vi và trang nguồn ở trên.</p>}
   </article>)}</div>}
   {onlyDirect&&!!links.items.length&&!links.items.some(i=>i.scope_level==='article_reference')&&<p role="status">Chưa có liên kết trực tiếp tới mục đang đọc. Tắt bộ lọc để xem quan hệ cấp văn bản.</p>}
  </>}
  <div className="guidance-columns" ref={reading}>
   <article className="guidance-reading-pane"><h3>Bên đang đọc · {document.number}</h3><p><a href="#guidance-links">↑ Chọn mục và xem quan hệ hướng dẫn</a></p>
    {leftError?<p role="alert">{leftError} <button onClick={()=>setRetry(v=>v+1)}>Tải lại nguồn</button></p>:leftSection?<Text section={leftSection} documentId={document.id}/>:<p role="status">Đang tải mục đang đọc…</p>}
   </article>
   <article className="guidance-reading-pane" aria-label="Nguồn đọc cùng"><h3>Nguồn đọc cùng</h3>
    {!choice?<p>Chọn một nút “Đọc song song” hoặc “Đọc phạm vi hướng dẫn” ở trên để mở nguồn tại đây.</p>:<>
     {rightError&&<p role="alert">{rightError} <button onClick={()=>setRetry(v=>v+1)}>Tải lại nguồn đọc cùng</button></p>}
     {!rightDoc&&!rightError&&<p role="status">Đang mở văn bản đọc cùng…</p>}
     {rightDoc&&<><h4>{rightDoc.number}</h4><details><summary>Tên văn bản đọc cùng</summary><p>{rightDoc.title}</p></details><p>Ngày bản công bố: {rightDoc.publication_date||'chưa rõ'}</p>
      <label>Mục nguồn đọc cùng<select value={choice.recordId} onChange={e=>setChoice({...choice,recordId:e.target.value})}><option value="">Chọn mục để đọc</option>{rightDoc.toc.map(t=><option key={t.record_id} value={t.record_id}>{t.title}</option>)}</select></label>
      <p className={direct?'reader-badge':'reader-warning'}>{direct?'Liên kết có viện dẫn trực tiếp; không chứng minh tương đương hoặc hướng dẫn toàn bộ điều.':'Mục đang chọn để tra cứu; chưa xác nhận quan hệ hướng dẫn riêng giữa hai mục này.'}</p>
      {!!choice.recordId&&!rightSection&&!rightError&&<p role="status">Đang tải nội dung đọc cùng…</p>}
      {rightSection&&<Text section={rightSection} documentId={rightDoc.id}/>}</>}
    </>}
   </article>
  </div>
 </section>;
}
