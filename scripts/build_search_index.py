#!/usr/bin/env python3
"""Build a compact prebuilt posting index for the static search sites."""
import json, math, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'scripts'))
import paraphrase_match as pm
DATA=ROOT/'search-data.json'
OUT=ROOT/'search-index.json'
def main():
    rows=json.loads(DATA.read_text(encoding='utf8'))
    if isinstance(rows,dict): rows=rows.get('data') or rows.get('rows') or []
    postings={}
    for i,row in enumerate(rows):
        q=row.get('q') or row.get('question') or ''
        for t in pm.tokens(q): postings.setdefault(t,[]).append(i)
    N=len(rows)
    idf={t:math.log((N+1)/(len(v)+1))+1 for t,v in postings.items()}
    payload={'format':'search-postings-v1','count':N,'postings':postings,'idf':idf,'def':math.log(N+1)+1}
    OUT.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')),encoding='utf8',newline='\n')
    for sub in ['krillion','webapp']:
        d=ROOT/sub
        if d.is_dir(): shutil.copyfile(OUT,d/'search-index.json')
    print(json.dumps({'questions':N,'tokens':len(postings),'bytes':OUT.stat().st_size,'copies':['.','krillion','webapp']},indent=2))
if __name__=='__main__': main()