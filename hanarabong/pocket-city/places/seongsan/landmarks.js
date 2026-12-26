const RELIEF_SITE='seongsan';
function addLandmark(mesh) {
  // The lookout runs along the western lip. Tiered timber seating faces east.
  const rows=6;
  for(let r=0;r<rows;r++){
    const y=-7+r*.36, x=-10+r*1.13,z=61.2-r*.39;
    const a=[x,y-9,z],b=[x+4.3,y+14,z];
    const platform=[[a[0]-.65,a[1],z],[a[0]+.65,a[1],z],[b[0]+.65,b[1],z],[b[0]-.65,b[1],z]];
    mesh.loft(platform.map(p=>[p[0],p[1],Math.min(p[2]-.4,reliefGround(p[0],p[1]).z)]),platform,r%2?'#a48461':'#907050');
    for(let i=0;i<18;i++){
      const p=reliefLerp(a,b,i/17);
      mesh.ribbon([p[0]-.56,p[1]+.11,z+.027],[p[0]+.56,p[1]-.11,z+.027],.09,'#745b47');
    }
  }
  for(let i=0;i<19;i++){
    const y=-16+i*1.32,x=-3.9+(y+16)*.19,z=59.37;
    mesh.post(x,y,z-.35,1.42,.12,'#574a3c');
    if(i<18)mesh.ribbon([x,y,z+1.06],[x+.25,y+1.32,z+1.06],.20,'#715b43');
  }
  for(let i=0;i<1450;i++){
    const x=rnd(i*8+81)*194-97,y=rnd(i*13+61)*194-97,g=reliefGround(x,y);
    if(g.kind!=='grass'||(x>-27&&x<2&&y>-24&&y<17))continue;
    if(RELIEF.trails.some(([,p])=>reliefPathDistance(x,y,p)<2.4))continue;
    const r=rnd(i+13), ridge=17+y*.39+8*Math.sin(y*.081);
    if(Math.abs(x-ridge)<5.5&&r>.34){
      // Exposed tuff on the crest, with shallow ledges amongst the grass.
      mesh.rock(x,y,g.z,1.2+1.8*r,1.4+1.7*r,1.3+3.4*r,reliefTint('#786c58',r*21-6),i);
    }else if(r>.54){
      mesh.rock(x,y,g.z,.7+r*1.35,.8+r, .65+r*.8,reliefTint('#62824a',r*27),i);
    }else{
      for(let j=0;j<3;j++){
        const o=j*.19;
        mesh.face([[x+o,y,g.z],[x+o+.13,y+.06,g.z],[x+o+.45,y+.13,g.z+.8+r]],'#aeb178');
      }
    }
  }
}
function animateLandmark(mesh,t){
  for(const [i,entry] of RELIEF.trails.entries()){
    const path=entry[1];
    for(let j=0;j<3;j++){
      const f=(.13+j*.28+i*.06+t*.006)%1,at=f*(path.length-1),p=reliefLerp(path[Math.floor(at)],path[Math.ceil(at)],at%1);
      mesh.visitor(p[0],p[1],p[2]+.59,i+j);
    }
  }
  for(let i=0;i<(SEASON.id==='sunrise'?15:4);i++){
    const row=i%5,y=-13+(i*7%18),x=-10+row*1.13+(y+16)*.18;
    mesh.visitor(x,y,61.24-row*.39,i);
  }
}
function paintSummitHorizon(g,w,h,t){
  const dawn=SEASON.id==='sunrise',facing=-Math.cos(YAW*Math.PI/180);
  if(facing<.30||PITCH>58)return;
  const horizon=h*.247;
  g.save();
  g.globalAlpha=Math.min(1,(facing-.30)*3,(58-PITCH)/12);
  g.fillStyle=dawn?'#f5e3c9':'#e2ebe0';g.fillRect(0,0,w,horizon+1);
  g.fillStyle=dawn?'#b9aca1':'#8daea9';g.fillRect(0,horizon,w,h*.13);
  if(dawn){
    const x=w*(.5+CAM_R[0]*.58),r=Math.min(w,h)*.048;
    const rise=.5-.5*Math.cos(Math.min(t,20)/20*Math.PI);
    const y=horizon-r*(.36+1.35*rise);
    g.save();g.beginPath();g.rect(0,0,w,horizon);g.clip();g.fillStyle='#eba25a';
    g.beginPath();g.arc(x,y,r,0,Math.PI*2);g.fill();g.restore();
    for(let i=0;i<5;i++){
      const span=r*(1-i*.13);g.fillStyle=i%2?'#dbb393':'#eac19b';
      g.fillRect(x-span*.5+Math.sin(i+t*.2)*r*.12,horizon+h*(.008+i*.009),span,Math.max(1,h*.004));
    }
  }
  // Bearings are geographic angles from east, sampled in the Skadi surface.
  g.fillStyle=dawn?'#8b8e76':'#90a68a';
  g.beginPath();g.moveTo(0,h*.51);
  for(let j=0;j<=100;j++){
    const f=j/100,theta=((YAW+180+(0.5-f)*96)%360+360)%360;
    const sample=RELIEF.horizon[Math.floor(theta)];
    g.lineTo(f*w,horizon+h*.033-h*Math.tan(sample*Math.PI/180)*.85);
  }
  g.lineTo(w,h*.51);g.closePath();g.fill();
  g.restore();
}

