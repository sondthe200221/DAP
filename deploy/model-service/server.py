"""Authenticated model gateway for a GPU Docker Space. No public Ollama endpoint."""
import asyncio
import hmac
import os
import subprocess
import time
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse
import uvicorn

MODELS={'bge-m3:567m':'7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab',
        'qwen2.5:7b':'845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e'}
process=None
@asynccontextmanager
async def lifespan(app):
    global process
    if not os.environ.get('VIETLEGAL_MODEL_API_KEY'):raise RuntimeError('Set private model API key before exposing this service')
    process=subprocess.Popen(['ollama','serve'])
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            for _ in range(90):
                try:
                    if (await c.get('http://127.0.0.1:11434/api/version')).status_code==200:break
                except httpx.HTTPError:pass
                await asyncio.sleep(1)
            else:raise RuntimeError('Ollama did not start')
        # Pull once per persistent cache; verify the exact embedding/model space afterward.
        for model in MODELS:
            task=await asyncio.create_subprocess_exec('ollama','pull',model)
            if await task.wait()!=0:raise RuntimeError('Model preparation failed')
        async with httpx.AsyncClient(timeout=10) as c:
            tags=(await c.get('http://127.0.0.1:11434/api/tags')).json()['models']
        by={m['name']:m['digest'] for m in tags}
        if any(by.get(name)!=digest for name,digest in MODELS.items()):
            raise RuntimeError('Installed model differs from pinned artifact; do not query the existing index')
        yield
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=20)

app=FastAPI(lifespan=lifespan)
@app.get('/healthz')
def health():return {'status':'ready'}
@app.api_route('/api/{endpoint}',methods=['GET','POST'])
async def proxy(endpoint:str,request:Request):
    expected='Bearer '+os.environ['VIETLEGAL_MODEL_API_KEY']
    if not hmac.compare_digest(request.headers.get('authorization',''),expected):raise HTTPException(401,'Unauthorized')
    if endpoint not in {'tags','chat','embed'}:raise HTTPException(404)
    payload=None
    if endpoint!='tags':
        raw=await request.body()
        if len(raw)>512*1024:raise HTTPException(413)
        try:payload=__import__('json').loads(raw)
        except Exception:raise HTTPException(422)
        if payload.get('model') not in MODELS:raise HTTPException(422,'Unsupported model')
        options=payload.setdefault('options',{})
        options['num_ctx']=min(int(options.get('num_ctx',8192)),8192)
        options['num_predict']=min(int(options.get('num_predict',1400)),2400)
        if endpoint=='embed':options['num_gpu']=0
        payload['stream']=False
    async with httpx.AsyncClient(timeout=300) as c:
        r=await c.request('GET' if endpoint=='tags' else 'POST','http://127.0.0.1:11434/api/'+endpoint,json=payload)
    return JSONResponse(r.json(),status_code=r.status_code)
if __name__=='__main__':uvicorn.run(app,host='0.0.0.0',port=int(os.environ.get('PORT','7860')))
