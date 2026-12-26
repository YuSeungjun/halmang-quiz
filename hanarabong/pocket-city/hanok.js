// Coordinates for a building's long axis, across its ridge, and above ground.
function inBuilding(obb) {
  const {c:[x,y],ax:[dx,dy]}=obb;
  return (u,v,z=0)=>[x+dx*u-dy*v,y+dy*u+dx*v,z];
}

function solidBand(bottom,top,colour) {
  return loft(bottom,top,n=>tone(n,soft(colour)))+shape(top,colour,.22);
}

// Four sloping eaves turn up at the hips. Above them the two gable ends
// are vertical, leaving triangular timber faces beneath the short ridge.
function tiledRoof(at,L,W,z,rise) {
  const courses=[
    {l:L/2,w:W/2,z,lift:.15*rise},
    {l:L*.46,w:W*.36,z:z+.14*rise,lift:.09*rise},
    {l:Math.max(L*.26,L/2-W*.31),w:W*.20,z:z+.49*rise,lift:.042*rise},
    {l:Math.max(L*.26,L/2-W*.31),w:.035,z:z+rise,lift:.05*rise}
  ];
  const corners=[[-1,-1],[1,-1],[1,1],[-1,1]];
  function pt(row,side,t) {
    const a=corners[side],b=corners[(side+1)%4];
    const u=a[0]+(b[0]-a[0])*t,v=a[1]+(b[1]-a[1])*t;
    return at(u*row.l,v*row.w,row.z+row.lift*(Math.abs(u*v)**3));
  }
  return ()=>{
    const pieces=[],tile=soft('#565c63');
    for(let k=0;k<3;k++) for(let side=0;side<4;side++){
      const long=side%2===0, gable=!long&&k===2;
      const sections=long?6:4,low=courses[k],high=courses[k+1];
      for(let i=0;i<sections;i++){
        const a=i/sections,b=(i+1)/sections;
        const p=[pt(low,side,a),pt(low,side,b),pt(high,side,b),pt(high,side,a)];
        const n=vNewell(p);
        if(!vis(n))continue;
        let svg=shape(p,gable?'#805d48':tone(n,tile),0);
        if(!gable && UPX<.49){
          const count=Math.max(1,Math.round((long?L:W)/sections/.58));
          for(let j=0;j<count;j++){
            const t=a+(b-a)*(j+.25)/count;
            svg+=edge(pt(low,side,t),pt(high,side,t),'#929399',.085);
          }
        }
        if(k===0)svg+=stick(p[0],p[1],.095,'#b3aca0',0);
        if(i===0&&!gable)svg+=stick(p[0],p[3],.12,'#a5a39b',0);
        pieces.push({at:avg(p),svg});
      }
    }
    const last=courses[3],end=last.z+last.lift;
    return pieces.sort((a,b)=>depthOf(a.at)-depthOf(b.at)).map(p=>p.svg).join('')+
      stick(at(-last.l,0,end),at(0,0,last.z),.16,'#b1ada1',0)+
      stick(at(0,0,last.z),at(last.l,0,end),.16,'#b1ada1',0);
  };
}

