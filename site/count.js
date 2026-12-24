// Counts visits without knowing who anyone is. This browser keeps its own first and last day here,
// and sends only "new" or "back", the page, and how long it was open. No id is ever sent.
{const HIT='https://go.andnowgoodnews.com/hit',K='agn-count',q=new URLSearchParams(location.search);
let L={},kept=true;const load=()=>{try{L=JSON.parse(localStorage.getItem(K)||'{}')||{}}catch{kept=false;L={}}},save=()=>{try{localStorage.setItem(K,JSON.stringify(L))}catch{kept=false}};
load();
const choice=q.has('dontcount')?'off':q.has('docount')?'on':'';
if(choice){L=choice==='off'?{off:1}:{};save();const n=document.createElement('p');n.setAttribute('role','status');n.textContent=choice==='off'?'Done. Visits from this browser are not counted.':'Visits from this browser are counted again.';n.style.cssText='margin:0;padding:14px 18px;background:#1b1a17;color:#fff;font:600 17px/1.4 sans-serif;text-align:center';document.body.prepend(n)}
const from=(q.get('from')||q.get('utm_source')||'').toLowerCase();
if(choice||q.has('from'))history.replaceState(null,'',location.pathname+location.hash);
const live=location.hostname==='andnowgoodnews.com'&&!navigator.webdriver&&!L.off;
const tell=o=>{if(live)try{const b=JSON.stringify(o);navigator.sendBeacon?.(HIT,b)||fetch(HIT,{method:'POST',body:b,keepalive:true}).catch(()=>{})}catch{}};
window.count=tell;
if(live){
  const file=location.pathname.replace(/^\/|\.html$/g,''),p=!file||file==='index'?'home':file,ua=navigator.userAgent;
  const on=/iPhone|iPod/.test(ua)?'iPhone':/iPad/.test(ua)||/Mac/.test(ua)&&navigator.maxTouchPoints>1?'iPad':/Android/.test(ua)?'Android':'Computer';
  let host='';try{host=new URL(document.referrer).hostname.replace(/^www\./,'')}catch{}
  if(host==='andnowgoodnews.com')host='';
  let moved=Date.now(),open=0,begun=false;
  const begin=()=>{
    load();begun=true;const now=Date.now(),d=new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).format(now),t=new Date(d+'T12:00Z'),w=new Date(t-((t.getUTCDay()+6)%7)*864e5).toISOString().slice(0,10),m=d.slice(0,7),o={p};
    if(!(now-L.at<18e5)){o.v=1;o.r=from||host;o.on=on}else if(L.p)o.f=L.p;
    if(L.d!==d)o.d=1;if(L.w!==w)o.w=1;if(L.m!==m)o.m=1;if(!L.first)o.n=1;
    L={first:L.first||d,d,w,m,at:now,p};save();if(!kept)o.d=o.w=o.m=o.n=0;tell(o)};
  const flush=()=>{if(open>=1){tell({s:Math.min(1800,Math.round(open))});open=0}load();L.at=Date.now();save()};
  const seen=()=>{if(document.visibilityState!=='visible'){if(begun)flush();return}moved=Date.now();load();if(!begun||!(Date.now()-L.at<18e5))begin()};
  document.addEventListener('visibilitychange',seen);addEventListener('pagehide',()=>begun&&flush());
  for(const e of['pointerdown','scroll','keydown','pointermove'])addEventListener(e,()=>{moved=Date.now()},{passive:true,capture:true});
  /* only time the page is showing and someone was here in the last two minutes */
  let last=Date.now();setInterval(()=>{const now=Date.now(),s=(now-last)/1000;last=now;if(document.visibilityState==='visible'&&now-moved<12e4)open+=Math.min(s,2);if(open>=1500)flush()},1000);
  seen()}
}
