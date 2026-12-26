// The board and its hit coordinates share one fixed, top-down coordinate system.
export const W = 760, H = 540;
export const plates = [
  {x:276,y:168,rx:86,ry:69,ink:'#49788a'},
  {x:504,y:168,rx:86,ry:69,ink:'#58754e'},
  {x:243,y:343,rx:86,ry:69,ink:'#975c50'},
  {x:521,y:343,rx:86,ry:69,ink:'#7e7191'}
];
export const home = {x:380,y:510};
export const eggPlate = {x:380,y:266,rx:61,ry:51,ink:'#976424'};
export const rivals = [
  {x:36,y:156,restX:141,restY:193,color:'#bc6548',name:'급한 사촌'},
  {x:680,y:37,restX:568,restY:139,color:'#4a8793',name:'욕심쟁이'},
  {x:735,y:424,restX:625,restY:378,color:'#a48135',name:'얌전한 사촌'}
];

function ellipse(c,x,y,rx,ry,fill,stroke='',width=1){
  c.beginPath();c.ellipse(x,y,rx,ry,0,0,Math.PI*2);
  if(fill){c.fillStyle=fill;c.fill()}
  if(stroke){c.strokeStyle=stroke;c.lineWidth=width;c.stroke()}
}
function shape(c,d,fill,stroke='',width=1){
  const p=new Path2D(d);
  if(fill){c.fillStyle=fill;c.fill(p)}
  if(stroke){c.lineWidth=width;c.strokeStyle=stroke;c.stroke(p)}
}
function line(c,x,y,x2,y2,color,width){
  c.beginPath();c.moveTo(x,y);c.lineTo(x2,y2);c.lineWidth=width;c.strokeStyle=color;c.stroke();
}
function tint(c,x,y,rx,ry,a,b){
  const g=c.createLinearGradient(x-rx,y-ry,x+rx*.5,y+ry);g.addColorStop(0,a);g.addColorStop(1,b);return g;
}
function plate(c,p,i){
  const {x,y,rx,ry,ink}=p;
  ellipse(c,x+4,y+7,rx+1,ry,'#79563760');
  ellipse(c,x,y+3,rx,ry,'#c8be9f','#786951',2);
  ellipse(c,x,y,rx,ry,tint(c,x,y,rx,ry,'#fffdf2','#e6e1c6'),ink,2.6);
  ellipse(c,x,y,rx-5,ry-5,'',ink,1.2);
  for(let j=0;j<42;j++){
    const a=j*Math.PI/21, s=Math.cos(a),t=Math.sin(a);
    c.save();c.translate(x+(rx-12)*s,y+(ry-12)*t);c.rotate(a);
    if(i===0){
      ellipse(c,0,-2,3.7,1.5,ink);
      if(j%2===0)ellipse(c,0,2,3.4,1.4,ink);
    }else if(i===1){
      line(c,-4,-2,3,2,ink,1.8);if(j%3===0)line(c,-4,2,3,-2,ink,1.6);
    }else{
      if(j%2===0)ellipse(c,0,0,2.5,2.5,ink);
      else ellipse(c,0,0,2,1.1,ink);
    }
    c.restore();
  }
  ellipse(c,x,y,rx-21,ry-21,tint(c,x,y,rx,ry,'#e4dfc9','#fffdf2'),ink,1.3);
  ellipse(c,x+1,y+1,rx-25,ry-25,'','#b3b49b',.85);
}

