"use client";
import {FormEvent,useEffect,useRef,useState} from 'react';
import './corpus-search.css';

type Criteria={q:string;mode:string;source:string;doc_type:string;area:string;article:string;published_from:string;published_to:string;document_id:string;offset:number;section_offset:number};
type Segment={text:string;match:boolean};
type Hit={record_id:string;article:string;title:string;content_sha256:string;snippet:{segments:Segment[];anchor:string;prefix_omitted:boolean;suffix_omitted:boolean;body_match:boolean}};
type Group={id:string;title:string;number:string;source:string;doc_type:string;publication_date:string|null;identity_scope:string;matching_sections:number;section_offset:number;section_limit:number;sections:Hit[]};
type Results={query:string;mode:string;total_groups:number;total_sections:number;offset:number;limit:number;results:Group[];note:string};
type Options={indexed_records:number;dated_records:number;undated_records:number;sources:string[];areas:{key:string;label:string}[];note:string};
const initial:Criteria={q:'',mode:'phrase',source:'',doc_type:'',area:'',article:'',published_from:'',published_to:'',document_id:'',offset:0,section_offset:0};
const sourceNames:Record<string,string>={official_gazette_law:'Công báo',phapdien:'Pháp điển',anle:'Bản án từ dataset',official_court:'Nguồn Tòa án',official_gazette:'Nguồn án lệ đã đối chiếu'};
const types:Record<string,string>={law:'Văn bản pháp luật',judgment:'Bản án',precedent:'Án lệ đã xác minh'};
const API='/backend-api/api/v1/legal/search';
async function json(url:string,signal:AbortSignal){const response=await fetch(url,{signal});const value=await response.json();if(!response.ok)throw new Error(typeof value.detail==='string'?value.detail:'Thông số tìm kiếm không hợp lệ hoặc dịch vụ chưa sẵn sàng.');return value;}

