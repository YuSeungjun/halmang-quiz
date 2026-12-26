// Natural terrain extension for Pocket City. Project through the kit's camera and use a
// depth buffer: paths, falling water and people can lie above or behind the same cliff.
const reliefTint = (hex, delta) => {
  const value = parseInt(hex.slice(1), 16);
  const ch = shift => Math.max(0, Math.min(255, ((value >> shift) & 255) + Math.round(delta)));
  return '#' + [ch(16), ch(8), ch(0)].map(v => v.toString(16).padStart(2,'0')).join('');
};
const reliefLerp = (a,b,t) => a.map((v,i)=>v+(b[i]-v)*t);
const reliefNoise = (x,y) => Math.sin(x*.13+y*.08)*.45 + Math.sin(y*.23-x*.037)*.32 + Math.cos(x*.043-y*.084)*.23;

class ReliefMesh {
  constructor() { this.points=[]; this.faces=[]; this.ids=new Map(); }
  point(p) {
    if (!this.ids.has(p)) { this.ids.set(p,this.points.length); this.points.push(p); }
    return this.ids.get(p);
  }
  face(points, colour, light=true, material='') {
    const [a,b,c]=points;
    const u=b.map((n,i)=>n-a[i]), v=c.map((n,i)=>n-a[i]);
    const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
    const len=Math.hypot(...n)||1;
    const shade=light ? (Math.abs(n[2])*.75+n[0]*.29-n[1]*.48)/len : .75;
    const colourValue=parseInt(colour.slice(1),16);
    let r=colourValue>>16, g=(colourValue>>8)&255, blue=colourValue&255;
    if (SEASON.id==='sunrise') {
      const sun=Math.max(0,n[0]/len);
      r=r*.91+16+sun*18; g=g*.81+8+sun*10; blue=blue*.83+13;
    }
    if (SEASON.wet) { r=r*.82+5; g=g*.87+5; blue=blue*.90+10; }
    const shift=(shade-.65)*24;
    const byte=v=>Math.min(255,Math.max(0,Math.round(v+shift)));
    const rgba=(255<<24)|(byte(blue)<<16)|(byte(g)<<8)|byte(r);
    const ids=points.map(p=>this.point(p));
    for(let i=1;i<ids.length-1;i++) this.faces.push([ids[0],ids[i],ids[i+1],rgba,material]);
  }
  ribbon(a,b,width,colour) {
    const dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy)||1;
    const offset=p=>[p[0]-dy/l*width/2,p[1]+dx/l*width/2,p[2]];
    const other=p=>[p[0]+dy/l*width/2,p[1]-dx/l*width/2,p[2]];
    this.face([other(a),other(b),offset(b),offset(a)],colour,false);
  }
  post(x,y,z,h,r,colour) {
    const a=[[x-r,y-r,z],[x+r,y-r,z],[x+r,y+r,z],[x-r,y+r,z]];
    this.loft(a,a.map(p=>[p[0],p[1],z+h]),colour);
  }
  loft(bottom,top,colour) {
    for(let i=0;i<bottom.length;i++){const j=(i+1)%bottom.length;this.face([bottom[i],bottom[j],top[j],top[i]],colour);}
    this.face(top,colour);
  }
  rock(x,y,z,rx,ry,h,colour,seed) {
    const base=[], shoulder=[], peak=[x+rx*.16,y-ry*.1,z+h];
    for(let i=0;i<7;i++){
      const angle=i*Math.PI*2/7+seed*.37, c=Math.cos(angle), s=Math.sin(angle);
      const radius=.78+.25*rnd(i*3+seed);
      base.push([x+rx*c*radius,y+ry*s*radius,z-.18]);
      shoulder.push([x+rx*c*radius*.88,y+ry*s*radius*.88,z+h*(.34+.22*rnd(i+seed))]);
    }
    for(let i=0;i<7;i++){const j=(i+1)%7;this.face([base[i],base[j],shoulder[j],shoulder[i]],colour);this.face([shoulder[i],shoulder[j],peak],colour);}
  }
  visitor(x,y,z,seed) {
    const shirt=['#aa513e','#377174','#d0a342','#687c94','#c8bb9e'][seed%5];
    this.post(x-.15,y,z,.76,.10,'#484950');this.post(x+.15,y+.08,z,.76,.10,'#484950');
    this.post(x,y,z+.68,.68,.25,shirt);this.rock(x,y,z+1.34,.22,.22,.38,'#c9a083',seed);
    this.rock(x,y,z+1.59,.23,.23,.19,'#493e38',seed);
  }
}

