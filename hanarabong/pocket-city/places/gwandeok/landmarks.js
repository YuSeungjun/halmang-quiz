// The mapped roof polygons follow the ridges of the pavilion, the two
// entrance gates, the halls and both parts of the courtyard gallery.
// Small brush-stroke paths on the east-facing 觀德亭 tablet.
const tablet=[
  [[[1,10],[7,10]],[[2,11],[2,9]],[[5,11],[5,9]],[[1,8],[3,8],[3,6],[1,6],[1,8]],[[4,8],[6,8],[6,6],[4,6],[4,8]],[[2,6],[0,3]],[[2,5],[2,1],[7,1]],[[2,4],[6,4]],[[2,3],[6,3]],[[4,5],[4,1]],[[8,11],[12,7]],[[9,11],[7,7]],[[9,8],[9,5]],[[11,8],[11,3],[12,2]],[[9,5],[7,1]]],
  [[[3,11],[.5,8]],[[3,8],[0,5]],[[2,6],[2,1]],[[4,10],[12,10]],[[8,12],[8,8]],[[4,8],[11,8],[11,5],[4,5],[4,8]],[[6,8],[6,5]],[[9,8],[9,5]],[[4,4],[12,4]],[[5,3],[4,1]],[[7,3],[7,1],[10,1]],[[10,3],[12,1]]],
  [[[6,12],[7,11]],[[1,10],[12,10]],[[3,8.7],[10,8.7],[10,6.4],[3,6.4],[3,8.7]],[[1,4],[1,5.2],[12,5.2],[11.5,4]],[[3,3.6],[10,3.6]],[[7,3.6],[7,.7],[5.4,1.3]]]
];
const halls = [
  ['w288746175','관덕정',{bays:5,depth:4,base:.85,posts:4.05,rise:4.3,open:true,terrace:true,inscription:tablet}],
  ['w375324381','외대문',{bays:3,base:.25,posts:4.9,rise:2.9,gate:true,upper:true}],
  ['w375324379','중대문',{bays:3,base:.20,posts:2.9,rise:2.3,gate:true}],
  ['w371619783','우련당',{bays:3,open:true,posts:3.1,rise:3.25}],
  ['w371619782','홍화각',{bays:5,depth:3,posts:3.65,rise:3.9}],
  ['w371619781','영주협당',{bays:5,posts:3.2,rise:3.4}],
  ['w371619784','연희각',{bays:5,posts:3.65,rise:3.7}],
  ['w371619785','망경루',{bays:5,posts:5.9,rise:3.8,upper:true}],
  ['w375324380','귤림당',{bays:3,posts:2.85,rise:2.65}],
  ['r21085189.0','동쪽 회랑',{bays:9,depth:1,base:.18,posts:2.35,rise:1.22,open:true,slim:true}],
  ['r21085189.1','서쪽 회랑',{bays:16,depth:1,base:.18,posts:2.35,rise:1.22,open:true,slim:true}]
];
const LANDMARKS=halls.map(([id,name,design])=>({name,ids:[id],build:()=>timberHall(findBuilding(id),design)}));

function springBanner(x,y,index) {
  const colours=['#bd5941','#e7c26a','#f7ecd0','#6c8592','#f2e3b9'];
  const colour=colours[index%colours.length],h=4.1+index%3*.23;
  return obj(rect(x,y,1,1),h+.2,t=>{
    const wave=.18*Math.sin(t*1.6+index);
    const flag=[[x,y,h],[x+1.13,y+wave,h-.17],[x+1.06,y+.12+wave,h-1.95],[x+.17,y+.06,h-1.60]];
    return stick([x,y,0],[x,y,h+.1],.067,'#836448')+shape(flag,colour,.45)+
      stick([x+.2,y,h-.42],[x+.84,y+wave,h-.57],.04,'#83593e',0);
  });
}

// The nangswe is a wooden ox carried during the spring rite.
function woodenOx(x,y) {
  const at=(u,v,z)=>[x+u,y+v,z],body=atZ(rect(x,y,2.6,1.03),1.02);
  return obj(rect(x,y,4,2),2.4,()=>{
    let s='';
    for(const u of [-.88,.90])for(const v of [-.35,.35])
      s+=stick(at(u,v,.06),at(u*.91,v*.85,1.1),.13,'#865737');
    s+=solidBand(body,atZ(rect(x+.04,y,2.52,.92),1.70),'#ad7748');
    s+=stick(at(.81,0,1.43),at(1.5,0,1.95),.38,'#ac7947');
    s+=stick(at(1.45,0,1.94),at(1.92,0,1.74),.26,'#ab7444');
    for(const v of [-1,1])s+=stick(at(1.45,v*.18,1.98),at(1.21,v*.57,2.27),.076,'#594634');
    return s+stick(at(-1.25,0,1.52),at(-1.5,.17,.61),.062,'#815236');
  });
}
function CITY_EXTRA() {
  if(SEASON.id!=='ipchun')return [];
  const banners=[[-10,-40],[-6,-39],[-2,-38],[2,-37],[6,-36],[10,-35],[-12,-23],[-8,-22],[-4,-21],[0,-20]];
  const models=banners.flatMap(([x,y],i)=>standable(x,y,0)?[springBanner(x,y,i)]:[]);
  // Paper streamers above the line of banners leave the procession route clear.
  for(const [a,b] of [[banners[0],banners[5]],[banners[6],banners[9]]]){
    const [x,y]=a,[endX,endY]=b,dx=endX-x,dy=endY-y;
    const point=t=>[x+dx*t,y+dy*t,4.05-.65*Math.sin(Math.PI*t)];
    const fp=[a,b,[endX,endY+.22],[x,y+.22]];
    models.push(obj(fp,4.2,time=>{
      let s='';
      for(let j=0;j<20;j++){
        const p=point(j/20),q=point((j+1)/20);
        s+=stick(p,q,.029,'#88765f');
        if(j%2===0)continue;
        const flutter=.16*Math.sin(time*1.7+j);
        s+=shape([p,q,[q[0]-.14,q[1]+flutter,q[2]-.54],[p[0]+.1,p[1]+flutter,p[2]-.67]],
          ['#e6b762','#efe1bb','#bc6553','#92a793'][Math.floor(j/2)%4],.18);
      }
      return s;
    }));
  }
  if(standable(-6,-30,0))models.push(woodenOx(-6,-30));
  return models;
}
