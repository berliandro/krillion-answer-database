#!/usr/bin/env python3
"""Create a deterministic replay fixture from a live Krillocity prompt."""
import argparse, json, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
BRIDGE='http://127.0.0.1:8768'
TOKEN='krillion-local-v1'
def slug(text):
    s=re.sub(r'[^a-z0-9]+','-',text.lower()).strip('-')
    return s[:60] or 'prompt'
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--prompt',required=True,help='exact on-screen wording')
    ap.add_argument('--out',default=None,help='output fixture path')
    a=ap.parse_args()
    q=a.prompt.strip()
    u=BRIDGE+'/api/krillocity-race-pool?q='+urllib.parse.quote(q)+'&t='+TOKEN
    pool=json.load(urllib.request.urlopen(u,timeout=20))['answers']
    seen=set(); rows=[]
    for item in pool:
        ans=str(item.get('answer','')).strip(); key=ans.lower()
        if not ans or key in seen: continue
        seen.add(key); rows.append({'answer':ans,'points':int(item.get('points',10)),'source':item.get('source','')})
    rows.sort(key=lambda x:(-x['points'],x['answer'].casefold()))
    fixture={'generated_at':datetime.now(timezone.utc).isoformat(),'prompt':q,
             'pool':rows,'expected':[r['answer'] for r in rows],
             'points_distribution':{str(p):sum(1 for r in rows if r['points']==p) for p in sorted({r['points'] for r in rows},reverse=True)}}
    out=Path(a.out) if a.out else ROOT/'tests'/'fixtures'/(slug(q)+'.json')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(fixture,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'fixture':str(out.relative_to(ROOT)),'answers':len(rows),'points':fixture['points_distribution']},indent=2))
if __name__=='__main__': main()