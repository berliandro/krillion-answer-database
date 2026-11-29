#!/usr/bin/env node
// Deterministic replay of logged Krillocity races through the shipped userscript.
// No browser, no bridge: a minimal DOM + fake clock drive the real source.
const fs=require('fs'), path=require('path'), vm=require('vm');
const ROOT=path.resolve(__dirname,'..');
const SRC=fs.readFileSync(path.join(ROOT,'injection/krillion-autofill.user.js'),'utf8');
const FIXDIR=path.join(__dirname,'fixtures');
function makeEl(tag){const e={tagName:tag,id:'',textContent:'',value:'',innerHTML:'',disabled:false,offsetParent:{},dataset:{},style:{},
  classList:{add(){},remove(){},contains(){return false},toggle(){}},
  getClientRects(){return [{}]},getBoundingClientRect(){return {width:100,height:20}},
  addEventListener(){},removeEventListener(){},dispatchEvent(){},setAttribute(){},removeAttribute(){},getAttribute(){return null},appendChild(c){return c},
  querySelector(sel){return makeEl(sel)},querySelectorAll(){return []},focus(){},click(){}};return e;}
function replay(fixture){
  let now=0,seq=0; const timers=[];
  const promptEl=makeEl('p'); promptEl.textContent=fixture.prompt;
  const inputEl=makeEl('input');
  const body=makeEl('body');
  const ids={}; const getEl=id=>ids[id]||(ids[id]=makeEl('div'));
  const document={body,readyState:'complete',createElement:makeEl,
    getElementById:getEl,
    querySelector(sel){if(sel==='p.kr-prompt')return promptEl;if(sel==='input.kr-input')return inputEl;if(sel[0]==='#')return getEl(sel.slice(1));return null;},
    querySelectorAll(sel){return sel==='p.kr-prompt'?[promptEl]:[];},
    addEventListener(){},createTextNode:t=>({textContent:t})};
  const storage={}; const localStorage={getItem:k=>k in storage?storage[k]:null,setItem:(k,v)=>{storage[k]=String(v)}};
  function GM_xmlhttpRequest(d){
    const url=d.url||''; let p=url; try{p=new URL(url).pathname;}catch(e){}
    let body={ok:true};
    if(p.indexOf('/api/all-tier')>-1) body={ok:true,version:5,data:[]};
    else if(p.indexOf('/api/all')>-1) body={ok:true,data:[]};
    else if(p.indexOf('/api/answers')>-1) body={ok:true,exact:true,groups:[{question:fixture.prompt,score:1,answers:fixture.expected}],count:fixture.expected.length};
    else if(p.indexOf('/api/krillocity-race-pool')>-1) body={ok:true,question:fixture.prompt,answers:fixture.pool,banks:[fixture.prompt]};
    else if(p.indexOf('/api/krillo-prompts')>-1||p.indexOf('/api/krillo-canonical')>-1) body={ok:true,data:[]};
    if(d.onload) d.onload({status:200,responseText:JSON.stringify(body),response:JSON.stringify(body),readyState:4});
  }
  const sandbox={console,window:null,document,localStorage,unsafeWindow:null,
    GM_xmlhttpRequest,GM_getValue:(k,d)=>k==='krillion.bot.v1'?true:k==='krillion.bot.mode.v1'?'krillomulti':d,
    GM_setValue:(k,v)=>{storage[k]=JSON.stringify(v)},GM_addStyle:()=>{},
    fetch:()=>Promise.resolve({ok:true,clone(){return this},json:async()=>({})}),
    MutationObserver:class{observe(){}disconnect(){}},
    HTMLInputElement:class{get value(){return this._v}set value(v){this._v=v}},
    Event:class{constructor(t){this.type=t}},KeyboardEvent:class{constructor(t,o){this.type=t;Object.assign(this,o||{})}},getComputedStyle:()=>({visibility:'visible',display:'block'}),
    performance:{getEntriesByType:()=>[]},location:{pathname:'/krillocity',hash:''},
    Date:{now:()=>now},Math,JSON,Set,Map,Object,Array,String,Number,Boolean,RegExp,Error,Promise,parseInt,parseFloat,isNaN,
    setTimeout:(fn,ms)=>{timers.push({id:++seq,at:now+(ms||0),fn});return seq},
    clearTimeout:id=>{const i=timers.findIndex(t=>t.id===id);if(i>-1)timers.splice(i,1)},
    __submits:[]};
  sandbox.window=sandbox; sandbox.unsafeWindow=sandbox; sandbox.globalThis=sandbox;
  const hook=src=>src.replace('function submitAnswer() {','function submitAnswer() { globalThis.__submits.push(state.lastFilled);');
  const ix=SRC.lastIndexOf('})();');
  const code=hook(SRC.slice(0,ix))+';globalThis.__replay={state,bot,promptText,raceBurst,raceBuildPool};'+SRC.slice(ix);
  vm.createContext(sandbox); vm.runInContext(code,sandbox);
  const advance=ms=>{now+=ms;for(let guard=0;guard<200;guard++){const due=timers.filter(t=>t.at<=now).sort((a,b)=>a.at-b.at);if(!due.length)break;const t=due[0];const i=timers.indexOf(t);if(i>-1)timers.splice(i,1);t.fn();}};
  return {sandbox,advance};
}
async function main(){
  const files=fs.readdirSync(FIXDIR).filter(f=>f.endsWith('.json'));
  if(!files.length) throw new Error('no fixtures in '+FIXDIR);
  let failed=0;
  for(const f of files){
    const fixture=JSON.parse(fs.readFileSync(path.join(FIXDIR,f),'utf8'));
    const {sandbox,advance}=replay(fixture);
    for(let i=0;i<12;i++) await Promise.resolve();
    const d=sandbox.__replay; d.bot.on=true; d.bot.mode='krillomulti';
    for(let i=0;i<fixture.expected.length+8;i++){ d.raceBurst(); advance(200); }
    const got=sandbox.__submits; const expected=fixture.expected;
    const pts=new Map(fixture.pool.map(r=>[r.answer,r.points]));
    const seq=got.map(a=>pts.get(a)??null);
    const desc=seq.every((p,i)=>p!==null&&(i===0||seq[i-1]>=p));
    const exact=got.length===expected.length&&got.every((a,i)=>a===expected[i]);
    const ok=exact&&desc; if(!ok)failed++;
    console.log((ok?'PASS':'FAIL')+' '+f+' submitted='+got.length+'/'+expected.length+' descending='+desc+' points='+JSON.stringify([...new Set(seq)]));
  }
  process.exit(failed?1:0);
}
main().catch(e=>{console.error(e);process.exit(1)});