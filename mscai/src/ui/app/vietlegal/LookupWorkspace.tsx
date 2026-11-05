"use client";
import {useRef,useState} from "react";
import SourceWorkspace,{SourceTarget} from "./SourceWorkspace";
import OfficialPublications from "./OfficialPublications";
import CorpusSearch from "./CorpusSearch";
import SupplementSearch from "./SupplementSearch";
import "./source-workspace.css";
import "./friendly-interface.css";
import "./conversation.css";

export default function LookupWorkspace(){
 const [target,setTarget]=useState<SourceTarget|null>(null);
 const sequence=useRef(0),trigger=useRef<HTMLElement|null>(null),background=useRef<HTMLDivElement>(null);
 function open(recordId:string,element?:HTMLElement,anchor?:string,find?:string){
  if(element&&!element.closest('.source-workspace'))trigger.current=element;
  setTarget({recordId,key:++sequence.current,anchor,find});
 }
 function close(){setTarget(null);requestAnimationFrame(()=>trigger.current?.isConnected&&trigger.current.focus({preventScroll:true}));}
 return <div className="vl-chat">
  <div ref={background}>
   <header className="chat-header"><div><a className="chat-brand" href="/vietlegal">VietLegal</a><p>Tìm và đọc văn bản pháp luật</p></div>
    <nav><a href="/vietlegal">Trao đổi với trợ lý →</a><a href="/vietlegal/documents">Thư viện văn bản →</a></nav></header>
   <main style={{maxWidth:1160,margin:'28px auto'}}>
    <h1 style={{fontSize:26}}>Bạn muốn tìm quy định nào?</h1>
    <p>Nhập cụm từ hoặc số điều để tìm đúng đoạn. Mở kết quả để đọc đầy đủ, đối chiếu thay đổi và xem hướng dẫn.</p>
    <CorpusSearch onOpen={open} onSearch={()=>setTarget(null)}/>
    <section style={{marginTop:28}}><h2 style={{fontSize:20}}>Các nguồn và tài liệu bổ sung</h2>
     <OfficialPublications onRead={open}/><SupplementSearch/>
    </section>
   </main>
  </div>
  {target&&<SourceWorkspace target={target} evidence={[]} background={background} onOpen={open} onClose={close}/>}
 </div>;
}
