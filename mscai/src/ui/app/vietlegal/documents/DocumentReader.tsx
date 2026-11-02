"use client";
import {FormEvent,MouseEvent,useEffect,useRef,useState} from 'react';
import './reader.css';
import HistoryCompare from './HistoryCompare';
import ProvisionInstruction,{ProvisionAnnotation} from './ProvisionInstructions';
import GuidanceReader from './GuidanceReader';
import MixReader from './MixReader';

type Toc={record_id:string;article:string;title:string;chapter:string|null;content_sha256:string;change_count?:number};
type Proof={article?:string;anchor?:string;source_url?:string};
type Relation={kind:string;source_number?:string;target_number?:string;effective_from?:string;evidence?:Proof};
type Doc={id:string;number:string;title:string;source:string;doc_type:string;publication_date:string|null;section_count:number;
 source_url:string|null;source_files?:{url:string;format:string;part:number}[];reading_note:string;identity_scope:string;numbering_gaps?:number[];numbering_note?:string;toc?:Toc[];change_annotation_count?:number;annotated_section_count?:number;
 edition_info?:{components:{number:string;effective_from:string;anchor:string}[]};
 legal_status?:{note:string;effective_from?:string;relations_in?:Relation[];relations_out?:Relation[]}};
type Section={id:string;content:string;article_title:string;content_sha256:string;source_url:string|null;provision_annotations?:ProvisionAnnotation[];annotation_note?:string;
 outline:{id:string;kind:string;label:string;start:number}[];metadata?:{content_scope?:string}};
