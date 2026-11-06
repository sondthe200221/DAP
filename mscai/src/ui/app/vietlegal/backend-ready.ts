/** Wake the gateway before authentication; credentials are submitted only once. */
export async function waitForBackend(options:{timeoutMs?:number;pollMs?:number;onWaiting?:()=>void}={}) {
 const deadline=Date.now()+(options.timeoutMs??90000);
 let waiting=false;
 while(Date.now()<deadline){
  try{
   const remaining=Math.max(1,deadline-Date.now());
   const signal=AbortSignal.timeout(Math.min(15000,remaining));
   let response=await fetch('/backend-api/healthz',{cache:'no-store',credentials:'same-origin',signal});
   // The local full API exposes /health; the lightweight cloud API exposes /healthz.
   if(response.status===404)response=await fetch('/backend-api/health',{cache:'no-store',credentials:'same-origin',signal});
   if(response.ok){const value=await response.json();if(value.status==='ok')return;}
  }catch{ /* Cold starts may return HTML 502 pages, abort or disconnect. */ }
  if(!waiting){waiting=true;options.onWaiting?.();}
  const delay=Math.min(options.pollMs??2000,Math.max(0,deadline-Date.now()));
  if(delay>0)await new Promise(resolve=>setTimeout(resolve,delay));
 }
 throw new Error('Chưa kết nối được máy chủ sau thời gian chờ. Vui lòng kiểm tra trạng thái dịch vụ rồi thử lại.');
}
