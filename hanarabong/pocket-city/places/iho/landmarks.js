// The axes and centres come from the two mapped footprints. The 8 × 4 × 12 m
// envelopes are published dimensions. The taper, rails and fittings follow photographs.
function horseBeacon(id, paint, direction) {
  const building = findBuilding(id);
  const [cx, cy] = building.obb.c;
  const [dx, dy] = building.obb.ax.map(n => n * direction);
  const at = (u, v, z) => [cx + dx*u - dy*v, cy + dy*u + dx*v, z];
  const ring = (u, v, length, width, z) =>
    rect(u, v, length, width).map(([a,b]) => at(a,b,z));
  const parts = [];

  function solid(rings, colour) {
    const first = rings[0], last = rings[rings.length-1];
    const footprint = hull(rings.flat().map(([x,y]) => [x,y]));
    parts.push({fp: footprint, z0: first[0][2], z1: last[0][2], draw() {
      const material = soft(colour);
      let result = '';
      for (let i=1; i<rings.length; i++) result += loft(rings[i-1],rings[i],n => tone(n,material));
      return result + shape(last,material.l,.23);
    }});
  }
  function railing(u0, u1, v, z, height, spacing) {
    const count = Math.ceil((u1-u0)/spacing);
    const a = at(u0,v,z), b = at(u1,v,z);
    parts.push({fp: [a,b,at(u1,v+.08,z),at(u0,v+.08,z)], z0:z, z1:z+height, draw() {
      let lines = stick(at(u0,v,z+height),at(u1,v,z+height),.055,paint);
      for (let i=0; i<=count; i++) {
        const u = u0+(u1-u0)*i/count;
        lines += stick(at(u,v,z),at(u,v,z+height),.035,paint);
      }
      return lines;
    }});
  }

  solid([ring(0,0,8.4,4.7,0), ring(0,0,8.4,4.7,.28)], '#8e8b82');
  for (const u of [-2.62,2.14]) for (const v of [-1.12,1.12]) {
    solid([ring(u,v,1.30,1.02,.28),ring(u,v,2.0,1.46,3.22)],paint);
  }
  solid([ring(-.30,0,6.7,3.45,3.22),ring(-.30,0,7.35,4,3.72),
         ring(-.30,0,7.35,4,4.98),ring(-.30,0,6.95,3.66,5.34)],paint);
  for (const v of [-1.72,1.72]) railing(-3.60,1.12,v,5.34,1,.52);
  solid([ring(1.72,0,2.95,3.42,5.34),ring(1.86,0,2.06,2.14,8.70)],paint);
  // Three stepped locks of mane on the sloping back of the neck.
  for (let i=0; i<3; i++) {
    const z=5.7+i*.94, u=.32+i*.15;
    solid([ring(u,0,.56,1.24,z),ring(u-.12,0,.72,1.30,z+.36),
           ring(u+.05,0,.48,1.14,z+.62)],paint);
  }
  solid([ring(2.32,0,2.66,2.12,8.70),ring(2.43,0,3.12,2.32,9.13),
         ring(2.32,0,2.82,2.14,9.68)],paint);
  for (const v of [-.96,.96]) railing(1.12,3.59,v,9.68,.47,.46);
  const crown = at(1.85,0,0);
  const round = (radius,z) => atZ(polygon(crown[0],crown[1],radius,10),z);
  solid([round(.87,9.68),round(.87,9.98)],paint);
  solid([round(.67,9.98),round(.67,11.12)],'#a7c7c4');
  for (let i=0; i<6; i++) {
    const a = i*Math.PI/3, u=1.85+.68*Math.cos(a), v=.68*Math.sin(a);
    solid([ring(u,v,.065,.065,9.98),ring(u,v,.065,.065,11.12)],paint);
  }
  solid([round(.91,11.12),round(.91,11.25),round(.12,11.55)],paint);
  solid([round(.07,11.55),round(.055,12)],paint);

  return obj(ccw(building.ring),12,() => planOrder(parts.map(p => ({...p,svg:p.draw()})),.03));
}

