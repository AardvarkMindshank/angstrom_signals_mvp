(C)=>{
const el=(h)=>{const t=document.createElement('template');t.innerHTML=h.trim();return t.content.firstChild};
const st=document.createElement('style');st.textContent=`.dg{display:flex;flex-wrap:wrap;gap:6px 22px;margin-bottom:6px}.dg>div{display:flex;flex-wrap:wrap;align-items:center;gap:4px}.dg .lb{font-size:13px;color:var(--ang-muted);margin-right:6px}
.dt{display:flex;gap:8px;align-items:center;font-size:13px;color:var(--ang-muted);margin:2px 0 14px}.dh{display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--ang-muted);padding:12px 0 4px}
.fsstrip{grid-template-columns:96px 54px 1fr 76px!important}.dd{display:block;font-size:13px;color:var(--ang-muted);font-weight:400;margin-left:0}.fschg .dd{color:var(--ang-muted)}.fschg{font-weight:600}
.dno{display:flex;flex-wrap:wrap;gap:0 8px;align-items:baseline;margin:18px 0 2px;font-weight:700;font-size:15px}.dno small{font-weight:400;font-size:13px;color:var(--ang-muted)}.dl{font-size:14px;margin-top:16px;padding-top:12px;border-top:1px solid var(--ang-border)}
@media(max-width:600px){.fsstrip{grid-template-columns:78px 46px 1fr 62px!important}.dg{flex-direction:column}.dg .lb{flex-basis:100%}}`;document.head.append(st);
const pk=document.querySelector('.fspick'),b=[...pk.children],g=el('<div class="dg"><div class="chips"><span class="lb">MarketNavi\'s</span></div><div class="chips"><span class="lb">Yours</span></div></div>');
b.forEach((x,i)=>g.children[i<2?0:1].append(x));pk.replaceWith(g);
document.querySelector('.fasof').append(' Next big event: CPI inflation, Wed, Jan 13, 08:30 PM.');document.querySelector('.fasof').after(el('<div class="dt"><svg style="flex:none" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg><span><b>Tested on 2021 to Oct 2024: no edge found.</b> A Candidate matches the conditions. It isn\'t a recommendation to trade.</span></div>'));
document.querySelector('.fstitle h2').textContent='Today\'s 4 Candidates';
const n=document.querySelector('.fsincenote');n.innerHTML='<span class="fsflag"><span class="fsmarkkey"></span><span><b>New today.</b> Broke out at the Jan 1, 07:00 AM close, at $21.13</span></span><span>Now $21.40, 11:55 AM <b class="good">(+1.3%)</b></span>';
n.after(el('<div class="dh"><span>Newest first</span><span></span><span>Now, from its breakout price</span></div>'));
const rows=[...document.querySelectorAll('.fsstrip')];
C.forEach(c=>{const f=c.p/(1+c.ch/100);c.from='$'+f.toFixed(2);c.when=new Date(Date.parse(c.day)+864e5).toLocaleDateString('en-US',{month:'short',day:'numeric'});});
rows.forEach((r,i)=>{const c=C[i+1];r.querySelector('.fsname').after(el(`<span class="dd">Day ${c.d}<br>${c.when}</span>`));const e=r.querySelector('.fschg');e.className='fschg '+(c.ch>=0?'good':'bad');e.innerHTML=(c.ch>=0?'+':'−')+Math.abs(c.ch).toFixed(1)+'%<span class="dd">'+c.from+'</span>';});
const ax=document.querySelector('.fsstripaxis');ax.style.gridTemplateColumns=getComputedStyle(rows[0]).gridTemplateColumns;ax.prepend(document.createElement('span'));
rows[2].before(el('<div class="dno">Said No today <small>NEAR: Fresh breakout said No, the price is back below $6.48. It leaves the list if it says No again at the Jan 2 close.</small></div>'));
ax.before();
document.querySelector('.fsfoot').textContent='Each chart shows the last four months of daily candles. Dashed: the price when it broke out.';
document.querySelector('.fsfoot').after(el('<p class="dl"><b>Left since yesterday:</b> Polkadot (DOT), after 5 days, −3.2%. Fresh breakout said No twice.</p>'));

const line=(svg,lvl,hi,lo,x0,W,H,pad)=>{const y=pad+((hi-lvl)/(hi-lo||1))*(H-2*pad);const l=document.createElementNS('http://www.w3.org/2000/svg','line');for(const[k,v]of Object.entries({x1:x0,x2:W,y1:y,y2:y,stroke:'#061a32','stroke-width':1.5,'stroke-dasharray':'4 3','vector-effect':'non-scaling-stroke'}))l.setAttribute(k,v);svg.append(l)};
const K=window.__k;[...document.querySelectorAll('.fsline')].forEach((svg,i)=>{const c=C[i+1],q=K[i+1],v=q.map(x=>x[4]);line(svg,c.p/(1+c.ch/100),Math.max(...v),Math.min(...v),(120-c.d)/120*1000-60,1000,34,3)});
}