function timberHall(b,design) {
  const at=inBuilding(b.obb),{L,W}=b.obb;
  const {bays=3,depth=2,base=.62,posts=3.5,rise=3.3,open=false,gate=false,fort=false,upper=false}=design;
  const l=L*.78,w=W*.72;
  const ring=(length,width,z,u=0)=>rect(u,0,length,width).map(([a,v])=>at(a,v,z));
  const postBase=fort?base+.25:base, eave=postBase+posts;
  const roof=tiledRoof(at,L,W,eave+.39,rise);
  const wall=ring(l*.94,w*.84,0);
  const shell=!open&&!gate ? block(wall,postBase+.15,eave-.16,{facade:'timber',wall:'#ded2ae',wood:'#80533d',slat:'#8d6549',shop:'none',floor:posts,bay:l/bays}) : null;
  return obj(ccw(b.ring),eave+rise+.65,()=>{
    let out='';
    if(design.terrace) {
      for(let i=0;i<3;i++){
        const width=w+4.65-i*.7,length=l+4.65-i*.7;
        out+=solidBand(ring(length,width,i*.16),ring(length,width,(i+1)*.16),'#b5ad9b');
      }
    }
    if(fort) {
      // The south gate's walkway bridges the open passage between two basalt piers.
      const gap=L*.30, pier=(L-gap)/2;
      const footings=[-1,1].map(sign=>{
        const u=sign*(gap+pier)/2,bot=ring(pier,W,0,u),top=ring(pier*.97,W*.95,base-.55,u);
        return {fp:bot,z1:base-.55,svg:solidBand(bot,top,'#79776a')};
      });
      out+=planOrder(footings)+solidBand(ring(L,W*.95,base-.55),ring(L,W*.95,base),'#77776a');
    }else{
      out+=solidBand(ring(l+.95,w+.95,design.terrace ? .48 : 0),ring(l+.95,w+.95,base),'#aaa392');
    }
    out+=solidBand(ring(l+.18,w+.18,base),ring(l+.18,w+.18,postBase+.12),'#92735a');
    const parts=[];
    // Within the open pavilion only the peripheral and inner post rows are present.
    for(let i=0;i<=bays;i++)for(let j=0;j<=depth;j++){
      if(i>0&&i<bays&&j>0&&j<depth&&(!open || j===Math.ceil(depth/2)))continue;
      const u=l*(i/bays-.5),v=w*(j/depth-.5),p=at(u,v,0);
      let draw=stick(at(u,v,postBase+.10),at(u,v,eave),design.slim ? .12 : .24,'#9d4e3d')+
        stick(at(u,v,postBase+.09),at(u,v,postBase+.37),design.slim ? .16 : .32,'#aaa397')+
        stick(at(u-.35,v,eave-.10),at(u+.35,v,eave-.10),.18,'#54786d',0);
      if(!design.slim){
        for(const [reach,z,colour] of [[.49,eave-.52,'#497363'],[.65,eave-.35,'#b97953'],[.80,eave-.19,'#517f71']]){
          draw+=stick(at(u-reach,v,z+.07),at(u+reach,v,z+.07),.115,colour,0);
          draw+=stick(at(u,v-reach,z),at(u,v+reach,z),.1,colour,0);
        }
      }
      parts.push({fp:rect(p[0],p[1],.34,.34),z1:eave,svg:draw});
    }
    if(shell){
      parts.push({fp:wall,z1:eave-.16,svg:shell.draw()});
    }
    out+=planOrder(parts);
    if(fort){
      for(const sign of [-1,1]){
        const v=sign*w/2;
        out+=stick(at(-l/2,v,postBase+.69),at(l/2,v,postBase+.69),.115,'#853f38');
        out+=stick(at(-l/2,v,postBase+.31),at(l/2,v,postBase+.31),.11,'#853f38');
        for(let i=0;i<=12;i++){
          const u=l*(i/12-.5);
          out+=stick(at(u,v,postBase+.24),at(u,v,postBase+.71),.065,'#99604b');
        }
        const u=sign*(L/2+.72);
        out+=stick(at(u,0,base-.1),at(u,0,eave+1.73),.042,'#716657');
        out+=shape([at(u,0,eave+1.53),at(u+.38,.19,eave+1.2),at(u+.68,.22,eave+.29),at(u+.27,.08,eave+.58)],'#b35144',.28);
      }
    }
    if(upper){
      out+=solidBand(ring(l+.3,w+.3,postBase+posts*.48),ring(l+.45,w+.45,postBase+posts*.55),'#945442');
      for(let side=0;side<4;side++){
        const a=ring(l,w,postBase+posts*.68)[side],c=ring(l,w,postBase+posts*.68)[(side+1)%4];
        if(vis(vNewell([a,c,[c[0],c[1],c[2]+1]]))){
          out+=stick(a,c,.10,'#9b5244');
          for(let n=0;n<9;n++){const p=a.map((x,j)=>x+(c[j]-x)*n/9);out+=stick([p[0],p[1],p[2]-.62],p,.06,'#98523f',0);}
        }
      }
    }
    out+=solidBand(ring(l+.22,w+.22,eave-.22),ring(l+.22,w+.22,eave+.01),'#994f42');
    out+=solidBand(ring(l+.55,w+.55,eave+.01),ring(l+.55,w+.55,eave+.27),'#5f8270');
    if(design.terrace){
      const v=w/2+.18;
      if(vis([ -b.obb.ax[1],b.obb.ax[0],0 ])){
        const plaque=(u,z)=>at(u,v,z);
        out+=shape([plaque(-1.95,eave-.18),plaque(1.95,eave-.18),plaque(1.95,eave-.99),plaque(-1.95,eave-.99)],'#403b2d',.3);
        for(const [index,glyph] of design.inscription.entries())for(const stroke of glyph){
          const points=stroke.map(([x,y])=>plaque((index-1)*.96+(.5-x/12)*.66,eave-.86+y*.047));
          for(let j=1;j<points.length;j++)out+=stick(points[j-1],points[j],.029,'#dbc68d',0);
        }
      }
    }
    return out+roof();
  });
}
