const RELIEF_SITE='handam';
const evening=()=>SEASON.id==='sunset';
function siteColour(kind,x,y){
  const day={water:'#398e9c',ground:'#b5b29b',road:'#aaa99b',basalt:'#5b615e'};
  const dusk={water:'#658589',ground:'#b3a18a',road:'#9c958c',basalt:'#505956'};
  if(evening()&&kind==='water'){
    const offshore=Math.min(1,Math.max(0,(-x-41)/45,(-y-40)/50));
    return mix('#668788','#93958f',offshore);
  }
  const c=(evening()?dusk:day)[kind];
  return reliefTint(c,kind==='water'?3*Math.sin(x*.04+y*.028):reliefNoise(x,y)*4);
}
function rectangularBuilding(id,x,y,l,w,angle){
  const ax=[Math.cos(angle),Math.sin(angle)];
  const ring=[[-l/2,-w/2],[l/2,-w/2],[l/2,w/2],[-l/2,w/2]].map(([u,v])=>[x+u*ax[0]-v*ax[1],y+u*ax[1]+v*ax[0]]);
  return {id,obb:{c:[x,y],ax,L:l,W:w},ring};
}
function bomnalSign(mesh,x,y,z){
  // White lettering on the timber kiosk facing the water.
  const glyphs=['110101110101110','111101101101111','101111111101101','101111111111101','010101111101101','100100100100111'];
  siteBox(mesh,x,y,z,3.65,.12,.92,'#58493d');
  glyphs.forEach((bits,n)=>{
    for(let i=0;i<bits.length;i++)if(bits[i]==='1'){
      siteBox(mesh,x-1.55+n*.54+i%3*.13,y-.078,z+.65-Math.floor(i/3)*.12,.12,.045,.115,'#fff2cd');
    }
  });
}
function addLandmark(mesh){
  const sunset=evening();
  const wall=['#d8ccb8','#d2c2aa','#d4c9b6','#adad9c'], roofs=['#918e7e','#aa8872','#858c82','#777e79'];
  for(const [i,b] of SCENE.buildings.entries()){
    const suffix=b.id.slice(-3),spring=['768','769','770'].includes(suffix);
    if(suffix==='767')continue; // courtyard wing belongs to the glass cafe below
    const h=spring?(suffix==='769'?4.0:3.35):(b.levels||((i%4===0)?2:1))*3.05+.55;
    siteHouse(mesh,b,{wall:spring?(suffix==='768'?'#e6b445':suffix==='769'?'#ecc75b':'#eaddc8'):wall[i%4],
      roof:spring?'#575952':roofs[i%4],h,gable:spring||i%5===2,glass:sunset?'#cea775':'#839e9c'});
  }
  const hall=rectangularBuilding('glass-hall',-40,40,28,13,-.40);
  const wing=SCENE.buildings.find(b=>b.id==='w374401767');
  siteHouse(mesh,hall,{wall:'#525b57',roof:'#686d61',h:5.3,stone:true,glass:sunset?'#d1a582':'#90afb3'});
  siteHouse(mesh,wing,{wall:'#62635b',roof:'#707967',h:4.3,stone:true,glass:sunset?'#ba987d':'#819998'});
  const hz=Math.max(...hall.ring.map(([x,y])=>siteGroundZ(x,y)))+5.70;
  siteBox(mesh,-40,40,hz,18.8,7.5,.19,'#828b62',-.40);
  for(let i=0;i<10;i++)mesh.rock(-44+i*.65,40-i*.28,hz+.15,.8,.6,.58,'#76865c',i);
  // Seaside cafe deck, parasols, stone front and the cup above the ordering kiosk.
  const outline=[[-49,12],[-35,6],[-29,2],[-19,-4],[-15,-11],[-11,-10],[-13,1],[-28,12],[-40,18]];
  const deck=outline.map(([x,y])=>[x,y,4.85]);
  mesh.loft(outline.map(([x,y])=>[x,y,siteGroundZ(x,y)-.1]),deck,'#a58967');
  const tables=[[-41,12],[-35,10],[-29,7],[-24,4],[-19,0],[-15,-3],[-10,-3],[-5,-4],[0,-4]];
  for(const [i,[x,y]] of tables.entries()){
    const z=i<6?4.88:siteGroundZ(x,y)+.15;
    siteTable(mesh,x,y,z,i*.7);
    if(i%3!==1)siteParasol(mesh,x,y,z,1.85,'#e3a638','#f5cd65');
  }
  const sx=12.8,sy=-13.1,sz=siteGroundZ(sx,sy);
  mesh.post(sx,sy,sz,4.1,.12,'#655a4a');
  mesh.loft(siteRing(sx,sy,sz+3.9,.47),siteRing(sx,sy,sz+4.65,.79),'#f0e7ce');
  mesh.face(siteRing(sx,sy,sz+4.66,.60),'#795847');
  for(let i=0;i<8;i++){
    const a=i*Math.PI/8,b=(i+1)*Math.PI/8;
    mesh.face([[sx+.64+.43*Math.sin(a),sy,sz+4.32+.31*Math.cos(a)],[sx+.64+.43*Math.sin(b),sy,sz+4.32+.31*Math.cos(b)],
      [sx+.64+.30*Math.sin(b),sy,sz+4.32+.20*Math.cos(b)],[sx+.64+.30*Math.sin(a),sy,sz+4.32+.20*Math.cos(a)]],'#eee3ca');
  }
  bomnalSign(mesh,5,-20.95,siteGroundZ(5,-19)+2.65);
  siteRocks(mesh,470);
  const rail=RELIEF.lip;
  for(let i=0;i<rail.length-1;i++){
    const [x,y]=rail[i],[u,v]=rail[i+1],a=[x+.6,y,3.7+.025*(x+50)+.013*(y+30)],b=[u+.6,v,3.7+.025*(u+50)+.013*(v+30)];
    mesh.post(a[0],a[1],a[2],.88,.08,'#7a6e56');
    mesh.ribbon([a[0],a[1],a[2]+.76],[b[0],b[1],b[2]+.76],.16,'#938369');
  }
  for(const [i,[x,y]] of [[15,42],[18,38],[2,38],[-27,53],[-23,60],[29,63],[40,59],[56,-1],[31,-18],[81,3],[77,88],[42,90],[-28,13]].entries()){
    const z=siteGroundZ(x,y);mesh.post(x,y,z,2.6,.15,'#77654d');
    mesh.rock(x,y,z+1.7,2.7,2.3,2.9,i%2?'#638655':'#75945c',i);
  }
}
function animateLandmark(mesh,t){
  reliefWaves(mesh,t,0,1);
  for(const [i,path] of RELIEF.trails.entries()){
    if(i%2)continue;
    const at=(t*.55+i*2.75)%(path.length-1),j=Math.floor(at),p=reliefLerp(path[j],path[j+1],at-j);
    const g=reliefGround(p[0],p[1]);
    if(g.kind==='ground'||g.kind==='road')mesh.visitor(p[0],p[1],g.z+.15,i);
  }
}
function paintCoastHorizon(g,w,h,camera){
  if(!evening()||camera.pitch>26)return;
  const west=Math.cos(camera.yaw*Math.PI/180);
  if(west<.55)return;
  g.save();g.globalAlpha=Math.min(1,(west-.55)*3,(26-camera.pitch)/6);
  const line=openSeaBackdrop(g,w,h,'#f3dcc2','#959791');
  if(line===null){g.restore();return;}
  const x=w*(.53+Math.sin(camera.yaw*Math.PI/180)*.48),r=Math.min(w,h)*.046;
  g.fillStyle='#e99b58';g.beginPath();g.arc(x,line-r*.97,r,0,Math.PI*2);g.fill();
  for(let i=0;i<8;i++){g.fillStyle=i%2?'#e1b58c':'#edc68e';g.fillRect(x-r*.7+i*.7,line+i*h*.009,r*(1.4-i*.11),Math.max(1,h*.004));}
  g.restore();
}