// Barycentric height queries keep details attached to the displayed triangle (including stairs).
const reliefCells = new Map();
function lookupCell(x,y){return Math.floor(x/10)+','+Math.floor(y/10);}
for(const [kind,a,b,c] of RELIEF.faces){
  const pts=[RELIEF.points[a],RELIEF.points[b],RELIEF.points[c]];
  const xs=pts.map(p=>Math.floor(p[0]/10)), ys=pts.map(p=>Math.floor(p[1]/10));
  const triangle=[kind,...pts];
  for(let x=Math.min(...xs);x<=Math.max(...xs);x++)for(let y=Math.min(...ys);y<=Math.max(...ys);y++){
    const key=x+','+y;
    if(!reliefCells.has(key))reliefCells.set(key,[]);
    reliefCells.get(key).push(triangle);
  }
}
function reliefGround(x,y) {
  for(const [kind,a,b,c] of reliefCells.get(lookupCell(x,y))||[]){
    const det=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
    if(Math.abs(det)<1e-7)continue;
    const u=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/det;
    const v=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/det;
    if(u>=-.001&&v>=-.001&&u+v<=1.001)return {kind,z:u*a[2]+v*b[2]+(1-u-v)*c[2]};
  }
  return {kind:'sea',z:0};
}

function addRockWalls(mesh) {
  for(const [kind,chain] of RELIEF.walls){
    const outward=new Map();
    if(kind==='tuff'){
      for(let j=0;j<chain.length;j++){
        const p=chain[j],a=chain[Math.max(0,j-1)],b=chain[Math.min(chain.length-1,j+1)];
        const dx=b[0]-a[0],dy=b[1]-a[1],len=Math.hypot(dx,dy)||1;
        let nx=dy/len,ny=-dx/len;
        if(reliefGround(p[0]+nx*1.2,p[1]+ny*1.2).kind==='tufftop'){nx=-nx;ny=-ny;}
        outward.set(p,[nx,ny]);
      }
    }
    for(let i=1;i<chain.length;i++){
      const a=chain[i-1],b=chain[i], basalt=kind==='basalt',tuff=kind==='tuff';
      const count=tuff?17:basalt?5:kind==='ledge'?4:3;
      function point(p,t){
        const w=Math.sin(t*Math.PI);
        const bending=tuff ? w*(1.1*Math.sin(p[0]*.071+p[1]*.054+t*5)+.9*Math.cos(p[1]*.037+t*3)) : 0;
        const bump=tuff ? w*(1.25*Math.sin(t*33+p[1]*.068)+1.5*Math.sin(t*14+p[0]*.086)-2.3*Math.exp(-((t-.26)**2)/.014)) : 0;
        const normal=outward.get(p)||[0,0];
        return [p[0]+normal[0]*bump,p[1]+normal[1]*bump,p[2]+(p[3]-p[2])*t+bending];
      }
      const strata=tuff?['#9d7354','#bf9670','#cca87c','#b18962','#d4b78a','#ad805c','#caa982']:
        basalt?['#515857','#555c5a','#606760','#5f665f','#6a6f65']:kind==='cut'?['#938675','#b29d80','#a79b82']:['#9c8265','#b89976','#c5a883','#ab8d6c'];
      for(let j=0;j<count;j++){
        const u=j/count,v=(j+1)/count;
        const colour=reliefTint(strata[j%strata.length],basalt?rnd(i*3)*15-7:reliefNoise(a[0],a[1])*5);
        mesh.face([point(a,u),point(b,u),point(b,v),point(a,v)],colour,true,tuff?'tuff':basalt?'basalt':'cut');
        if(tuff||basalt){
          const a0=point(a,u),b0=point(b,u);
          if(tuff)mesh.face([a0,b0,point(b,u+.009),point(a,u+.009)],'#876c55',false);
          else if(j===1||j===2||j===3){
            const a1=point(a,v);
            mesh.face([a0,reliefLerp(a0,b0,.047),reliefLerp(a1,point(b,v),.022),a1],'#494e4b',false);
          }
        }
      }
    }
  }
}

