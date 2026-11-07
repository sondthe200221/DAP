"use client";
import {FormEvent,useEffect,useState} from 'react';
import './conversation.css';
import {waitForBackend} from './backend-ready';

const API='/backend-api/api/v2';
type Profile={id:string;username:string;role:string};
type Conversation={id:string;title:string};
type Evidence={id:string;article_title:string;law_name:string;article:string;source:string;source_url?:string;excerpt:string};
type Result={status:string;answer:string;evidence:Record<string,Evidence>;elapsed_ms?:number;repair_attempted?:boolean;
 review?:{answer_complete:boolean;critical_missing:string[];claims:{claim_id:number;label:string;reason:string}[]};
 publication?:{published_claim_ids:number[];withheld_claims:{claim_id:number;reason:string}[];coverage_missing:string[]};
 verified_claims?:{id:number;text:string;source_ids:string[]}[];
 plan?:{intent_status:string;information_status:string;missing:string[];reference_status:string}};
type Message={id:string;role:string;content:string;detail?:{result?:Result;request_id?:string}};
type PendingTurn={cid:string;text:string;requestId:string};
type Upload={id:string;filename:string;state:string;scope:string;error?:string;metadata?:Record<string,unknown>};
const stages:Record<string,string>={understanding:'Đang hiểu tình huống và ngữ cảnh',retrieval:'Đang tìm nguồn liên quan',generation:'Đang soạn câu trả lời',review:'Đang đối chiếu nội dung với nguồn',repair:'Đang chỉnh phần chưa đủ căn cứ'};
const uploadStates:Record<string,string>={queued:'Chờ xử lý',processing:'Đang đọc và lập chỉ mục',ready:'Sẵn sàng',review:'Chờ quản trị viên kiểm tra',failed:'Xử lý chưa thành công',deleted:'Đã xóa'};
async function request(path:string,options:RequestInit={}){
 const r=await fetch(API+path,{...options,credentials:'same-origin',cache:'no-store'});
 if(!r.ok){const v=await r.json().catch(()=>({}));const unavailable=[502,503,504].includes(r.status);throw new Error(typeof v.detail==='string'?v.detail:unavailable?'Máy chủ đang khởi động hoặc tạm thời chưa kết nối được. Vui lòng đợi rồi thử lại.':'Không hoàn tất yêu cầu. Vui lòng thử lại.');}
 return r.json();
}
const json=(value:unknown)=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});

