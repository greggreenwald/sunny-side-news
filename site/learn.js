// Learns, on this device only, from the stories you liked, saved, opened or marked "Not good news".
// A word counts once it is in two or more stories you marked the same way (five if you only opened them), and only as far as it is commoner there than in
// other stories on the same topics. So marking a few AI stories does not turn it against AI itself.
const LEARN={
  stop:new Set('the and for are was were but not you all any can had her his its our out who why how new now one two get got has have that this with from will your they their them what when where into more most than then after about could would should says said over under just also been being some such only other first year years day days week people make made may might like time here there these those which while amid across against before between during through still back down off per via use uses used using help helps world news best good great top big set back'.split(' ')),
  words(i){
    const w=(i.t+' '+(i.s||'')).toLowerCase().replace(/[’']s\b/g,'').match(/[\p{L}\p{N}]{2,}/gu)||[];
    const f=new Set(w.map(x=>x.length>4&&/[^s]s$/.test(x)?x.slice(0,-1):x).filter(x=>!LEARN.stop.has(x)&&!/^\d+$/.test(x)&&(x.length>2||x==='ai')));
    if(i.pub)f.add('from '+i.pub);
    return f;
  },
  // How much commoner each word is in `marked` (each story may carry a weight w) than in `items` on the same topics.
  lean(marked,items){
    const by={},mix={},n=new Map(),out=new Map();
    for(const i of items){const t=by[i.topic]??={n:0,c:new Map()};t.n++;for(const w of LEARN.words(i))t.c.set(w,(t.c.get(w)||0)+1)}
    let N=0;for(const i of marked){const g=i.w??1;N+=g;mix[i.topic]=(mix[i.topic]||0)+g;for(const w of LEARN.words(i))n.set(w,(n.get(w)||0)+g)}
    const K=3;
    for(const[w,c]of n){
      if(c<(w.startsWith('from ')?2.99:1.99))continue;
      let p=0;for(const t in mix)p+=mix[t]/N*((by[t]?.c.get(w)||0)+.5)/((by[t]?.n||0)+20);
      const v=Math.log((c+K*p)/((N+K)*p));
      if(v>.5)out.set(w,Math.min(v,3)*Math.min(1,c/4));
    }
    return out;
  },
  // Words that lift a story (above 0) or lower it (below 0). `yes` holds likes, saves and opens.
  study(no,yes,items,ok=[]){
    const down=LEARN.lean(no,items),up=LEARN.lean(yes,items),out=new Map();
    for(const w of new Set([...down.keys(),...up.keys()])){const v=(up.get(w)||0)-(down.get(w)||0);if(Math.abs(v)>.25&&!ok.includes(w))out.set(w,v)}
    return out;
  },
  // How far to move one story: down by up to 2.5, up by at most 1 so fresh and varied stories still get in.
  move(i,L){if(!L.size)return 0;let s=0;for(const w of LEARN.words(i))s+=L.get(w)||0;return Math.max(-2.5,Math.min(1,s*(s<0?.6:.35)))},
};
if(typeof module!=='undefined')module.exports=LEARN;
