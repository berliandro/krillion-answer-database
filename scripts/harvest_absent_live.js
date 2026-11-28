#!/usr/bin/env node
// Find the 5 target wordings in current Krillocity races and harvest their
// game-graded answers from public race results into the separate archive.
const TARGETS=['Name any kind of paper','Name any one television channel','Name one kind of doctor','Name one kind of milk','Name one type of berry'];
const API='https://playdaily.org/api/krillion/blitz';
const H={origin:'https://playdaily.org',referer:'https://playdaily.org/krillocity','user-agent':'Mozilla/5.0'};
const S=0,K='Is6n8Pek-bT1XoO_w1QCv7';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function get(u){try{const r=await fetch(u,{headers:H});const t=await r.text();let j;try{j=JSON.parse(t)}catch(e){}return {status:r.status,j};}catch(e){return {status:0};}}
(async()=>{
  const found=[]; const jobs=[];
  for(const race of [106238,106239])for(let room=1;room<=1000;room++)jobs.push({race,room:'race2-'+room});
  let cursor=0;
  await Promise.all(Array.from({length:12},async()=>{
    while(cursor<jobs.length){
      const j=jobs[cursor++];
      const r=await get(`${API}/lineup?room=${j.room}&race=${j.race}&upto=6&s=${S}&k=${encodeURIComponent(K)}`);
      if(r.status!==200||!r.j||!Array.isArray(r.j.prompts))continue;
      r.j.prompts.forEach((p,i)=>{if(TARGETS.includes(p.text))found.push({room:j.room,race:j.race,slot:i,prompt:p.text,id:p.id});});
    }
  }));
  const rows=[]; const report=[];
  for(const f of found){
    const res=await get(`${API}/results?room=${f.room}&race=${f.race}&s=${S}&k=${encodeURIComponent(K)}&m=${f.race}%3A0%3Alive%3A1`);
    const all=(res.j&&res.j.rows)||[]; const sr=all.filter(x=>Number(x.s)===f.slot);
    const seen=new Set(); let n=0,kr=0;
    for(const row of sr)for(let k=0;k<(row.w||[]).length;k++){
      const a=String(row.w[k]||'').trim(),p=Number(row.v[k]);
      if(!a||!Number.isFinite(p)||seen.has(a.toLowerCase()))continue; seen.add(a.toLowerCase());
      rows.push({source:'krillocity',room:f.room,race:f.race,slot:f.slot,prompt_id:f.id,prompt:f.prompt,answer:a,game_points:p,other_players:1,match:true,zero_match:false,authoritative:false});
      n++; if(p===100)kr++;
    }
    report.push({...f,resultRows:all.length,answers:n,krillion:kr});
  }
  if(rows.length){
    for(let i=0;i<rows.length;i+=50){
      await Promise.all(rows.slice(i,i+50).map(async b=>{try{await fetch('http://127.0.0.1:8768/api/krillo-answers-batch?t=krillion-local-v1',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({answers:[b]})});}catch(e){}}));
    }
  }
  console.log(JSON.stringify({found:found.length,answersPosted:rows.length,report},null,2));
})().catch(e=>{console.error(e);process.exit(1)});