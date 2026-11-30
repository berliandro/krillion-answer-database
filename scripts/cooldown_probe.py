#!/usr/bin/env python3
"""Profile rate-limit (HTTP 425) windows from public read-only endpoints."""
import argparse, concurrent.futures, json, statistics, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
API='https://playdaily.org/api/krillion/blitz'
H={'Origin':'https://playdaily.org','Referer':'https://playdaily.org/krillocity','User-Agent':'Mozilla/5.0'}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers=H),timeout=12) as r:
            return r.status, json.loads(r.read(4000).decode('utf8',errors='replace'))
    except urllib.error.HTTPError as e:
        try: j=json.loads(e.read(2000).decode('utf8',errors='replace'))
        except Exception: j={}
        return e.code, j
    except Exception as e: return 0, {'error':str(e)[:120]}
def discover_race(hint):
    """Find the newest race whose results endpoint still returns rows."""
    found=[]
    start=hint-20 if hint else 106200
    for base in range(start,start+240,20):
        for race in range(base,base+20):
            st,j=get(f'{API}/results?room=race2-1&race={race}&m={race}:join')
            if st==200 and isinstance(j,dict) and len(j.get('rows') or [])>0: found.append(race)
    return max(found) if found else hint

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--race',type=int,default=0); ap.add_argument('--rooms',type=int,default=40); ap.add_argument('--concurrency',type=int,default=12); a=ap.parse_args()
    a.race=discover_race(a.race)
    st,shift=get(f'{API}/results?room=race2-1&race={a.race}&m={a.race}:join')
    s=str((shift.get('shift') or {}).get('s',0)); k=str((shift.get('shift') or {}).get('k','Is6n8Pek-bT1XoO_w1QCv7'))
    samples=[]
    # An intentionally wrong token still returns the authoritative 425 wait,
    # so the limiter can be profiled even when every race has expired.
    probe_k='invalid-probe-token' if not a.race else k
    def one(room):
        u=f'{API}/lineup?room=race2-{room}&race={a.race or 106238}&upto=1&s={urllib.parse.quote(s)}&k={urllib.parse.quote(probe_k)}'
        status,j=get(u)
        return {'room':room,'status':status,'wait_ms':(j.get('wait') if isinstance(j,dict) else None)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.concurrency) as ex:
        samples=list(ex.map(one,range(1,a.rooms+1)))
    waits=[x['wait_ms'] for x in samples if isinstance(x['wait_ms'],(int,float)) and x['wait_ms']>0]
    ok=sum(1 for x in samples if x['status']==200)
    throttled=sum(1 for x in samples if x['status']==425)
    p50=int(statistics.median(waits)) if waits else 0
    p95=int(sorted(waits)[max(0,int(len(waits)*0.95)-1)]) if waits else 0
    rec={'generated_at':datetime.now(timezone.utc).isoformat(),'policy':'GET-only read-only probe',
      'race':a.race,'rooms_probed':a.rooms,'ok':ok,'throttled':throttled,
      'wait_samples':len(waits),'wait_p50_ms':p50,'wait_p95_ms':p95,
      'recommended_batch':max(1,int(ok*0.8)) if ok else 8,
      'recommended_pause_ms':p50 if p50 else 200}
    p=ROOT/'data'/'cooldown_samples.json'; p.write_text(json.dumps(rec,indent=2,ensure_ascii=False),encoding='utf8',newline='\n')
    print(json.dumps(rec,indent=2))
if __name__=='__main__': main()