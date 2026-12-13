import os, subprocess, time, httpx, sys
from pathlib import Path

def test_real_http_workflow():
    db='/tmp/spendflow-http-test.db'; Path(db).unlink(missing_ok=True)
    env={**os.environ,'DATABASE_URL':os.getenv('TEST_DATABASE_URL', 'sqlite:///'+db),'MCP_API_KEY':'test-secret','SECRET_KEY':'test-session-secret','PYTHONPATH':'backend'}
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--port','8125'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                if httpx.get('http://127.0.0.1:8125/health').status_code==200: break
            except httpx.ConnectError: time.sleep(.1)
        else: raise AssertionError('Server failed to start')
        with httpx.Client(base_url='http://127.0.0.1:8125',follow_redirects=True) as c:
            assert c.get('/api/requests').status_code==401
            assert c.post('/api/login',json={'email':'demo@spendflow.app','password':'bad'}).status_code==401
            token=c.post('/api/login',json={'email':'demo@spendflow.app','password':'SpendFlowDemo2026!'}).json()['token']; h={'Authorization':'Bearer '+token}
            data={'title':'Laptop order','department':'Engineering','vendor':'Dell','requester':'Alex','justification':'Onboarding','items':[{'name':'Laptop','quantity':10,'unit_price':'65000.10'}]}
            r=c.post('/api/requests',headers=h,json=data); assert r.status_code==200,r.text
            item=r.json(); assert item['total']==650001
            data['items'][0]['quantity']=2
            assert c.put('/api/requests/'+str(item['id']),headers=h,json=data).json()['total']==130000.2
            url='/api/requests/'+str(item['id'])+'/transition'
            assert c.post(url,headers=h,json={'action':'approve'}).status_code==409
            assert c.post(url,headers=h,json={'action':'submit'}).status_code==200
            assert c.post(url,headers=h,json={'action':'approve'}).json()['status']=='approved'
            assert c.post(url,headers=h,json={'action':'approve'}).status_code==409
            assert next(x for x in c.get('/api/budgets',headers=h).json() if x['department']=='Engineering')['approved']==130000.2
            assert len(c.get('/api/activity',headers=h).json())==4
            assert c.post('/mcp/',json={}).status_code==401
            mh={'Authorization':'Bearer test-secret','Accept':'application/json, text/event-stream','Content-Type':'application/json'}
            init={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-03-26','capabilities':{},'clientInfo':{'name':'test','version':'1'}}}
            r=c.post('/mcp/',headers=mh,json=init); assert r.status_code==200,r.text
            r=c.post('/mcp',headers=mh,json=init,follow_redirects=False); assert r.status_code==200,r.text
            r=c.post('/mcp/',headers=mh,json={'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}}); assert r.status_code==200 and 'create_purchase_request' in r.text,r.text
            args={'title':'MCP laptop','department':'Engineering','vendor':'Dell','justification':'Onboarding','items':[{'name':'Laptop','quantity':1,'unit_price':'500'}]}
            r=c.post('/mcp/',headers=mh,json={'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'create_purchase_request','arguments':args}}); assert r.status_code==200 and 'MCP laptop' in r.text,r.text
            assert any(x['title']=='MCP laptop' for x in c.get('/api/requests',headers=h).json())
            if os.getenv('TEST_DATABASE_URL'):
                from concurrent.futures import ThreadPoolExecutor
                ids=[]
                for i in range(2):
                    d={'title':f'Concurrent {i}','department':'Marketing','vendor':'Demo','justification':'Test','items':[{'name':'Item','quantity':1,'unit_price':'600000'}]}
                    created=c.post('/api/requests',headers=h,json=d).json(); ids.append(created['id'])
                    assert c.post(f"/api/requests/{created['id']}/transition",headers=h,json={'action':'submit'}).status_code==200
                def approve(i):
                    return httpx.post(f'http://127.0.0.1:8125/api/requests/{i}/transition',headers=h,json={'action':'approve'}).status_code
                with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(approve,ids))
                assert sorted(results)==[200,409], results

    finally:
        proc.terminate(); proc.wait(timeout=5)
