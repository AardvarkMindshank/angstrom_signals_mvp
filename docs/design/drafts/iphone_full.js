const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch();
const modes=[['iPhone 13',devices['iPhone 13']],['iPhone SE',devices['iPhone SE']],['iPhone 13 land',devices['iPhone 13 landscape']],['iPhone SE land',devices['iPhone SE landscape']]];
for(const [n,dv] of modes){const c=await b.newContext({...dv});const p=await c.newPage();
await p.goto('file://'+__dirname+'/groups_page/provided_groups.html');await p.waitForTimeout(1500);
const r=await p.evaluate(()=>{const cv=document.createElement('canvas').getContext('2d');const roots=[document,document.getElementById('edhost').shadowRoot];
 const cut=[],small=[];
 const vis=e=>{const x=e.getBoundingClientRect();if(!x.width||!x.height)return false;let a=e;while(a){if(a.tagName==='DETAILS'&&!a.open&&!e.closest('summary'))return false;a=a.parentElement||(a.getRootNode&&a.getRootNode().host)}return true};
 roots.forEach(R=>R.querySelectorAll('select,input,button,a').forEach(el=>{if(!vis(el))return;const cs=getComputedStyle(el);cv.font=`${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  const t=el.tagName==='SELECT'?(el.options[el.selectedIndex]||{}).text||'':el.tagName==='INPUT'?(el.value||el.placeholder||''):'';
  if(t){const need=cv.measureText(t).width+(el.tagName==='SELECT'?34:20);if(need>el.clientWidth+1)cut.push(t.slice(0,30)+' '+Math.round(need)+'>'+el.clientWidth)}
  const x=el.getBoundingClientRect();if(el.closest('#edhost')===null&&R===document&&!el.closest('.app'))return; if(x.height<43.5||x.width<43.5)small.push((el.getAttribute('aria-label')||el.textContent||el.tagName).trim().slice(0,22)+' '+Math.round(x.width)+'x'+Math.round(x.height))}));
 return {sw:document.documentElement.scrollWidth,cut:cut.slice(0,8),ncut:cut.length,small:[...new Set(small)].slice(0,10),nsmall:small.length}});
console.log(n,JSON.stringify(r));
await p.screenshot({path:`full_${n.replace(/ /g,'')}.png`,fullPage:true});await c.close();}
await b.close();})();
