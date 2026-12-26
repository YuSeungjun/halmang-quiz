const RELIEF_SITE='yongmeori';
function addLandmark(mesh){
  for(let i=0;i<980;i++){
    const x=rnd(i*5+29)*194-97,y=rnd(i*11+7)*194-97,g=reliefGround(x,y),r=rnd(i+12);
    if(g.kind==='tufftop'){
      if(i%3===0)mesh.rock(x,y,g.z,.8+r*2.5,1+r*1.7,.65+r*1.5,reliefTint('#728b54',r*28-6),i);
    }else if(g.kind==='shelf'||g.kind==='wetrock'){
      // Weathered seams continue across the exposed wave-cut platform.
      const a=[x,y,g.z+.045],x1=x+1.5+r*2,y1=y+.4+Math.sin(x*.14)*.85,other=reliefGround(x1,y1);
      if(other.kind===g.kind)mesh.ribbon(a,[x1,y1,other.z+.06],.20+r*.20,r>.5?'#967857':'#d1b28b');
    }
  }
}
function animateLandmark(mesh,t) {
  const high=SEASON.id==='tide', level=high?2.9:0;
  reliefWaves(mesh,t,level,high?1.8:1);
  const shore=RELIEF.walls.filter(([kind])=>kind==='ledge');
  for(const [,chain] of shore){
    for(let i=0;i<chain.length-2;i+=2){
      const [x,y]=chain[i], next=chain[i+1];
      const dx=next[0]-x,dy=next[1]-y,len=Math.hypot(dx,dy)||1;
      const pulse=Math.sin(t*(high?1.6:.9)+i*.36);
      if(pulse<-.2)continue;
      const px=dy/len*(high?2.4:1)*pulse,py=-dx/len*(high?2.4:1)*pulse;
      mesh.ribbon([x+px,y+py,level+.16],[next[0]+px,next[1]+py,level+.10],high?.68:.32,'#d3e4d9');
    }
  }
  if(!high){
    // Visitors stay on the mapped path and only on the uncovered rock shelf.
    const [,path]=RELIEF.trails[0];
    for(const [i,offset] of [17,39,57,86,125,141].entries()){
      const step=(offset+t*.55)%path.length, p=reliefLerp(path[Math.floor(step)],path[(Math.floor(step)+1)%path.length],step%1);
      const floor=reliefGround(p[0],p[1]);
      if(floor.kind==='wetrock'||floor.kind==='shelf')mesh.visitor(p[0],p[1],floor.z+.05,i);
    }
  }
}