const API='/backend-api/api/v1/legal';
const names:Record<string,string>={official_gazette_law:'Công báo',phapdien:'Pháp điển',judgment:'Bản án',precedent:'Án lệ',law:'Văn bản pháp luật'};
const relations:Record<string,string>={amends:'Sửa đổi',guides:'Hướng dẫn',repeals:'Quy định hết hiệu lực',replaces:'Thay thế',repeals_with_transitional_exceptions:'Hết hiệu lực có chuyển tiếp'};
const fold=(s:string)=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').toLowerCase();
async function read(url:string,signal:AbortSignal){const r=await fetch(url,{signal});if(!r.ok)throw new Error(r.status===404?'Không tìm thấy nguồn phù hợp.':'Chưa tải được dữ liệu. Kiểm tra kết nối backend và cấu hình corpus.');return r.json();}
function Highlight({text,query}:{text:string;query:string}){
 if(!query.trim())return <>{text}</>;
 const q=query.toLocaleLowerCase('vi');const t=text.toLocaleLowerCase('vi');const parts=[];let pos=0;let at=t.indexOf(q);
 while(at>=0&&parts.length<400){parts.push(text.slice(pos,at),<mark key={at}>{text.slice(at,at+q.length)}</mark>);pos=at+q.length;at=t.indexOf(q,pos);}
 parts.push(text.slice(pos));return <>{parts}</>;
}
type Props={embedded?:boolean;recordId?:string;initialAsOf?:string;initialAnchor?:string;initialFind?:string;onRecordChange?:(record:string,label:string)=>void};
type Destination={document:string;record:string;view:string;hash:string;asOf?:string;procedure?:string;find?:string};
export default function DocumentReader({embedded=false,recordId='',initialAsOf,initialAnchor='',initialFind='',onRecordChange}:Props){
 const root=useRef<HTMLDivElement>(null);
 const [destination,setDestination]=useState<Destination|null>(null);
 const [anchor,setAnchor]=useState('');
 const [contextDate,setContextDate]=useState(initialAsOf);
 const [contextProcedure,setContextProcedure]=useState<string|undefined>();
 const [query,setQuery]=useState('');const [source,setSource]=useState('');const [kind,setKind]=useState('');
 const [criteria,setCriteria]=useState({q:'',source:'',kind:'',offset:0});const [listing,setListing]=useState<{total:number;results:Doc[]}|null>(null);
 const [listBusy,setListBusy]=useState(false);const [listError,setListError]=useState('');
 const [docId,setDocId]=useState('');const [selected,setSelected]=useState('');const [doc,setDoc]=useState<Doc|null>(null);
 const [section,setSection]=useState<Section|null>(null);const [error,setError]=useState('');const [message,setMessage]=useState('');
 const [tocQuery,setTocQuery]=useState('');const [find,setFind]=useState('');const [tab,setTab]=useState('text');const [retry,setRetry]=useState(0);
 const [instructionsVisible,setInstructionsVisible]=useState(true);const [onlyAnnotated,setOnlyAnnotated]=useState(false);const [instructionDate,setInstructionDate]=useState('');
 useEffect(()=>{const now=new Date();setInstructionDate(initialAsOf||`${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`);},[initialAsOf]);
 useEffect(()=>{
  if(embedded)return;
  const controller=new AbortController();setListBusy(true);setListError('');
  const p=new URLSearchParams({q:criteria.q,offset:String(criteria.offset),limit:'20'});if(criteria.source)p.set('source',criteria.source);if(criteria.kind)p.set('doc_type',criteria.kind);
  read(`${API}/documents?${p}`,controller.signal).then(setListing).catch(e=>{if(!controller.signal.aborted)setListError(e.message);}).finally(()=>{if(!controller.signal.aborted)setListBusy(false);});
  return()=>controller.abort();
 },[criteria,retry,embedded]);
 useEffect(()=>{
  if(embedded){setDestination({document:'',record:recordId,view:'text',hash:initialAnchor,asOf:initialAsOf,find:initialFind});return;}
  const restore=()=>{const p=new URLSearchParams(window.location.search);setDestination({document:p.get('document')||'',record:p.get('record')||'',view:p.get('view')||'text',hash:window.location.hash,asOf:p.get('as_of')||undefined,procedure:p.get('procedure')||undefined,find:p.get('find')||''});};
  restore();window.addEventListener('popstate',restore);return()=>window.removeEventListener('popstate',restore);
 },[embedded,recordId,initialAsOf,initialAnchor,initialFind]);
 useEffect(()=>{
  if(!destination)return;
  const controller=new AbortController();setError('');setMessage('');setTocQuery('');setFind(destination.find||'');
  setTab(['text','source','history','guidance','mix'].includes(destination.view)?destination.view:'text');
  setAnchor(destination.hash);setContextDate(destination.asOf);setContextProcedure(destination.procedure);
  if(destination.asOf)setInstructionDate(destination.asOf);
  if(destination.document){setDocId(destination.document);setSelected(destination.record);}
  else if(destination.record){
   setDocId('');setSelected('');
   read(`${API}/documents/by-record/${encodeURIComponent(destination.record)}`,controller.signal).then(v=>{
    if(controller.signal.aborted)return;setDocId(v.document_id);setSelected(v.record_id);
    if(v.corrected_from)setMessage('Đã mở bản sửa ranh giới nội dung. Bản nhập cũ được giữ để kiểm toán.');
   }).catch(e=>{if(!controller.signal.aborted)setError(e.message);});
  }else{setDocId('');setSelected('');}
  return()=>controller.abort();
 },[destination,retry]);
 useEffect(()=>{const item=doc?.toc?.find(t=>t.record_id===selected);if(doc&&doc.id===docId&&item)onRecordChange?.(selected,`${doc.number} · ${item.title}`);},[doc,docId,selected,onRecordChange]);
 useEffect(()=>{
  setDoc(null);setSection(null);if(!docId)return;const controller=new AbortController();setError('');
  read(`${API}/documents/${docId}`,controller.signal).then(v=>{if(controller.signal.aborted)return;setDoc(v);setSelected(old=>old||v.toc[0]?.record_id||'');})
   .catch(e=>{if(!controller.signal.aborted)setError(e.message);});return()=>controller.abort();
 },[docId,retry]);
 useEffect(()=>{
  setSection(null);if(!doc||!selected)return;const controller=new AbortController();setError('');
  read(`${API}/documents/${doc.id}/sections/${encodeURIComponent(selected)}`,controller.signal).then(v=>{if(!controller.signal.aborted)setSection(v);})
   .catch(e=>{if(!controller.signal.aborted)setError(e.message);});return()=>controller.abort();
 },[doc,selected,retry]);
 useEffect(()=>{
  const hash=embedded?anchor:window.location.hash;
  if(section&&tab==='text'&&/^#(?:p-\d+|change-[a-f0-9]{24})$/.test(hash)){
   const target=root.current?.querySelector<HTMLElement>(`#${CSS.escape(hash.slice(1))}`);
   if(target instanceof HTMLDetailsElement)target.open=true;target?.scrollIntoView({block:'center'});
  }
 },[section,anchor,embedded,tab]);
 function choose(id:string,record=''){
  setMessage('');setError('');setTocQuery('');setFind('');setTab('text');setAnchor('');setDocId(id);setSelected(record);
  if(!embedded)window.history.pushState(null,'',`/vietlegal/documents?document=${encodeURIComponent(id)}${record?`&record=${encodeURIComponent(record)}`:''}`);
 }
 function follow(event:MouseEvent<HTMLDivElement>){
  if(!embedded||event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const link=(event.target as HTMLElement).closest<HTMLAnchorElement>('a[href]');if(!link)return;
  const raw=link.getAttribute('href')||'';
  if(raw.startsWith('#')){event.preventDefault();setAnchor(raw);const target=root.current?.querySelector<HTMLElement>(`#${CSS.escape(raw.slice(1))}`);if(target instanceof HTMLDetailsElement)target.open=true;target?.scrollIntoView({block:'center'});return;}
  const url=new URL(link.href,window.location.origin);
  if(url.origin!==window.location.origin||url.pathname!=='/vietlegal/documents')return;
  const p=url.searchParams;if(!p.get('document')&&!p.get('record'))return;
  event.preventDefault();setDestination({document:p.get('document')||'',record:p.get('record')||'',view:p.get('view')||'text',hash:url.hash,asOf:p.get('as_of')||contextDate,procedure:p.get('procedure')||undefined});
 }
 function search(e:FormEvent){e.preventDefault();setCriteria({q:query.trim(),source,kind,offset:0});}
 const toc=doc?.toc||[];const position=toc.findIndex(t=>t.record_id===selected);
 const filtered=toc.filter(t=>fold(`${t.title} ${t.article}`).includes(fold(tocQuery))&&(!onlyAnnotated||!!t.change_count));
 const lines: {text:string;offset:number}[]=[];let cursor=0;
 for(const line of section?.content.match(/[^\n]*\n|[^\n]+$/g)||[]){lines.push({text:line.replace(/\r?\n$/,''),offset:cursor});cursor+=Array.from(line).length;}
 return <div ref={root} onClickCapture={follow} className={`vl-reader${embedded?' vl-reader--embedded':''}`}>
  {!embedded&&<>
  <header className="reader-header"><div><a href="/vietlegal">← Hỏi tình huống</a><h1>Thư viện văn bản</h1><p>Tra nguồn, đọc từng điều và kiểm tra bản công bố.</p></div><span className="reader-badge">Đọc văn bản và đối chiếu nguồn</span></header>
  <form className="reader-search" onSubmit={search}>
   <label>Số hiệu hoặc tên văn bản<input maxLength={300} value={query} onChange={e=>setQuery(e.target.value)} placeholder="Ví dụ: 44/VBHN-VPQH, Luật Đất đai"/></label>
   <label>Nguồn<select value={source} onChange={e=>setSource(e.target.value)}><option value="">Tất cả nguồn</option><option value="official_gazette_law">Công báo — văn bản bổ sung</option><option value="phapdien">Pháp điển</option></select></label>
   <label>Loại nguồn<select value={kind} onChange={e=>setKind(e.target.value)}><option value="">Tất cả loại</option><option value="law">Văn bản pháp luật</option><option value="judgment">Bản án</option><option value="precedent">Án lệ đã xác minh</option></select></label>
   <button disabled={listBusy}>{listBusy?'Đang tìm…':'Tìm văn bản'}</button>
  </form>
  <details className="reader-results" open={!docId}><summary>Kết quả tra cứu {listing?`· ${listing.total.toLocaleString('vi-VN')} nhóm nguồn`:''}</summary>
   <p className="reader-muted">Nhóm nguồn không phải số văn bản duy nhất đã xác minh. Không tự ghép các bản công bố hoặc đề mục khác nhau.</p>
   {listError&&<p role="alert">{listError} <button onClick={()=>setRetry(v=>v+1)}>Thử lại</button></p>}
   {listBusy?<p role="status">Đang tải danh mục…</p>:listing&&<><div className="reader-list">{listing.results.map(d=><button key={d.id} className="reader-result" onClick={()=>choose(d.id)}><strong>{d.title}</strong><span>{d.number} · {names[d.source]||d.source} · {d.section_count} mục văn bản{d.publication_date?` · bản ngày ${d.publication_date}`:''}</span><small>{d.identity_scope==='dated_official_publication'?'Bản công bố có ngày đối chiếu':'Phạm vi nguồn chưa xác nhận đầy đủ'}</small></button>)}</div>
   {!listing.results.length&&<p role="status">Chưa tìm thấy. Thử số hiệu, bỏ bộ lọc hoặc dùng tên ngắn hơn.</p>}
   <nav className="reader-pages" aria-label="Trang kết quả"><button disabled={!criteria.offset} onClick={()=>setCriteria(v=>({...v,offset:Math.max(0,v.offset-20)}))}>Trang trước</button><span>{listing.total?criteria.offset+1:0}–{Math.min(criteria.offset+20,listing.total)} / {listing.total}</span><button disabled={criteria.offset+20>=listing.total} onClick={()=>setCriteria(v=>({...v,offset:v.offset+20}))}>Trang sau</button></nav></>}
  </details>
  </>}
  {error&&<p className="reader-warning" role="alert">{error} <button onClick={()=>setRetry(v=>v+1)}>Thử tải lại</button></p>}
  {message&&<p className="reader-warning" role="status">{message}</p>}
  {docId&&!doc&&!error&&<p role="status">Đang mở văn bản…</p>}
  {doc&&<section>
   <div className="reader-document-heading"><h2>{doc.title}</h2><p>{doc.number} · {names[doc.source]||doc.source}{doc.publication_date?` · Ngày bản công bố: ${doc.publication_date}`:''}</p>
    {!!doc.change_annotation_count&&<p className="reader-badge">{doc.change_annotation_count} vị trí chỉ dẫn theo chú thích · {doc.annotated_section_count} mục có nhãn</p>}
    <p className="reader-warning">{doc.reading_note}</p>
    {!!doc.numbering_gaps?.length&&<p className="reader-muted">Có khoảng số điều cần kiểm tra: {doc.numbering_gaps.slice(0,30).join(', ')}. {doc.numbering_note}</p>}
    <nav className="reader-tabs" aria-label="Nội dung đọc"><button aria-pressed={tab==='text'} onClick={()=>setTab('text')}>Nội dung văn bản</button><button aria-pressed={tab==='source'} onClick={()=>setTab('source')}>Nguồn và quan hệ</button><button aria-pressed={tab==='history'} onClick={()=>setTab('history')}>Lịch sử và so sánh</button><button aria-pressed={tab==='guidance'} onClick={()=>setTab('guidance')}>Hướng dẫn thi hành</button><button aria-pressed={tab==='mix'} onClick={()=>setTab('mix')}>Đọc theo sửa đổi</button></nav>
   </div>
   {tab==='mix'?<MixReader key={doc.id+selected+(contextDate||'')+(contextProcedure||'')} initialAsOf={contextDate} initialProcedure={contextProcedure} document={{...doc,toc:doc.toc||[]}} initialRecord={selected}/>:tab==='guidance'?<GuidanceReader key={doc.id+selected+(contextDate||'')} initialAsOf={contextDate} document={{...doc,toc:doc.toc||[]}} initialRecord={selected}/>:tab==='history'?<HistoryCompare key={doc.id+selected} document={{...doc,toc:doc.toc||[]}} initialRecord={selected}/>:tab==='source'?<div className="reader-panel"><h3>Thông tin đối chiếu</h3><p>{doc.legal_status?.note||'Chưa đối chiếu đầy đủ hiệu lực và lịch sử sửa đổi.'}</p>
    <p>Mốc hiệu lực chung được ghi nhận: {doc.legal_status?.effective_from||'Chưa xác định hoặc bản hợp nhất không có mốc độc lập'}. Không tự kết luận áp dụng cho hồ sơ.</p>
    {doc.source_url&&<p><a href={doc.source_url} target="_blank" rel="noopener noreferrer">Mở trang nguồn ↗</a></p>}
    {doc.source_files?.map(f=><p key={f.part}><a href={f.url} target="_blank" rel="noopener noreferrer">Bản gốc {f.format?.toUpperCase()} · phần {f.part} ↗</a></p>)}
    {!!doc.edition_info?.components.length&&<><h3>Các thành phần theo lời dẫn hợp nhất</h3><p className="reader-muted">Mốc của thành phần không tự chứng minh nội dung mọi điều đã áp dụng.</p><ul>{doc.edition_info.components.map((c,i)=><li key={i}><strong>{c.number}</strong> · mốc {c.effective_from}<details><summary>Xem chứng cứ lời dẫn</summary><p>{c.anchor}</p></details></li>)}</ul></>}
    <h3>Quan hệ đã có chứng cứ</h3>{[...(doc.legal_status?.relations_in||[]),...(doc.legal_status?.relations_out||[])].map((r,i)=><div className="reader-relation" key={i}><strong>{relations[r.kind]||r.kind}</strong><p>{r.source_number} → {r.target_number} · mốc {r.effective_from||'chưa rõ'}</p><p>{r.evidence?.article}: {r.evidence?.anchor}</p>{r.evidence?.source_url&&<a href={r.evidence.source_url} target="_blank" rel="noopener noreferrer">Nguồn quan hệ ↗</a>}</div>)}
    {!doc.legal_status?.relations_in?.length&&!doc.legal_status?.relations_out?.length&&<p>Chưa có quan hệ được đối chiếu trong danh mục này; không có nghĩa văn bản không bị sửa đổi.</p>}
   </div>:<div className="reader-layout">
    <details className="reader-toc" open={!embedded}><summary>Mục lục văn bản · {toc.length} mục</summary><label>Tìm trong mục lục<input value={tocQuery} onChange={e=>setTocQuery(e.target.value)}/></label><button className="instruction-filter" aria-pressed={onlyAnnotated} onClick={()=>setOnlyAnnotated(v=>!v)}>Chỉ mục có chỉ dẫn</button>
     <nav aria-label="Mục lục văn bản">{filtered.map(t=><button key={t.record_id} aria-current={selected===t.record_id?'location':undefined} onClick={()=>choose(doc.id,t.record_id)}>{t.chapter&&<small>{t.chapter}</small>}{t.title}{!!t.change_count&&<small>{t.change_count} chỉ dẫn theo chú thích</small>}</button>)}</nav>{!filtered.length&&<p>Không có mục phù hợp.</p>}
    </details>
    <article className="reader-text"><nav className="reader-pages" aria-label="Điều trước và sau"><button disabled={position<=0} onClick={()=>choose(doc.id,toc[position-1].record_id)}>← Mục trước</button><span>{position+1}/{toc.length}</span><button disabled={position<0||position>=toc.length-1} onClick={()=>choose(doc.id,toc[position+1].record_id)}>Mục sau →</button></nav>
     {!section?<p role="status">{error?'Không mở được nội dung.':'Đang tải nội dung…'}</p>:<>
      <h3>{section.article_title}</h3><label>Đánh dấu chữ trong mục đang đọc<input maxLength={200} value={find} onChange={e=>setFind(e.target.value)} placeholder="Nhập cụm từ cần tìm"/></label>
      <p><a href={`/vietlegal/documents?document=${doc.id}&record=${encodeURIComponent(section.id)}`}>Liên kết trực tiếp tới mục này</a>{section.source_url&&<> · <a href={section.source_url} target="_blank" rel="noopener noreferrer">Đối chiếu nguồn ↗</a></>}</p><button onClick={()=>setTab('guidance')}>Xem hướng dẫn cho mục này</button>
      {!!section.outline.length&&<details className="reader-outline"><summary>Đi tới đoạn đánh số trong mục này</summary><p className="reader-muted">Các vị trí được nhận diện từ bố cục văn bản. Hãy kiểm tra lại tên khoản và điểm trong bản gốc.</p>{section.outline.map(p=><a key={p.id} href={`#${p.id}`}>{p.label}</a>)}</details>}
      <div className="instruction-toolbar"><button aria-pressed={instructionsVisible} onClick={()=>setInstructionsVisible(v=>!v)}>{instructionsVisible?'Ẩn chỉ dẫn thay đổi':'Hiện chỉ dẫn thay đổi'}</button><label>Ngày đối chiếu mốc chú thích<input type="date" value={instructionDate} onInput={e=>setInstructionDate(e.currentTarget.value)} onChange={e=>setInstructionDate(e.target.value)}/></label></div>
      <p className="reader-muted">{section.annotation_note} Màu chỉ đánh dấu đoạn mang chú thích.{!section.provision_annotations?.length&&' Mục này chưa có chỉ dẫn đủ điều kiện gắn.'}</p>
      <div className="reader-content">{lines.map(line=>{const annotations=instructionsVisible?(section.provision_annotations||[]).filter(a=>a.start===line.offset):[];return <div key={line.offset} className={annotations.length?'source-with-instruction':''}><p id={`p-${line.offset}`} className={anchor===`#p-${line.offset}`?'reader-anchor-active':undefined}><Highlight text={line.text||' '} query={find}/></p>{annotations.map(a=><ProvisionInstruction key={a.id} annotation={a} documentId={doc.id} asOf={instructionDate} onCompare={()=>setTab('history')}/>)}</div>;})}</div>
      <details className="reader-muted"><summary>Thông tin đối chiếu đoạn văn bản</summary><p>Mã lưu trữ: {section.id}</p><p>Mã kiểm tra nội dung: {section.content_sha256}</p></details>
     </>}
    </article>
   </div>}
  </section>}
  {!docId&&!error&&<p className="reader-empty">{embedded?'Đang xác định nguồn trích dẫn…':'Chọn một kết quả để mở mục lục và nội dung. Bạn cũng có thể mở thẳng một điều từ trích dẫn trong phần hỏi đáp.'}</p>}
 </div>;
}
