#!/usr/bin/env python3
"""Build a compact prebuilt posting index for the static search sites."""
import brotli, gzip, json, math, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'scripts'))
import paraphrase_match as pm
DATA=ROOT/'search-data.json'
OUT=ROOT/'search-index.json'
SNAPSHOTS = ('search-index.json', 'search-data.json')
SITE_DIRS = ('', 'krillion', 'webapp')

def compress_snapshots():
    """Write .gz and .br siblings for every static snapshot in every site root."""
    out = {}
    for sub in SITE_DIRS:
        d = ROOT / sub if sub else ROOT
        for name in SNAPSHOTS:
            p = d / name
            if not p.exists():
                continue
            raw = p.read_bytes()
            (d / (name + '.gz')).write_bytes(gzip.compress(raw, compresslevel=9))
            (d / (name + '.br')).write_bytes(brotli.compress(raw, quality=11))
            out[str((Path(sub) / name).as_posix())] = {
                'raw': len(raw),
                'gz': (d / (name + '.gz')).stat().st_size,
                'br': (d / (name + '.br')).stat().st_size,
            }
    return out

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
    sizes = compress_snapshots()
    print(json.dumps({'questions':N,'tokens':len(postings),'bytes':OUT.stat().st_size,'copies':['.','krillion','webapp'],'compressed':sizes},indent=2))
if __name__=='__main__': main()