export default function ConversationWorkspace(){
 const [profile,setProfile]=useState<Profile|null>(null),[checking,setChecking]=useState(true);
 const [username,setUsername]=useState(''),[password,setPassword]=useState('');
 const [conversations,setConversations]=useState<Conversation[]>([]),[selected,setSelected]=useState('');
 const [messages,setMessages]=useState<Message[]>([]),[question,setQuestion]=useState('');
 const [uploads,setUploads]=useState<Upload[]>([]),[uploadScope,setUploadScope]=useState('private');
 const [busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[progress,setProgress]=useState('');
 const [pending,setPending]=useState<PendingTurn|null>(null);
 const [view,setView]=useState<{filename:string;text:string}|null>(null);
 const [publication,setPublication]=useState<{id:string;title:string;number:string;source_url:string;publication_date:string;legal_status_note:string;extraction_checked:boolean}|null>(null);
 async function list(){setConversations(await request('/conversations'));}
 async function files(cid=selected){setUploads(await request('/uploads'+(cid?'?conversation_id='+cid:'')));}
 useEffect(()=>{request('/auth/me').then(async u=>{setProfile(u);setConversations(await request('/conversations'));}).catch(()=>{}).finally(()=>setChecking(false));},[]);
 useEffect(()=>{if(!profile)return;files().catch(()=>{});const timer=setInterval(()=>files().catch(()=>{}),5000);return()=>clearInterval(timer);},[profile,selected]);
 async function login(e:FormEvent){e.preventDefault();setNotice('');setBusy(true);try{await waitForBackend({onWaiting:()=>setNotice('Đang chờ máy chủ khởi động. Yêu cầu đăng nhập sẽ được gửi khi kết nối sẵn sàng…')});setNotice('');setProfile(await request('/auth/login',json({username,password})));setPassword('');await list();}catch(e){setNotice((e as Error).message);}finally{setBusy(false);}}
 async function create(){const c=await request('/conversations',json({title:'Cuộc trao đổi mới'}));setSelected(c.id);setMessages([]);setQuestion('');setPending(null);await list();return c.id as string;}
 async function open(cid:string){setNotice('');try{const c=await request('/conversations/'+cid);setSelected(cid);setMessages(c.messages);setQuestion('');const last:Message|undefined=c.messages.at(-1);setPending(last?.role==='user'&&last.detail?.request_id?{cid,text:last.content,requestId:last.detail.request_id}:null);}catch(e){setNotice((e as Error).message);}}
 async function send(e:FormEvent){
  e.preventDefault();if(!question.trim()||busy||pending)return;
  const text=question.trim();setQuestion('');await submit(text);
 }
 async function submit(text:string,retry?:PendingTurn){
  if(busy)return;setBusy(true);setNotice('');setProgress(stages.understanding);
  try{
   const cid=retry?.cid||selected||await create();const requestId=retry?.requestId||crypto.randomUUID();
   setPending({cid,text,requestId});if(!retry)setMessages(old=>[...old,{id:crypto.randomUUID(),role:'user',content:text}]);
   const r=await fetch(API+'/conversations/'+cid+'/stream',{...json({message:text,request_id:requestId}),credentials:'same-origin'});
   if(!r.ok||!r.body){const v=await r.json().catch(()=>({}));throw new Error(v.detail||'Không kết nối được hội thoại.');}
   const reader=r.body.getReader(),decoder=new TextDecoder();let buffer='',received=false;
   while(true){const {done,value}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});
    let boundary;while((boundary=buffer.indexOf('\n\n'))>=0){const block=buffer.slice(0,boundary);buffer=buffer.slice(boundary+2);
     const event=block.split('\n').find(l=>l.startsWith('event:'))?.slice(6).trim();const raw=block.split('\n').filter(l=>l.startsWith('data:')).map(l=>l.slice(5).trim()).join('\n');if(!raw)continue;
     const data=JSON.parse(raw);if(event==='status')setProgress(stages[data.stage]||'Đang xử lý');
     if(event==='error')throw new Error(data.message);
     if(event==='result'){received=true;setPending(null);setMessages(old=>[...old,{id:crypto.randomUUID(),role:'assistant',content:data.answer,detail:{result:data}}]);}
    }
   }
   if(!received)throw new Error('Kết nối kết thúc trước khi có kết quả. Mở lại hội thoại để kiểm tra lượt đã lưu.');
   await list();
  }catch(e){setNotice((e as Error).message);}finally{setBusy(false);setProgress('');}
 }
 async function upload(file:File){setNotice('');try{const cid=selected||await create();const form=new FormData();form.append('file',file);form.append('scope',uploadScope);if(uploadScope==='private')form.append('conversation_id',cid);await request('/uploads',{method:'POST',body:form});setNotice('Đã nhận tài liệu. Bạn có thể tiếp tục trao đổi trong lúc hệ thống xử lý.');await files(cid);}catch(e){setNotice((e as Error).message);}}
 async function inspect(u:Upload){try{setView(await request('/uploads/'+u.id+'/text'));}catch(e){setNotice((e as Error).message);}}
 async function remove(u:Upload){if(!window.confirm('Xóa tài liệu khỏi các lượt truy xuất mới? Nội dung đã lưu trong lịch sử hội thoại vẫn được giữ.'))return;try{await request('/uploads/'+u.id+'/delete',json({}));await files();}catch(e){setNotice((e as Error).message);}}
 async function publish(e:FormEvent){e.preventDefault();if(!publication)return;try{await request('/uploads/'+publication.id+'/publish',json(publication));setPublication(null);await files();setNotice('Đã công bố văn bản vào kho truy xuất chung. Quan hệ sửa đổi cần được đối chiếu riêng.');}catch(e){setNotice((e as Error).message);}}
 function exportedThread(){return messages.map(m=>{
  const sources=Object.entries(m.detail?.result?.evidence||{}).map(([id,r])=>
   `${id.replace('E','Nguồn ')}: ${r.article_title}\n${r.law_name||''}\n${r.excerpt}\n${r.source==='case_document'||r.source==='uploaded_law'?new URL(r.source_url||'',window.location.origin).href:window.location.origin+'/vietlegal/documents?record='+encodeURIComponent(r.id)}`).join('\n\n');
  return (m.role==='user'?'Bạn':'VietLegal')+':\n'+m.content.replace(/\[E(\d+)\]/g,'[Nguồn $1]')+(sources?'\n\nCác nguồn:\n'+sources:'');
 }).join('\n\n--------------------\n\n');}
 async function copyThread(){try{await navigator.clipboard.writeText(exportedThread());setNotice('Đã sao chép cuộc trao đổi kèm nguồn.');}catch{setNotice('Trình duyệt chưa cho phép sao chép. Bạn có thể tải cuộc trao đổi.');}}
 function downloadThread(){const url=URL.createObjectURL(new Blob(['\ufeff',exportedThread()],{type:'text/plain;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download='VietLegal-cuoc-trao-doi.txt';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 if(checking)return <main className="vl-chat"><p>Đang kết nối…</p></main>;
 return <main className="vl-chat">
  <header className="chat-header"><div><a href="/vietlegal" className="chat-brand">VietLegal</a><p>Trao đổi tình huống và kiểm tra căn cứ pháp lý</p></div><nav><a href="/vietlegal/lookup">Tìm và đọc văn bản</a>{profile&&<button onClick={async()=>{await request('/auth/logout',json({}));setProfile(null);setMessages([]);setSelected('');}}>Đăng xuất · {profile.username}</button>}</nav></header>
  {notice&&<p role="status" className="chat-notice">{notice}</p>}
  {!profile?<section className="chat-login"><h1>Đăng nhập để bắt đầu cuộc trao đổi</h1><p>Hội thoại và tài liệu được lưu riêng theo tài khoản. Liên hệ quản trị viên để nhận tài khoản thử nghiệm.</p><form onSubmit={login}><label>Tên tài khoản<input autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} required/></label><label>Mật khẩu<input type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required/></label><button disabled={busy}>{busy?'Đang kết nối…':'Đăng nhập'}</button></form><p><a href="/vietlegal/lookup">Mở thư viện văn bản chung →</a></p></section>:<div className="chat-layout">
   <aside className="chat-sidebar"><button disabled={busy} onClick={()=>create().catch(e=>setNotice(e.message))}>＋ Cuộc trao đổi mới</button><h2>Cuộc trao đổi của bạn</h2>{conversations.map(c=><button disabled={busy} className={selected===c.id?'chat-selected':''} key={c.id} onClick={()=>open(c.id)}>{c.title}</button>)}
    <h2>Tài liệu liên quan</h2><p>PDF có chữ, DOCX hoặc TXT, tối đa 25 MiB. Bản scan cần OCR trước.</p>{profile.role==='admin'&&<label>Phạm vi tải lên<select value={uploadScope} onChange={e=>setUploadScope(e.target.value)}><option value="private">Hồ sơ riêng của cuộc trao đổi</option><option value="shared">Văn bản pháp luật chung — cần duyệt</option></select></label>}
    <label className="upload-button">＋ Tải tài liệu<input type="file" accept=".pdf,.docx,.txt" onChange={e=>{const f=e.target.files?.[0];if(f)upload(f);e.target.value='';}}/></label>
    <div className="chat-files">{uploads.map(u=><article key={u.id}><strong>{u.filename}</strong><small>{u.scope==='private'?'Hồ sơ riêng':'Kho chung'} · {uploadStates[u.state]||u.state}</small>{u.error&&<p className="chat-error">{u.error}</p>}<div><button onClick={()=>inspect(u)}>Đọc</button>{u.state==='failed'&&<button onClick={()=>request('/uploads/'+u.id+'/retry',json({})).then(()=>files()).catch(e=>setNotice(e.message))}>Thử lại</button>}{profile.role==='admin'&&u.state==='review'&&<button onClick={()=>setPublication({id:u.id,title:u.filename,number:'',source_url:'',publication_date:'',legal_status_note:'Chưa xác minh đầy đủ hiệu lực và các quan hệ sửa đổi.',extraction_checked:false})}>Duyệt công bố</button>}<button onClick={()=>remove(u)}>Xóa</button></div></article>)}</div>
   </aside>
   <section className="chat-main" aria-label="Nội dung hội thoại">{!!messages.length&&<nav aria-label="Lưu cuộc trao đổi" style={{display:'flex',gap:10,justifyContent:'flex-end',marginBottom:16}}><button disabled={busy} onClick={copyThread}>Sao chép kèm nguồn</button><button disabled={busy} onClick={downloadThread}>Tải cuộc trao đổi</button></nav>}<div className="chat-messages" aria-live="polite">{messages.length===0&&<div className="chat-welcome"><h1>Bạn đang gặp tình huống gì?</h1><p>Bạn có thể kể sự việc, hỏi tiếp hoặc đính kèm hồ sơ. Khi chưa rõ chủ thể hoặc điều kiện, trợ lý sẽ hỏi thêm.</p><p>Nguồn pháp luật và tài liệu bạn cung cấp được phân biệt trong kết quả.</p></div>}
    {messages.map(m=><article key={m.id} className={'chat-message chat-'+m.role}><strong>{m.role==='user'?'Bạn':'VietLegal'}</strong><div className="chat-answer">{m.role==='assistant'?m.content.replace(/\[E(\d+)\]/g,'[Nguồn $1]'):m.content}</div>{m.detail?.result&&<AnswerDetail result={m.detail.result}/>}</article>)}{busy&&<p role="status" className="chat-progress">{progress}…</p>}
    </div>{pending&&!busy&&<div className="chat-notice"><p>Lượt hỏi vừa rồi chưa nhận được kết quả. Thử lại sẽ dùng đúng lượt đã lưu.</p><button onClick={()=>submit(pending.text,pending)}>Thử lại lượt hỏi</button> <button onClick={()=>open(pending.cid)}>Kiểm tra kết quả đã lưu</button></div>}<form className="chat-composer" onSubmit={send}><label htmlFor="chat-question">Tiếp tục trao đổi</label><textarea id="chat-question" value={question} onChange={e=>setQuestion(e.target.value)} maxLength={6000} placeholder="Mô tả tình huống hoặc hỏi tiếp về nội dung vừa trao đổi…" rows={3} disabled={busy||!!pending}/><div><small>Đối chiếu nguồn trước khi quyết định cho hồ sơ thực tế.</small><button disabled={busy||!!pending||!question.trim()}>Gửi câu hỏi →</button></div></form></section>
  </div>}
  {view&&<div className="chat-modal"><section><button onClick={()=>setView(null)}>Đóng</button><h2>{view.filename}</h2><pre>{view.text||'Tài liệu chưa xử lý xong.'}</pre></section></div>}
  {publication&&<div className="chat-modal"><section><button onClick={()=>setPublication(null)}>Đóng</button><h2>Kiểm tra văn bản trước khi công bố</h2><p>Đọc bản trích xuất, kiểm tra số hiệu và nguồn gốc. Công bố không tự xác nhận mọi quan hệ sửa đổi hoặc hiệu lực.</p><form onSubmit={publish}>{(['title','number','source_url','publication_date','legal_status_note'] as const).map(k=><label key={k}>{{title:'Tên văn bản',number:'Số hiệu',source_url:'URL công bố chính thức',publication_date:'Ngày công bố',legal_status_note:'Ghi chú hiệu lực và giới hạn'}[k]}<input type={k==='publication_date'?'date':k==='source_url'?'url':'text'} required value={publication[k]} onChange={e=>setPublication({...publication,[k]:e.target.value})}/></label>)}<label><input type="checkbox" checked={publication.extraction_checked} onChange={e=>setPublication({...publication,extraction_checked:e.target.checked})}/> Tôi đã kiểm tra nội dung trích xuất và thông tin nguồn.</label><button disabled={!publication.extraction_checked}>Công bố vào kho chung</button></form></section></div>}
 </main>;
}

function AnswerDetail({result}:{result:Result}){
 const entries=Object.entries(result.evidence||{});
 return <div className="chat-result">{result.plan?.missing?.length?<p>Thông tin cần làm rõ: {result.plan.missing.join('; ')}</p>:null}
  {result.review&&<details><summary>Đối chiếu nội dung với nguồn</summary><p>Đánh giá tự động hỗ trợ đọc nguồn, chưa chứng nhận tính đúng pháp lý.</p>{result.review.claims.map(c=>{
   const withheld=result.publication?.withheld_claims.find(w=>w.claim_id===c.claim_id);
   return <div key={c.claim_id}><p>Ý {c.claim_id}: {{supported:'Có nguồn hỗ trợ',unsupported:'Chưa đủ nguồn',contradicted:'Có dấu hiệu mâu thuẫn',needs_context:'Cần thêm ngữ cảnh'}[c.label]||c.label} — {c.reason}</p>{withheld&&<p>Chưa đưa ý này vào câu trả lời: {withheld.reason}</p>}</div>;
  })}{result.verified_claims&&result.status!=='answered'&&<p>Các phần đã đối chiếu cần được đọc cùng điều kiện và giới hạn của toàn bộ câu trả lời.</p>}</details>}
  {!!entries.length&&<details open={result.status!=='answered'}><summary>Các nguồn dùng trong lượt trả lời ({entries.length})</summary>{entries.map(([id,r])=><article className="chat-source" key={id}><span>{id.replace('E','Nguồn ')} · {r.source==='case_document'?'Hồ sơ bạn cung cấp':'Tài liệu pháp luật'}</span><h3>{r.article_title}</h3><p>{r.law_name}</p><pre>{r.excerpt}</pre>{r.source==='case_document'||r.source==='uploaded_law'?<a href={r.source_url} target="_blank" rel="noopener noreferrer">Tải tài liệu nguồn ↗</a>:<a href={'/vietlegal/documents?record='+encodeURIComponent(r.id)} target="_blank" rel="noopener noreferrer">Đọc và kiểm tra nguồn ↗</a>}</article>)}</details>}
 </div>;
}