function backdrop(c){
  c.fillStyle='#c1cfb7';c.fillRect(0,0,W,H);
  for(let x=-20;x<W;x+=38){c.fillStyle='#6f9c862f';c.fillRect(x,0,16,H);c.fillStyle='#648b7730';c.fillRect(x+21,0,2,H)}
  for(let y=-10;y<H;y+=38){c.fillStyle='#608e7c35';c.fillRect(0,y,W,16);c.fillStyle='#fdf9da60';c.fillRect(0,y+21,W,2)}
  const top='M145 52 Q150 48 159 48 L595 48 Q603 48 610 53 L680 112 Q687 118 688 126 L706 371 Q707 379 701 386 L628 466 Q622 474 612 475 L157 475 Q148 475 141 469 L66 408 Q59 402 59 393 L66 136 Q66 128 72 121 Z';
  c.save();c.translate(3,10);shape(c,top,'#6d72594d');c.restore();
  c.save();c.translate(0,5);shape(c,top,'#835b3f','#644936',3);c.restore();
  shape(c,top,tint(c,350,255,300,180,'#efc28e','#d9a36e'),'#71523c',2.6);
  c.save();c.clip(new Path2D(top));
  for(let i=0;i<91;i++){
    const y=45+i*5.2, a=Math.sin(i*21)*15;
    shape(c,'M45 '+y+' Q185 '+(y+a)+' 300 '+(y+2)+' T550 '+(y-a*.4)+' T731 '+(y+1),'',i%4?'#995d3825':'#fff1cc65',i%3?1:1.6);
  }
  c.restore();
  c.save();c.translate(380,262);c.scale(.972,.957);c.translate(-380,-262);shape(c,top,'','#986948',1.4);c.restore();
  // Indigo napkin and a barley-tea cup on the far edge of the table.
  c.save();c.translate(127,253);c.rotate(-.19);
  shape(c,'M-44 -36 L34 -41 L47 34 L-35 42 Z','#6b8279','#526d64',1.5);
  for(let j=-28;j<35;j+=7){line(c,j,-33,j+10,33,'#dde0bb',1)}
  c.restore();
  c.save();c.translate(128,247);ellipse(c,3,5,26,21,'#503f354d');
  ellipse(c,0,1,25,22,'#eae7ce','#48685d',1.8);ellipse(c,0,-3,20,16,'#c0b393','#5f7567',1.3);
  ellipse(c,0,-2,17,12,'#ad8247');ellipse(c,-6,-5,5,1.8,'#edd29b');c.restore();
  plates.forEach((p,i)=>plate(c,p,i));
  // A pair of resting grooves, so the player's side reads at a glance.
  c.save();c.translate(372,438);c.rotate(.1);shape(c,'M-27 -6 Q-3 1 24 -8 L27 0 Q-1 10 -28 2 Z','#67847a','#425e52',1.4);c.restore();
}
function egg(c){
  shape(c,'M-34 0 C-35 -15 -23 -29 -8 -30 C8 -31 28 -18 34 -2 C40 12 26 27 10 28 C-9 29 -31 20 -34 0Z','#d0a377','#755b43',1.8);
  shape(c,'M-34 -4 C-34 -19 -20 -31 -6 -32 C12 -32 29 -17 34 -4 C38 11 24 23 8 24 C-11 25 -31 15 -34 -4Z',tint(c,0,-3,31,25,'#fffef0','#f5e9c6'),'#826e51',1.35);
  ellipse(c,4,-4,17,15,'#dd861d','#bd731c',1.2);ellipse(c,3,-5,15.4,13.3,tint(c,0,-4,17,12,'#ffcf4b','#efaa24'));
  for(let i=0;i<13;i++){const a=i*2.4,r=3+(i%4)*2.4;ellipse(c,3+Math.cos(a)*r,-5+Math.sin(a)*r,1.4,1,i%2?'#eaa023':'#ffdc6e')}
}
function garlic(c){
  shape(c,'M-5 -31 Q-5 -40 0 -40 Q3 -32 7 -25 C9 -19 21 -18 29 -7 C39 12 25 26 7 28 C-8 33 -29 25 -32 10 C-35 -6 -24 -14 -15 -19 Q-5 -23 -5 -31Z',tint(c,-2,-4,30,28,'#fff5d9','#d8af9f'),'#875f59',1.8);
  for(const d of ['M-2 -24 Q-24 -4 -15 22','M2 -23 Q-11 3 -4 27','M5 -21 Q14 -1 8 24','M8 -19 Q29 -3 21 18'])shape(c,d,'','#b58a86',1.7);
  for(let i=0;i<7;i++)line(c,-8+i*2.8,26,-10+i*3.2,30+i%3,'#90765e',1.2);
}
function fish(c){
  shape(c,'M19 -4 Q31 -12 39 -18 L37 -5 L42 8 Q28 8 20 3Z','#799c9c','#45656b',1.6);
  shape(c,'M-5 -10 L6 -22 L17 -14 L13 -8 M-2 9 L10 18 L14 10','#6b9398','#45656b',1.3);
  shape(c,'M-39 -1 C-25 -16 -1 -23 21 -7 Q27 -2 21 5 C0 19 -26 19 -39 -1Z',tint(c,0,0,28,16,'#54848d','#d6dfc7'),'#3b5d62',1.8);
  shape(c,'M-21 -11 Q-13 0 -23 9 M-37 1 L-31 3','','#426669',1.3);
  ellipse(c,-27,-3,3,3,'#fff2c9');ellipse(c,-27.4,-3,1.6,1.7,'#233f44');
  for(let j=0;j<3;j++)for(let i=0;i<5;i++){
    c.save();c.translate(-11+i*6+(j%2)*2,j*5-6);shape(c,'M0 -2 Q4 0 0 2','','#597e80',.9);c.restore();
  }
}
function tofu(c){
  shape(c,'M-29 -13 L5 -27 L30 -13 L29 14 L-4 28 L-29 13 Z','#eedeba','#8b7960',1.8);
  shape(c,'M-29 -13 L5 -27 L30 -13 L-4 2 Z','#fffae3','#a49475',1.3);
  shape(c,'M-4 2 L30 -13 L29 14 L-4 28 Z','#dfcaa4','#a49475',1.1);
  for(const [x,y] of [[-18,1],[-10,14],[8,9],[19,5],[4,-17],[-10,-12]])ellipse(c,x,y,1.6,1.2,'#bfa886');
  line(c,-4,-12,5,-17,'#81935a',3);line(c,3,-10,10,-12,'#63794d',2.5);
}
function kimchi(c){
  shape(c,'M-30 -7 Q-36 -21 -23 -21 Q-20 -32 -10 -23 Q-3 -31 5 -20 Q18 -25 19 -11 L33 10 Q31 21 15 23 Q-3 21 -13 13 Z','#ca5537','#874b30',1.7);
  shape(c,'M-28 -15 Q-12 -12 -1 -2 Q13 12 28 10 L23 20 Q9 18 -3 8 Z','#f1ad63','#ad6743',1.1);
  shape(c,'M-11 -18 Q5 -17 10 -5 L27 7 L20 8 Q3 -2 -11 -12Z','#e58a46');
  shape(c,'M-29 -8 Q-23 -10 -18 -4 M-14 -22 Q-10 -19 -4 -17 M-10 0 Q-2 0 2 7','','#9f392b',2.5);
  for(const [x,y] of [[-17,-11],[3,-8],[12,10],[-5,3]])ellipse(c,x,y,2,1,'#f9ce8b');
}
function potato(c){
  shape(c,'M-31 -6 C-34 -20 -20 -29 -7 -25 Q2 -23 11 -22 C28 -24 36 -5 30 9 Q23 24 9 24 L-10 22 Q-28 19 -31 -6Z',tint(c,0,0,30,25,'#efc578','#c18d4f'),'#826445',1.9);
  for(const [x,y] of [[-20,-9],[-9,11],[4,-13],[18,5],[10,17]]){
    ellipse(c,x,y,2.3,1.8,'#a87b48');line(c,x-2,y+2,x+1,y+2,'#e7bd7e',1.1);
  }
}
function snail(c){
  shape(c,'M-29 9 C-34 -6 -21 -23 -6 -23 Q4 -25 12 -20 L28 -29 L24 -12 Q33 -4 30 8 Q23 26 4 24 Q-19 27 -29 9Z',tint(c,0,0,28,23,'#c4a67d','#816753'),'#645141',1.8);
  shape(c,'M8 16 C-14 21 -24 4 -16 -9 C-8 -22 12 -18 16 -4 C20 6 10 14 2 10 C-6 7 -7 -2 -1 -5 Q6 -8 8 -2 Q9 2 5 2','','#674f40',3);
  shape(c,'M19 -12 L25 -20 M22 -8 L27 -12 M-23 8 Q-20 15 -15 17','','#dfc09b',2);
}
const foodArt={egg,garlic,fish,tofu,kimchi,potato,snail};
function food(c,f,t){
  const size=f.size||1;
  c.save();c.translate(f.x,f.y);c.rotate(f.angle);c.scale(size,size);
  ellipse(c,2,5,33,19,'#62503e38');foodArt[f.kind](c);c.restore();
  if(f.stealUntil>t){
    c.save();c.strokeStyle='#fff8d3';c.lineWidth=2;c.setLineDash([6,7]);c.beginPath();c.ellipse(f.x,f.y,39*size,31*size,0,0,Math.PI*2);c.stroke();c.restore();
  }
}

