// A north-up cutaway of the summit, in local metres. Both projections draw this mesh.
const RELIEF_SITE = 'hallasan';
const LANDMARKS = [];
const [markerX, markerY] = RELIEF.stone;
const summitFloor = reliefGround(markerX, markerY).z + 1.25;
const snowScene = () => SEASON.id === 'winter';
const patch = (x,y) => .5 + .24*Math.sin(x*.028 + Math.sin(y*.023)*2) + .21*Math.cos(y*.045-x*.013);

// Stipple and short, broken ink strokes follow the heath, stone and water in world space.
for(const [name,axes] of Object.entries({heather:[.68,.27,0,-.29,.92,0],lava:[.40,.54,.15,-.33,.08,1.7],tarn:[.28,.07,0,-.13,1.1,0]})){
  reliefMaterials[name]=axes;
  const field=new Int8Array(128*128);
  for(let y=0;y<128;y++)for(let x=0;x<128;x++){
    const a=x*Math.PI/64,b=y*Math.PI/64;
    const fleck=Math.sin(5*a+2*Math.sin(2*b))*Math.cos(7*b-a)+.65*Math.sin(9*a-4*b);
    const grain=reliefGrain[128*y+x];
    field[128*y+x]=Math.round(name==='heather'?grain*.8+5*fleck-5*Math.max(0,fleck-.6):
      name==='lava'?grain+6*fleck+5*Math.cos(6*b+Math.sin(3*a)):grain*.24+2*Math.sin(7*b+Math.sin(2*a)));
  }
  reliefTextures[name]=field;
}

function mountainVertex([x,y,z,tone,exposure,inside]) {
  const variation = patch(x,y);
  const clamp=v=>Math.max(0,Math.min(1,v));
  const inner=clamp((inside+12)/62);
  const meadow=inner*clamp((78-z+RELIEF.water)/65);
  const rib=.5+.5*Math.sin(y*.13-x*.037+3*Math.sin(x*.026));
  let hue;
  if(snowScene()){
    hue=mix('#c3d0d3','#dce1df',variation*.44+inner*.48);
    hue=mix(hue,'#677681',clamp(exposure*.018-1+rib*.51));
  }else{
    hue=mix('#3c674d','#7f984f',clamp(variation*.8+inner*.28));
    hue=mix(hue,'#afba65',meadow*(.8+.15*variation));
    hue=mix(hue,mix('#646b66','#a59b83',rib*.6+variation*.3),exposure*.01);
  }
  return [x,y,z,tone,...[1,3,5].map(i=>parseInt(hue.slice(i,i+2),16))];
}

function drawTrails(mesh) {
  for (const [kind,line] of RELIEF.trails) {
    const wood = kind === 'steps', width = wood ? 1.85 : 1.35;
    for (let i=1;i<line.length;i++) {
      const [x,y]=line[i-1], [xx,yy]=line[i];
      const a=[x,y,reliefGround(x,y).z+.38], b=[xx,yy,reliefGround(xx,yy).z+.38];
      const length=Math.hypot(xx-x,yy-y);
      if (!length) continue;
      const across=(p,n,h)=>[p[0]-(yy-y)/length*n,p[1]+(xx-x)/length*n,p[2]+h];
      mesh.ribbon(a,b,width,snowScene()?'#bec5be':wood?'#a98d68':'#b9aa84');
      if (!wood) continue;
      // The timber steps have a thin handrail on the downslope side.
      mesh.post(...across(a,.87,0),.87,.065,'#64594a');
      mesh.ribbon(across(a,.87,.87),across(b,.87,.87),.11,snowScene()?'#d8ddda':'#796549');
      for (let s=.45;s<length;s+=.62) {
        const p=reliefLerp(a,b,s/length);
        mesh.ribbon(across(p,-.88,.025),across(p,.88,.025),.07,'#796e59');
      }
    }
  }
}

