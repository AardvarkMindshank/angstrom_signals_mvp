const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch();
for (const dev of ['iPhone 13','iPhone SE']){
const c=await b.newContext({...devices[dev]});const p=await c.newPage();
await p.goto('file://'+__dirname+'/groups_page/provided_groups.html');await p.waitForTimeout(1500);
const r=await p.evaluate(()=>{const root=document.getElementById('edhost').shadowRoot;const cv=document.createElement('canvas').getContext('2d');
 const cut=[];root.querySelectorAll('select,input').forEach(el=>{const cs=getComputedStyle(el);cv.font=`${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  const txt=el.tagName==='SELECT'?(el.options[el.selectedIndex]||{}).text||'':el.value;const need=cv.measureText(txt).width+(el.tagName==='SELECT'?34:20);
  if(el.getBoundingClientRect().width&&need>el.clientWidth+1)cut.push(`${txt.slice(0,40)} needs ${Math.round(need)} has ${el.clientWidth}`)});
 const boxes=[...root.querySelectorAll('.rule button, .rule input, .rule select, .clause > *')].filter(e=>e.getBoundingClientRect().width).map(e=>[e,e.getBoundingClientRect()]);
 const over=[];for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){const a=boxes[i][1],c=boxes[j][1];if(boxes[i][0].contains(boxes[j][0])||boxes[j][0].contains(boxes[i][0]))continue;
  const ox=Math.min(a.right,c.right)-Math.max(a.left,c.left),oy=Math.min(a.bottom,c.bottom)-Math.max(a.top,c.top);if(ox>2&&oy>2)over.push(`${boxes[i][0].tagName}/${(boxes[i][0].title||boxes[i][0].value||'').slice(0,20)} x ${boxes[j][0].tagName}/${(boxes[j][0].title||boxes[j][0].value||'').slice(0,20)}`)}
 return {cut:cut.slice(0,12),ncut:cut.length,over:over.slice(0,8),nover:over.length,sw:document.documentElement.scrollWidth}});
console.log(dev,JSON.stringify(r,null,1));
const host=await p.$('#edhost');const bb=await host.boundingBox();
await p.screenshot({path:`iph_${dev.replace(' ','')}.png`,clip:{x:0,y:bb.y+700,width:devices[dev].viewport.width,height:1400},fullPage:true});
await c.close();}
await b.close();})();
