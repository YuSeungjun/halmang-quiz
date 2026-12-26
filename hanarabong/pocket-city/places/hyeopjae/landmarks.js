const RELIEF_SITE='hyeopjae';
function siteColour(kind,x,y){
  if(kind==='water'){
    const distance=Math.max(0,y-x*.32+4);
    const edge=Math.max(0,(Math.max(y,-x)-73)/24);
    const depth=Math.min(1,Math.max(distance/65,edge));
    return mix('#b3dcce','#53a4a6',depth*(2-depth));
  }
  const c=({basalt:'#525d5b',sand:'#eddfba',dune:'#b7b48b'})[kind];
  return reliefTint(c,reliefNoise(x*.6,y*.6)*3.8);
}
function addLandmark(mesh){
  for(const [i,b] of SCENE.buildings.entries()){
    siteHouse(mesh,b,{wall:i?'#c1b195':'#d4c5a7',roof:i?'#817969':'#80948a',h:i?3.6:4.3});
  }
  const summer=SEASON.id==='summer';
  // The exposed lava fingers break the shell-sand beach into small coves.
  siteRocks(mesh,1100);
  for(const shore of RELIEF.shore){
    for(let i=1;i<shore.length;i++){
      const a=shore[i-1],b=shore[i],dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy)||1;
      const p=(v,d,z)=>[v[0]+d*dy/len,v[1]-d*dx/len,z];
      if(rnd(i*4)>.13)mesh.ribbon(p(a,1.2,.12),p(b,1.4,.12),.25+rnd(i*.5)*.7,'#e7eee0');
      if(i%7<4)mesh.ribbon(p(a,3.7,.11),p(b,3.8,.11),.24,'#cce5d5');
    }
  }
  for(let i=0;i<300;i++){
    const x=rnd(i*3+84)*195-97.5,y=rnd(i*5+31)*195-97.5,g=reliefGround(x,y);
    if(g.kind!=='sand')continue;
    const r=.10+rnd(i)*.14;
    mesh.face([[x-r,y,g.z+.035],[x+r,y+r*.5,g.z+.035],[x+.03,y+r,g.z+.035]],'#f6edcf',false);
  }
  for(let i=0;i<25;i++){
    const x=-66+(i%10)*8.7,y=-47+(i%10)*2.1-Math.floor(i/10)*8;
    if(reliefGround(x,y).kind!=='sand'||(!summer&&i%9!==0))continue;
    const z=siteGroundZ(x,y);
    siteParasol(mesh,x,y,z,1.95,i%3===0?'#e78a4f':i%3===1?'#579a9f':'#ce6950',i%3===1?'#aad0c3':'#f3d8a1');
    siteBox(mesh,x+1.1,y-1.7,z+.08,1.03,2.07,.08,i%2?'#b87964':'#769d9e',.26);
  }
  for(let i=0;i<20;i++){
    const x=-94+rnd(i*6+44)*68,y=-94+rnd(i*19+72)*20;
    if(reliefGround(x,y).kind==='dune')reliefPine(mesh,x,y,siteGroundZ(x,y),4.5+rnd(i+2)*2,i);
  }
}
function animateLandmark(mesh,t){
  reliefWaves(mesh,t,0,1.45);
  const guests=SEASON.id==='summer'?21:5;
  for(let i=0;i<guests;i++){
    const x=-69+(i*17%126)+Math.sin(t*.12+i)*2.1,y=-22+(x+22)*.29-(i%4)*2.7;
    const g=reliefGround(x,y);if(g.kind==='sand')mesh.visitor(x,y,g.z+.06,i);
  }
}
function paintCoastHorizon(g,w,h,camera){
  // Biyangdo is about two kilometres offshore. Draw the measured angular elevation
  // against its geographic bearing, so it leaves the frame when the visitor turns inland.
  const forward=((camera.yaw+180)%360+360)%360;
  const delta=((forward-130+540)%360)-180;
  if(Math.abs(delta)>66||camera.pitch>26)return;
  g.save();g.globalAlpha=Math.min(1,(26-camera.pitch)/5,(66-Math.abs(delta))/12);
  const horizon=openSeaBackdrop(g,w,h,'#deebe4','#55a6a8'),fov=71,scale=w/fov;
  if(horizon===null){g.restore();return;}
  const island=RELIEF.island;
  g.beginPath();
  for(let i=island.length-1;i>=0;i--){
    const x=w*.5+(delta+130-(90+i*.5))*scale;
    const y=horizon-island[i]*scale*1.13;
    if(i===island.length-1)g.moveTo(x,horizon);g.lineTo(x,y);
  }
  g.lineTo(w*.5+(delta+40)*scale,horizon);g.closePath();g.fillStyle='#62857a';g.fill();
  for(let i=0;i<14;i++){
    const x=((i*.283)%1)*w,y=horizon+h*(.017+(i%5)*.023);
    g.fillStyle=i%2?'#a4cdc5':'#9bc6bc';g.fillRect(x,y,w*(.026+.017*(i%3)),Math.max(1,h*.0027));
  }
  g.restore();
}
