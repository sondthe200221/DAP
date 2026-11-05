"""Real local Gradio queue protocol test; GPU/model responses are explicit test doubles."""
import json
import os
from pathlib import Path
import secrets
import socket
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['GRADIO_ANALYTICS_ENABLED']='False'
os.environ['VIETLEGAL_SPACE_SECRET']=secrets.token_urlsafe(32)

if __name__=='__main__':
    import gradio as gr
    from gradio_client import Client
    from vietlegal.space_worker import SpaceWorker
    from vietlegal.space_rpc import call,pack
    worker=SpaceWorker(lambda:None,lambda p:{'content':'{"test":true}','finish_reason':'stop'})
    with gr.Blocks(analytics_enabled=False) as demo:
        wire=gr.Textbox(visible=False);signature=gr.Textbox(visible=False);result=gr.JSON(visible=False)
        button=gr.Button(visible=False)
        button.click(worker.handle,inputs=[wire,signature],outputs=result,api_name='rpc',concurrency_limit=1)
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    try:
        demo.queue(max_size=8).launch(server_name='127.0.0.1',server_port=port,prevent_thread_lock=True,
                                     quiet=True,show_error=False)
        client=Client(f'http://127.0.0.1:{port}',verbose=False)
        health=call('health',{},client=client)
        if health['status']!='awake':raise AssertionError('Health RPC failed')
        wire,signature=pack('health',{})
        first=client.predict(wire,signature,api_name='/rpc')
        replay=client.predict(wire,signature,api_name='/rpc')
        if not first['ok'] or replay['code']!='invalid_request':raise AssertionError('Replay protection failed')
        generated=call('generate',{'messages':[{'role':'user','content':'Kiểm tra giao thức'}],
                                 'schema':{'type':'object'},'num_ctx':8192,'max_tokens':20},client=client)
        if json.loads(generated['content'])!={'test':True}:raise AssertionError('JSON transport failed')
        report={'passed':True,'gradio_version':gr.__version__,'real_local_gradio_queue':True,
                'signature_and_replay_verified':True,'hidden_components_api_accessible':True,
                'generated_response':'test_double','gpu_tested':False,'huggingface_host_tested':False}
        out=Path(__file__).resolve().parents[1]/'reports/upgrade/gradio-transport.json'
        out.write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps(report))
    finally:
        demo.close()
