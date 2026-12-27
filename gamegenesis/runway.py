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
    def wait(self,task_id:str,timeout_s=300):
        if not task_id or not all(c.isalnum() or c in '-_' for c in task_id) or timeout_s<=0: raise ValueError('invalid task')
        deadline=time.monotonic()+timeout_s
        while time.monotonic()<deadline:
            r=self.client.get('tasks/'+task_id); r.raise_for_status(); data=r.json()
            if data['status']=='SUCCEEDED': return data['output']
            if data['status'] in ('FAILED','CANCELLED','CANCELED'): raise RuntimeError(f'Runway task {data["status"]}')
            time.sleep(min(5,max(0,deadline-time.monotonic())))
        raise TimeoutError('Runway task still pending; resume by task ID')
