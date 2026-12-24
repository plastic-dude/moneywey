const STOP=new Set("LTD LIMITED NIG NIGERIA AND THE OF ENT ENTERPRISES VENTURES INTL INTERNATIONAL CO COY PLC MR MRS LATE ESTATE".split(" "));
const STATUS={pending:["Still at the bank","Reactivate at a branch before it moves to the CBN."],moved:["Moved to the CBN","Reclaim through the bank, confirm on the CBN search."],dormant:["Dormant at the bank","Ask the bank to reactivate it."]};
let meta=null;const cache={};
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const toks=s=>(s.toUpperCase().match(/[A-Z]{3,}/g)||[]).filter(t=>!STOP.has(t));
async function shard(k){if(!(k in cache)){cache[k]=fetch(`data/s/${k.toLowerCase()}.json`).then(r=>r.ok?r.json():[]).catch(()=>[])}return cache[k]}
async function init(){
  meta=await fetch("data/meta.json").then(r=>r.json());
  $("#total").textContent=meta.total.toLocaleString("en-NG");
  $("#banks").textContent=new Set(meta.sources.map(s=>s.bank)).size;
  $("#built").textContent=meta.built||"recently";
  $("#srcs").innerHTML=meta.sources.map(s=>`<li><b>${esc(s.bank)}</b>: <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.list)}</a> (${s.count.toLocaleString("en-NG")})</li>`).join("");
  const q=new URLSearchParams(location.search).get("q");if(q){$("#q").value=q;run(q)}
}
async function run(q){
  const t=toks(q),out=$("#out");
  if(!t.length){out.innerHTML=`<p class="none">Type at least one name of 3 letters or more.</p>`;return}
  out.innerHTML=`<p class="summary">Searching…</p>`;
  const key=[...t].sort((a,b)=>b.length-a.length)[0].slice(0,2);
  const rows=await shard(key);
  const hits=rows.filter(r=>{const rt=r[0].match(/[A-Z]+/g)||[];return t.every(x=>rt.some(w=>w.startsWith(x)))});
  hits.sort((a,b)=>score(b,t)-score(a,t));
  history.replaceState(null,"","?q="+encodeURIComponent(q));
  render(q,t,hits);
}
function score(r,t){const rt=r[0].match(/[A-Z]+/g)||[];return t.filter(x=>rt.includes(x)).length*10-rt.length}
function render(q,t,hits,shown=25){
  const out=$("#out");const url=location.origin+location.pathname;
  const share=`https://wa.me/?text=${encodeURIComponent(`Banks are holding money in thousands of Nigerian names. I just searched ${meta.total.toLocaleString("en-NG")} dormant accounts on MoneyWey. Check your name and your parents' (free, takes 5 seconds): ${url}`)}`;
  if(!hits.length){out.innerHTML=`<div class="none"><p class="summary">No match for <b>${esc(q)}</b> in these lists.</p><p class="small">Try a shorter version (surname plus one first name), the name as it was on an old account, or a parent's or late relative's name. Banks we don't cover yet may still hold something: the CBN search checks moved funds bank by bank.</p><a class="share" href="${share}" target="_blank" rel="noopener">Tell family on WhatsApp</a> <a href="#alert">Get an alert if it shows up later</a></div>`;$("#an").value=q;return}
  const cards=hits.slice(0,shown).map(r=>{const s=meta.sources[r[1]],st=STATUS[s.status];
    const meta2=[s.bank,r[2]&&`${r[2]} branch`,r[3]==="C"?"Business account":r[3]==="I"?"Personal account":"",r[4]].filter(Boolean).map(esc).join(" · ");
    return `<div class="card"><div class="n">${esc(r[0])}</div><div class="m">${meta2}</div><span class="badge ${s.status}">${st[0]}</span><div class="m">${st[1]} <a href="${esc(s.url)}" target="_blank" rel="noopener">Bank's list</a><a href="${esc(s.help)}" target="_blank" rel="noopener">How to reclaim</a></div></div>`}).join("");
  out.innerHTML=`<p class="summary"><b>${hits.length.toLocaleString("en-NG")}</b> possible match${hits.length>1?"es":""} for <b>${esc(q)}</b>. Check the branch and name carefully: a match is a lead, not proof.</p>${cards}${hits.length>shown?`<button class="more" id="more">Show more</button>`:""}<p><a class="share" href="${share}" target="_blank" rel="noopener">Tell family on WhatsApp</a></p>`;
  const m=$("#more");if(m)m.onclick=()=>render(q,t,hits,shown+50);
}
$("#af").addEventListener("submit",async e=>{e.preventDefault();const m=$("#am");m.textContent="Saving…";
  try{const r=await fetch("/api/alert",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({names:$("#an").value,contact:$("#ac").value,consent:$("#ak").checked})});
  const d=await r.json();m.textContent=d.ok?`Done. We'll watch for ${d.names.join(", ")}.`:(d.error||"Something went wrong.");if(d.ok)e.target.reset()}catch{m.textContent="No connection. Please try again."}});
$("#f").addEventListener("submit",e=>{e.preventDefault();run($("#q").value)});
init();
