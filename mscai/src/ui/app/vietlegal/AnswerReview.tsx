import {BookOpenCheck,MessageSquareText,CheckCircle2,Info} from 'lucide-react';
import {readableCitations,reviewReasons} from './friendly-language';

type Claim={claim:string;label:string;confidence:number|null;reason?:string;accepted?:boolean};
export type Review={l1?:{passed:boolean;cited?:string[];invalid?:string[]};l2?:{status:string;decision?:string;warning?:string;claim_count?:number;claims?:Claim[]}};

export default function AnswerReview({audit,status}:{audit:Review;status:string}) {
  const first=audit.l1;
  const second=audit.l2;
  const supported=second?.status==='supported'&&second?.decision!=='block';
  const pending=!second||['disabled','unavailable'].includes(second.status);
  return <section className="answer-review" aria-label="Kiểm tra câu trả lời">
    <div className="answer-review-heading"><h3>Câu trả lời đã được kiểm tra thế nào?</h3><p>Kiểm tra tự động giúp bạn đối chiếu; chưa thay thế việc đọc văn bản và xem tình tiết thực tế.</p></div>
    <div className="answer-review-steps">
      <div className="answer-review-step"><BookOpenCheck size={21}/><div><strong>1. Kiểm tra nguồn trích dẫn</strong><p>{first?.passed?'Các trích dẫn khớp với nguồn tìm được.':first?'Có trích dẫn chưa xác định được nguồn.':'Lượt này chưa có câu trả lời để kiểm tra trích dẫn.'}</p></div><span className={first?.passed?'review-state review-ok':'review-state'}>{first?.passed?'Đã kiểm tra':first?'Cần xem lại':'Chưa thực hiện'}</span></div>
      <div className="answer-review-step"><MessageSquareText size={21}/><div><strong>2. Đối chiếu nội dung với nguồn</strong><p>{supported?'Bộ kiểm tra tự động tìm được căn cứ hỗ trợ các nhận định.':!first?.passed?'Thực hiện sau khi xác định được các nguồn trích dẫn.':pending?'Chưa hoàn tất đối chiếu nội dung của kết quả này.':'Có nhận định chưa đủ căn cứ hoặc chưa giữ đúng điều kiện, ngoại lệ.'}</p></div><span className={supported?'review-state review-ok':'review-state'}>{supported?'Đã đối chiếu':pending?'Chưa thực hiện':'Cần xem lại'}</span></div>
    </div>
    {second?.claims?.length ? <details className="review-details"><summary>Xem nhận định nào đã có căn cứ · {second.claim_count??second.claims.length} nhận định</summary>
      {second.claims.map((claim,i)=>{
        const accepted=claim.accepted??(claim.label==='entailment'&&claim.confidence!==null&&claim.confidence>=.8);
        const label=claim.label==='clarification'?'Cần bổ sung thông tin':accepted?'Tìm được hỗ trợ trong nguồn':claim.label==='contradiction'?'Có dấu hiệu trái với nguồn':'Chưa đủ căn cứ xác nhận';
        return <article className="review-claim" key={i}><strong>{accepted?<CheckCircle2 size={15}/>:<Info size={15}/>} Nhận định {i+1} · {label}</strong><p>{readableCitations(claim.claim)}</p>{claim.reason&&reviewReasons[claim.reason]&&<small>{reviewReasons[claim.reason]}</small>}</article>;
      })}
      {status!=='answered'&&<p className="review-note">Các câu phía trên là phần đang được kiểm tra, chưa phải kết luận của trợ lý. Bản trả lời chưa đạt được giữ lại.</p>}
    </details>:null}
    <p className="review-note">Kết quả này chưa xác nhận văn bản còn hiệu lực hoặc áp dụng đúng cho hồ sơ của bạn.</p>
  </section>;
}