// Brush strokes on the volcanic-stone stele, in the order 白, 鹿, 潭.
const inscription = [
  [[[.48,.02],[.32,.20]],[[.16,.16],[.15,.92]],[[.16,.22],[.83,.14],[.78,.88]],[[.2,.53],[.72,.48]],[[.16,.90],[.80,.83]]],
  [[[.47,.02],[.58,.12]],[[.15,.2],[.88,.15]],[[.22,.17],[.18,.60],[.06,.94]],[[.25,.33],[.83,.29],[.80,.52],[.20,.57]],[[.43,.20],[.4,.54]],[[.61,.19],[.59,.54]],[[.39,.55],[.33,.91],[.52,.82]],[[.36,.70],[.51,.65]],[[.64,.54],[.60,.88],[.79,.92],[.92,.78]],[[.84,.61],[.64,.70]]],
  [[[.09,.14],[.21,.24]],[[.05,.39],[.18,.47]],[[.07,.87],[.22,.62]],[[.31,.14],[.93,.09]],[[.34,.20],[.34,.36],[.85,.32],[.87,.16],[.34,.20]],[[.48,.17],[.47,.34]],[[.66,.16],[.65,.33]],[[.38,.43],[.38,.69],[.83,.64],[.83,.39],[.38,.43]],[[.39,.55],[.81,.51]],[[.29,.80],[.93,.73]],[[.6,.68],[.56,.98]]]
];
function drawLookout(mesh) {
  const deck=(x,y,z=0)=>[markerX+x,markerY+y,summitFloor+z];
  const rings=[[-.7,-4.6],[6.8,-4.6],[6.8,4.6],[-.7,4.6]];
  mesh.loft(rings.map(([x,y])=>deck(x,y,-.55)),rings.map(([x,y])=>deck(x,y)),snowScene()?'#becac6':'#a58b68');
  for (let x=-.65;x<6.8;x+=.24) mesh.ribbon(deck(x,-4.6,.015),deck(x,4.6,.015),.023,'#746859');
  for (const [a,b] of [[[-.7,-4.6],[-.7,4.6]],[[-.7,-4.6],[5,-4.6]],[[-.7,4.6],[5,4.6]]]) {
    const n=Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/1.8);
    for(let j=0;j<=n;j++)mesh.post(...deck(a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n),.94,.07,'#695e4d');
    for(const h of [.37,.90]) {
      const p=deck(...a,h),q=deck(...b,h);
      mesh.ribbon(p,q,.078,snowScene()?'#ced7d5':'#8c765b');
      mesh.face([p,q,[q[0],q[1],q[2]-.05],[p[0],p[1],p[2]-.05]],'#73634f');
    }
  }
  const profile=[[-.62,.01],[.64,.01],[.65,.43],[.52,1.14],[.26,1.21],[-.17,1.57],[-.48,1.39],[-.57,.81]];
  const front=profile.map(([y,z])=>deck(.21,y,z)),back=profile.map(([y,z])=>deck(-.30,y*.87,z*.96));
  for(let i=0;i<front.length;i++){
    const j=(i+1)%front.length;
    mesh.face([front[i],front[j],back[j],back[i]],snowScene()&&i>=3&&i<=5?'#c8d1d1':'#5c615b',true,'basalt');
  }
  mesh.face(front,'#454b47',false,'basalt');mesh.face(back,'#525751',false,'basalt');
  inscription.forEach((glyph,row)=>{
    for(const stroke of glyph)for(let i=1;i<stroke.length;i++){
      const [u,v]=stroke[i-1],[s,t]=stroke[i], l=Math.hypot(s-u,t-v)||1;
      const dy=-(t-v)/l*.026,dz=(s-u)/l*.026;
      const point=(a,b)=>deck(.216,-.24+a*.38,1.28-(row*1.08+b)*.335);
      mesh.face([point(u-dy,v-dz),point(u+dy,v+dz),point(s+dy,t+dz),point(s-dy,t-dz)],'#dedbd0',false);
    }
  });
}