function chopsticks(c,base,tip,color,open,extent=137){
  const a=Math.atan2(tip.y-base.y,tip.x-base.x),len=extent;
  c.save();c.translate(tip.x,tip.y);c.rotate(a);c.lineCap='round';
  for(const sign of [-1,1]){
    const gap=sign*(open?6.8:2.2),rear=sign*8;
    shape(c,'M0 '+gap+' L-'+len+' '+(rear-3.1)+' Q-'+(len+5)+' '+rear+' -'+len+' '+(rear+3.1)+' Z','#ead0a3','#73563f',1.45);
    line(c,-len+4,rear,-len+42,rear,color,5);
    line(c,-len+13,rear-2,-len+13,rear+2,'#f6dfad',1.3);
  }
  c.restore();
}
const openGripRadius=32, closedGripRadius=8;
function gripRing(c,x,y,radius,ready,unit=1){
  c.save();c.translate(x,y);c.scale(unit,unit);
  ellipse(c,0,0,radius,radius,ready?'#205d4b':'','#fffdf0',5);
  ellipse(c,0,0,radius,radius,'',ready?'#205d4b':'#b15412',2.5);
  if(ready)shape(c,'M-4 0 l2.7 2.8 5.6 -6','','#fffdf0',2.2);
  c.restore();
}
function tag(c,x,y,label,color){
  const compact=c.canvas.clientWidth<480;
  const height=compact?32:24;
  c.save();c.font=compact?'600 23px Text, sans-serif':'600 16px Text, sans-serif';
  const width=c.measureText(label).width+21;
  c.beginPath();c.roundRect(x-width/2,y-height/2,width,height,height/2);c.fillStyle=color;c.fill();
  c.textAlign='center';c.textBaseline='middle';c.fillStyle='#fffdf0';c.fillText(label,x,y+.3);c.restore();
}

