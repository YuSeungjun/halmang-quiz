const RELIEF_SITE='hallim';
const caveX=-51,caveY=-34;
function siteColour(kind,x,y){
  if(kind==='cave')return '#757568';
  return mix('#89a46b','#6b8b58',.43+.24*Math.sin(x*.047+y*.033)+.12*Math.cos(y*.105));
}
function gardenTree(mesh,x,y,h,seed){
  const z=siteGroundZ(x,y);
  mesh.post(x,y,z,h*.72,h*.037,'#746347');
  if(seed%4===0){
    // Fan palms. Each folded leaf narrows and droops well below its central ribs.
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6+seed,len=h*(.36+rnd(i+seed)*.16);
      const dx=Math.cos(a),dy=Math.sin(a),root=[x,y,z+h*.72];
      const mid=[x+dx*len*.60,y+dy*len*.60,z+h*(.94+.06*rnd(i))];
      const tip=[x+dx*len,y+dy*len,z+h*(.67+.08*rnd(i+1))];
      const l=[mid[0]-dy*.59,mid[1]+dx*.59,mid[2]-.24],r=[mid[0]+dy*.59,mid[1]-dx*.59,mid[2]-.25];
      mesh.face([root,l,tip,mid],'#497951');mesh.face([root,mid,tip,r],'#729653');
    }
  }else{
    for(let i=0;i<4;i++){
      const a=seed+i*2.4,spread=i===3?0:h*.27;
      const tx=x+Math.cos(a)*spread,ty=y+Math.sin(a)*spread,tz=z+h*(i===3?.76:.57);
      mesh.rock(tx,ty,tz,h*.31,h*.29,h*.32,i%2?'#537d4c':'#608651',seed+i);
    }
  }
}
function caveEntrance(mesh){
  const z=-3.5;
  // The walk descends from the south into a low basalt vault; cream streaks
  // represent the mineral coatings visible inside the real lava tubes.
  for(let i=0;i<16;i++){
    const y=-56+i*1.03,level=1.63-i*.32;
    siteBox(mesh,caveX,y,z,5.25,1.08,Math.max(.14,level-z),i%2?'#ada994':'#9c9987');
    siteBox(mesh,caveX,y+.36,level+.015,5.18,.21,.045,'#c1b79d');
    if(i%3===0)for(const side of [-1,1])mesh.post(caveX+side*2.6,y,level,1.0,.08,'#695d4b');
    if(i<15)for(const side of [-1,1])mesh.ribbon([caveX+side*2.6,y,level+.93],[caveX+side*2.6,y+1.06,level+.61],.15,'#7a6d55');
  }
  const n=14,front=[],back=[],outer=[];
  for(let i=0;i<=n;i++){
    const a=i*Math.PI/n,dx=Math.cos(a),dz=Math.sin(a);
    front.push([caveX+dx*5.2,caveY-.5+.44*Math.cos(3*a),z+dz*(4.65+.55*Math.sin(3*a+.6)+.35*Math.cos(7*a))]);
    back.push([caveX+dx*3.0,caveY+5,z+.18+dz*2.7]);
    outer.push([caveX+dx*7.1,caveY-1.0+.51*Math.sin(i),z+dz*6.3+.9]);
  }
  mesh.face([...back,[caveX,caveY+5,z]],'#303c37',false);
  for(let i=0;i<n;i++){
    mesh.face([front[i],front[i+1],back[i+1],back[i]],i%4===0?'#8a8874':'#616559',true,'tuff');
    mesh.face([front[i],outer[i],outer[i+1],front[i+1]],i%3?'#697366':'#878678',true,'basalt');
    mesh.face([outer[i],outer[i+1],[outer[i+1][0],caveY+5,2.6],[outer[i][0],caveY+5,2.6]],'#6e8456');
  }
  for(let i=0;i<16;i++){
    const a=.25+i*.17,x=caveX+Math.cos(a)*4.4,top=z+Math.sin(a)*4.55;
    mesh.face([[x-.14,caveY+.05,top],[x+.17,caveY+.06,top],[x+.05,caveY+.14,top-.25-rnd(i)*.7]],'#c2b99c');
  }
  for(let i=0;i<48;i++){
    const side=i%2?1:-1,y=-54+rnd(i*13+2)*19,x=caveX+side*(3.4+rnd(i+2)*2.8);
    const r=.48+rnd(i*7+1)*1.1;
    mesh.rock(x,y,z+.23,r*1.2,r,r*(.6+rnd(i+4)),i%3?'#66695e':'#82816e',i);
  }
  for(let i=0;i<66;i++){
    const side=i%2?1:-1,along=rnd(i*7+33),y=-54+along*24;
    const x=caveX+side*(5.5+.8*Math.sin(along*5)+rnd(i)*2.6);
    const z=siteGroundZ(x,y),r=.7+rnd(i*19)*.95;
    mesh.rock(x,y,z-.18,r*1.15,r,r*.89,i%3?'#506e43':'#688549',i);
    for(let j=0;j<5;j++){
      const a=j*1.257+i,dx=Math.cos(a),dy=Math.sin(a);
      mesh.face([[x,y,z+.1],[x+dx*r*.65-dy*.24,y+dy*r*.65+dx*.24,z+r*.88],
        [x+dx*r*1.5,y+dy*r*1.5,z+r*.49],[x+dx*r*.65+dy*.24,y+dy*r*.65-dx*.24,z+r*.95]],'#719052');
    }
  }
  for(let i=0;i<23;i++){
    const a=i*.33,x=caveX+Math.cos(a)*7.3,y=caveY+Math.sin(a)*3.5;
    if(y<caveY-2)continue;
    mesh.rock(x,y,1.3,1.6,1.3,1+rnd(i)*1.4,'#4f714a',i);
  }
}
function addLandmark(mesh){
  siteTread(mesh,RELIEF.trails[5],7.4,'#788455',.03);
  for(const path of RELIEF.trails){
    siteTread(mesh,path,3.35,'#a99b77');siteTread(mesh,path,2.76,'#cabb96',.08);
  }
  caveEntrance(mesh);
  for(let i=0;i<240;i++){
    const x=rnd(i*13+11)*192-96,y=rnd(i*9+98)*192-96;
    if(Math.hypot((x-caveX)*.72,y+47)<20||Math.hypot(x-53,y-40)<24)continue;
    if(RELIEF.trails.some(path=>reliefPathDistance(x,y,path)<4.2))continue;
    gardenTree(mesh,x,y,4+rnd(i+6)*6,i);
  }
  const bloom=SEASON.id==='hydrangea',garden=RELIEF.trails[5];
  for(let i=1;i<garden.length-1;i+=2){
    const p=garden[i],a=garden[i-1],b=garden[i+1],len=Math.hypot(b[0]-a[0],b[1]-a[1])||1;
    for(const side of [-1,1]){
      const offset=side*(2.60+rnd(i+3)*1.25),x=p[0]-(b[1]-a[1])*offset/len,y=p[1]+(b[0]-a[0])*offset/len,z=siteGroundZ(x,y);
      mesh.rock(x,y,z,1.8+rnd(i),1.5+rnd(i+5)*.55,1.35,'#4e7c50',i);
      if(!bloom)continue;
      for(let j=0;j<7;j++){
        const angle=j*2.4+i,r=.28+j*.16;
        const colour=['#8499c2','#b1a2cb','#a0b8d3','#e2dbd1','#bfadc9'][(i+j)%5];
        mesh.rock(x+Math.cos(angle)*r,y+Math.sin(angle)*r,z+1.03+.36*rnd(j+i),.55,.52,.46,colour,i+j);
      }
    }
  }
  for(const [x,y,a] of [[-67,-32,.2],[-40,-57,-.3],[39,31,1.12],[72,54,.4]]){
    const z=siteGroundZ(x,y);siteBox(mesh,x,y,z+.48,1.8,.54,.14,'#895f42',a);
    for(const d of [-.67,.67])mesh.post(x+Math.cos(a)*d,y+Math.sin(a)*d,z,.49,.09,'#625d4f');
  }
}
function animateLandmark(mesh,t){
  for(const i of [1,2,4,5,7])siteWalker(mesh,RELIEF.trails[i],t,i);
}