function addTrails(mesh) {
  for(const [kind,path] of RELIEF.trails){
    const road=['residential','unclassified','tertiary','service'].includes(kind);
    const steps=kind==='steps',board=RELIEF_SITE==='seongsan';
    if(RELIEF_SITE==='yongmeori')continue; // The ledge itself is the walking surface.
    for(let i=1;i<path.length;i++){
      const a=path[i-1],b=path[i],lift=board?.55:.21;
      const top=p=>[p[0],p[1],p[2]+lift];
      const w=road?5.2:board?2.25:1.8;
      if(Math.abs(b[2]-a[2])>3)continue;
      mesh.ribbon(top(a),top(b),w,road?'#898b83':board?'#9e8062':'#c3b597');
      if(board||steps){
        const dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy)||1;
        const side=(p,n,z)=>[p[0]-dy/l*n,p[1]+dx/l*n,p[2]+lift+z];
        for(const n of [-w*.48,w*.48]){
          mesh.post(...side(a,n,0),.91,.085,'#6a5340');
          mesh.ribbon(side(a,n,.91),side(b,n,.91),.14,'#6b503c');
        }
        for(const t of [.15,.52,.87]){
          const p=reliefLerp(a,b,t);
          mesh.ribbon(side(p,-w*.49,.06),side(p,w*.49,.06),.13,'#6d5847');
        }
      }
    }
  }
}

function addSea(mesh) {
  const level=SEASON.id==='tide'?2.9:0;
  const top=[[-100,-100,level],[100,-100,level],[100,100,level],[-100,100,level]];
  mesh.loft(top.map(p=>[p[0],p[1],-4]),top,SEASON.id==='tide'?'#438987':'#529c9e');
  for(let i=0;i<540;i++){
    const x=rnd(i*5+28)*197-98,y=rnd(i*9+42)*197-98;
    const h=reliefGround(x,y);
    if(h.kind!=='sea'&&h.z>level-.1)continue;
    const l=1.2+rnd(i*12)*3.5;
    mesh.ribbon([x-l,y,level+.035],[Math.min(99,x+l),y+.24,level+.035],.22+rnd(i)*.26,i%4?'#76b5b2':'#afcfbd');
  }
}

function addRoof(mesh,b,guard) {
  const ring=b.ring,z=Math.max(b.z,...ring.map(p=>reliefGround(p[0],p[1]).z)),wall=guard?2.65:4.25;
  const base=ring.map(p=>[...p,Math.min(b.z-2,reliefGround(p[0],p[1]).z-.25)]), eaves=ring.map(p=>[...p,z+wall]);
  mesh.loft(base,eaves,guard?'#816e53':'#c4ad85');
  for(let i=0;i<ring.length;i++){
    const a=ring[i],b2=ring[(i+1)%ring.length], dx=b2[0]-a[0],dy=b2[1]-a[1],len=Math.hypot(dx,dy);
    const nx=(.5*(a[0]+b2[0])-b.center[0])*.012,ny=(.5*(a[1]+b2[1])-b.center[1])*.012;
    const wallPt=(t,h)=>[a[0]+dx*t+nx,a[1]+dy*t+ny,z+h];
    const bays=Math.max(2,Math.floor(len/(guard?3:3.8)));
    for(let j=0;j<bays;j++){
      const u=(j+.22)/bays,v=(j+.75)/bays;
      mesh.face([wallPt(u,.88),wallPt(v,.88),wallPt(v,wall-.56),wallPt(u,wall-.56)],guard?'#526661':'#665f4d',false);
      if(!guard)mesh.post(...wallPt((j+.08)/bays,0),wall,.22,'#9c614b');
    }
  }
  const [cx,cy]=b.center,[ux,uy]=b.axis;
  const length=Math.max(...ring.map(p=>Math.abs((p[0]-cx)*ux+(p[1]-cy)*uy)));
  const ridge=(sign)=>[cx+sign*ux*length*.6,cy+sign*uy*length*.6,z+wall+(guard?1.15:4.4)];
  const rim=ring.map(p=>[cx+(p[0]-cx)*1.04,cy+(p[1]-cy)*1.04,z+wall+.35]);
  const ends=rim.map(p=>ridge(Math.sign((p[0]-cx)*ux+(p[1]-cy)*uy)));
  for(let i=0;i<4;i++){
    const j=(i+1)%4;mesh.face([rim[i],rim[j],ends[j],ends[i]],guard?'#695f4f':'#53605b');
    for(let k=1;k<(guard?6:18);k++){
      const t=k/(guard?6:18),p=reliefLerp(rim[i],rim[j],t),q=reliefLerp(ends[i],ends[j],t);
      p[2]+=.03;q[2]+=.03;mesh.ribbon(p,q,.10,guard?'#7e7564':'#78807a');
    }
  }
}

