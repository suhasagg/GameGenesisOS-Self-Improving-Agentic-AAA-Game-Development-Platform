"""Paid offline cinematic adapter; never used by the production planner automatically."""
import httpx, time, os
from urllib.parse import urlsplit

class Runway:
    def __init__(self,key=None,client=None):
        key=key or os.getenv('RUNWAYML_API_SECRET')
        if not key: raise RuntimeError('RUNWAYML_API_SECRET missing')
        self.client=client or httpx.Client(base_url='https://api.dev.runwayml.com/v1/',headers={'Authorization':f'Bearer {key}','X-Runway-Version':'2024-11-06'},timeout=30)
    def submit(self, *, model:str, prompt_image:str, prompt_text:str, duration:int, ratio:str, approved:bool):
        if not approved: raise PermissionError('explicit paid-generation approval required')
        if urlsplit(prompt_image).scheme!='https' or not 1<=duration<=10 or not 1<=len(prompt_text)<=1000: raise ValueError('invalid cinematic request')
        # Do not automatically retry POST: timeout could have created a billable task.
        r=self.client.post('image_to_video',json={'model':model,'promptImage':prompt_image,'promptText':prompt_text,'duration':duration,'ratio':ratio}); r.raise_for_status(); return r.json()['id']
    def submit_mesh(self, *, model: str, approved: bool, prompt_text: str | None = None, references: list[dict] | None = None):
        """Submit an approved text- or image-to-GLB asset generation task.

        Reference images must be authorized, pre-hosted HTTPS images of one original subject.
        This adapter never uploads Drive references or acquires rights on the caller's behalf.
        """
        if not approved: raise PermissionError('explicit paid-generation and reference-use approval required')
        caps={'trellis_2':1,'tripo3d_h3_1':4,'tripo3d_h3_5':4,'hunyuan_3d_3_1_pro':8}
        if model not in caps or bool(prompt_text)==bool(references): raise ValueError('select an allowed mesh model and exactly one input mode')
        if prompt_text:
            if model=='trellis_2' or not prompt_text.strip() or len(prompt_text)>1024: raise ValueError('model/text input not supported')
            endpoint='text_to_mesh'; payload={'model':model,'promptText':prompt_text}
        else:
            if not 1<=len(references)<=caps[model]: raise ValueError('invalid number of reference views')
            normalized=[]
            for ref in references:
                if set(ref)-{'uri','type'} or not isinstance(ref.get('uri'),str) or urlsplit(ref['uri']).scheme!='https' or not urlsplit(ref['uri']).hostname: raise ValueError('authorized HTTPS image URI required')
                normalized.append(dict(ref))
            if model=='trellis_2': payload={'model':model,'imageUri':normalized[0]['uri']}
            else:
                types=[ref.get('type','front') for ref in normalized]
                if model.startswith('tripo'):
                    expected=['front','left','back','right'][:len(normalized)]
                    if len(normalized)>1 and (any('type' not in x for x in normalized) or set(types)!=set(expected)): raise ValueError('Tripo multi-view requires ordered contiguous front, left, back, right views')
                    if len(normalized)==1 and types[0] not in ('front','left','back','right'): raise ValueError('invalid Tripo view')
                    normalized.sort(key=lambda x: ['front','left','back','right'].index(x.get('type','front')))
                else:
                    allowed={'front','left','back','right','top','bottom','left_front','right_front'}
                    if set(types)-allowed or 'front' not in types or len(set(types))!=len(types): raise ValueError('Hunyuan requires front and unique supported views')
                payload={'model':model,'referenceImages':normalized}
            endpoint='image_to_mesh'
        r=self.client.post(endpoint,json=payload); r.raise_for_status(); return r.json()['id']
    def wait(self,task_id:str,timeout_s=300):
        if not task_id or not all(c.isalnum() or c in '-_' for c in task_id) or timeout_s<=0: raise ValueError('invalid task')
        deadline=time.monotonic()+timeout_s
        while time.monotonic()<deadline:
            r=self.client.get('tasks/'+task_id); r.raise_for_status(); data=r.json()
            if data['status']=='SUCCEEDED': return data['output']
            if data['status'] in ('FAILED','CANCELLED','CANCELED'): raise RuntimeError(f'Runway task {data["status"]}')
            time.sleep(min(5,max(0,deadline-time.monotonic())))
        raise TimeoutError('Runway task still pending; resume by task ID')
