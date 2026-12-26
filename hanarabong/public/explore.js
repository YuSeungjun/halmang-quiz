'use strict';

// These small paper models illustrate the landmarks. The relief map is geographic.
const jejuAtlas = (() => {
  const places = [
    {id: 'iho', name: '이호테우 말등대', area: '제주시 이호동', position: [126.45227, 33.50218],
      scene: 'assets/iho-pocket-city.html',
      intro: '두 등대를 확대해 보세요. 빨간 말과 하얀 말의 머리 위에 작은 등불이 있어요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CNTS_000000000019997', build: harbor},
    {id: 'gwandeok', name: '관덕정', area: '제주시 삼도이동', position: [126.52149, 33.51335],
      scene: 'assets/gwandeok-pocket-city.html',
      intro: '관덕정 처마 아래를 살펴보세요. 광장 건너에는 제주목 관아가 있어요.',
      source: 'https://visitjeju.net/kr/detail/view?contentsid=CONT_000000000500551', build: pavilion},
    {id: 'seongeup', name: '성읍마을', area: '서귀포시 표선면', position: [126.80203, 33.38577],
      scene: 'assets/seongeup-pocket-city.html',
      intro: '정의읍성 남문에서 돌담을 따라 초가 마당으로 들어가 보세요.',
      source: 'https://digital.khs.go.kr/heri/heriDetail.do?ctptNo=1483901880000&ctptUid=13898859687482401849', build: village},
    {id: 'jeongbang', name: '정방폭포', area: '서귀포시 동홍동', position: [126.5715451, 33.2448578],
      scene: 'assets/jeongbang-pocket-city.html', thumbnail: 'assets/jeongbang-mini.webp',
      intro: '바다 쪽에서 폭포를 바라보세요. 검은 절벽 틈으로 흰 물줄기가 쏟아져요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500531'},
    {id: 'seongsan', name: '성산일출봉', area: '서귀포시 성산읍', position: [126.9397946, 33.4595479],
      scene: 'assets/seongsan-pocket-city.html', thumbnail: 'assets/seongsan-mini.webp',
      intro: '바다 위로 솟은 절벽 너머에 초록빛 분화구가 보여요. 정상 전망대에선 동쪽 바다를 바라볼 수 있어요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500349'},
    {id: 'yongmeori', name: '용머리해안', area: '서귀포시 안덕면', position: [126.3146766, 33.2318224],
      scene: 'assets/yongmeori-pocket-city.html', thumbnail: 'assets/yongmeori-mini.webp',
      intro: '바윗길을 따라가 보세요. 고개를 들면 굽이굽이 휘어진 지층이 보여요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500471'},
    {id: 'handam', name: '애월 한담 카페거리', area: '제주시 애월읍', position: [126.30953, 33.46260],
      scene: 'assets/handam-pocket-city.html', thumbnail: 'assets/handam-mini.webp',
      intro: '카페 테라스 아래로 바닷가 산책길이 이어져요. 모퉁이를 돌면 검은 바위 사이로 바다가 보여요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CNTS_000000000020159'},
    {id: 'hyeopjae', name: '협재해수욕장', area: '제주시 한림읍', position: [126.23920, 33.39431],
      scene: 'assets/hyeopjae-pocket-city.html', thumbnail: 'assets/hyeopjae-mini.webp',
      intro: '검은 바위 사이에 흰 모래밭이 있어요. 바다 건너 보이는 섬이 비양도예요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500697'},
    {id: 'hallim', name: '한림공원', area: '제주시 한림읍', position: [126.24175, 33.38718],
      scene: 'assets/hallim-pocket-city.html', thumbnail: 'assets/hallim-mini.webp',
      intro: '나무 그늘에 난 돌계단을 따라 쌍용굴 입구로 내려가요. 정원 안쪽에는 수국동산이 있어요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CONT_000000000500690'},
    {id: 'hallasan', name: '한라산', area: '한라산국립공원', position: [126.529419, 33.361431],
      scene: 'assets/hallasan-pocket-city.html', thumbnail: 'assets/hallasan-mini.webp',
      intro: '모형을 한 바퀴 돌려 보세요. ‘정상에서’를 누르면 정상석 너머로 백록담이 보여요.',
      source: 'https://www.visitjeju.net/kr/detail/view?contentsid=CNTS_000000000019970'}
  ];
  const map = document.querySelector('#atlas-map');
  const detail = document.querySelector('#atlas-detail');
  const model = document.querySelector('#atlas-model');
  const index = document.querySelector('#atlas-places');
  const refresh = document.querySelector('#atlas-refresh');
  const recommendationCount = 5;
  let recommendations = places.slice(0, recommendationCount);
  const intro = document.querySelector('#atlas-intro');
  const mapIntro = intro.textContent;
  const placeLink = document.querySelector('#atlas-place-link');
  const spots = document.querySelector('#atlas-spots');
  const initialAngle = -.64;
  let selected, yaw = initialAngle, drag;
  let currentArrival;

  function updateArrival(play) {
    currentArrival?.cancel();
    currentArrival = undefined;
    delete map.dataset.arrival;
    if (!play || matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    map.dataset.arrival = 'waiting';
    const cloud = map.querySelector('.cloud-west');
    const arrival = cloud.getAnimations().find(a => a.animationName === 'atlas-cloud-drift');
    if (!arrival) {
      delete map.dataset.arrival;
      return;
    }
    currentArrival = arrival;
    function finish() {
      if (currentArrival !== arrival) return;
      currentArrival = undefined;
      delete map.dataset.arrival;
    }
    arrival.finished.then(finish, finish);
    const images = [map.querySelector('.atlas-relief'), cloud];
    // Slow or unavailable artwork should never hold up the map links.
    const fallback = setTimeout(finish, 1500);
    Promise.all(images.map(image => {
      image.loading = 'eager';
      return image.decode();
    })).then(() => {
      if (currentArrival === arrival) map.dataset.arrival = 'playing';
    }, finish).finally(() => clearTimeout(fallback));
  }

  // Geometry is in local metres of the illustrated plot. Each part owns its faces
  // so a large base never paints over people, roofs or small roof details.
  function tint(hex, delta) {
    const value = parseInt(hex.slice(1), 16);
    return 'rgb(' + [16, 8, 0].map(shift => Math.max(0, Math.min(255, ((value >> shift) & 255) + delta))) + ')';
  }
  function rect(x, y, w, d, z) {
    return [[x-w/2,y-d/2,z],[x+w/2,y-d/2,z],[x+w/2,y+d/2,z],[x-w/2,y+d/2,z]];
  }
  function ring(x, y, z, rx, ry, n = 12) {
    return Array.from({length:n}, (_,i) => {
      const a = 2*Math.PI*i/n;
      return [x+rx*Math.cos(a), y+ry*Math.sin(a), z];
    });
  }
  function face(part, pts, color) { part.push({pts, color}); }
  function band(part, bottom, top, color, cap = true) {
    for (let i=0; i<bottom.length; i++) {
      const j=(i+1)%bottom.length;
      const dx=bottom[j][0]-bottom[i][0], dy=bottom[j][1]-bottom[i][1];
      const shade=Math.round(14*(dx-dy*.55)/(Math.hypot(dx,dy)||1));
      face(part,[bottom[i],bottom[j],top[j],top[i]],tint(color,shade));
    }
    if (cap) face(part,top,color);
  }
  function box(part, x,y,z,w,d,h,color) { band(part,rect(x,y,w,d,z),rect(x,y,w,d,z+h),color); }
  function disc(part,x,y,z,r,h,color,n=10) { band(part,ring(x,y,z,r,r,n),ring(x,y,z+h,r,r,n),color); }
  function piece(scene,x,y,layer=2) { const p=[]; scene.push({x,y,layer,p}); return p; }
  function ground(scene, color, edge) {
    const base=piece(scene,0,0,0);
    box(base,0,0,-.68,10,8,.6,edge);
    box(base,0,0,-.08,10,8,.08,color);
    return piece(scene,0,0,1);
  }
  function tree(scene,x,y,s) {
    const p=piece(scene,x,y);
    disc(p,x,y,0,.13*s,1.8*s,'#755d43',7);
    const clusters=[[-.35,0,1.8,.77,'#66815a'],[.34,.15,1.85,.63,'#849a68'],[0,-.08,2.25,.75,'#798f61']];
    for (const [dx,dy,z,r,c] of clusters) {
      const a=ring(x+dx*s,y+dy*s,(z-.48)*s,.45*r*s,.5*r*s,7);
      const b=ring(x+dx*s,y+dy*s,z*s,r*s,r*.87*s,7);
      const t=ring(x+dx*s,y+dy*s,(z+.48)*s,.38*r*s,.32*r*s,7);
      band(p,a,b,c); band(p,b,t,c);
    }
  }
  function harbor(scene) {
    const sea=ground(scene,'#80b4ae','#5a9294');
    for (let i=0;i<46;i++) {
      const x=(i*47%93)/10-4.6, y=(i*31%71)/10-3.5;
      face(sea,rect(x,y,.16+i%5*.12,.035,.017),i%3 ? '#a3cbc0':'#679f9c');
    }
    for (const [x,y,dir,c] of [[-2.65,-1.95,1,'#efe9d1'],[2.05,1.3,-1,'#bf4b37']]) {
      const pier=piece(scene,x,y,1.5);
      box(pier,x,y,.02,4.65,1.7,.34,'#85887b');
      box(pier,x,y,.36,4.7,1.74,.09,'#c8c4ad');
      for (let i=0;i<10;i++) {
        const px=x-2.07+i*.46;
        box(pier,px,y+.83,.07,.39,.16,.24,i%2?'#767b70':'#92978c');
      }
      disc(pier,x,y,.45,.77,.19,'#d3ceba');
      for (const side of [-1,1]) {
        for (const along of [-1.9,-1.45,1.45,1.9]) {
          disc(pier,x+along,y+side*.66,.45,.051,.13,'#615e50',7);
        }
      }
      const p=piece(scene,x,y);
      // Extrude the distinctive horse profile across the narrow axis of the tower.
      const outline=[[-1.12,1.95],[-.79,2.02],[-.81,.66],[-.47,.66],[-.28,1.48],[.36,1.48],[.55,.66],[.84,.66],[.83,2.41],[1.30,2.67],[1.49,2.92],[1.04,3.12],[.82,3.65],[.53,3.79],[.52,3.48],[.32,3.53],[.23,2.31],[-.72,2.31],[-1.07,2.45]];
      const flank = offset => outline.map(([u,z])=>[x+u*dir,y+offset,z]);
      const a=flank(-.28), b=flank(.28);
      face(p,a,tint(c,-10)); face(p,b,c);
      for(let i=0;i<a.length;i++) { const j=(i+1)%a.length; face(p,[a[i],a[j],b[j],b[i]],tint(c, i%3===0?12:-12)); }
      disc(p,x+.62*dir,y,3.63,.16,.21,'#64685e');
      disc(p,x+.62*dir,y,3.84,.12,.17,'#fbdd90');
      disc(p,x+.62*dir,y,4.01,.17,.065,c);
    }
  }
  function thatch(scene,x,y,s) {
    let p=piece(scene,x,y);
    box(p,x,y,0,2.65*s,1.5*s,1.1*s,'#c7b99a');
    p=piece(scene,x,y);
    box(p,x-.32*s,y+.76*s,.06*s,.48*s,.04*s,.87*s,'#735e46');
    box(p,x+.66*s,y+.76*s,.41*s,.49*s,.04*s,.42*s,'#696c55');
    p=piece(scene,x,y);
    const e=ring(x,y,1.05*s,1.9*s,1.18*s,16);
    const m=ring(x,y,1.51*s,1.64*s,.91*s,16);
    const t=ring(x,y,1.88*s,1.03*s,.42*s,16);
    band(p,e,m,'#bf9b61'); band(p,m,t,'#d7b975');
    for (const f of [.28,.69]) {
      const rope=e.map((v,i)=>v.map((q,k)=>q+(m[i][k]-q)*f));
      band(p,rope,rope.map(([a,b,c])=>[a,b,c+.023]),'#99845c',false);
    }
  }
  function stoneWall(scene,x,y,n,axis) {
    for (let i=0;i<n;i++) {
      const a=x+(axis==='x'?i*.42:0), b=y+(axis==='y'?i*.42:0);
      const p=piece(scene,a,b);
      box(p,a,b,0,.45,.44,.28,i%2?'#818478':'#6c7068');
      box(p,a+.04,b,.28,.35,.32,.21+(i%3)*.025,'#818474');
    }
  }
  function village(scene) {
    const base=ground(scene,'#aeb984','#817c62');
    face(base,[[-1.9,-4,.01],[-.69,-4,.01],[1.45,4,.01],[.13,4,.01]],'#d6c49a');
    face(base,rect(-2.6,1.15,3.7,3.55,.015),'#c8bc91');
    thatch(scene,-2.62,.46,.99); thatch(scene,2.24,-1.3,1.02); thatch(scene,2.8,2.28,.75);
    stoneWall(scene,-4.6,2.9,8,'x'); stoneWall(scene,1.13,-2.92,8,'x');
    stoneWall(scene,-.1,-3.25,8,'y');
    tree(scene,-3.4,-2.23,1.25); tree(scene,3.91,-2.84,.86);
  }
  function pavilion(scene) {
    const base=ground(scene,'#d5c6a4','#8c8c78');
    for (let i=0;i<6;i++) face(base,rect(-2+i*.8,3.15,.75,1.6,.015),'#bebaa3');
    let p=piece(scene,0,0);
    box(p,0,0,.02,6.6,4.25,.28,'#9a9c8b');
    box(p,0,0,.30,6.27,3.95,.18,'#b8b7a1');
    box(p,0,0,.48,5.98,3.63,.20,'#947851');
    box(p,0,2.07,.04,2.3,.46,.14,'#b0af9d');
    p=piece(scene,0,0);
    for (const x of [-2.68,-1.61,-.54,.54,1.61,2.68]) for(const y of [-1.48,1.48]){
      disc(p,x,y,.68,.145,.15,'#b2b09c',8);
      disc(p,x,y,.83,.115,1.67,'#985540',8);
      box(p,x,y,2.45,.34,.34,.17,'#537e64');
      box(p,x,y,2.60,.46,.41,.13,'#9b604a');
    }
    p=piece(scene,0,0);
    box(p,0,0,2.74,6.25,3.57,.16,'#56765e');
    box(p,0,0,2.90,6.55,3.86,.12,'#995e49');
    // Swept eaves and individual tile ribs around the hipped roof.
    function roofEdge(w,d,z,lift) {
      const points=[];
      for(const [sx,sy,ex,ey,n] of [[-w,-d,w,-d,22],[w,-d,w,d,11],[w,d,-w,d,22],[-w,d,-w,-d,11]])
        for(let i=0;i<n;i++){const t=i/n;points.push([sx+(ex-sx)*t,sy+(ey-sy)*t,z+lift*Math.pow(Math.abs(2*t-1),3)]);}
      return points;
    }
    p=piece(scene,0,0);
    const low=roofEdge(3.78,2.39,3.05,.30), mid=roofEdge(3.13,1.65,3.27,.24), top=roofEdge(2.32,.16,4.24,.12);
    for(const [a,b] of [[low,mid],[mid,top]]) for(let i=0;i<a.length;i++){
      const j=(i+1)%a.length;
      face(p,[a[i],a[j],b[j],b[i]], ['#526567','#627577','#566a6b'][i%3]);
    }
    p=piece(scene,0,0);
    box(p,0,0,4.24,4.9,.33,.16,'#58686a');
    tree(scene,-3.95,-2.65,.84); tree(scene,3.94,-2.74,1.02);
  }
  function draw(canvas, place, angle) {
    const ctx=canvas.getContext('2d');
    if (!ctx) return;
    const w=canvas.width,h=canvas.height;
    const s=Math.min(w/14.9,h/11);
    const c=Math.cos(angle), n=Math.sin(angle);
    const depth=([x,y,z]) => x*n+y*c+z*.52;
    const project=([x,y,z]) => [w*.5+(x*c-y*n)*s,h*.59+((x*n+y*c)*.5-z*.91)*s];
    ctx.clearRect(0,0,w,h);
    const scene=[];
    place.build(scene);
    scene.sort((a,b)=> a.layer-b.layer || (a.x-b.x)*n+(a.y-b.y)*c);
    for(const part of scene) {
      const faces=part.p.map(f=>({...f,d:f.pts.reduce((sum,v)=>sum+depth(v),0)/f.pts.length}));
      faces.sort((a,b)=>a.d-b.d);
      for(const {pts,color} of faces) {
        ctx.beginPath();
        pts.forEach((v,i)=>{const [x,y]=project(v); if(i) ctx.lineTo(x,y); else ctx.moveTo(x,y);});
        ctx.closePath(); ctx.fillStyle=color; ctx.fill();
        ctx.strokeStyle=color; ctx.lineWidth=.55; ctx.lineJoin='round'; ctx.stroke();
      }
    }
  }

  function markCurrentPlace() {
    for (const link of index.children) {
      if (selected && link.hash === '#explore/' + selected.id) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }
  }

  function placeThumbnail(place, width, height) {
    if (place.thumbnail) {
      const img = new Image(width, height);
      img.alt = '';
      img.src = window.hanarabongPocket?.media[place.thumbnail] || place.thumbnail;
      return img;
    }
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    canvas.setAttribute('aria-hidden', 'true');
    draw(canvas, place, initialAngle);
    return canvas;
  }

  function drawRecommendations() {
    const list = document.createDocumentFragment();
    for (const p of recommendations) {
      const item=document.createElement('a');
      item.href='#explore/'+p.id;
      item.innerHTML='<span><strong></strong><small></small></span><svg class="icon" aria-hidden="true"><use href="#chevron"/></svg>';
      item.prepend(placeThumbnail(p,160,116));
      item.querySelector('strong').textContent=p.name;
      item.querySelector('small').textContent=p.area;
      list.append(item);
    }
    index.replaceChildren(list);
    markCurrentPlace();
  }

  function shuffled(items) {
    const copy = [...items];
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }

  refresh.addEventListener('click', async () => {
    if (refresh.getAttribute('aria-disabled') === 'true') return;
    refresh.setAttribute('aria-disabled', 'true');
    index.setAttribute('aria-busy', 'true');
    try {
      const unseen = shuffled(places.filter(p => !recommendations.includes(p)));
      const next = unseen.concat(shuffled(recommendations)).slice(0, recommendationCount);
      if (next.length > 1 && next[0] === recommendations[0]) next.push(next.shift());
      if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
        const spin = refresh.querySelector('svg').animate(
          [{transform: 'rotate(0deg)'}, {transform: 'rotate(360deg)'}],
          {duration: 420, easing: 'ease-in-out'}
        );
        await spin.finished;
      }
      recommendations = next;
      drawRecommendations();
      document.querySelector('#atlas-refresh-status').textContent =
        '추천 장소를 새로 골랐어요. ' + next.map(p => p.name).join(', ');
    } finally {
      index.removeAttribute('aria-busy');
      refresh.removeAttribute('aria-disabled');
    }
  });

  function init() {
    drawRecommendations();
    refresh.hidden = places.length < 2;
    for (const p of places) {
      const pin=document.createElement('a');
      pin.href='#explore/'+p.id;
      pin.className='atlas-pin pin-'+p.id;
      pin.style.setProperty('--map-x', ((p.position[0] - 126.07) / .97 * 100) + '%');
      pin.style.setProperty('--map-y', ((33.615 - p.position[1]) / .52 * 100) + '%');
      pin.innerHTML='<span class="pin-dot" aria-hidden="true"></span><span class="pin-flag"><span></span></span>';
      pin.querySelector('.pin-flag span').textContent=p.name;
      pin.querySelector('.pin-flag').prepend(placeThumbnail(p,104,78));
      spots.append(pin);
    }
  }
  function turn(diff) { yaw+=diff; draw(model,selected,yaw); }
  detail.querySelectorAll('[data-turn]').forEach(b=>b.addEventListener('click',()=>turn(Number(b.dataset.turn)*Math.PI/6)));
  model.addEventListener('pointerdown', e=>{
    if (!e.isPrimary || e.button!==0) return;
    drag={id:e.pointerId,x:e.clientX};
    model.setPointerCapture(e.pointerId);
  });
  model.addEventListener('pointermove', e=>{
    if (!drag || drag.id!==e.pointerId) return;
    turn((e.clientX-drag.x)*.012); drag.x=e.clientX;
  });
  model.addEventListener('lostpointercapture', ()=>{drag=null;});
  function closeScene() {
    const frame = detail.querySelector('iframe');
    if (frame) frame.remove();
    detail.classList.remove('has-pocket-city');
  }

  function showPlace(id, enteringChapter) {
    if (!index.children.length) init();
    selected=places.find(p=>p.id===id);
    const open=Boolean(selected);
    document.querySelector('#atlas-title').textContent=selected?.name || '제주 둘러보기';
    intro.textContent=selected?.intro || (open ? selected.area+' · 미니어처를 좌우로 돌려보세요.' : mapIntro);
    placeLink.hidden=!selected?.source;
    if (selected?.source) placeLink.href=selected.source;
    map.hidden=open; detail.hidden=!open;
    updateArrival(enteringChapter && !open);
    markCurrentPlace();
    document.querySelector('.atlas-credit').hidden = Boolean(selected?.scene);
    document.querySelector('#atlas-figure-caption').textContent=open?'미니어처 스케치 · 형태와 배치는 단순화했어요.':'제주도 지형도';
    closeScene();
    if (selected) {
      yaw=initialAngle;
      if (selected.scene) {
        const frame = document.createElement('iframe');
        frame.title = selected.name + ' 포켓시티';
        frame.src = window.hanarabongPocket?.media[selected.scene] || selected.scene;
        detail.classList.add('has-pocket-city');
        detail.append(frame);
      } else {
        model.setAttribute('aria-label',selected.name+' 미니어처');
        draw(model,selected,yaw);
      }
    }
    return selected?.name;
  }
  return {showPlace, closeScene};
})();