let reliefStatic,reliefSeason,reliefOverview;
function makeRelief() {
  if(typeof buildSitePlate==='function')return buildSitePlate();
  const mesh=new ReliefMesh();
  if(RELIEF_SITE!=='seongsan')addSea(mesh);
  const palette={grass:RELIEF_SITE==='seongsan'?'#92ac65':'#91a46c',stream:'#6babad',shingle:'#929088',wetrock:'#987e63',shelf:'#c3a178',tufftop:'#a2aa70'};
  for(const [kind,a,b,c] of RELIEF.faces){
    const p=RELIEF.points[a],q=RELIEF.points[b],r=RELIEF.points[c];
    const x=(p[0]+q[0]+r[0])/3,y=(p[1]+q[1]+r[1])/3;
    const base=kind==='tufftop'&&x>12+Math.sin(y*.10)*14?'#b6a480':palette[kind];
    mesh.face([p,q,r],reliefTint(base,reliefNoise(x,y)*(kind==='grass'?5:3)),true,kind);
  }
  addRockWalls(mesh);addTrails(mesh);
  for(const b of RELIEF.buildings)addRoof(mesh,b,RELIEF_SITE==='seongsan');
  addLandmark(mesh);
  return mesh;
}

// Draw two-sided flat-colour triangles against the same depth values on every orbit.
// A small engraved texture in world coordinates remains attached to the drawn surface while turning.
const reliefGrain = new Int8Array(128*128);
for(let y=0;y<128;y++)for(let x=0;x<128;x++){
  const hash=Math.sin(x*38.71+y*171.03)*43758.5453;
  const seed=hash-Math.floor(hash);
  reliefGrain[y*128+x]=Math.round((seed-.5)*7+2*Math.sin(x*.20+y*.10));
}
const reliefTextures={};
const reliefMaterials={
  grass:[1.2,3.4,0, .4,4.4,0], tufftop:[1.4,2.2,0, .4,5,0],
  shingle:[2,2,0, -2,3,0], shelf:[.7,.6,.3, 2,1.6,0], wetrock:[.7,.65,.6, 1.6,2,0],
  tuff:[1.3,1.15,.2, .06,-.07,5], basalt:[4.4,3.2,.15, .22,.11,1.1], cut:[.4,.4,.4,.3,.1,1.9]
};
let reliefSurface,reliefPixels,reliefRGBA,reliefDepth;
function plotMesh(mesh,width,height,projected) {
  const pts=projected || mesh.points.map(p=>{const s=P(...p);return [s[0]*paintScale,s[1]*paintScale,depthOf(p)];});
  for(const [ia,ib,ic,colour,material] of mesh.faces){
    const a=pts[ia],b=pts[ib],c=pts[ic];
    if(!a||!b||!c)continue;
    const x0=Math.max(0,Math.ceil(Math.min(a[0],b[0],c[0])-.5)), x1=Math.min(width-1,Math.floor(Math.max(a[0],b[0],c[0])-.5));
    const y0=Math.max(0,Math.ceil(Math.min(a[1],b[1],c[1])-.5)), y1=Math.min(height-1,Math.floor(Math.max(a[1],b[1],c[1])-.5));
    if(x0>x1||y0>y1)continue;
    const ux=b[0]-a[0],uy=b[1]-a[1],vx=c[0]-a[0],vy=c[1]-a[1],det=ux*vy-uy*vx;
    if(Math.abs(det)<.00001)continue;
    const du=vy/det,dv=-uy/det, zu=b[2]-a[2],zv=c[2]-a[2],dx=x0+.5-a[0];
    const mat=reliefMaterials[material], grainField=reliefTextures[material] || reliefGrain;
    const pa=mesh.points[ia],pb=mesh.points[ib],pc=mesh.points[ic];
    const tone=pa[3] || 0, toneU=(pb[3] || 0)-tone, toneV=(pc[3] || 0)-tone;
    const blended=pa.length===7 && pb.length===7 && pc.length===7;
    const rgb=blended ? [4,5,6].map(i=>[pa[i],pb[i]-pa[i],pc[i]-pa[i]]) : null;
    let u0=0,v0=0,ua=0,ub=0,va=0,vb=0;
    if(mat){
      const t=(p,k)=>p[0]*mat[k]+p[1]*mat[k+1]+p[2]*mat[k+2];
      u0=t(mesh.points[ia],0);v0=t(mesh.points[ia],3);
      ua=t(mesh.points[ib],0)-u0;ub=t(mesh.points[ic],0)-u0;
      va=t(mesh.points[ib],3)-v0;vb=t(mesh.points[ic],3)-v0;
    }
    for(let y=y0;y<=y1;y++){
      const dy=y+.5-a[1];let u=du*dx-vx/det*dy,v=dv*dx+ux/det*dy,idx=y*width+x0;
      for(let x=x0;x<=x1;x++,idx++,u+=du,v+=dv){
        if(u<-.00001||v<-.00001||u+v>1.00001)continue;
        const z=a[2]+u*zu+v*zv;
        if(z>=reliefDepth[idx]){
          reliefDepth[idx]=z;
          const grain=mat?grainField[((Math.floor(v0+u*va+v*vb)&127)<<7)|(Math.floor(u0+u*ua+v*ub)&127)]:0;
          const ink=grain+Math.round(tone+u*toneU+v*toneV);
          if(blended){
            const red=rgb[0],green=rgb[1],blue=rgb[2];
            reliefRGBA[idx]=(255<<24)|((blue[0]+blue[1]*u+blue[2]*v+ink)<<16)|
              ((green[0]+green[1]*u+green[2]*v+ink)<<8)|(red[0]+red[1]*u+red[2]*v+ink);
          }else reliefRGBA[idx]=colour+ink*65793;
        }
      }
    }
  }
}
function paintRelief(g,t,camera) {
  const w=frameCanvas.width,h=frameCanvas.height;
  if(!reliefSurface||reliefSurface.width!==w||reliefSurface.height!==h){
    reliefSurface=makeSurface(w,h);
    reliefPixels=reliefSurface.getContext('2d').createImageData(w,h);
    reliefRGBA=new Uint32Array(reliefPixels.data.buffer);reliefDepth=new Float32Array(w*h);
  }
  if(reliefSeason!==SEASON.id){reliefSeason=SEASON.id;reliefStatic=null;reliefOverview=null;}
  // The lookout inset retains its metre-scale steps, people and east-facing horizon.
  const wide=typeof HEADLAND!=='undefined' &&
    (camera.zoom<1.05 || Math.abs(camera.x)>85 || Math.abs(camera.y)>85);
  reliefDepth.fill(-Infinity);reliefRGBA.fill(0);
  if(wide){
    reliefOverview ||= makeHeadland();
    plotMesh(reliefOverview,w,h);
  }else{
    reliefStatic ||= makeRelief();
    const moving=new ReliefMesh();animateLandmark(moving,t);
    if(camera.eyeLevel && typeof paintSummitView==='function')paintSummitView(reliefStatic,moving,w,h,camera);
    else {plotMesh(reliefStatic,w,h);plotMesh(moving,w,h);}
  }
  reliefSurface.getContext('2d').putImageData(reliefPixels,0,0);
  g.save();g.setTransform(1,0,0,1,0,0);
  if(!wide && RELIEF_SITE==='seongsan' && (SEASON.id==='sunrise'||PITCH<24))paintSummitHorizon(g,w,h,t);
  if(typeof paintCoastHorizon==='function')paintCoastHorizon(g,w,h,camera);
  g.drawImage(reliefSurface,0,0);g.restore();
}