export default function CorpusSearch({onOpen,onSearch}:{onOpen:(record:string,trigger:HTMLElement,anchor:string,find:string)=>void;onSearch:()=>void}){
 const [form,setForm]=useState(initial);const [options,setOptions]=useState<Options|null>(null);
 const [optionsError,setOptionsError]=useState('');const [attempt,setAttempt]=useState(0);
 const [results,setResults]=useState<Results|null>(null);const [criteria,setCriteria]=useState<Criteria|null>(null);
 const [busy,setBusy]=useState(false);const [error,setError]=useState('');
 const request=useRef<AbortController|null>(null);const sequence=useRef(0);
 useEffect(()=>{const c=new AbortController();setOptionsError('');json(API+'/options',c.signal).then(v=>{if(!c.signal.aborted)setOptions(v);}).catch(e=>{if(!c.signal.aborted)setOptionsError('Chưa tải được chỉ mục văn bản. '+e.message);});return()=>c.abort();},[attempt]);
 useEffect(()=>()=>{request.current?.abort();},[]);
 function field(key:keyof Criteria,value:string){setForm(v=>({...v,[key]:value}));}
 async function search(next:Criteria){
  request.current?.abort();const controller=new AbortController();request.current=controller;const id=++sequence.current;
  setBusy(true);setError('');setResults(null);setCriteria(next);onSearch();
  const params=new URLSearchParams();Object.entries(next).forEach(([key,value])=>{if(value!==''&&value!==null)params.set(key,String(value));});params.set('limit','10');
  try{const value=await json(API+'?'+params,controller.signal);if(sequence.current===id&&!controller.signal.aborted)setResults(value);}
  catch(cause){if(sequence.current===id)setError(controller.signal.aborted?'Đã dừng tìm kiếm.':cause instanceof Error?cause.message:'Không tải được kết quả.');}
  finally{if(sequence.current===id){setBusy(false);request.current=null;}}
 }
 function submit(event:FormEvent){event.preventDefault();void search({...form,document_id:'',offset:0,section_offset:0});}
 return <div className="corpus-search">
  <h2>Tìm trong nội dung văn bản</h2>
  <p className="corpus-muted">Tìm cụm từ hoặc mã điều, xem đoạn khớp và mở đúng vị trí nguồn. Không cần mô hình AI.</p>
  {!options&&!optionsError&&<p role="status">Đang chuẩn bị chỉ mục văn bản…</p>}
  {optionsError&&<p role="alert">{optionsError} <button type="button" onClick={()=>setAttempt(v=>v+1)}>Tải lại bộ lọc</button></p>}
  {options&&<p className="corpus-muted">{options.indexed_records.toLocaleString('vi-VN')} bản ghi chính có thể tìm · phụ lục/biểu mẫu tra tại mục riêng.</p>}
  <form onSubmit={submit}>
   <label>Cụm từ hoặc nội dung quy định<input maxLength={300} value={form.q} onChange={e=>field('q',e.target.value)} placeholder="Ví dụ: chi phí được trừ, thanh toán không dùng tiền mặt"/></label>
   <div className="corpus-filters">
    <label>Cách khớp<select value={form.mode} onChange={e=>field('mode',e.target.value)}><option value="phrase">Cụm từ liên tiếp</option><option value="all">Có tất cả các từ</option></select></label>
    <label>Mã điều chính xác<input maxLength={100} value={form.article} onChange={e=>field('article',e.target.value)} placeholder="Điều 9 hoặc Điều 33.4.LQ.142"/></label>
    <label>Nguồn tìm kiếm<select value={form.source} onChange={e=>field('source',e.target.value)}><option value="">Tất cả nguồn</option>{options?.sources.map(s=><option key={s} value={s}>{sourceNames[s]||s}</option>)}</select></label>
    <label>Loại nguồn tìm kiếm<select value={form.doc_type} onChange={e=>field('doc_type',e.target.value)}><option value="">Tất cả loại</option>{Object.entries(types).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
    <label>Lĩnh vực theo nguồn<select value={form.area} onChange={e=>field('area',e.target.value)}><option value="">Tất cả lĩnh vực</option>{options?.areas.map(a=><option key={a.key} value={a.key}>{a.label}</option>)}</select></label>
    <label>Bản công bố từ ngày<input type="date" value={form.published_from} onInput={e=>field('published_from',e.currentTarget.value)} onChange={e=>field('published_from',e.target.value)}/></label>
    <label>Bản công bố đến ngày<input type="date" value={form.published_to} onInput={e=>field('published_to',e.currentTarget.value)} onChange={e=>field('published_to',e.target.value)}/></label>
   </div>
   <p className="corpus-muted">{options?.note||'Ngày lọc là ngày bản công bố đã biết, không phải ngày hiệu lực. Nguồn chưa rõ ngày bị loại khi lọc ngày.'}</p>
   <div className="corpus-actions"><button type="submit" disabled={busy||(!form.q.trim()&&!form.article.trim())}>{busy?'Đang tìm trong văn bản…':'Tìm trong văn bản'}</button><button type="button" onClick={()=>{request.current?.abort();setForm(initial);setResults(null);setCriteria(null);setError('');sequence.current++;setBusy(false);onSearch();}}>Xóa điều kiện</button>{busy&&<button type="button" onClick={()=>request.current?.abort()}>Dừng tìm kiếm</button>}</div>
  </form>
  {busy&&<p role="status">Đang tìm và gom kết quả theo nguồn/bản công bố…</p>}
  {error&&<p role="alert">{error} {criteria&&<button onClick={()=>search(criteria)}>Thử tìm lại</button>}</p>}
  {results&&criteria&&<section aria-label="Kết quả tìm trong văn bản" className="corpus-results">
   <p role="status"><strong>{results.total_sections.toLocaleString('vi-VN')} mục khớp · {results.total_groups.toLocaleString('vi-VN')} nhóm nguồn/bản công bố</strong></p>
   <p className="corpus-muted">{results.note}</p>
   {criteria.document_id&&<button onClick={()=>search({...criteria,document_id:'',offset:0,section_offset:0})}>← Trở lại tất cả bản công bố khớp</button>}
   {!results.results.length&&<p>Chưa có kết quả khớp. Thử “Có tất cả các từ”, cụm ngắn hơn hoặc bỏ bớt bộ lọc.</p>}
   {results.results.map(group=><article className="corpus-group" key={group.id}>
    <h3>{group.title}</h3><p>{group.number} · {sourceNames[group.source]||group.source} · {types[group.doc_type]||group.doc_type}</p>
    <p className="corpus-muted">Ngày bản công bố: {group.publication_date||'Chưa xác định'} · {group.matching_sections.toLocaleString('vi-VN')} mục khớp{group.identity_scope!=='dated_official_publication'?' · Nhóm cùng nguồn/đề mục, chưa xác nhận cùng phiên bản':''}</p>
    {group.sections.map(hit=><div className="corpus-hit" key={hit.record_id}><h4>{hit.title}</h4><p>{hit.snippet.prefix_omitted?'…':''}{hit.snippet.segments.map((segment,i)=>segment.match?<mark key={i}>{segment.text}</mark>:segment.text)}{hit.snippet.suffix_omitted?'…':''}</p>
     {!hit.snippet.body_match&&<small>Khớp ở tên, số hiệu hoặc mã điều; đoạn trên là phần đầu nội dung.</small>}
     <button onClick={event=>onOpen(hit.record_id,event.currentTarget,'#'+hit.snippet.anchor,results.mode==='phrase'?results.query:'')}>Đọc đúng vị trí khớp →</button>
    </div>)}
    {!criteria.document_id&&group.matching_sections>group.sections.length&&<button onClick={()=>search({...criteria,document_id:group.id,offset:0,section_offset:0})}>Xem tất cả {group.matching_sections} mục khớp trong bản này</button>}
    {!!criteria.document_id&&<nav className="corpus-actions" aria-label="Trang các mục khớp"><button disabled={!group.section_offset} onClick={()=>search({...criteria,section_offset:Math.max(0,group.section_offset-group.section_limit)})}>Mục khớp trước</button><span>{group.section_offset+1}–{Math.min(group.matching_sections,group.section_offset+group.sections.length)} / {group.matching_sections}</span><button disabled={group.section_offset+group.section_limit>=group.matching_sections} onClick={()=>search({...criteria,section_offset:group.section_offset+group.section_limit})}>Mục khớp sau</button></nav>}
   </article>)}
   {!criteria.document_id&&results.total_groups>0&&<nav className="corpus-actions" aria-label="Trang bản công bố khớp"><button disabled={!results.offset} onClick={()=>search({...criteria,offset:Math.max(0,criteria.offset-results.limit)})}>Bản công bố trước</button><span>{results.offset+1}–{Math.min(results.total_groups,results.offset+results.limit)} / {results.total_groups}</span><button disabled={results.offset+results.limit>=results.total_groups} onClick={()=>search({...criteria,offset:criteria.offset+results.limit})}>Bản công bố sau</button></nav>}
  </section>}
 </div>;
}