// Wave-breaking concrete arms on the seaward edges of the two pier heads.
// Their distribution is illustrative, following the mapped coastline.
function armour() {
  const blocks = [];
  for (const line of SCENE.shore) for (let i=1; i<line.length; i++) {
    const [x,y]=line[i-1], dx=line[i][0]-x, dy=line[i][1]-y, len=Math.hypot(dx,dy);
    for (let s=1.5; s<len; s+=3.1) {
      const px=x+dx*s/len, py=y+dy*s/len;
      if (!(px<0 && (py>23 || py< -28))) continue;
      const seed = blocks.length;
      const angle=seed*2.39996, col=['#c6bcaa','#cfc7b6','#aaa79a','#d8cbb2'][seed%4];
      const fp=rect(px,py,3.3,3.3);
      blocks.push(obj(fp,2.0,() => {
        const core=[px,py,.84];
        const ends=Array.from({length:3},(_,k)=>[px+1.5*Math.cos(angle+k*2.094),py+1.5*Math.sin(angle+k*2.094),.31]);
        ends.push([px+.43*Math.cos(angle),py+.43*Math.sin(angle),1.97]);
        const material=soft(col);
        return ends.sort((a,b)=>depthOf(a)-depthOf(b)).map(end=>{
          const axis=norm(sub(end,core)), u=norm(cross(axis,[0,0,1])), v=cross(axis,u);
          const section=(centre,radius)=>Array.from({length:6},(_,k)=>{
            const s=k*Math.PI/3;
            return centre.map((c,i)=>c+radius*(Math.cos(s)*u[i]+Math.sin(s)*v[i]));
          });
          const tip=section(end,.34);
          return loft(section(core,.66),tip,n=>tone(n,material))+
            (vis(axis)?shape(tip,tone(axis,material),.12):'');
        }).join('');
      }));
    }
  }
  return blocks;
}

// The deck joints, low kerbs and paired metal rails follow the photographed
// approaches. The two runs meet the lighthouse footprints on their landward side.
function promenades() {
  const pieces=[];
  for (const path of CITY.promenades) for (let j=1; j<path.length; j++) {
    const [x,y]=path[j-1], dx=path[j][0]-x, dy=path[j][1]-y, len=Math.hypot(dx,dy);
    const at=(u,v,z)=>[x+(dx*u-dy*v)/len,y+(dy*u+dx*v)/len,z];
    const bays=Math.ceil(len/4);
    for (let i=0; i<bays; i++) {
      const a=i*len/bays, b=(i+1)*len/bays;
      const strip=(width,offset,z)=>[at(a,offset-width/2,z),at(b,offset-width/2,z),
        at(b,offset+width/2,z),at(a,offset+width/2,z)];
      pieces.push(obj(strip(4.15,0,0),1.35,()=>{
        let svg=shape(strip(4.15,0,.06),'#c5bda9',.2);
        for (const side of [-1.92,1.92]) {
          svg+=loft(strip(.28,side,.06),strip(.28,side,.38),n=>tone(n,soft('#a59b86')));
          svg+=shape(strip(.28,side,.38),'#c9c1a9',.15);
          for (const z of [.77,1.12]) svg+=stick(at(a,side,z),at(b,side,z),.055,'#626f6b',.12);
          svg+=stick(at(a,side,.35),at(a,side,1.29),.095,'#596661',.14);
        }
        return svg;
      }));
    }
  }
  return pieces;
}

const LANDMARKS = [
  {name:'빨간 말등대',ids:['w1513265602'],build:()=>horseBeacon('w1513265602','#d74036',1)},
  {name:'하얀 말등대',ids:['w1513265601'],build:()=>horseBeacon('w1513265601','#fffbea',-1)},
  {name:'방파제 소파 블록',build:armour},
  {name:'방파제 보행로',build:promenades}
];

// An illustrated rowing course in the open water between the pier heads.
// The crews share a lap clock so their spacing also holds at the turning buoys.
const regatta = {x:-8, y:-1, rx:36, ry:14};
const crewColours = ['#d96334','#ad403e','#597e9c','#dc8138',
                     '#7a5293','#d94f37','#417e76','#a54f68'];

