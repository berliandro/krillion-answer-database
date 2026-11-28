#!/usr/bin/env node
// Harvest specific absent prompt banks through the game's public API.
// Deals classic laps until each target wording appears, then fetches the
// graded bank with the documented 425 wait + ticket round-trip.
const fs=require('fs'), path=require('path'), os=require('os');
const ROOT=path.resolve(__dirname,'..');
const DATA=path.join(ROOT,'data');
const OUT=path.join(DATA,'answers_injection.jsonl');
const TEMP=path.join(process.env.TEMP||os.tmpdir(),'opencode');
const TARGETS=JSON.parse(fs.readFileSync(path.join(TEMP,'absent_targets.json'),'utf8'));
const H={'content-type':'application/json',origin:'https://playdaily.org',referer:'https://playdaily.org/krillion','user-agent':'Mozilla/5.0'};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function json(url,opts){const r=await fetch(url.startsWith('http')?url:'https://playdaily.org'+url,{headers:H,...opts});const t=await r.text();let b;try{b=JSON.parse(t)}catch(e){b=t}return {status:r.status,body:b};}
function existing(){const s=new Set();for(const f of fs.readdirSync(DATA)){if(!/^answers.*\.jsonl$/i.test(f))continue;for(const l of fs.readFileSync(path.join(DATA,f),'utf8').split(/\r?\n/)){if(!l.trim())continue;try{const o=JSON.parse(l);if(o.question&&o.answer)s.add(o.question+'\u0000'+o.answer)}catch(e){}}}return s;}
(async()=>{
  const found=new Map(); let lap=null, deals=0;
  const MAX_DEALS=Number(process.env.KRILLO_MAX_DEALS||400);
  for(let i=0;i<MAX_DEALS && found.size<TARGETS.length;i++){
    const body={mode:'classic'}; if(lap)body.lap=lap;
    const d=await json('/api/krillion/deal',{method:'POST',body:JSON.stringify(body)});
    if(d.status!==200||!d.body||!Array.isArray(d.body.prompts)){await sleep(1500);continue;}
    deals++; lap=d.body.lap||lap;
    for(const p of d.body.prompts){if(TARGETS.includes(p.text)&&!found.has(p.text)&&d.body.tickets&&d.body.tickets[p.id])found.set(p.text,{id:p.id,ticket:d.body.tickets[p.id]});}
  }
  const seen=existing(); const rows=[]; const report=[];
  for(const target of TARGETS){
    const hit=found.get(target);
    if(!hit){report.push({prompt:target,found:false,answers:0});continue;}
    const url='/api/krillion/answers?prompt='+encodeURIComponent(hit.id)+'&ticket='+encodeURIComponent(hit.ticket);
    let data=null;
    for(let a=0;a<12;a++){
      const r=await json(url);
      if(r.status===200&&Array.isArray(r.body.answers)){data=r.body.answers;break;}
      if(r.status===425){const w=Math.min(180000,Math.max(0,Number(r.body&&r.body.wait)||65000));await sleep(w+2000);continue;}
      if([400,403,404].includes(r.status))break;
      await sleep(5000);
    }
    if(!data){report.push({prompt:target,found:true,answers:0,error:'no bank'});continue;}
    let n=0,kr=0;
    for(const pair of data){
      if(!Array.isArray(pair)||pair.length<2)continue;
      const tier=Number(pair[0]), answer=String(pair[1]||'').trim();
      if(!answer||seen.has(target+'\u0000'+answer))continue;
      const isK=tier===5; seen.add(target+'\u0000'+answer);
      rows.push({question:target,answer,is_krillion:isK,source_url:'https://playdaily.org/krillion'});
      n++; if(isK)kr++;
    }
    report.push({prompt:target,found:true,answers:n,krillion:kr,total:data.length});
  }
  if(rows.length)fs.appendFileSync(OUT,rows.map(r=>JSON.stringify(r)+'\n').join(''));
  console.log(JSON.stringify({deals,found:found.size,newRows:rows.length,report},null,2));
})().catch(e=>{console.error(e);process.exit(1)});