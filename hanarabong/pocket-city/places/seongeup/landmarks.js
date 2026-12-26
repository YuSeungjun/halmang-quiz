// An eight-sided eave rounds the corners of the thick thatch. The rope grid
// follows each roof slope, including the short hips at either end.
function thatchedHome(b) {
  const at=inBuilding(b.obb),L=b.obb.L,W=b.obb.W;
  const seed=Number(b.id.slice(1))%11,wall=1.95+seed*.034,rise=Math.min(2.1,W*.24);
  const a=L*.5,breadth=W*.5;
  function octagon(x,y,z) {
    const bevel=Math.min(y*.33,x*.25);
    return [[-x+bevel,-y],[x-bevel,-y],[x,-y+bevel],[x,y-bevel],
      [x-bevel,y],[-x+bevel,y],[-x,y-bevel],[-x,-y+bevel]].map(([u,v])=>at(u,v,z));
  }
  const roof=[octagon(a*.97,breadth*.95,wall-.10),octagon(a,breadth,wall+.19),
    octagon(a-.34*breadth,.78*breadth,wall+rise*.61),
    octagon(a-.70*breadth,.40*breadth,wall+rise*.94),octagon(a-.89*breadth,.12*breadth,wall+rise)];
  const core=rect(0,0,L*.87,W*.79).map(([u,v])=>at(u,v,0));
  const fresh=CITY.roofWork.includes(b.id);
  const between=(p,q,t)=>p.map((x,k)=>x+(q[k]-x)*t);
  return obj(ccw(b.ring),wall+rise,()=>{
    const renewal=fresh&&SEASON.id==='ieong',straw=renewal?'#e6bd69':['#bca077','#cbb184','#bdab85','#ad9677'][seed%4];
    let s=solidBand(core,core.map(([x,y])=>[x,y,wall]),'#827e6b');
    for(let i=0;i<4;i++){
      const j=(i+1)%4,a=core[i],b=core[j],normal=vNewell([a,b,[b[0],b[1],wall]]);
      if(!vis(normal))continue;
      const point=(t,z)=>{const p=between(a,b,t);p[2]=z;return p;};
      if(UPX<.34){
        const len=Math.hypot(a[0]-b[0],a[1]-b[1]),n=Math.max(2,Math.round(len/.88));
        for(let row=0;row<3;row++)for(let k=0;k<n;k++){
          const t=(k+.5*(row%2))/n;
          s+=edge(point(t,.31+row*.46),point(t+.63/n,.35+row*.46),'#ac9f88',.095);
        }
      }
      if(i%2===0){
        s+=shape([point(.13,.12),point(.43,.12),point(.43,wall-.10),point(.13,wall-.10)],'#755743',.32);
        for(let k=1;k<7;k++)s+=edge(point(.13+.3*k/7,.16),point(.13+.3*k/7,wall-.12),'#9a7c61',.037);
        s+=shape([point(.54,.59),point(.80,.59),point(.80,wall-.29),point(.54,wall-.29)],'#624e3c',.32);
        for(let k=0;k<4;k++)s+=edge(point(.56+k*.071,.63),point(.56+k*.071,wall-.29),'#b39063',.08);
      }
    }
    for(let tier=1;tier<roof.length;tier++)for(let i=0;i<8;i++){
      const j=(i+1)%8,lo=roof[tier-1],hi=roof[tier];
      const face=[lo[i],lo[j],hi[j],hi[i]],n=vNewell(face);
      if(!vis(n))continue;
      s+=shape(face,tone(n,soft(straw)),0);
      if(UPX>.60)continue;
      const count=Math.max(1,Math.round(Math.hypot(roof[1][i][0]-roof[1][j][0],roof[1][i][1]-roof[1][j][1])/1.05));
      for(let k=0;k<count;k++)s+=edge(between(lo[i],lo[j],k/count),between(hi[i],hi[j],k/count),'#826a4c',.075);
      if(tier>1 && UPX<.30){
        for(let k=0;k<count*3;k++){
          const t=(k+.43)/(count*3),p=between(lo[i],lo[j],t),q=between(hi[i],hi[j],t);
          s+=edge(between(p,q,.10+.08*(k%3)),between(p,q,.72+.06*(k%4)),'#d3bb8b',.03);
        }
      }
      if(tier>1)s+=edge(lo[i],lo[j],'#907b55',.060);
    }
    return s+shape(roof[4],straw,.25);
  });
}

function basaltWall(wall) {
  const foot=ccw(wall.ring),h=wall.height;
  return obj(foot,h,()=>{
    let s=solidBand(atZ(foot,0),atZ(foot,h),'#7a7562');
    if(UPX>.56)return s;
    for(let i=0;i<foot.length;i++){
      const a=foot[i],b=foot[(i+1)%foot.length],dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy);
      if(!vis([dy,-dx,0])||len<1)continue;
      const n=Math.ceil(len/1.2),rows=Math.max(1,Math.round(h/.56));
      // Small, uneven basalt faces sit close together with dark joints.
      for(let row=0;row<rows;row++)for(let j=-1;j<n;j++){
        const noise=Math.sin((i+1)*17+j*13+row*31);
        const t=Math.max(0,(j+.47*(row%2)+.085*noise)/n);
        const e=Math.min(1,(j+.93+.47*(row%2)-.045*noise)/n);
        if(e<=t)continue;
        const p=(k,z)=>[a[0]+dx*k,a[1]+dy*k,z];
        const z=h*(row+.07)/rows,top=h*(row+.91+.055*noise)/rows,bevel=(e-t)*.10;
        const stone=[p(t+bevel,z),p(e-bevel,z+.02),p(e,z+.13),p(e-.4*bevel,top-.08),p(e-bevel,top),p(t+bevel,top-.018),p(t,top-.13),p(t,z+.1)];
        s+=shape(stone,['#706854','#857b63','#696556','#8a806d'][Math.abs(i+row*7+j)%4],.14);
      }
    }
    return s;
  });
}
const gateID='w1550406223';
const LANDMARKS=[
  {name:'정의읍성 남문',ids:[gateID],build:()=>timberHall(findBuilding(gateID),{fort:true,open:true,bays:3,depth:2,base:3.8,posts:2.15,rise:2.8})},
  ...CITY.thatchIds.map(id=>({name:'초가 '+id,ids:[id],build:()=>thatchedHome(findBuilding(id))})),
  {name:'성곽과 돌담',ids:[],build:()=>CITY.stoneWalls.map(basaltWall)}
];

// Dried grass tied in sheaves and coils of rope in the working courtyard.
function CITY_EXTRA() {
  if(SEASON.id!=='ieong')return [];
  return CITY.bundles.flatMap(([x,y],i)=>{
    if(!standable(x,y,0))return [];
    return [obj(rect(x,y,1.8,1.6),1.8,()=>{
      const bottom=atZ(polygon(x,y,.62,7),.04),waist=atZ(polygon(x+.09,y,.26,7),.78);
      const head=atZ(polygon(x+.16,y,.46,7),1.49);
      let s=solidBand(bottom,waist,'#c5a162')+solidBand(waist,head,'#dec086');
      s+=solidBand(atZ(polygon(x+.09,y,.28,7),.76),atZ(polygon(x+.10,y,.28,7),.89),'#846c49');
      if(i%3===0)for(const r of [.58,.46,.34]){const coil=atZ(polygon(x+1,y+.43,r,11),.12);for(let j=0;j<11;j++)s+=stick(coil[j],coil[(j+1)%11],.065,'#b79056',0);}
      return s;
    })];
  });
}
