// The three western sites use the same Pocket City camera and metre-based relief primitives.
function buildSitePlate() {
  const mesh=new ReliefMesh();
  if(RELIEF.shore||RELIEF.lip){
    mesh.face([[-100,-100,-.02],[100,-100,-.02],[100,100,-.02],[-100,100,-.02]],siteColour('water',0,80),false);
  }
  for(const [kind,i,j,k] of RELIEF.faces){
    const pts=[RELIEF.points[i],RELIEF.points[j],RELIEF.points[k]];
    const x=(pts[0][0]+pts[1][0]+pts[2][0])/3,y=(pts[0][1]+pts[1][1]+pts[2][1])/3;
    mesh.face(pts,siteColour(kind,x,y),false,
      ({basalt:'basalt',garden:'grass',ground:'shingle',sand:'shelf',dune:'grass'})[kind]||'');
  }
  addRockWalls(mesh);
  addLandmark(mesh);
  return mesh;
}

const siteGroundZ=(x,y)=>reliefGround(x,y).z;
function siteBox(mesh,x,y,z,w,d,h,colour,angle=0) {
  const cs=Math.cos(angle),sn=Math.sin(angle);
  const base=[[-w/2,-d/2],[w/2,-d/2],[w/2,d/2],[-w/2,d/2]].map(([u,v])=>[x+u*cs-v*sn,y+u*sn+v*cs,z]);
  mesh.loft(base,base.map(([a,b])=>[a,b,z+h]),colour);
}
function siteRing(x,y,z,r,n=10) {
  return Array.from({length:n},(_,i)=>[x+r*Math.cos(i*2*Math.PI/n),y+r*Math.sin(i*2*Math.PI/n),z]);
}
function siteParasol(mesh,x,y,z,r,col,accent) {
  mesh.post(x,y,z,2.45,.055,'#785e48');
  const rim=siteRing(x,y,z+2.14,r),middle=siteRing(x,y,z+2.52,r*.64);
  for(let i=0;i<rim.length;i++){
    const j=(i+1)%rim.length,c=i%2?accent:col;
    mesh.face([rim[i],rim[j],middle[j],middle[i]],c);
    mesh.face([middle[i],middle[j],[x,y,z+2.72]],c);
    const lip=reliefLerp(rim[i],rim[j],.5);lip[2]-=.13;
    mesh.face([rim[i],rim[j],lip],c);
  }
}
function siteTable(mesh,x,y,z,seed) {
  mesh.post(x,y,z,.68,.10,'#655849');
  mesh.face(siteRing(x,y,z+.70,.63),'#a88661');
  for(let n=0;n<3;n++){
    const a=n*Math.PI*2/3+seed,px=x+Math.cos(a),py=y+Math.sin(a);
    siteBox(mesh,px,py,z+.37,.43,.43,.10,'#917051',a);
    mesh.post(px,py,z,.38,.11,'#685846');
    siteBox(mesh,px+Math.cos(a)*.21,py+Math.sin(a)*.21,z+.43,.09,.43,.42,'#a58461',a);
  }
}
function siteTread(mesh,path,width,colour,lift=.06){
  for(let i=1;i<path.length;i++){
    const a=path[i-1],b=path[i];mesh.ribbon([a[0],a[1],a[2]+lift],[b[0],b[1],b[2]+lift],width,colour);
  }
}
function siteWalker(mesh,path,t,seed,speed=.55) {
  if(path.length<2)return;
  const at=(t*speed+seed*3.17)%(2*(path.length-1));
  const f=Math.min(at,2*(path.length-1)-at),i=Math.min(path.length-2,Math.floor(f));
  const p=reliefLerp(path[i],path[i+1],f-i);
  mesh.visitor(p[0],p[1],p[2]+.14,seed);
}
function siteRocks(mesh,count) {
  for(let i=0;i<count;i++){
    const x=rnd(i*5+69)*196-98,y=rnd(i*9+34)*196-98,g=reliefGround(x,y);
    if(g.kind!=='basalt')continue;
    const r=.4+2.8*rnd(i*21+6);
    mesh.rock(x,y,g.z-.25,r*1.4,r,.4+r*.58,reliefTint('#485358',rnd(i*7+9)*23-9),i);
  }
}
// Frame a real footprint. Rows of panes follow the edges, including oblique facades.
function siteHouse(mesh,b,options) {
  const {ring,obb}=b, {wall,roof,glass='#97adac',h=5,gable=false,stone=false}=options;
  const [x,y]=obb.c,z=Math.max(...ring.map(([a,b])=>siteGroundZ(a,b)))+.12;
  const top=ring.map(([a,b])=>[a,b,z+h]);
  mesh.loft(ring.map(([a,b])=>[a,b,siteGroundZ(a,b)-.15]),top,wall);
  for(let i=0;i<top.length;i++){
    const a=top[i],q=top[(i+1)%top.length],len=Math.hypot(a[0]-q[0],a[1]-q[1]);
    if(len<2)continue;
    const count=Math.max(1,Math.floor(len/(stone?2.9:3.05)));
    function point(f,level){
      const v=reliefLerp(a,q,f),dx=v[0]-x,dy=v[1]-y,n=Math.hypot(dx,dy)||1;
      return [v[0]+dx/n*.06,v[1]+dy/n*.06,z+level];
    }
    for(let j=0;j<count;j++){
      if(stone&&i%3===1)continue;
      const left=(j+.13)/count,right=(j+.88)/count;
      const sill=stone?.26:.82;
      mesh.face([point(left,sill),point(right,sill),point(right,h-.50),point(left,h-.50)],
        j%3===1?reliefTint(glass,7):glass,false);
      if(stone)mesh.face([point(left,h*.51),point(right,h*.50),point(right,h*.57),point(left,h*.58)],'#cad5c9',false);
    }
  }
  const [ax,ay]=obb.ax;
  const p=(u,v,hz)=>[x+u*ax-v*ay,y+u*ay+v*ax,hz];
  if(gable){
    const l=obb.L/2+.27,w=obb.W/2+.34;
    const e=[p(-l,-w,z+h),p(l,-w,z+h),p(l,w,z+h),p(-l,w,z+h)];
    const ridge=[p(-l,0,z+h+w*.40),p(l,0,z+h+w*.40)];
    mesh.face([e[0],e[1],ridge[1],ridge[0]],roof);
    mesh.face([ridge[0],ridge[1],e[2],e[3]],roof);
    mesh.face([e[0],e[3],ridge[0]],wall);mesh.face([e[1],e[2],ridge[1]],wall);
  }else{
    mesh.loft(top,top.map(([a,b,c])=>[a,b,c+.23]),roof);
  }
}

// Keep the horizon above the far side of the survey, even on a narrow canvas.
function openSeaBackdrop(g,w,h,sky,offshore){
  const backEdge=Math.min(...[[-100,-100],[100,-100],[100,100],[-100,100]].map(([x,y])=>P(x,y,0)[1]*paintScale));
  const horizon=Math.min(h*.23,backEdge-h*.035);
  if(horizon<h*.08)return null;
  g.fillStyle=sky;g.fillRect(0,0,w,horizon);
  g.fillStyle=offshore;g.fillRect(0,horizon,w,h-horizon);
  return horizon;
}
