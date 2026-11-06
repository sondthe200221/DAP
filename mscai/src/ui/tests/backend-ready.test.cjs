const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const ts=require('typescript');
const source=fs.readFileSync(path.join(__dirname,'../app/vietlegal/backend-ready.ts'),'utf8');
const code=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
function load(fetch){const exports={};vm.runInNewContext(code,{exports,fetch,AbortSignal,Date,Promise,setTimeout,Error});return exports.waitForBackend;}
test('cold HTML 502 is followed by a health retry; no credentials or POST are sent',async()=>{
 let calls=0,notifications=0;
 const wait=load(async(url,options)=>{assert.equal(options.method,undefined);assert.equal(options.body,undefined);assert.equal(url,'/backend-api/healthz');return ++calls===1?{status:502,ok:false}:{status:200,ok:true,json:async()=>({status:'ok'})};});
 await wait({pollMs:0,onWaiting:()=>notifications++});assert.equal(calls,2);assert.equal(notifications,1);
});
test('local API falls back to health only when healthz is absent',async()=>{
 const urls=[];const wait=load(async(url)=>{urls.push(url);return url.endsWith('healthz')?{status:404,ok:false}:{status:200,ok:true,json:async()=>({status:'ok'})};});
 await wait();assert.deepEqual(urls,['/backend-api/healthz','/backend-api/health']);
});
test('a 200 HTML page is not mistaken for gateway readiness',async()=>{
 let calls=0;const wait=load(async()=>({status:200,ok:true,json:async()=>{if(++calls===1)throw new SyntaxError('HTML');return {status:'ok'};}}));
 await wait({pollMs:0});assert.equal(calls,2);
});
test('unavailable gateway has a bounded wait and returns a useful error',async()=>{
 let calls=0;const wait=load(async()=>{calls++;return {status:503,ok:false};});
 await assert.rejects(wait({timeoutMs:15,pollMs:1}),/Chưa kết nối được máy chủ/);assert.ok(calls>0);
});