function buildSitePlate() {
  const mesh=new ReliefMesh();
  const terrain=RELIEF.points.map(mountainVertex);
  const lake=RELIEF.points.map(([x,y,z])=>[x,y,z,Math.round(6*patch(x,y))]);
  for(const [kind,i,j,k] of RELIEF.faces) {
    if(kind==='water') mesh.face([lake[i],lake[j],lake[k]],snowScene()?'#c1d0d4':'#397f84',false,'tarn');
    else mesh.face([terrain[i],terrain[j],terrain[k]],'#7c965e',false,kind==='rock'?'lava':'heather');
  }
  for(let i=1;i<RELIEF.shore.length;i++){
    const a=RELIEF.shore[i-1],b=RELIEF.shore[i],dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy);
    if(l<.01)continue;
    const at=(p,n)=>[p[0]-dy/l*n,p[1]+dx/l*n,RELIEF.water+.09];
    mesh.face([at(a,-.5),at(b,-.5),at(b,1.25),at(a,1.25)],snowScene()?'#dce0db':'#9caa83',false);
  }
  // Short exposed buttresses on the west and south rims rise out of the DEM's
  // broad crest. Break the bands where vegetation covers the rock in the photos.
  for(let i=0;i<RELIEF.rim.length;i++){
    const [x,y]=RELIEF.rim[i], [xx,yy]=RELIEF.rim[(i+1)%RELIEF.rim.length];
    if(x>90 || (y>100 && x>-145) || Math.sin(i*.40)+.45*Math.cos(i*.77)<-.38)continue;
    const length=Math.hypot(xx-x,yy-y),r=Math.hypot(x,y),nx=-x/r,ny=-y/r;
    for(let j=0;j<Math.ceil(length/9);j++){
      const t=(j+.35)/Math.ceil(length/9),px=x+(xx-x)*t,py=y+(yy-y)*t;
      const seed=i*23+j,z=reliefGround(px,py).z,span=4+rnd(seed+5)*6;
      const peak=[px,py,z+2+rnd(seed+13)*5],tip=[px-ny*span,py+nx*span,z+1];
      const toe=(d,side)=>{
        const ax=px+nx*d-ny*side,ay=py+ny*d+nx*side;
        return [ax,ay,reliefGround(ax,ay).z-.8];
      };
      const foot=toe(8+rnd(seed)*10,span*.45),back=toe(-6,-span*.42);
      mesh.face([toe(3,-span),foot,peak],snowScene()?'#89939c':'#6e756d',true,'lava');
      mesh.face([foot,tip,peak],snowScene()?'#9ca7ae':'#91917f',true,'lava');
      mesh.face([peak,tip,back],snowScene()?'#cdd6d7':'#878d77',true,'lava');
      mesh.face([peak,back,toe(3,-span)],snowScene()?'#a5afb2':'#687365',true,'lava');
    }
  }
  for(let i=0;i<RELIEF.edge.length;i++){
    const a=RELIEF.points[RELIEF.edge[i]],b=RELIEF.points[RELIEF.edge[(i+1)%RELIEF.edge.length]];
    const skirt=(p,z)=>[p[0],p[1],z];
    const layer=(top,bottom,col)=>mesh.face([skirt(a,top(a)),skirt(b,top(b)),skirt(b,bottom(b)),skirt(a,bottom(a))],col,true,'cut');
    layer(p=>p[2],p=>p[2]-5,snowScene()?'#89968e':'#736e58');
    layer(p=>p[2]-5,p=>p[2]*.42-13,'#a29a84');
    layer(p=>p[2]*.42-13,()=>-25,'#928c7e');
  }
  for(let i=0;i<1850;i++){
    const x=(rnd(i*17+2)-.5)*986,y=(rnd(i*11+4)-.5)*986;
    const {kind,z}=reliefGround(x,y);
    if(kind==='rock' || (kind==='rim' && rnd(i+22)>.89)){
      // Fractured rock ribs show through both the summer cover and wind-scoured snow.
      const size=2+rnd(i+32)*5;
      const bed=Math.min(z,reliefGround(x,y+size*.8).z,reliefGround(x,y-size*.8).z);
      mesh.rock(x,y,bed-.55,size*.74,size*1.48,size*.68,snowScene()?'#879299':'#818779',i);
    } else if(kind==='scrub' && patch(x,y)>.36 && i%2===0){
      mesh.rock(x,y,z-.3,3+rnd(i+3)*4,2+rnd(i*9)*4,1.4,snowScene()?'#afbfbc':'#547757',i);
    }
  }
  drawTrails(mesh);
  drawLookout(mesh);
  return mesh;
}

