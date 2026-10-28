"use client";
import { FormEvent,useEffect,useRef,useState } from 'react';
type Item={id:string;law_id:string;law_name:string;article_title:string;source_url:string;excerpt:string;is_excerpt:boolean;
  metadata:{content_kind:string;source_files:{url:string;format:string;part:number}[]}};
const LABELS:Record<string,string>={form:'Biểu mẫu',annex:'Phụ lục',editorial_note:'Chú thích biên tập',attachment_index_entry:'Mục lục/phần dẫn'};
export default function SupplementSearch(){
  const [query,setQuery]=useState('');const [law,setLaw]=useState('');const [kind,setKind]=useState('');
  const [items,setItems]=useState<Item[]|null>(null);const [busy,setBusy]=useState(false);const [error,setError]=useState('');
  const [total,setTotal]=useState<number|null>(null);const [full,setFull]=useState<Record<string,string>>({});
  const request=useRef<AbortController|null>(null);
  useEffect(()=>()=>request.current?.abort(),[]);
  async function search(event:FormEvent){
    event.preventDefault();if(request.current||query.trim().length<2)return;
    const controller=new AbortController();request.current=controller;setBusy(true);setError('');setItems(null);setFull({});
    try{
      const response=await fetch('/backend-api/api/v1/legal/supplements/search',{method:'POST',signal:controller.signal,
        headers:{'Content-Type':'application/json'},body:JSON.stringify({query,kinds:kind?[kind]:['form','annex'],law_id:law.trim()||null})});
      if(!response.ok)throw new Error('Chưa tra cứu được phụ lục/biểu mẫu. Kiểm tra số hiệu hoặc thử lại.');
      const body=await response.json();setItems(body.results);setTotal(body.total_indexed);
    }catch(cause){if(!controller.signal.aborted)setError(cause instanceof Error?cause.message:'Lỗi kết nối.');}
    finally{request.current=null;setBusy(false);}
  }
  async function expand(item:Item){
    if(full[item.id]){setFull(old=>{const next={...old};delete next[item.id];return next;});return;}
    try{const response=await fetch(`/backend-api/api/v1/legal/records/${encodeURIComponent(item.id)}`);
      if(!response.ok)throw new Error();const row=await response.json();
      if(typeof row.content!=='string')throw new Error();setFull(old=>({...old,[item.id]:row.content}));
    }catch{setError('Không mở được trích đoạn đầy đủ. Bạn vẫn có thể mở tệp gốc.');}
  }
  return <details style={{marginBottom:18,padding:16,border:'1px solid #334155',borderRadius:10,color:'#cbd5e1',fontSize:13}}>
    <summary style={{cursor:'pointer',fontWeight:600}}>Tra cứu phụ lục, biểu mẫu và chú thích nguồn{total!==null?` · ${total.toLocaleString('vi-VN')} trích đoạn`:''}</summary>
    <p style={{color:'#94a3b8',lineHeight:1.7}}>Tìm riêng phần phụ lục/biểu mẫu và chú thích đã trích từ bản gốc có hash. Chú thích là thông tin biên tập, không phải điều luật độc lập. Bố cục bảng và ô điền cần xem trong tệp gốc.</p>
    <form onSubmit={search} style={{display:'flex',gap:10,flexWrap:'wrap'}}>
      <input disabled={busy} aria-label="Tìm nội dung phụ lục hoặc biểu mẫu" maxLength={4000} value={query} onChange={e=>setQuery(e.target.value)} placeholder="Ví dụ: đơn đề nghị hưởng trợ cấp thất nghiệp" style={{flex:'1 1 280px',background:'#090d16',color:'#f1f5f9',border:'1px solid #475569',borderRadius:8,padding:10}}/>
      <input disabled={busy} aria-label="Số hiệu văn bản chứa phụ lục (tùy chọn)" maxLength={100} value={law} onChange={e=>setLaw(e.target.value)} placeholder="Số hiệu, ví dụ 374/2025/NĐ-CP" style={{flex:'1 1 220px',background:'#090d16',color:'#f1f5f9',border:'1px solid #475569',borderRadius:8,padding:10}}/>
      <select disabled={busy} aria-label="Loại trích đoạn bổ sung" value={kind} onChange={e=>setKind(e.target.value)} style={{background:'#090d16',color:'#f1f5f9',border:'1px solid #475569',borderRadius:8,padding:10}}>
        <option value="">Biểu mẫu và phụ lục</option>{Object.entries(LABELS).map(([value,label])=><option key={value} value={value}>{label}</option>)}
      </select><button className="vl-button" disabled={busy||query.trim().length<2}>{busy?'Đang tìm…':'Tìm phần bổ sung'}</button>
    </form>
    {busy&&<button type="button" className="vl-button" style={{marginTop:10}} onClick={()=>request.current?.abort()}>Dừng tìm phụ lục</button>}
    {error&&<p role="alert" style={{color:'#fca5a5'}}>{error}</p>}
    {items&&<div style={{display:'grid',gap:12,marginTop:14}}>
      <p role="status" style={{margin:0}}>{items.length} trích đoạn tìm được{total!==null?` trong ${total.toLocaleString('vi-VN')} trích đoạn bổ sung`:''}</p>
      {items.map(item=><article key={item.id} style={{background:'#111827',border:'1px solid #334155',borderRadius:8,padding:14}}>
        <span style={{color:item.metadata.content_kind==='editorial_note'?'#fcd34d':'#7dd3fc'}}>{LABELS[item.metadata.content_kind]} · {item.law_id}</span>
        <h3 style={{fontSize:14,lineHeight:1.7}}>{item.article_title}</h3>
        <p style={{whiteSpace:'pre-wrap',lineHeight:1.8,maxHeight:full[item.id]?450:260,overflowY:'auto'}}>{full[item.id]||item.excerpt}</p>
        <div style={{display:'flex',gap:12,flexWrap:'wrap',alignItems:'center'}}>
          {item.is_excerpt&&<button className="vl-button" onClick={()=>expand(item)}>{full[item.id]?'Thu gọn trích đoạn':'Đọc trích đoạn đầy đủ'}</button>}
          <a href={item.source_url} target="_blank" rel="noopener noreferrer" style={{color:'#7dd3fc'}}>Trang công bố ↗</a>
          {item.metadata.source_files.map(file=><a key={file.part} href={file.url} target="_blank" rel="noopener noreferrer" style={{color:'#6ee7b7'}}>Bản gốc {file.format.toUpperCase()}{item.metadata.source_files.length>1?` phần ${file.part}`:''} ↗</a>)}
        </div>
      </article>)}
      {items.length===0&&<p>Chưa tìm thấy trích đoạn phù hợp. Thử tên biểu mẫu, số hiệu khác hoặc mở bản gốc trong danh mục văn bản.</p>}
    </div>}
  </details>;
}
