const STOP=new Set("LTD LIMITED NIG NIGERIA AND THE OF ENT ENTERPRISES VENTURES INTL INTERNATIONAL CO COY PLC MR MRS MISS DR LATE ESTATE ACCT ACCOUNT".split(" "));
const CAT={commercial:"Commercial bank",merchant:"Merchant bank","non-interest":"Non-interest bank",microfinance:"Microfinance bank",mortgage:"Mortgage bank",development:"Development bank","payment-service":"Payment service bank"};
const STATUS={pending:["Still at the bank","Reactivate at a branch before it moves to the CBN."],moved:["Moved to the CBN","Reclaim through the bank, confirm on the CBN search."],dormant:["Dormant at the bank","Ask the bank to reactivate it."],unclaimed:["Unclaimed dividend",""],uncredited:["Uncredited pension",""],employer:["Employer with uncredited pension money",""]};
const KIND={bank:"Bank account",dividend:"Unclaimed dividend",pension:"Uncredited pension","pension-employer":"Employer pension remittance"};
const SEC="https://eportal.sec.gov.ng/non-mandated";
let filt="all";const group=k=>k==="pension-employer"?"pension":k;
let meta=null,branches=[],last=null;const cache={};
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const words=s=>(s.toUpperCase().replace(/'/g,"").match(/[A-Z]+/g)||[]);
const toks=s=>words(s).filter(t=>t.length>=3&&!STOP.has(t));
const fmt=n=>n.toLocaleString("en-NG");
async function shard(k){if(!(k in cache)){cache[k]=fetch(`data/s/${k.toLowerCase()}.json`).then(r=>r.ok?r.json():[]).catch(()=>[])}return cache[k]}
async function init(){
  [meta,branches]=await Promise.all([fetch("data/meta.json").then(r=>r.json()),fetch("data/branches.json").then(r=>r.json()).catch(()=>[])]);
  const K=meta.kinds||{bank:{records:meta.total,institutions:meta.banks}};
  const banks=meta.banks;
  $("#total").textContent=fmt(meta.total);
  $("#built").textContent=meta.built||"recently";
  const parts=[];
  if(K.bank&&K.bank.records)parts.push(`<b>${fmt(K.bank.records)}</b> dormant accounts at ${K.bank.institutions} banks`);
  if(K.dividend&&K.dividend.records)parts.push(`<b>${fmt(K.dividend.records)}</b> unclaimed dividends from ${K.dividend.institutions} companies`);
  const pen=(K.pension||{}).records||0,emp=(K["pension-employer"]||{}).records||0;
  if(pen)parts.push(`<b>${fmt(pen)}</b> workers with uncredited pensions at ${K.pension.institutions} PFAs`);
  if(emp)parts.push(`<b>${fmt(emp)}</b> employers whose pension remittances were never credited`);
  $("#kinds").innerHTML=parts.join(", ");
  document.querySelector('meta[property="og:description"]').content=`MoneyWey searches ${fmt(meta.total)} names on Nigerian dormant bank account, unclaimed dividend and uncredited pension lists. Free, private, no sign-up.`;
  const li=s=>`<li><b>${esc(s.bank)}</b>: <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.list)}</a> (${fmt(s.count)})${s.registrar?` · registrar: <a href="${esc(s.help)}" target="_blank" rel="noopener">${esc(s.registrar)}</a>`:""}</li>`;
  const by={};meta.sources.filter(s=>(s.kind||"bank")==="bank").forEach(s=>(by[s.category]=by[s.category]||[]).push(s));
  const of=k=>meta.sources.filter(s=>s.kind===k);
  const emps=of("pension-employer");
  $("#srcs").innerHTML=Object.keys(CAT).filter(c=>by[c]).map(c=>`<h3>${esc(CAT[c])}s</h3><ul>${by[c].map(li).join("")}</ul>`).join("")
    +(of("dividend").length?`<h3>Unclaimed dividends</h3><ul>${of("dividend").map(li).join("")}</ul>`:"")
    +(of("pension").length?`<h3>Uncredited pensions (workers)</h3><ul>${of("pension").map(li).join("")}</ul>`:"")
    +(emps.length?`<h3>Uncredited pensions (employers)</h3><ul><li><b>PenCom</b>: <a href="${esc(emps[0].url)}" target="_blank" rel="noopener">${esc(emps[0].list)}</a>, ${emps.length} PFAs (${fmt(emps.reduce((a,s)=>a+s.count,0))})</li></ul>`:"");
  document.querySelectorAll("#chips button").forEach(b=>b.onclick=()=>{filt=b.dataset.k;document.querySelectorAll("#chips button").forEach(x=>x.classList.toggle("on",x===b));if(last)render(...last)});
  const q=new URLSearchParams(location.search).get("q");if(q){$("#q").value=q;run(q)}
}
async function run(q){
  const t=toks(q),out=$("#out");
  if(!t.length){out.innerHTML=`<p class="none">Type at least one name of 3 letters or more.</p>`;return}
  out.innerHTML=`<p class="summary">Searching…</p>`;
  // any order of names works: every typed word must start one word of the record
  const lead=[...t].sort((a,b)=>b.length-a.length)[0];
  const key=(meta.split||[]).includes(lead.slice(0,2))?lead.slice(0,3):lead.slice(0,2);
  const rows=await shard(key);
  const hits=rows.filter(r=>{const rt=words(r[0]);return t.every(x=>rt.some(w=>w.startsWith(x)))});
  hits.sort((a,b)=>score(b,t)-score(a,t));
  history.replaceState(null,"","?q="+encodeURIComponent(q));
  render(q,t,hits);
}
function score(r,t){const rt=words(r[0]);return t.filter(x=>rt.includes(x)).length*10-rt.length}
function steps(s,r){
  const k=s.kind||"bank";
  if(k==="dividend")return `Contact <a href="${esc(s.help)}" target="_blank" rel="noopener">${esc(s.registrar||"the registrar")}</a> with a valid ID to claim it, and also check the <a href="${SEC}" target="_blank" rel="noopener">SEC search</a>. <a href="${esc(s.url)}" target="_blank" rel="noopener">Company's list</a>`;
  if(k==="pension")return `Contact ${esc(s.bank)} with your RSA PIN and a valid ID and ask them to credit it. <a href="${esc(s.url)}" target="_blank" rel="noopener">PFA's list</a>`;
  if(k==="pension-employer")return `If you worked here, ask this employer's HR or ${esc(s.bank)} (its PFA) whether your contributions are in it. Have your RSA PIN ready. <a href="${esc(s.url)}" target="_blank" rel="noopener">PenCom's list</a>`;
  return `${STATUS[s.status][1]} <a href="${esc(s.url)}" target="_blank" rel="noopener">Bank's list</a><a href="${esc(s.help)}" target="_blank" rel="noopener">How to reclaim</a>`;
}
function render(q,t,all,shown=25){
  last=[q,t,all];
  const out=$("#out");const url=location.origin+location.pathname;
  const share=`https://wa.me/?text=${encodeURIComponent(`Banks, companies and pension firms are holding money in thousands of Nigerian names. I just searched ${fmt(meta.total)} names on MoneyWey. Check yours and your parents' (free, takes 5 seconds): ${url}`)}`;
  const cnt={all:all.length,bank:0,dividend:0,pension:0};all.forEach(r=>cnt[group(meta.sources[r[1]].kind||"bank")]++);
  const chips=$("#chips");chips.hidden=!all.length;
  chips.querySelectorAll("button").forEach(b=>{const k=b.dataset.k;b.textContent=`${{all:"All",bank:"Banks",dividend:"Dividends",pension:"Pensions"}[k]} (${fmt(cnt[k])})`});
  const hits=filt==="all"?all:all.filter(r=>group(meta.sources[r[1]].kind||"bank")===filt);
  if(!all.length){out.innerHTML=`<div class="none"><p class="summary">No match for <b>${esc(q)}</b> in these lists.</p><p class="small">Try a shorter version (surname plus one first name), the name as it was on an old account or share certificate, or a parent's or late relative's name. Lists we don't cover yet may still hold something: the <a href="https://fi-ubtf.cbn.gov.ng/" target="_blank" rel="noopener">CBN search</a> checks moved bank funds and the <a href="${SEC}" target="_blank" rel="noopener">SEC search</a> checks dividends at many more companies.</p><a class="share" href="${share}" target="_blank" rel="noopener">Tell family on WhatsApp</a> <a href="#alert">Get an alert if it shows up later</a></div>`;$("#an").value=q;return}
  const cards=hits.slice(0,shown).map(r=>{const s=meta.sources[r[1]],k=s.kind||"bank",st=STATUS[s.status]||[KIND[k],""];
    const d=typeof r[2]==="number"?branches[r[2]]:r[2];
    const meta2=[s.bank,k==="bank"?CAT[s.category]:s.as_of&&`list as at ${s.as_of}`,d&&(k==="bank"?`${d} branch`:d),k==="bank"&&(r[3]==="C"?"Business account":r[3]==="I"?"Personal account":""),r[4]].filter(Boolean).map(esc).join(" · ");
    return `<div class="card"><div class="n">${esc(r[0])}</div><div class="m">${meta2}</div><span class="badge ${esc(s.status)}">${esc(st[0])}</span>${r[3]==="E"?`<span class="badge estate">Estate: claimed by next of kin</span>`:""}<div class="m">${steps(s,r)}${r[3]==="E"?`<br>Next of kin or administrators claim this with the death certificate and letters of administration or probate.`:""}</div></div>`}).join("");
  out.innerHTML=`<p class="summary"><b>${fmt(all.length)}</b> possible match${all.length>1?"es":""} for <b>${esc(q)}</b>. Check the name and institution carefully: a match is a lead, not proof.</p>${hits.length?cards:`<p class="none small">No ${esc({bank:"bank",dividend:"dividend",pension:"pension"}[filt])} matches. Tap All to see the rest.</p>`}${hits.length>shown?`<button class="more" id="more">Show more</button>`:""}<p><a class="share" href="${share}" target="_blank" rel="noopener">Tell family on WhatsApp</a></p>`;
  const m=$("#more");if(m)m.onclick=()=>render(q,t,all,shown+50);
}
$("#af").addEventListener("submit",async e=>{e.preventDefault();const m=$("#am");m.textContent="Saving…";
  try{const r=await fetch("/api/alert",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({names:$("#an").value,contact:$("#ac").value,consent:$("#ak").checked})});
  const d=await r.json();m.textContent=d.ok?`Done. We'll watch for ${d.names.join(", ")}.`:(d.error||"Something went wrong.");if(d.ok)e.target.reset()}catch{m.textContent="No connection. Please try again."}});
$("#f").addEventListener("submit",e=>{e.preventDefault();run($("#q").value)});
init();
