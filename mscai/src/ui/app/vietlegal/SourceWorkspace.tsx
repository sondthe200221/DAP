"use client";
import {RefObject,useCallback,useEffect,useRef,useState} from 'react';
import DocumentReader from './documents/DocumentReader';
import {sourceName} from './friendly-language';

export type SourceTarget={recordId:string;key:number;asOf?:string;anchor?:string;find?:string};
type Evidence={label:string;recordId:string;title:string};
type Props={target:SourceTarget;evidence:Evidence[];background:RefObject<HTMLDivElement>;onOpen:(record:string,trigger?:HTMLElement)=>void;onClose:()=>void};

export default function SourceWorkspace({target,evidence,background,onOpen,onClose}:Props){
 const panel=useRef<HTMLElement>(null);
 const close=useRef<HTMLButtonElement>(null);
 const body=useRef<HTMLDivElement>(null);
 const [expanded,setExpanded]=useState(false);
 const [mobile,setMobile]=useState(false);
 const [record,setRecord]=useState(target.recordId);
 const [sourceLabel,setSourceLabel]=useState('');
 const recordChanged=useCallback((value:string,label:string)=>{setRecord(value);setSourceLabel(label);body.current?.scrollTo({top:0});},[]);
 const modal=mobile||expanded;
 const closeAction=useRef(onClose);closeAction.current=onClose;
 useEffect(()=>{const media=window.matchMedia('(max-width:1050px)');const update=()=>setMobile(media.matches);update();media.addEventListener('change',update);return()=>media.removeEventListener('change',update);},[]);
 useEffect(()=>{setRecord(target.recordId);setSourceLabel('');body.current?.scrollTo({top:0});close.current?.focus({preventScroll:true});},[target.key,target.recordId]);
 useEffect(()=>{
  const element=background.current;if(!modal||!element)return;
  element.inert=true;return()=>{element.inert=false;};
 },[modal,background]);
 useEffect(()=>{
  const keydown=(event:KeyboardEvent)=>{
   // Let native select/date controls handle Escape while they have focus.
   if(event.key==='Escape'&&!(event.target instanceof HTMLSelectElement)&&!(event.target instanceof HTMLInputElement&&event.target.type==='date')){event.preventDefault();closeAction.current();return;}
   if(event.key!=='Tab'||!modal||!panel.current)return;
   const items=Array.from(panel.current.querySelectorAll<HTMLElement>('a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),summary,[tabindex="0"]')).filter(item=>item.getClientRects().length>0);
   const first=items[0],last=items[items.length-1];
   if(event.shiftKey&&(document.activeElement===first||!panel.current.contains(document.activeElement))){event.preventDefault();last?.focus();}
   else if(!event.shiftKey&&(document.activeElement===last||!panel.current.contains(document.activeElement))){event.preventDefault();first?.focus();}
  };
  window.addEventListener('keydown',keydown);return()=>window.removeEventListener('keydown',keydown);
 },[modal]);
 return <aside ref={panel} id="source-workspace" className="source-workspace" data-modal={modal} role={modal?'dialog':'region'} aria-modal={modal||undefined} aria-labelledby="source-workspace-title">
  <header className="source-workspace-header">
   <div><h2 id="source-workspace-title">Đọc và kiểm tra nguồn</h2><p>Giữ nguyên câu hỏi và kết quả tra cứu</p></div>
   <div className="source-workspace-actions">
    {!mobile&&<button aria-pressed={expanded} onClick={()=>setExpanded(value=>!value)}>{expanded?'Thu về bên cạnh':'Mở rộng'}</button>}
    <button ref={close} onClick={onClose} aria-label="Đóng phần đọc nguồn">Đóng ×</button>
   </div>
  </header>
  <div className="source-workspace-context">
   {sourceLabel&&<p className="source-workspace-identity" title={sourceLabel}>{sourceLabel}</p>}
   {!!evidence.length&&<nav aria-label="Nguồn trong kết quả">{evidence.map(item=><button key={item.label} title={item.title} aria-pressed={record===item.recordId} onClick={event=>onOpen(item.recordId,event.currentTarget)}>{sourceName(item.label)}</button>)}</nav>}
   <a href={`/vietlegal/documents?record=${encodeURIComponent(record)}${record===target.recordId&&target.find?`&find=${encodeURIComponent(target.find)}`:''}${record===target.recordId?target.anchor||'':''}`} target="_blank" rel="noopener noreferrer">Mở nguồn toàn trang ↗</a>
   {target.asOf&&<p>Ngày tình huống: {target.asOf}. Các công cụ đối chiếu được điền sẵn mốc này; bạn có thể đổi ngày để kiểm tra.</p>}
  </div>
  <div ref={body} className="source-workspace-body"><DocumentReader key={target.key} embedded recordId={target.recordId} initialAsOf={target.asOf} initialAnchor={target.anchor} initialFind={target.find} onRecordChange={recordChanged}/></div>
 </aside>;
}
