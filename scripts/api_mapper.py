#!/usr/bin/env python3
"""Map the public read-only Krillion API surface."""
import argparse, json, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
BASE='https://playdaily.org'
H={'Origin':BASE,'Referer':BASE+'/krillion','User-Agent':'Mozilla/5.0'}
# GET-only: these endpoints read public data and never submit answers or join modes.
ENDPOINTS=[
 ('/api/krillion/answers', [{'prompt':'x','ticket':'x'},{'q':'x'},{}]),
 ('/api/krillion/blitz/lineup', [{'room':'race2-1','race':'106238','upto':'1'},
   {'room':'race2-1','race':'106238','upto':'1','s':'0','k':'Is6n8Pek-bT1XoO_w1QCv7'},
   {'room':'race2-1','upto':'1'}]),
 ('/api/krillion/blitz/results', [{'room':'race2-1','race':'106238','m':'106238:join'},
   {'room':'race2-1','race':'106238','s':'0','k':'Is6n8Pek-bT1XoO_w1QCv7','m':'106238:join'}]),
 ('/api/krillion/blitz/rooms', [{}]),
 ('/api/krillion/blitz/daily', [{}]),
]
KNOWN={'/api/krillion/answers','/api/krillion/blitz/lineup','/api/krillion/blitz/results','/api/krillion/blitz/rooms','/api/krillion/blitz/daily'}
def probe(path, params):
    u=BASE+path+('?' + urllib.parse.urlencode(params) if params else '')
    req=urllib.request.Request(u,headers=H,method='GET')
    try:
        with urllib.request.urlopen(req,timeout=12) as r:
            raw=r.read(8000); status=r.status
    except urllib.error.HTTPError as e:
        raw=e.read(2000); status=e.code
    except Exception as e:
        return {'status':0,'error':str(e)[:160]}
    text=raw.decode('utf8',errors='replace')
    try: j=json.loads(text)
    except Exception: j=None
    shape={}
    if isinstance(j,dict): shape={k:(len(v) if isinstance(v,(list,dict)) else type(v).__name__) for k,v in list(j.items())[:8]}
    elif isinstance(j,list): shape={'list_len':len(j)}
    wait=None
    if status==425 and isinstance(j,dict): wait=j.get('wait')
    return {'status':status,'shape':shape,'sample':text[:180],'wait':wait}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--delay',type=float,default=0.4); a=ap.parse_args()
    out=[]
    for path,cases in ENDPOINTS:
        for params in cases:
            res=probe(path,params)
            out.append({'endpoint':path,'params':params,**res})
            if res.get('wait'):
                time.sleep(min(5.0, max(0.2, float(res['wait'])/1000)))
            else: time.sleep(a.delay)
    report={'generated_at':datetime.now(timezone.utc).isoformat(),
      'policy':'GET-only read-only probe; no answer submissions, no mode joins',
      'probes':len(out),'known_endpoints':sorted(KNOWN),
      'new_endpoints':sorted({x['endpoint'] for x in out} - KNOWN),
      'status_counts':{str(s):sum(1 for x in out if x['status']==s) for s in sorted({x['status'] for x in out})},
      'results':out}
    p=ROOT/'data'/'api_surface.json'; p.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8',newline='\n')
    print(json.dumps({'probes':report['probes'],'status_counts':report['status_counts'],
      'new_endpoints':report['new_endpoints'],'out':str(p.relative_to(ROOT))},indent=2))
if __name__=='__main__': main()