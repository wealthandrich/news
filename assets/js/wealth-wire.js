const topics=["CITIZENSHIP BY INVESTMENT","RESIDENCY","UAE GOLDEN VISA","OFFSHORE STRUCTURING","GOLD","GLOBAL MOBILITY","SECOND PASSPORT","TAX RESIDENCY"];
document.getElementById('ticker').textContent=(topics.join("  ·  ")+"  ·  ").repeat(4);

// Scroll reveals
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)e.target.classList.add('in')}),{threshold:.12});
document.querySelectorAll('.reveal').forEach(el=>io.observe(el));

// Animated counters
document.querySelectorAll('[data-count]').forEach(el=>{
  const target=+el.dataset.count,prefix=el.dataset.prefix||'';let start;
  const step=t=>{start=start||t;const p=Math.min((t-start)/1600,1);
    el.textContent=prefix+Math.round(target*(1-Math.pow(1-p,3))).toLocaleString();
    if(p<1)requestAnimationFrame(step)};
  requestAnimationFrame(step);
});

// Gold particle field, reacts to the pointer
const c=document.getElementById('particles'),x=c.getContext('2d');let W,H,pts=[],mouse={x:-999,y:-999};
function resize(){W=c.width=innerWidth;H=c.height=innerHeight;
  pts=Array.from({length:Math.min(110,W/12)},()=>({x:Math.random()*W,y:Math.random()*H,r:Math.random()*1.9+.4,s:Math.random()*.35+.08,o:Math.random()*.7+.2}));}
resize();addEventListener('resize',resize);
addEventListener('pointermove',e=>{mouse.x=e.clientX;mouse.y=e.clientY});
(function draw(){x.clearRect(0,0,W,H);
  for(const p of pts){p.y-=p.s;if(p.y<-4){p.y=H+4;p.x=Math.random()*W}
    const dx=p.x-mouse.x,dy=p.y-mouse.y,d=Math.hypot(dx,dy);
    if(d<130){p.x+=dx/d*1.1;p.y+=dy/d*1.1}
    x.beginPath();x.arc(p.x,p.y,p.r,0,7);x.fillStyle=`rgba(212,175,55,${p.o})`;x.fill();}
  requestAnimationFrame(draw);})();

// Searchable archive of every existing story, links preserved
const filters=["All","Citizenship","Golden Visa","UAE","Gold","Offshore","Residency","Passport"];
let posts=[],active="All",shown=24;
const chips=document.getElementById('chips'),results=document.getElementById('results'),
      count=document.getElementById('count'),search=document.getElementById('search'),more=document.getElementById('more');
filters.forEach(f=>{const b=document.createElement('button');b.className='chip'+(f==='All'?' active':'');b.textContent=f;
  b.onclick=()=>{active=f;shown=24;document.querySelectorAll('.chip').forEach(el=>el.classList.toggle('active',el===b));render()};
  chips.appendChild(b);});
search.addEventListener('input',()=>{shown=24;render()});
more.onclick=()=>{shown+=24;render()};
function render(){
  const q=search.value.trim().toLowerCase();
  const list=posts.filter(p=>(active==='All'||p.title.toLowerCase().includes(active.toLowerCase()))
    &&(!q||p.title.toLowerCase().includes(q)));
  count.textContent=list.length.toLocaleString()+" stories";
  results.innerHTML=list.slice(0,shown).map(p=>
    `<article class="card"><p class="meta">${p.date}</p><h2>${p.title}</h2><a href="${p.url}">Read story</a></article>`).join('');
  more.style.display=list.length>shown?'inline-block':'none';
}
fetch('data/posts.json').then(r=>r.json()).then(d=>{posts=d;render()})
  .catch(()=>{count.textContent='Archive is loading from the repository.'});
