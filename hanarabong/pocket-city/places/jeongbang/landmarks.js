const RELIEF_SITE='jeongbang';
const lip=[-5.55,6.71,23.9];
// The mapped stream crosses the diagonal face of the mapped basalt cliff here.
function fallPoint(u,t) {
  const spill=1.05+t*2.75+t*t*1.5;
  return [lip[0]+u*.71+spill*.71,lip[1]+u*.71-spill*.71,lip[2]*(1-t)+.30];
}
function addLandmark(mesh){
  for(let i=0;i<24;i++){
    const u=-4.1+i*.35,width=.30+.16*rnd(i);
    const colour=['#eff4e5','#b7d6d0','#d5e9e1','#f6f3e4','#95bfbb'][i%5];
    for(let j=0;j<5;j++){
      const a=j/5,b=(j+1)/5;
      mesh.face([fallPoint(u,a),fallPoint(u+width,a),fallPoint(u+width+.18*b,b),fallPoint(u-.16*b,b)],colour,false);
    }
  }
  for(let i=0;i<1450;i++){
    const x=rnd(i*5+31)*194-97,y=rnd(i*11+9)*194-97;
    const g=reliefGround(x,y),r=rnd(i+4);
    if(g.kind==='shingle'){
      mesh.rock(x,y,g.z,.65+r*2.5,.58+r*1.8,.65+r*2.1,reliefTint('#767975',r*31-14),i);
    } else if(g.kind==='grass'&&i%3===0){
      const b=RELIEF.buildings[0];
      if(Math.abs(x-b.center[0])<25&&Math.abs(y-b.center[1])<14)continue;
      if(RELIEF.trails.some(([,p])=>reliefPathDistance(x,y,p)<4.1))continue;
      if(r>.48)reliefPine(mesh,x,y,g.z,4.8+r*6.1,i);
      else mesh.rock(x,y,g.z,2.7+r*4.8,2.3+r*3.6,2+r*5,reliefTint('#507948',r*32),i);
    }
  }
  // Split basalt columns below the wooded lip. The seams follow the vertical rock face.
  const cliff=RELIEF.walls.find(([kind])=>kind==='basalt')[1];
  for(let i=1;i<cliff.length;i++){
    const a=cliff[i-1],b=cliff[i],t=.12+.72*rnd(i*5), x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t;
    if(Math.hypot(x-lip[0],y-lip[1])<5.5)continue;
    const length=Math.hypot(b[0]-a[0],b[1]-a[1]),dx=(b[1]-a[1])/length,dy=-(b[0]-a[0])/length;
    const h=5+rnd(i)*14;
    const foot=[x+dx*.55,y+dy*.55,.5],rx=1+rnd(i)*.65;
    const rim=Array.from({length:6},(_,j)=>[foot[0]+rx*Math.cos(j*Math.PI/3),foot[1]+rx*Math.sin(j*Math.PI/3),foot[2]]);
    mesh.loft(rim,rim.map(p=>[p[0]-.33*dx,p[1]-.33*dy,h+.5*Math.sin(p[0])]),reliefTint('#5c665f',rnd(i)*24-10));
    if(i%3!==0){
      const z=a[3]-.6;
      mesh.rock(x,y,z,1.1+rnd(i)*2.3,1.5+rnd(i+1),1.1+rnd(i),'#587446',i);
      mesh.rock(x+dx*.68,y+dy*.68,z-1.8,.8,1.1,1.9,'#647e4b',i+2);
    }
  }
  // Wooden access stair on the east bank. Follow the ledge down to the shingle.
  const path=[[23,14.8,24.7],[27,12,20],[32,9,15],[37,7,10],[42,5,5],[46,3,1.35]];
  for(let i=1;i<path.length;i++){
    for(let j=0;j<6;j++){
      const a=reliefLerp(path[i-1],path[i],j/6),b=reliefLerp(path[i-1],path[i],(j+1)/6);
      mesh.ribbon(a,[b[0],b[1],a[2]],2,'#9a7e5e');
      if(j%2===0)mesh.post(a[0],a[1]+.9,a[2],1,.08,'#655541');
      mesh.ribbon([a[0],a[1]+.9,a[2]+1],[b[0],b[1]+.9,b[2]+1],.16,'#655541');
    }
  }
}
function viewingBoat(mesh,x,y,heading,t,seed) {
  const co=Math.cos(heading),si=Math.sin(heading),bob=.12*Math.sin(t+seed);
  const p=(a,b,z)=>[x+a*co-b*si,y+a*si+b*co,z+bob];
  const ring=[[-6.2,0],[-4.5,-1.25],[2.8,-1.5],[5.4,-.9],[6.4,0],[4.4,1.3],[-4.2,1.3]];
  mesh.loft(ring.map(([a,b])=>p(a*.87,b*.70,.18)),ring.map(([a,b])=>p(a,b,1.16+Math.abs(a)*.042)),'#795039');
  for(const a of [-3,-.8,1.5,3.4])mesh.face([p(a-.15,-1,1.44),p(a+.16,-1,1.44),p(a+.16,1,1.44),p(a-.15,1,1.44)],'#b99a71');
  for(const a of [-2,.7,3]){const q=p(a,0,1.5);mesh.visitor(...q,seed+Math.round(a+2));}
  const mid=p(-3,.65,2);mesh.ribbon(mid,p(-4.8,3.5,.1+Math.sin(t)*.22),.23,'#b29366');
}
function animateLandmark(mesh,t) {
  reliefWaves(mesh,t,0,1);
  for(let i=0;i<25;i++){
    const u=-4+rnd(i+39)*8,phase=(t*(.6+rnd(i)*.45)+rnd(i+5))%1;
    const a=fallPoint(u,phase*.88),b=fallPoint(u,Math.min(1,phase*.88+.075+.07*rnd(i)));
    for(const q of [a,b]){q[0]+=.20;q[1]-=.20;}
    const w=.12+.20*rnd(i);
    mesh.face([a,[a[0]+w,a[1]+w,a[2]],[b[0]+w,b[1]+w,b[2]],b],'#fffdf0',false);
  }
  for(let i=0;i<30;i++){
    const angle=i*2.4,r=1+4.8*rnd(i+11),p=fallPoint((rnd(i)-.5)*7,1);
    mesh.rock(p[0]+Math.cos(angle)*r,p[1]+Math.sin(angle)*r,.18,.65+rnd(i),.5+rnd(i),.38+.35*Math.sin(i+t*3),'#d1e4da',i);
  }
  if(SEASON.id==='boats'){
    viewingBoat(mesh,3+Math.sin(t*.17)*2,-32,.39,t,3);
    viewingBoat(mesh,20,-41+Math.sin(t*.13),-.43,t,8);
  }
}