function tewooAt(t,index,colour) {
  const phase = .22 + index*2*Math.PI/crewColours.length + t*.052;
  const c = Math.cos(phase), s = Math.sin(phase);
  const x = regatta.x + regatta.rx*c, y = regatta.y + regatta.ry*s;
  const tx = -regatta.rx*s, ty = regatta.ry*c, speed = Math.hypot(tx,ty);
  const dx = tx/speed, dy = ty/speed;
  const at = (u,v,z) => [x+dx*u-dy*v, y+dy*u+dx*v, z];
  const deck = .36 + .07*Math.sin(1.5*t+index);
  const crew = [[-1.75,0,.70],[.95,-.83,0],[.26,.86,0]];

  function rower([u,v,platform],seat) {
    const side = v<0 ? -1 : 1;
    const stroke = Math.sin(t*2.1 + index*1.3 + seat*.4);
    const feet = deck+.19+platform, lean = .22*stroke;
    const hip=at(u,v,feet+.78), shoulder=at(u+lean,v,feet+1.32);
    const grip=at(u+lean+.27,v+side*.28,feet+1.02);
    let svg=stick(at(u-.18,v-.12,feet),hip,.11,'#3e4646')+
            stick(at(u+.22,v+.12,feet),hip,.11,'#505a55')+
            stick(hip,shoulder,.23,colour);
    svg+=ball(at(u+lean,v,feet+1.60),.20,soft('#ca9671'),.22);
    svg+=stick(at(u+lean-.07,v,feet+1.73),at(u+lean+.07,v,feet+1.73),.14,'#483c33');
    const blade=at(u-1.55+stroke*.85,v+side*1.48,.13+.15*(1-stroke*stroke));
    svg+=stick(grip,blade,.072,'#785338')+
         stick(blade,blade.map((n,i)=>n+.16*(grip[i]-n)),.14,'#a0784e')+
         stick(shoulder,grip,.09,'#c28d66');
    return svg;
  }

  const fp = rect(0,0,7.5,3.6).map(([u,v])=>at(u,v,0).slice(0,2));
  return obj(fp,3.2,() => {
    let drawing='';
    for (const side of [-1,1]) {
      drawing+=edge(at(-3.1,side*1.36,.04),at(-5.4,side*2.16,.04),'#b2d9ce',.14);
    }
    for (let i=0;i<9;i++) {
      const v=(i-4)*.35, length=3.35-.11*Math.abs(i-4);
      drawing+=stick(at(-length,v,deck),at(length,v,deck),.205,i%2?'#a67a4c':'#c39a65');
    }
    for (const u of [-2.15,1.85]) drawing+=stick(at(u,-1.58,deck+.16),at(u,1.58,deck+.16),.12,'#694f35');
    for (const u of [-2.35,-1.15]) for (const v of [-.76,.76]) {
      drawing+=stick(at(u,v,deck+.15),at(u,v,deck+.81),.10,'#806245');
    }
    drawing+=shape(rect(-1.75,0,1.58,1.9).map(([u,v])=>at(u,v,deck+.87)),'#c79f70',.23);
    const orderedCrew = crew.map((p,i)=>({p,i,depth:depthOf(at(p[0],p[1],0))}))
                            .sort((a,b)=>a.depth-b.depth);
    for (const {p,i} of orderedCrew) drawing+=rower(p,i);
    return drawing;
  });
}

function CITY_EXTRA(t) {
  if (SEASON.id !== 'festival') return [];
  const flotilla=crewColours.map((colour,i)=>tewooAt(t,i,colour));
  for (const side of [-1,1]) {
    const x=regatta.x+side*(regatta.rx-7), y=regatta.y;
    flotilla.push(obj(rect(x,y,1.5,1.5),.9,()=>
      ball([x,y,.34+.08*Math.sin(1.6*t+side)],.55,soft('#e4ad3d'),.25)));
  }
  return flotilla;
}