function reliefPathDistance(x,y,path) {
  let best=Infinity;
  for(let i=1;i<path.length;i++){
    const a=path[i-1],b=path[i],dx=b[0]-a[0],dy=b[1]-a[1];
    const t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1)));
    best=Math.min(best,Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy));
  }
  return best;
}
function reliefPine(mesh,x,y,z,h,seed){
  mesh.post(x,y,z,h*.72,h*.032,'#755f49');
  for(let branch=0;branch<5;branch++){
    const theta=seed+branch*2.4, radius=branch===4?0:h*(.13+.055*rnd(seed+branch));
    const px=x+Math.cos(theta)*radius,py=y+Math.sin(theta)*radius;
    const level=z+h*(.52+.07*branch);
    mesh.ribbon([x,y,level-h*.14],[px,py,level],.23,'#695a43');
    mesh.rock(px,py,level,h*(.27-.022*branch),h*.21,h*.16,branch%2?'#518458':'#466f50',seed+branch);
  }
}
function reliefWaves(mesh,t,level,area){
  for(let i=0;i<75;i++){
    const x=rnd(i*7+11)*187-94, y=rnd(i*7+20)*187-94;
    const g=reliefGround(x,y);
    if(g.kind!=='sea'&&g.kind!=='water'&&g.z>level-.35)continue;
    const k=.5+.5*Math.sin(t*.9+i*2.3);
    if(k<.2)continue;
    const length=(1+k*2.5)*(area||1),yy=y+Math.sin(t*.65+i)*.95;
    mesh.ribbon([x-length,yy,level+.09],[x,yy+.25,level+.09],.08+k*.28,'#d4e4d8');
    mesh.ribbon([x,yy+.25,level+.09],[x+length*.62,yy+.12,level+.09],.10+k*.17,'#bdcfc3');
  }
}