// Fine ink on the coast and a soft, continuous wash across the grassy bowl.
reliefMaterials.heath=[.45,.61,0,-.51,.34,0];
reliefMaterials.brush=[.73,.20,-.18,-.27,.57,.12];
reliefMaterials.seacliff=[.67,.73,.1,-.07,.03,.72];
reliefMaterials.openwater=[.12,.35,0,-.21,.84,0];
for(const name of ['heath','brush','seacliff','openwater']){
  const field=new Int8Array(128*128);
  for(let v=0;v<128;v++)for(let u=0;u<128;u++){
    const a=u*Math.PI/64,b=v*Math.PI/64;
    const mottle=(Math.sin(3*a+2*Math.sin(b))+Math.cos(6*b+2*a)+.65*Math.sin(9*a-7*b+2*Math.cos(a)))/2.65;
    const ink=reliefGrain[v*128+u];
    field[v*128+u]=Math.round(name==='seacliff'?ink*1.3+7*mottle+3*Math.sin(b*5+Math.sin(a)*2):
      name==='brush'?ink*1.4+11*mottle:name==='openwater'?ink*.36+2*Math.sin(4*b+2*Math.cos(a)):ink*.75+4*mottle);
  }
  reliefTextures[name]=field;
}
function makeHeadland() {
  const mesh=new ReliefMesh(), sea=-83;
  const [west,south,east,north]=HEADLAND.bounds;
  const water=[[west,south,sea],[east,south,sea],[east,north,sea],[west,north,sea]];
  mesh.loft(water.map(([x,y])=>[x,y,sea-6]),water,'#245e77');
  for(let row=0;row<8;row++)for(let col=0;col<8;col++){
    const point=(i,j)=>[west+(east-west)*i/8,south+(north-south)*j/8,sea+.018,
      9*Math.sin(i*.46+j*.24)+3*Math.cos(i*.83-j*.52)];
    mesh.face([point(col,row),point(col+1,row),point(col+1,row+1),point(col,row+1)],'#245e77',false,'openwater');
  }
  // Short streaks of sky and long blue-green swells follow the open water around the cape.
  for(let i=1;i<1450;i++){
    const x=west+rnd(i*11+3)*(east-west),y=south+rnd(i*7+6)*(north-south);
    const length=2+rnd(i*27)*12;
    mesh.ribbon([x,y,sea+.04],[Math.min(east,x+length),Math.min(north,y+length*.18),sea+.04],
      .55+rnd(i)*1.35,i%6?'#357180':'#528b95');
  }
  for(const [kind,a,b,c] of HEADLAND.faces){
    const p=HEADLAND.points[a],q=HEADLAND.points[b],r=HEADLAND.points[c];
    const x=(p[0]+q[0]+r[0])/3,y=(p[1]+q[1]+r[1])/3;
    const shelf=kind==='rock';
    const west=Math.min(1,Math.max(0,(110-x+y*.14)/155));
    const outside=kind==='slope';
    const growth=.5+.5*Math.sin(x*.030+Math.sin(y*.031)*2)*Math.cos(y*.023-x*.017);
    let colour='#6d9951';
    if(kind==='rim')colour=mix('#78934f','#608047',growth*.47+west*.35);
    if(outside)colour=mix('#426b4c','#628650',growth*.66+Math.max(0,.21-west*.3));
    if(shelf)colour=mix('#414f55','#69716b',growth*.58);
    mesh.face([p,q,r],colour,false,shelf?'seacliff':outside?'brush':'heath');
  }
  for(const chain of HEADLAND.cuts){
    for(let i=1;i<chain.length;i++){
      const a=chain[i-1],b=chain[i];
      mesh.face([[a[0],a[1],sea],[b[0],b[1],sea],b,a],'#706c58',true,'cut');
    }
  }
  // Each irregular column shares its upper and lower ends with the neighbouring
  // column. Light ash beds and dark weathered tuff follow the changing cliff face.
  const levels=[0,.080,.158,.21,.235,.31,.36,.39,.47,.54,.60,.65,.70,.80,.89,1];
  const strata=['#465157','#57616a','#6b7271','#adaea0','#616969','#838a82','#b3b4a4',
    '#5e686a','#6e7371','#939789','#646c67','#717769','#53694e','#476547','#4f7449'];
  for(const chain of HEADLAND.cliffs){
    const columns=chain.map(([x,y,z,bx,by,bz])=>{
      const fold=Math.sin(.024*x+.013*y),spur=.5+.5*Math.sin(.056*x-.032*y);
      const scallop=Math.sin(x*.116+y*.068);
      return levels.map(t=>{
        const wave=Math.sin(Math.PI*t);
        const u=t+wave*(.092*fold+.055*Math.cos(x*.010-y*.044)+.018*scallop);
        const recess=wave*(.38*Math.sin(t*18+fold)+.22*scallop-(1-t)*spur*1.8);
        return [bx+(x-bx)*(t+recess),by+(y-by)*(t+recess),bz+(z-bz)*u];
      });
    });
    for(let i=1;i<columns.length;i++){
      const a=columns[i-1],b=columns[i],[x,y]=chain[i];
      const run=Math.hypot(x-chain[i-1][0],y-chain[i-1][1])||1;
      const aspect=((y-chain[i-1][1])*.68-(x-chain[i-1][0])*.32)/run;
      const cleft=10*Math.cos(x*.094-y*.063)+6*Math.sin(x*.027+y*.033)-14*aspect;
      for(let j=0;j<strata.length;j++){
        const t=levels[j],seam=Math.sin(x*.014+y*.027+t*5)+.46*Math.sin(x*.047-y*.034);
        const vegetation=t>.54 && seam+(t-.74)*4>.05;
        const hue=vegetation?mix('#4c674b','#73904e',t):strata[j];
        // In recessed gullies the pale beds break up into shadowed tuff.
        const bedrock=.48+.36*Math.sin(x*.018+y*.022+Math.sin(y*.041)*.65)+.20*Math.cos(x*.048-y*.017+t*2.4);
        const base=vegetation?hue:mix(hue,'#46575c',Math.min(.93,Math.max(.06,bedrock)));
        mesh.face([a[j],b[j],b[j+1],a[j+1]],reliefTint(base,cleft),true,vegetation?'brush':'seacliff');
      }
    }
  }
  for(const shore of HEADLAND.shore){
    for(let i=1;i<shore.length;i++){
      const a=shore[i-1],b=shore[i],dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy)||1;
      const waterPoint=(p,d)=>[p[0]+dy/len*d,p[1]-dx/len*d,sea+.20];
      const band=(lo,hi,c)=>mesh.face([waterPoint(a,lo),waterPoint(b,lo),waterPoint(b,hi),waterPoint(a,hi)],c,false);
      band(-.8,9+3*Math.sin(i*.28),'#57939b');
      if(rnd(i*5)>.16)band(.3,2+2*rnd(i*3),'#c4d9cf');
      if(rnd(i*8)>.58)mesh.ribbon(waterPoint(a,12),waterPoint(b,13),1.6,'#9ec3c0');
    }
  }
  for(const path of HEADLAND.paths){
    for(let i=1;i<path.length;i++)mesh.ribbon(path[i-1],path[i],1.9,'#c4ae87');
  }
  // A few angular outcrops interrupt the western crown. Most of the crest is grass.
  const ridge=HEADLAND.crest;
  for(let i=2;i<ridge.length-2;i++){
    const [x,y,z]=ridge[i],a=ridge[i-2],b=ridge[i+2];
    const group=Math.sin(i*.23)+.45*Math.cos(i*.13);
    if(x>115||group<.32||rnd(i*3)<.42)continue;
    const dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy)||1;
    const tx=dx/len,ty=dy/len,nx=ty,ny=-tx;
    const h=4+group*7+rnd(i*11)*6, l=5+rnd(i)*8;
    const foot=[[x-tx*l-nx*4,y-ty*l-ny*4,z-4],[x+nx*6,y+ny*6,z-4],
      [x+tx*l,y+ty*l,z-4],[x-nx*5,y-ny*5,z-4]];
    const top=[x+tx*2,y+ty*2,z+h], shoulder=[x-tx*l*.54+nx,y-ty*l*.54+ny,z+h*.84];
    mesh.face([foot[0],foot[1],shoulder],'#6b7662',true,'tuff');
    mesh.face([foot[1],foot[2],top,shoulder],'#838779',true,'tuff');
    mesh.face([foot[2],foot[3],top],'#626f60',true,'tuff');
    mesh.face([foot[3],foot[0],shoulder,top],'#596556',true,'tuff');
  }
  return mesh;
}