function animateLandmark(mesh,t) {
  // The two walkers stay on one mapped stretch of timber stairs east of the lake.
  const steps=RELIEF.trails.find(([kind,line])=>kind==='steps' && line.length>20);
  if(!steps)return;
  const line=steps[1];
  for(let i=0;i<2;i++) {
    const progress=(.5-.5*Math.cos(t*.025+i*1.24))*(line.length-1);
    const j=Math.min(Math.floor(progress),line.length-2);
    const [x,y]=reliefLerp(line[j],line[j+1],progress-j);
    mesh.visitor(x,y,reliefGround(x,y).z+.44,i+1);
  }
  if(snowScene())return;
  for(let i=0;i<35;i++){
    const x=(rnd(i*13+8)-.5)*180+58,y=(rnd(i*19+6)-.5)*136+64;
    if(reliefGround(x,y).kind!=='water')continue;
    const pulse=.5+.5*Math.sin(.84*t+i*.72);
    if(pulse>.45)mesh.ribbon([x-2*pulse,y,RELIEF.water+.12],[x+3*pulse,y+.22,RELIEF.water+.12],.5,'#9cbeb1');
  }
}

function paintSummitView(terrain,walkers,w,h,camera) {
  // Looking west from beside the summit marker: a pinhole projection with a
  // near clipping plane, using the same triangles and depth buffer as the map.
  const eye=[markerX+3.65,markerY+.4,summitFloor+1.70];
  const focal=Math.min(w*.64,h*1.02)*camera.zoom/.72;
  const near=.28;
  const distance=p=>(eye[0]-p[0])*CAM_V[0]+(eye[1]-p[1])*CAM_V[1]+(eye[2]-p[2])*CAM_V[2];
  function project(p,d){
    const dx=p[0]-eye[0],dy=p[1]-eye[1],dz=p[2]-eye[2];
    return [w*.5+focal*(dx*CAM_R[0]+dy*CAM_R[1]+dz*CAM_R[2])/d,
            h*.50-focal*(dx*CAM_U[0]+dy*CAM_U[1]+dz*CAM_U[2])/d,1/d];
  }
  reliefRGBA.fill(snowScene()?0xffe9e1d3:0xffe2d6bf);
  for(const mesh of [distantSlopes(),terrain,walkers]){
    const depths=mesh.points.map(distance);
    const screen=mesh.points.map((p,i)=>depths[i]>=near?project(p,depths[i]):null);
    plotMesh(mesh,w,h,screen);
    const clipped={points:[],faces:[]}, projected=[];
    for(const [a,b,c,colour,material] of mesh.faces){
      if((screen[a]&&screen[b]&&screen[c])||(!screen[a]&&!screen[b]&&!screen[c]))continue;
      const ids=[a,b,c],first=clipped.points.length;
      for(let n=0;n<3;n++){
        const i=ids[n],j=ids[(n+1)%3];
        if(screen[i]){clipped.points.push(mesh.points[i]);projected.push(screen[i]);}
        if(!!screen[i]!==!!screen[j]){
          const alpha=(near-depths[i])/(depths[j]-depths[i]);
          const p=mesh.points[i].map((v,k)=>v+((mesh.points[j][k]||0)-v)*alpha);
          clipped.points.push(p);projected.push(project(p,near));
        }
      }
      for(let n=first+2;n<clipped.points.length;n++)clipped.faces.push([first,n-1,n,colour,material]);
    }
    plotMesh(clipped,w,h,projected);
  }
}

let horizonMesh,horizonSeason;
function distantSlopes(){
  if(horizonSeason===SEASON.id)return horizonMesh;
  horizonSeason=SEASON.id;
  horizonMesh=new ReliefMesh();
  for(let i=0;i<RELIEF.horizon.length;i++){
    const a=RELIEF.horizon[i],b=RELIEF.horizon[(i+1)%RELIEF.horizon.length];
    for(let j=1;j<a.length;j++){
      const haze=Math.min(.94,Math.log1p(j*.4)/1.75);
      const colour=mix(snowScene()?'#b6c4c5':'#698769','#adbfc0',haze);
      horizonMesh.face([a[j-1],b[j-1],b[j],a[j]],colour,true);
    }
  }
  return horizonMesh;
}
