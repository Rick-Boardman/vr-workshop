"""Run only inside the local ComfyUI container. One fixed image graph, no saved output."""
import asyncio,json,sys,uuid
from aiohttp import ClientSession,WSMsgType

def node(kind,**inputs):
    return dict(class_type=kind,inputs=inputs)

async def render(prompt):
    client=uuid.uuid4().hex
    graph={
        '1':node('CheckpointLoaderSimple',ckpt_name='flux1-schnell-fp8.safetensors'),
        '2':node('CLIPTextEncode',clip=['1',1],text=prompt),
        '3':node('ConditioningZeroOut',conditioning=['2',0]),
        '4':node('EmptySD3LatentImage',width=640,height=512,batch_size=1),
        '5':node('KSampler',model=['1',0],positive=['2',0],negative=['3',0],latent_image=['4',0],
                 steps=4,cfg=1.0,sampler_name='euler',scheduler='simple',denoise=1.0,seed=int(client[:8],16)),
        '6':node('VAEDecode',samples=['5',0],vae=['1',2]),
        '7':node('SaveImageWebsocket',images=['6',0])}
    async with ClientSession() as session:
        async with session.ws_connect('http://127.0.0.1:8188/ws?clientId='+client) as ws:
            async with session.post('http://127.0.0.1:8188/prompt',json=dict(prompt=graph,client_id=client)) as res:
                res.raise_for_status()
                job=(await res.json())['prompt_id']
            receiving=False
            async for msg in ws:
                if msg.type==WSMsgType.BINARY and receiving and msg.data[8:12]==b'\x89PNG':
                    sys.stdout.buffer.write(msg.data[8:])
                    return
                if msg.type!=WSMsgType.TEXT: continue
                event=msg.json()
                data=event['data']
                if data.get('prompt_id')!=job: continue
                if event['type'] in ('execution_error','execution_interrupted','execution_success'): break
                if event['type']=='executing': receiving=data['node']=='7'
    raise RuntimeError('Reference generation failed')

if __name__=='__main__':
    asyncio.run(asyncio.wait_for(render(sys.stdin.buffer.read().decode('utf8')),180))