function lessonDish(c,x,y,kind,scale,ink){
  c.save();c.translate(x,y);c.scale(scale,scale);
  plate(c,{x:0,y:0,rx:76,ry:57,ink},kind==='egg'?0:1);
  foodArt[kind](c);c.restore();
}
function lessonLabel(c,x,y,text,fill='#245a45'){
  c.save();c.font='600 17px Text, sans-serif';
  const width=c.measureText(text).width+26;
  c.fillStyle=fill;c.beginPath();c.roundRect(x-width/2,y-14,width,28,12);c.fill();
  c.fillStyle='#fffdf1';c.textAlign='center';c.textBaseline='middle';c.fillText(text,x,y+1);c.restore();
}
export function drawReceipt(canvas){
  const c=canvas.getContext('2d');
  c.clearRect(0,0,canvas.width,canvas.height);c.lineCap='round';c.lineJoin='round';
  lessonDish(c,98,80,'egg',1.18,'#4c806c');
}
export function drawLesson(canvas,page){
  const c=canvas.getContext('2d');
  c.setTransform(canvas.width/480,0,0,canvas.height/190,0,0);
  c.clearRect(0,0,480,190);c.lineJoin='round';c.lineCap='round';
  c.fillStyle='#e7bd8b';c.beginPath();c.roundRect(-6,12,492,166,20);c.fill();
  for(let j=0;j<12;j++){
    const y=19+j*14;
    shape(c,'M0 '+y+' q97 -5 191 1 t185 0 t110 -1','',j%3?'#aa784523':'#fff3db68',1.4);
  }
  if(page===0){
    lessonDish(c,133,111,'egg',1.1,'#47788a');lessonDish(c,345,109,'garlic',.86,'#95584b');
    lessonLabel(c,133,30,'독새기!');
    shape(c,'M127 43 l6 7 6 -7Z','#245a45');
    chopsticks(c,{x:300,y:205},{x:155,y:120},'#377357',true,105);
  }else if(page===1){
    for(const [i,x] of [116,355].entries()){
      lessonDish(c,x,111,'egg',.85,'#47788a');
      chopsticks(c,{x:x+105,y:181},{x,y:110},'#327454',!i,109);
      gripRing(c,x,110,i?closedGripRadius:openGripRadius,!!i);
      lessonLabel(c,x,32,i?'손 떼기':'꾹 누르기');
    }
    shape(c,'M216 103 h39 m-9 -8 9 8 -9 8','','#635b40',3);
  }else if(page===2){
    plate(c,{x:244,y:105,rx:142,ry:65,ink:'#986a39'},0);
    chopsticks(c,{x:38,y:28},{x:188,y:102},'#bd6849',false,141);
    c.save();c.setLineDash([4,6]);shape(c,'M191 109 Q227 131 263 106','','#3b6650',3);c.restore();
    shape(c,'M251 106 l13 -3 -5 13','','#3b6650',3);
    food(c,{x:296,y:96,kind:'egg',angle:-.28,size:.92},0);
    chopsticks(c,{x:423,y:185},{x:314,y:103},'#2d7657',true,122);
    lessonLabel(c,301,33,'가로채기 +100점');
  }else{
    for(const [i,kind] of ['egg','kimchi','potato','snail'].entries()){
      lessonDish(c,66+i*116,i%2?117:101,kind,.72,plates[i].ink);
    }
    lessonLabel(c,240,32,'몬딱!');
    chopsticks(c,{x:361,y:195},{x:305,y:116},'#327454',true,91);
  }
}
export function painter(canvas){
  const c=canvas.getContext('2d');
  const cached=document.createElement('canvas');cached.width=W*2;cached.height=H*2;
  const bg=cached.getContext('2d');bg.scale(2,2);backdrop(bg);
  function resize(){
    const scale=Math.min(2.5,window.devicePixelRatio||1)*canvas.getBoundingClientRect().width/W;
    if(scale<=0)return;
    const width=Math.round(W*scale),height=Math.round(H*scale);
    if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height}
  }
  resize();new ResizeObserver(resize).observe(canvas);
  return function render(s){
    c.setTransform(canvas.width/W,0,0,canvas.height/H,0,0);
    c.lineCap='round';c.lineJoin='round';c.drawImage(cached,0,0,W,H);
    if(s.lastEgg)plate(c,eggPlate,0);
    for(const f of s.foods)food(c,f,s.time);
    s.bots.forEach((bot,i)=>{
      const r=rivals[i];
      if(bot.warn){c.save();c.setLineDash([3,8]);line(c,bot.tip.x,bot.tip.y,bot.mark.x,bot.mark.y,r.color+'99',2);c.restore()}
      chopsticks(c,r,bot.tip,r.color,bot.open,148);
    });
    if(s.flight){
      const u=Math.min(1,(s.time-s.flight.start)/.42);
      const {snack,to}=s.flight;
      food(c,{...snack,x:snack.x+(to.x-snack.x)*u,y:snack.y+(to.y-snack.y)*u-36*Math.sin(Math.PI*u),
        size:snack.size*(1-.75*u),stealUntil:0},s.time);
    }
    if(s.phase==='play' && s.aim){
      c.save();c.setLineDash([3,8]);line(c,s.tip.x,s.tip.y,s.aim.x,s.aim.y,'#34624b91',2);c.restore();
      if(!s.holding||Math.hypot(s.aim.x-s.tip.x,s.aim.y-s.tip.y)>20){
        ellipse(c,s.aim.x,s.aim.y,7,7,'','#614d39',2);ellipse(c,s.aim.x,s.aim.y,2,2,'#614d39');
      }
    }
    chopsticks(c,home,s.tip,'#2e795b',s.open,163);
    if(s.phase==='play'&&!s.recovery){
      // Measure in screen pixels so the opening and the check remain legible on phones.
      const unit=W/canvas.clientWidth;
      const remaining=s.holding?Math.min(1,Math.hypot(s.aim.x-s.tip.x,s.aim.y-s.tip.y)/s.gripDistance):1;
      const radius=s.canGrab?closedGripRadius:14+(openGripRadius-14)*remaining;
      const raised=s.holding&&s.touchGrip;
      const y=raised?Math.max((openGripRadius+3)*unit,s.tip.y-46*unit):s.tip.y;
      if(raised)line(c,s.tip.x,s.tip.y,s.tip.x,y,'#fffdf0',2*unit);
      gripRing(c,s.tip.x,y,radius,s.canGrab,unit);
    }
    tag(c,381,506,'내 젓가락','#245a45');
    for(const e of s.effects){
      const age=s.time-e.born;const y=e.y-12-age*30;
      c.save();c.globalAlpha=Math.min(1,(1-age)*3);c.font='800 26px Text, sans-serif';c.textAlign='center';c.lineWidth=5;c.strokeStyle='#fff5dd';c.strokeText(e.text,e.x,y);c.fillStyle=e.color;c.fillText(e.text,e.x,y);c.restore();
    }
  };
}
