import {W,H,plates,eggPlate,home,rivals,painter,drawLesson,drawReceipt} from './art.js';

const $=id=>document.getElementById(id);
const board=$('board'), draw=painter(board), modal=$('modal'), content=$('modal-body');
const leaveDialog=$('leave-dialog');
const siteMenu=$('chapter-nav'), menuButton=$('chapter-toggle');
const music=$('table-music'), musicVolume=$('music-volume'), musicMute=$('music-mute');
const names={egg:'독새기',garlic:'마농',fish:'괴기',tofu:'둠비',kimchi:'짐치',potato:'지슬',snail:'보말',all:'몬딱'};
const gloss={egg:'달걀',garlic:'마늘',fish:'생선',tofu:'두부',kimchi:'김치',potato:'감자',snail:'고둥',all:'모두'};
const menus=[['egg','garlic','fish','tofu'],['egg','kimchi','potato','snail']];
const gripHint='반찬을 꾹 누르고 초록 원에 체크가 뜨면 손을 떼세요.';
const contestSlots=new Set([4,8]); // Each order lasts 3.5 seconds.
const voiceClips=new Map();
let activeVoice=null, voiceRequest=0;
function read(key){try{return localStorage.getItem('ds-'+key)}catch{return null}}
function save(key,value){try{localStorage.setItem('ds-'+key,value)}catch{/* Guest play remains available. */}}
const randomId=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
const player=read('player')||randomId;
save('player',player);
const nicknames=['귤밭고양이','바닷가보말','동백토끼','오름참새','돌담고양이','귤빛해녀','노을갈매기','한라산노루','마농한쪽','지슬대장','보말친구','바람돌이','독새기달인','밥상노루','감귤오리','바당거북이'];
function randomName(current){
  const choices=nicknames.filter(name=>name!==current);
  return choices[Math.floor(Math.random()*choices.length)];
}
const nickname=$('nickname');
let pickedName='', pickedTag='';
let nameShake;
function nicknameProblem(value){
  const name=value.trim();
  if(!name)return '닉네임 입력하세요.';
  if(/[\p{C}\p{Z}]/u.test(name.replaceAll(' ','')))return '보이지 않는 문자를 지우고 다시 입력하세요.';
  return '';
}
function setNicknameError(message='', submitted=false){
  nameShake?.cancel();
  nickname.setAttribute('aria-invalid',String(Boolean(message)));
  const error=$('nickname-error');
  if(error.textContent!==message)error.textContent=message;
  if(!submitted||screen!=='lobby')return;
  nickname.focus();
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
    nameShake=nickname.closest('.name-row').animate(
      [0,-3,3,-2,0].map(x=>({transform:'translateX('+x+'px)'})),
      {duration:240,easing:'ease-in-out'}
    );
  }
}
function showTag(name,tag){
  pickedName=name;pickedTag=tag;
  nickname.style.setProperty('--name-length',String(name.length));
  $('name-tag').textContent=tag?'#'+tag:'';
  $('name-tag').hidden=!tag;
}
function drawName(){
  nickname.value=randomName(nickname.value.trim());
  const number=crypto.getRandomValues(new Uint32Array(1))[0]%10000;
  showTag(nickname.value,String(number).padStart(4,'0'));
  setNicknameError();
}
let sound=read('sound')!=='off', audioCtx, frameTime=performance.now(), accumulator=0;
const savedVolume=Number(read('music-volume'));
let lastMusicVolume=Number.isInteger(savedVolume)&&savedVolume>0&&savedVolume<=100?savedVolume:musicVolume.valueAsNumber;
let musicGain;
musicVolume.value=read('music-muted')==='on'?0:lastMusicVolume;
let pointer=null, keyboardHeld=false, selected=0, session=null, orderList=[];
let screen='lobby', roundScreen='lobby', countdownLeft=0;
let rankPeriod=null, rankPage=1, rankRequest=0, pendingScore=null;
let s, random, messageUntil=0;
const point=(x,y)=>({x,y});
const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const mix=(a,b,u)=>a+(b-a)*u;
const lerp=(a,b,u)=>point(mix(a.x,b.x,u),mix(a.y,b.y,u));
const rest=()=>point(380,411);
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
function generator(day){
  let n=Number(day.replaceAll('-',''))||1;
  return ()=>{n=(Math.imul(1664525,n)+1013904223)>>>0;return n/4294967296};
}
function koreanDay(){return new Date(Date.now()+9*3600000).toISOString().slice(0,10)}
function shuffled(items){
  const result=[...items];
  for(let i=result.length-1;i>0;i--){
    const j=Math.floor(random()*(i+1));
    [result[i],result[j]]=[result[j],result[i]];
  }
  return result;
}
function serveMenu(menu){
  const foods=[];
  for(const [i,kind] of shuffled(menu).entries()){
    const plate=plates[i];
    for(const sign of [-1,1]){
      const x=plate.x+sign*(25+random()*7),y=plate.y-sign*(10+random()*7);
      foods.push({kind,x,y,startX:x,startY:y,plate,size:kind==='garlic'?.74:.86,angle:random()*.5-.25,
        vx:0,vy:0,stealUntil:0,available:0,rim:false});
    }
  }
  return foods;
}
function showWords(menu){
  const items=[...menu,'all'].map(kind=>{
    const word=document.createElement('span');
    word.append(names[kind]+' ');
    const meaning=document.createElement('small');meaning.textContent=gloss[kind];word.append(meaning);
    return word;
  });
  $('menu-words').replaceChildren(...items);
}
function prepare(day){
  random=generator(day);
  const [foods,secondCourse]=menus.map(serveMenu);
  const first=shuffled(menus[0].slice(1)),second=shuffled(menus[1].slice(1));
  // Slots 4 and 8 call the egg contest, then use this slot's regular order.
  orderList=['egg',...first,first[0],...second,second[0],'egg'];
  showWords(menus[0]);
  for(const badge of document.querySelectorAll('.rival-seat.won')){
    badge.classList.remove('won');
  }
  $('order-caption').hidden=true;
  s={phase:'ready',time:0,foods,secondCourse,order:'egg',orderIndex:-1,tip:rest(),aim:null,holding:false,open:true,
    recovery:0,from:rest(),moves:[],score:0,combo:0,longest:0,steals:0,effects:[],
    lastEgg:null,grace:null,touchGrip:false,winner:null,flight:null,
    bots:rivals.map((r,i)=>({tip:point(r.restX,r.restY),mark:point(r.restX,r.restY),mode:'rest',
      at:1.15+i*.28,open:true,warn:false,from:point(r.restX,r.restY),food:null}))};
}
function soundState(){
  $('sound').querySelector('span').textContent=sound?'소리 켜짐':'소리 꺼짐';
  $('sound').setAttribute('aria-pressed',String(sound));
  syncMusic();
}
function gameInView(){
  return screen==='game'&&!document.hidden&&!modal.open&&!leaveDialog.open&&siteMenu.hidden;
}
function syncMusic(){
  const level=musicVolume.valueAsNumber;
  const label=sound?level+'%':'꺼짐';
  musicVolume.disabled=musicMute.disabled=!sound;
  musicVolume.setAttribute('aria-valuetext',label);
  musicVolume.style.setProperty('--level',sound?level+'%':'0%');
  $('music-level').textContent=label;
  musicMute.setAttribute('aria-pressed',String(!sound||level===0));
  musicMute.title=!sound?'전체 소리 꺼짐':level===0?'배경음악 음소거 해제':'배경음악 음소거';
  if(!sound||level===0||s.phase!=='play'||!gameInView()){
    music.pause();return;
  }
  if(musicGain)musicGain.gain.value=level/100;
  else music.volume=level/100;
  if(music.paused)music.play().catch(error=>{
    if(error.name==='NotAllowedError'&&gameInView()&&sound&&musicVolume.valueAsNumber>0)
      feedback('배경음악을 들으려면 음량을 한 번 조절해 주세요.',3);
  });
}
function setMusicVolume(level){
  musicVolume.value=level;
  if(level>0){
    lastMusicVolume=level;save('music-volume',String(level));unlockSound();
  }
  save('music-muted',level===0?'on':'off');
  syncMusic();
}
musicVolume.addEventListener('input',()=>setMusicVolume(musicVolume.valueAsNumber));
musicMute.onclick=()=>setMusicVolume(musicVolume.valueAsNumber===0?lastMusicVolume:0);
function stopVoice(){
  voiceRequest++;
  if(activeVoice){activeVoice.stop();activeVoice=null}
}
async function say(key){
  stopVoice();
  if(!sound||!audioCtx)return;
  const request=voiceRequest;
  if(!voiceClips.has(key)){
    const load=fetch('doksaegi/'+key+'.wav').then(response=>{
      if(!response.ok)throw Error('음성을 읽을 수 없어요.');
      return response.arrayBuffer();
    }).then(bytes=>audioCtx.decodeAudioData(bytes));
    voiceClips.set(key,load);
  }
  try{
    const clip=await voiceClips.get(key);
    if(request!==voiceRequest)return;
    const source=audioCtx.createBufferSource();
    source.buffer=clip;source.connect(audioCtx.destination);activeVoice=source;
    source.onended=()=>{if(activeVoice===source)activeVoice=null};
    source.start();
  }catch{voiceClips.delete(key)}
}
function tone(freq,delay=0,length=.09){
  if(!sound||!audioCtx)return;
  const t=audioCtx.currentTime+delay, osc=audioCtx.createOscillator(), gain=audioCtx.createGain();
  osc.type='sine';osc.frequency.setValueAtTime(freq,t);gain.gain.setValueAtTime(.0001,t);
  gain.gain.exponentialRampToValueAtTime(.11,t+.008);gain.gain.exponentialRampToValueAtTime(.0001,t+length);
  osc.connect(gain);gain.connect(audioCtx.destination);osc.start(t);osc.stop(t+length);
}
function unlockSound(){
  if(!sound)return;
  try{
    const Context=window.AudioContext||window.webkitAudioContext;
    audioCtx??=new Context();
    if(audioCtx.state!=='running')audioCtx.resume().catch(()=>{});
    if(!musicGain){
      const gain=audioCtx.createGain();
      audioCtx.createMediaElementSource(music).connect(gain).connect(audioCtx.destination);
      musicGain=gain;music.volume=1;
    }
  }catch{/* Native media playback and captions remain available. */}
}
function feedback(text,duration=1.4){
  $('feedback').textContent=text;messageUntil=s.time+duration;
}
function announceOrder(){
  $('order').textContent=s.lastEgg?'마지막 독새기!':names[s.order]+'!';
  $('caption-word').textContent=$('order').textContent;
  $('caption-meaning').textContent=s.lastEgg?'가운데 한 알':s.order==='all'?'아무 반찬이나 집으세요':gloss[s.order];
  $('order-caption').hidden=false;
  if(s.lastEgg)feedback('독새기 하나 남았어요!',3.5);
  else if(s.order==='all')feedback('마지막 5초! 아무 반찬이나 집으세요.',5);
  else feedback('이번 반찬은 '+gloss[s.order]+'!');
  say(s.order);
}
function hud(){
  const fields={score:s.score.toLocaleString('ko-KR'),combo:String(s.combo),seconds:String(Math.max(0,Math.ceil(40-s.time)))};
  for(const [id,value] of Object.entries(fields)){
    const el=$(id);
    if(el.textContent!==value)el.textContent=value;
  }
  $('time-fill').style.transform='scaleX('+Math.max(0,1-s.time/40)+')';
  $('time-fill').style.background=s.time>=35?'#bc6038':'';
}
function effect(p,text,color){s.effects.push({x:clamp(p.x,57,W-57),y:p.y,text,color,born:s.time})}
function record(move){
  s.moves.push(move);
  if(move==='miss'){s.combo=0;hud();return}
  s.combo++;s.longest=Math.max(s.longest,s.combo);
  const gain=Math.min(200,50+s.combo*50)+(move==='steal'?100:0);
  if(move==='steal')s.steals++;
  s.score+=gain;hud();return gain;
}
function activeFoods(){return s.lastEgg?[s.lastEgg]:s.foods}
function available(){return activeFoods().filter(f=>f.available<=s.time)}
function rememberOrder(){
  if(s.holding&&!s.grace){
    s.grace={until:s.time+.3,foods:available().filter(f=>s.order==='all'||f.kind===s.order)};
  }
}
function graceFoods(){
  if(!s.grace||s.time>s.grace.until)return [];
  return s.grace.foods.filter(f=>f.available<=s.time);
}
function gripFoods(){
  const foods=available();
  for(const f of graceFoods())if(!foods.includes(f))foods.push(f);
  return foods;
}
function contactAtTip(){
  let food=null, distance=Infinity;
  // When a platter is replaced, both courses can occupy the same spot for
  // 300 ms. Finish the grip on the old serving if it is still within reach.
  for(const candidate of graceFoods()){
    if(dist(candidate,s.tip)<=29*candidate.size+4)return {food:candidate,catchable:true,edge:true};
  }
  for(const candidate of available()){
    const d=dist(candidate,s.tip);
    if(d<distance){food=candidate;distance=d}
  }
  return {food, catchable:food!==null&&distance<=29*food.size+4,
    edge:food!==null&&distance<=46*food.size+4};
}
function resetRivals(){
  s.bots.forEach((b,i)=>{
    const r=rivals[i];
    b.tip=point(r.restX,r.restY);b.mode='rest';b.warn=false;b.open=true;b.food=null;
    b.at=s.time+.16+i*.13;
  });
}
function startContest(){
  s.lastEgg={kind:'egg',plate:eggPlate,x:eggPlate.x,y:eggPlate.y,angle:-.18,size:1.04,
    vx:0,vy:0,stealUntil:0,available:0,rim:false,bumpedAt:null};
  s.order='egg';resetRivals();
  // The first cousin bumps the egg, the next follows it. Swap their seats
  // for the second contest so the player has to read the new direction.
  const leader=s.orderIndex===4?0:1;
  s.bots.forEach((b,i)=>{b.at=s.time+.16+((i-leader+3)%3)*.24});
}
function clearContest(){
  // A grip already reaching for the vanished egg must not become a miss.
  if(s.holding)cancelGrip();
  s.lastEgg=null;
  resetRivals();
}
function settleContest(){
  clearContest();
  s.order=orderList[s.orderIndex];
  announceOrder();
}
function pushFood(f,source,force,byBot){
  const d=Math.max(1,dist(f,source));
  f.vx=(f.x-source.x)/d*force;f.vy=(f.y-source.y)/d*force;
  if(byBot)f.stealUntil=s.time+1.15;
  f.rim=true;
}
function takeFood(f){
  f.available=s.time+1.15;f.x=f.startX;f.y=f.startY;f.vx=f.vy=f.stealUntil=0;f.rim=false;
}
function moveFoods(dt){
  for(const f of available()){
    const speed=Math.hypot(f.vx,f.vy);
    if(speed<2){f.vx=f.vy=0;continue}
    f.x+=f.vx*dt;f.y+=f.vy*dt;f.angle+=f.vx*dt*.008;
    // The raised rim deflects a rolling morsel along its own platter.
    const dx=(f.x-f.plate.x)/(f.plate.rx-20),dy=(f.y-f.plate.y)/(f.plate.ry-18);
    if(f.rim && dx*dx+dy*dy>1){
      const nx=dx/(f.plate.rx-20),ny=dy/(f.plate.ry-18),dot=(f.vx*nx+f.vy*ny)/(nx*nx+ny*ny);
      if(dot>0){f.vx-=1.6*dot*nx;f.vy-=1.6*dot*ny;f.rim=false}
    }
    f.vx*=Math.exp(-2.8*dt);f.vy*=Math.exp(-2.8*dt);
    if(f.x<97||f.x>660){f.vx*=-.6;f.x=clamp(f.x,97,660)}
    if(f.y<87||f.y>438){f.vy*=-.6;f.y=clamp(f.y,87,438)}
  }
}
function beginBot(bot,r,i){
  let options=available().filter(f=>s.order==='all'||f.kind===s.order);
  if(!s.lastEgg && i===0 && random()<.16)options=available();
  if(!options.length){bot.at=s.time+.12;return}
  options.sort((a,b)=>dist(a,r)-dist(b,r));
  const target=i===1?options.at(-1):options[0];
  bot.food=target;bot.from=point(r.restX,r.restY);bot.mark=point(target.x,target.y);
  bot.mode='warn';bot.warn=true;bot.open=true;
  const warningTime=s.lastEgg ? .34 : [.38,.46,.54][i]*rivalPace();
  bot.at=s.time+warningTime;
}
function rivalPace(){return 1-.43*Math.min(1,s.time/35)}
function celebrateCatch(f,i){
  if(s.winner)$('seat-'+s.winner.index).classList.remove('won');
  s.winner={index:i,until:s.time+.85};
  $('seat-'+i).classList.add('won');
  s.flight={snack:{...f},to:rivals[i],start:s.time};
  settleContest();
}
function updateBots(){
  s.bots.forEach((b,i)=>{
    const r=rivals[i],idle=point(r.restX,r.restY);
    if(b.mode==='rest'){
      b.tip=idle;if(s.time>=b.at)beginBot(b,r,i);return;
    }
    if(b.mode==='warn'){
      if(s.lastEgg)b.mark=point(s.lastEgg.x,s.lastEgg.y);
      b.tip=lerp(idle,b.mark,.12);
      if(s.time>=b.at){
        b.mode='reach';b.from=b.tip;b.duration=.30*rivalPace();b.at=s.time+b.duration;b.warn=false;
      }
      return;
    }
    if(b.mode==='reach'){
      if(s.lastEgg)b.mark=point(s.lastEgg.x,s.lastEgg.y);
      b.tip=lerp(b.from,b.mark,clamp(1-(b.at-s.time)/b.duration,0,1));
      if(s.time<b.at)return;
      const f=b.food;
      if(f===s.lastEgg){
        if(f.bumpedAt===null){
          pushFood(f,r,220,true);f.bumpedAt=s.time;effect(f,'툭!','#926334');
          // Give the others a brief visible chase, not a frozen wait on the egg.
          for(const other of s.bots){
            if(other!==b && other.mode==='reach'){
              other.from={...other.tip};other.duration=.54;other.at=s.time+.54;
            }
          }
        }else if(s.time>=f.bumpedAt+.5){
          celebrateCatch(f,i);return;
        }else{
          b.from={...b.tip};b.duration=f.bumpedAt+.52-s.time;b.at=s.time+b.duration;return;
        }
      }else if(f.available<=s.time && dist(f,b.mark)<41){
        const contested=s.bots.some(other=>other!==b && other.food===f && ['reach','warn'].includes(other.mode));
        const shoveChance=contested ? .48 : [.13,.34,.13][i];
        if(random()<shoveChance){
          pushFood(f,r,185+random()*80,true);effect(f,'툭!','#926334');
        }else{
          effect(f,'쏙!','#726447');
          takeFood(f);
        }
      }
      b.open=false;b.from=b.tip;b.mode='return';b.duration=.32*rivalPace();b.at=s.time+b.duration;return;
    }
    b.tip=lerp(b.from,idle,clamp(1-(b.at-s.time)/b.duration,0,1));
    if(s.time>=b.at){b.mode='rest';b.open=true;b.at=s.time+([.76,.92,1.08][i]+random()*.32)*rivalPace()}
  });
}
function release(){
  if(!s.holding||s.phase!=='play')return;
  const {food:f,catchable,edge}=contactAtTip();
  const priorHit=graceFoods().includes(f);
  const contestEgg=Boolean(f)&&f===s.lastEgg;
  s.holding=false;s.open=false;s.recovery=.26;s.from={...s.tip};
  s.grace=null;
  if(catchable){
    if(s.order==='all'||(s.lastEgg?contestEgg:f.kind===s.order)||priorHit){
      const stolen=f.stealUntil>s.time && Math.hypot(f.vx,f.vy)>8;
      const gain=record(stolen?'steal':'hit');
      effect(f,(stolen?'가로채기 ':'')+'+'+gain,'#236147');
      if(contestEgg)settleContest();
      feedback((stolen?'가로채기! ':'')+names[f.kind]+' +'+gain+'점');tone(stolen?740:570);tone(880,.065);
    }else{
      record('miss');effect(f,'앗!','#ac4e3a');feedback('그건 '+names[f.kind]+'! 이번엔 '+names[s.order]+'!');tone(180);
    }
    if(!contestEgg)takeFood(f);
  }else if(edge){
    pushFood(f,home,235,false);effect(f,'데굴!','#99652b');feedback('반찬이 굴러가요! 젓가락으로 따라가 보세요.');tone(290);
  }else{
    record('miss');effect(s.tip,'헛손질','#8a594a');
    feedback('조금 더 꾹! 원이 작아지면 손을 떼세요.');tone(170);
  }
}
function beginHold(touch=false){
  if(s.phase!=='play'||s.holding||s.recovery>0||!s.aim)return false;
  s.gripDistance=Math.max(1,dist(s.tip,s.aim));
  s.holding=true;s.open=true;s.grace=null;s.touchGrip=touch;return true;
}
function step(dt){
  s.time=Math.min(40,s.time+dt);
  if(s.time>=40){finish();return}
  const idx=s.time>=35?10:Math.floor(s.time/3.5);
  if(idx!==s.orderIndex){
    if(s.lastEgg)clearContest();
    else rememberOrder();
    s.orderIndex=idx;
    if(idx===5){
      s.foods=s.secondCourse;showWords(menus[1]);resetRivals();selected=0;
    }
    if(contestSlots.has(idx))startContest();
    else s.order=idx===10?'all':orderList[idx];
    announceOrder();
  }
  moveFoods(dt);updateBots();
  if(s.winner&&s.time>=s.winner.until){
    $('seat-'+s.winner.index).classList.remove('won');s.winner=null;
  }
  if(s.flight&&s.time>=s.flight.start+.42)s.flight=null;
  if(s.holding){
    const d=dist(s.tip,s.aim);if(d>.01)s.tip=lerp(s.tip,s.aim,Math.min(1,dt*650/d));
  }else if(s.recovery>0){
    s.recovery=Math.max(0,s.recovery-dt);
    s.tip=lerp(s.from,rest(),1-s.recovery/.26);if(s.recovery===0)s.open=true;
  }
  if(s.time>=messageUntil){$('feedback').textContent=gripHint;messageUntil=Infinity}
  s.effects=s.effects.filter(e=>s.time-e.born<1);hud();
}
let lastPaint='';
function paint(){
  const key=[s.phase,s.time,board.width,board.height,document.fonts.status].join('/');
  if(key===lastPaint)return;
  draw({...s,foods:gripFoods(),canGrab:s.holding&&contactAtTip().catchable});
  lastPaint=key;
}
function frame(now){
  const elapsed=Math.max(0,now-frameTime)/1000;frameTime=now;
  if(gameInView()){
    if(s.phase==='countdown'){
      countdownLeft=Math.max(0,countdownLeft-elapsed);
      if(countdownLeft===0){
        $('countdown').hidden=true;
        s.phase='play';s.orderIndex=0;announceOrder();syncMusic();
      }else{
        const count=String(Math.ceil(countdownLeft));
        if($('count').textContent!==count)$('count').textContent=count;
      }
    }else if(s.phase==='play'){
      accumulator+=elapsed;
      while(accumulator>=1/60 && s.phase==='play'){accumulator-=1/60;step(1/60)}
    }
    if(screen==='game')paint();
  }
  requestAnimationFrame(frame);
}
function pointerAim(e){
  const r=board.getBoundingClientRect();
  return point(clamp((e.clientX-r.left)/r.width*W,0,W),clamp((e.clientY-r.top)/r.height*H,0,H));
}
board.addEventListener('pointerdown',e=>{
  if(e.button!==0||pointer!==null||s.phase!=='play'||keyboardHeld)return;
  e.preventDefault();board.focus({preventScroll:true});s.aim=pointerAim(e);
  if(beginHold(e.pointerType==='touch')){pointer=e.pointerId;board.setPointerCapture(pointer)}
});
board.addEventListener('pointermove',e=>{
  if(s.phase==='play'&&!keyboardHeld && (e.pointerType==='mouse'&&pointer===null||e.pointerId===pointer))s.aim=pointerAim(e);
});
board.addEventListener('pointerup',e=>{if(e.pointerId===pointer){s.aim=pointerAim(e);release();pointer=null}});
function cancelGrip(){
  s.holding=false;s.open=true;s.recovery=0;s.grace=null;s.tip=rest();pointer=null;keyboardHeld=false;
}
board.addEventListener('pointercancel',e=>{if(e.pointerId===pointer)cancelGrip()});
function selectFood(delta){
  const items=available().sort((a,b)=>a.x-b.x);
  if(!items.length)return;
  selected=(selected+delta+items.length)%items.length;
  s.aim=point(items[selected].x,items[selected].y);
}
board.addEventListener('keydown',e=>{
  if(s.phase!=='play'||pointer!==null)return;
  if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();selectFood(e.key==='ArrowLeft'?-1:1)}
  if(e.code==='Space'){e.preventDefault();if(!e.repeat){if(!s.aim)selectFood(0);keyboardHeld=beginHold()}}
});
board.addEventListener('keyup',e=>{if(e.code==='Space'&&keyboardHeld){e.preventDefault();release();keyboardHeld=false}});
board.addEventListener('blur',()=>{if(keyboardHeld)cancelGrip()});
async function api(action,data){
  const options={headers:{'X-Table-Player':player},signal:AbortSignal.timeout(5500)};
  if(action==='finish')options.keepalive=true;
  if(data){options.method='POST';options.headers['Content-Type']='application/json';options.body=JSON.stringify(data)}
  const res=await fetch('/api/table/'+action,options);
  if(!res.ok){
    const detail=await res.json().catch(()=>({}));
    throw Object.assign(Error(detail.error||String(res.status)),{status:res.status});
  }
  return res.json();
}
function showScreen(next){
  screen=next;
  if(next!=='game')music.pause();
  setSiteMenu(false);
  for(const id of ['lobby','game','result','ranking'])$(id).hidden=id!==next;
  $('ranks').hidden=next==='ranking';
  window.scrollTo(0,0);
}
function setStarting(busy){
  for(const id of ['nickname','random-name','start','help','replay','rename'])$(id).disabled=busy;
  $('start').textContent=busy?'밥상 차리는 중…':'밥상에 앉기';
  $('replay').textContent=busy?'밥상 차리는 중…':'한 판 더';
}
async function start(){
  if(screen==='ranking'||!['ready','done'].includes(s.phase))return;
  const name=nickname.value.trim(), problem=nicknameProblem(name);
  if(problem){setNicknameError(problem,true);return}
  setNicknameError();unlockSound();nickname.value=name;
  if(sound&&musicVolume.valueAsNumber>0)music.preload='auto';
  music.currentTime=0;
  if(name!==pickedName)showTag('','');
  const proposedTag=pickedTag;
  s.phase='loading';setStarting(true);
  try{
    session=await api('start',{name,tag:pickedTag||null});
    if(pickedTag)showTag(name,session.name.slice(-4));
  }catch(error){
    session=null;
    if(error.status===400){
      s.phase='ready';setStarting(false);roundScreen='lobby';
      if(screen==='ranking')updateReturnLabel();else showScreen('lobby');
      setNicknameError(error.message,true);return;
    }
  }
  $('connection').hidden=!!session;
  $('connection').textContent=session?'':'서버에 연결할 수 없어 연습판으로 시작해요.';
  prepare(session?.day||koreanDay());
  s.displayName=session?.name||(pickedTag?name+'#'+pickedTag:name);
  s.phase='countdown';countdownLeft=3;accumulator=0;selected=0;cancelGrip();
  $('order').textContent='젓가락 준비!';$('count').textContent='3';$('countdown').hidden=false;
  $('feedback').textContent=proposedTag!==pickedTag?'별명 번호를 새로 받았어요. '+s.displayName:gripHint;
  hud();setStarting(false);
  roundScreen='game';
  window.addEventListener('beforeunload',warnBeforeUnload);
  if(screen==='ranking'){updateReturnLabel();loadRanks(1,true)}
  else{
    enterRoundHistory();
    showScreen('game');
    if(document.hidden)pauseGame();else resume();
  }
}
function suspend(){
  if(s.phase==='play')cancelGrip();
  stopVoice();music.pause();
}
function pauseGame(){
  if(screen!=='game'||modal.open||leaveDialog.open)return;
  suspend();showDialog('잠깐 쉬는 중');
  actions([['이어서 하기',closeDialog],['놀이 방법',help]]);
}
function resume(focusBoard=true){
  if(screen!=='game'||modal.open||leaveDialog.open||!siteMenu.hidden)return;
  frameTime=performance.now();
  if(document.hidden){pauseGame();return}
  if(s.phase==='play'){say(s.order);syncMusic()}
  if(focusBoard)board.focus({preventScroll:true});
}
function setSiteMenu(open){
  if(siteMenu.hidden===!open)return;
  siteMenu.hidden=!open;menuButton.setAttribute('aria-expanded',String(open));
  if(screen!=='game')return;
  if(open)suspend();else resume(false);
}
menuButton.onclick=()=>setSiteMenu(siteMenu.hidden);
siteMenu.addEventListener('click',e=>{if(e.target.closest('a'))setSiteMenu(false)});
function closeMenuOutside(e){
  if(!siteMenu.hidden&&!siteMenu.contains(e.target)&&!menuButton.contains(e.target))setSiteMenu(false);
}
document.addEventListener('pointerdown',closeMenuOutside);
document.addEventListener('focusin',closeMenuOutside);
function showDialog(title){
  modal.classList.remove('guide');
  content.replaceChildren();const h=document.createElement('h2');h.id='modal-title';h.textContent=title;content.append(h);
  if(!modal.open)modal.showModal();
}
function closeDialog(){
  if(modal.open)modal.close();
  resume();
}
function actions(items){
  const box=document.createElement('div');box.className='dialog-actions';
  items.forEach(([label,fn],i)=>{const b=document.createElement('button');b.className=i===0?'primary':'secondary';b.textContent=label;b.onclick=fn;box.append(b)});
  content.append(box);
}
const lessons=[
  {title:'할망이 부른 반찬 찾기',text:'“독새기!” 하면 달걀을 찾아요. 밥상 위 자막에 반찬 이름과 뜻이 함께 나와요.',
    note:'새 반찬이 올라오면 밥상 아래 낱말도 바뀌어요.',alt:'달걀과 마늘 접시 가운데 독새기 자막이 달걀을 가리키는 그림'},
  {title:'꾹 눌렀다 손 떼기',text:'반찬을 꾹 누르면 큰 주황색 원이 줄어들어요. 작은 초록색 원에 체크가 뜨면 손을 떼세요.',
    note:'연달아 집으면 100점, 150점, 세 번째부터는 200점이에요. 빗나가거나 다른 반찬을 집으면 처음부터 세요.',
    keys:'키보드는 좌우 방향키로 고르고 스페이스바를 눌렀다 떼세요.',alt:'젓가락 끝의 큰 주황색 테두리와 반찬에 닿았을 때 뜨는 작은 초록색 체크 원을 나란히 보여 주는 그림'},
  {title:'마지막 독새기 가로채기',text:'한 판에 두 번, 가운데 접시에 독새기 한 알이 나와요. 사촌보다 먼저 집어 보세요.',
    note:'사촌이 밀어서 굴러가는 반찬을 가로채면 100점을 더 받아요.',alt:'사촌 젓가락에 밀린 독새기가 굴러가고 내 젓가락이 그 앞에서 기다리는 그림'},
  {title:'“몬딱!” 하면 아무 반찬이나',text:'마지막 5초예요. “몬딱!”은 모두라는 뜻이에요. 가까운 반찬부터 집어 보세요.',
    note:'시간이 다 되면 이번 판 점수를 볼 수 있어요.',alt:'몬딱 자막 아래 달걀, 김치, 감자, 고둥 네 접시가 모두 펼쳐진 그림'}
];
function help(){
  if(s.phase==='loading')return;
  if(screen==='game')suspend();
  showDialog('놀이 방법');modal.classList.add('guide');
  content.append($('guide-template').content.cloneNode(true));
  let page=0;
  const picture=$('guide-picture'), prev=$('guide-prev'), next=$('guide-next');
  function showPage(){
    const lesson=lessons[page];
    $('guide-title').textContent=lesson.title;$('guide-count').textContent=(page+1)+' / '+lessons.length;
    $('guide-text').textContent=lesson.text;$('guide-note').textContent=lesson.note;
    if(lesson.keys){
      const keys=document.createElement('small');keys.textContent=lesson.keys;$('guide-note').append(keys);
    }
    picture.setAttribute('aria-label',lesson.alt);drawLesson(picture,page);
    prev.disabled=page===0;
    next.textContent=page<lessons.length-1?'다음':screen==='game'?'이어서 하기':'입장 화면으로';
    if(prev.disabled&&document.activeElement===prev)next.focus();
    modal.scrollTop=0;
  }
  prev.onclick=()=>{page--;showPage()};
  next.onclick=()=>{if(page===lessons.length-1)closeDialog();else{page++;showPage()}};
  $('guide-close').onclick=closeDialog;showPage();next.focus({preventScroll:true});
  document.fonts.ready.then(()=>{if(picture.isConnected)drawLesson(picture,page)});
}
const formatScore=n=>n.toLocaleString('ko-KR');
function rankRow(record){
  const tr=document.createElement('tr');
  tr.insertCell().textContent=record.rank+'위';
  const name=tr.insertCell();name.textContent=record.name;
  if(record.mine){
    tr.className='mine';
    const mine=document.createElement('span');mine.className='mine-label';mine.textContent='나';name.append(mine);
  }
  const score=tr.insertCell(), unit=document.createElement('small');unit.textContent='점';
  score.append(formatScore(record.score),unit);return tr;
}
async function loadRanks(page,reset=false){
  const request=++rankRequest, period=rankPeriod;
  const status=$('rank-status'), retry=$('rank-retry');
  $('rank-prev').disabled=true;$('rank-next').disabled=true;
  retry.hidden=true;status.textContent='순위를 불러오는 중…';
  if(reset){
    $('rank-rows').replaceChildren();$('rank-mine').hidden=true;$('player-count').textContent='';
    $('rank-pages').hidden=true;
  }
  try{
    if(pendingScore)await pendingScore;
    if(request!==rankRequest)return;
    const query=new URLSearchParams({period,page:String(page)});
    if(session&&s.displayName)query.set('name',s.displayName);
    const data=await api('board?'+query);
    if(request!==rankRequest)return;
    rankPage=data.page;
    $('rank-rows').replaceChildren(...data.rows.map(rankRow));
    const pinned=data.me&&!data.rows.some(row=>row.mine);
    $('rank-mine').hidden=!pinned;
    if(pinned)$('rank-mine').textContent='내 순위 '+data.me.rank+'위 · '+data.me.name+' · '+formatScore(data.me.score)+'점';
    $('player-count').textContent='별명 '+formatScore(data.players)+'개';
    $('rank-page-number').textContent=rankPage+' / '+data.totalPages;
    $('rank-pages').hidden=!data.players;
    $('rank-prev').disabled=rankPage<=1;$('rank-next').disabled=rankPage>=data.totalPages;
    status.textContent=data.players?'':period==='today'?'오늘 첫 기록을 남겨 보세요.':'아직 기록이 없어요. 첫 판을 시작해 보세요.';
  }catch{
    if(request!==rankRequest)return;
    status.textContent='순위를 불러오지 못했어요.';
    retry.hidden=false;retry.onclick=()=>loadRanks(page,reset);
  }
}
$('rank-prev').onclick=()=>loadRanks(rankPage-1);
$('rank-next').onclick=()=>loadRanks(rankPage+1);
function updateReturnLabel(){
  $('return-label').textContent={game:'이어서 하기',result:'이번 판 기록으로',lobby:'입장 화면으로'}[roundScreen];
}
// Give a running game its own Back destination, including on a direct visit.
let historyIndex=history.state?.tableIndex??0;
function readRoute(){
  const index=window.navigation?.currentEntry?.index;
  historyIndex=index>=0?index:history.state?.tableIndex??historyIndex+1;
  if(history.state?.tableIndex!==historyIndex)history.replaceState({...history.state,tableIndex:historyIndex},'');
  return {index:historyIndex,url:location.href,state:history.state};
}
let shownRoute=readRoute();
function pushRoute(state,url){
  history.pushState({...state,tableIndex:historyIndex+1},'',url);
  shownRoute=readRoute();
}
function enterRoundHistory(){
  if(!history.state?.tableRound)pushRoute({tableRound:true},location.href);
  s.hasRoundEntry=true;
}
function roundActive(){return s.phase==='countdown'||s.phase==='play'}
function warnBeforeUnload(event){
  event.preventDefault();event.returnValue=true;
  pauseGame();
}
function abandonRound(){
  window.removeEventListener('beforeunload',warnBeforeUnload);
  suspend();session=null;s.phase='ready';s.hasRoundEntry=false;s.aim=null;
  if(modal.open)modal.close();
  roundScreen='lobby';showScreen('lobby');
}
function askToLeave(ranking,go,stay){
  if(screen==='game')suspend();
  $('leave-title').textContent=ranking?'순위표를 볼까요?':'밥상에서 나갈까요?';
  const exitNote=session?'지금 나가면 이번 판 점수는 순위표에 올라가지 않아요.':'지금 나가면 연습판이 끝나요.';
  $('leave-note').textContent=ranking?'순위표를 보는 동안 밥상이 잠시 멈춰요. 돌아오면 이어서 할 수 있어요.':exitNote;
  $('leave-stay').textContent=screen==='game'&&!modal.open?'이어서 하기':'취소';
  $('leave-confirm').textContent=ranking?'순위표 보기':'나가기';
  $('leave-stay').onclick=()=>{leaveDialog.close();if(stay)stay();else resume()};
  $('leave-confirm').onclick=()=>{leaveDialog.close();go()};
  if(!leaveDialog.open)leaveDialog.showModal();
  $('leave-stay').focus();
}
leaveDialog.addEventListener('cancel',event=>{event.preventDefault();$('leave-stay').click()});
function rankFromHash(){return location.hash==='#rank/today'?'today':location.hash==='#rank/all'?'all':null}
function syncRoute(){
  const period=rankFromHash();
  if(period===rankPeriod)return;
  const entering=screen!=='ranking';
  rankPeriod=period;
  if(!period){
    rankRequest++;
    showScreen(roundScreen);
    if(roundScreen==='game'){enterRoundHistory();resume()}
    else (roundScreen==='result'?$('result-title'):$('ranks')).focus();
    return;
  }
  if(entering){
    if(screen==='game')suspend();
    if(modal.open)modal.close();
    showScreen('ranking');$('rank-title').focus({preventScroll:true});
  }
  updateReturnLabel();
  for(const key of ['today','all']){
    const tab=$('rank-'+key);
    if(key===period)tab.setAttribute('aria-current','page');else tab.removeAttribute('aria-current');
  }
  $('period-note').textContent=period==='today'?'별명마다 오늘 가장 높았던 점수를 보여줘요. 한국 시간으로 자정에 새 순위가 시작돼요.':'별명마다 지금까지 가장 높았던 점수를 보여줘요.';
  loadRanks(1,true);
}
document.addEventListener('click',e=>{
  const link=e.target.closest('a[href]');
  if(!link||e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||
     (link.target&&link.target!=='_self')||link.hasAttribute('download'))return;
  if(link.getAttribute('href').startsWith('#rank/')){
    e.preventDefault();
    if(location.hash===link.hash)return;
    const openRank=()=>{
      if(screen==='ranking'){
        history.replaceState(history.state,'',link.hash);shownRoute=readRoute();
      }else pushRoute({fromTable:true},link.hash);
      syncRoute();
    };
    if(roundActive()&&screen==='game')askToLeave(true,openRank);
    else openRank();
  }else if(roundActive()){
    e.preventDefault();
    askToLeave(false,()=>{abandonRound();location.assign(link.href)});
  }
});
$('rank-back').onclick=()=>{
  if(history.state?.fromTable){history.back();return}
  history.replaceState({tableIndex:historyIndex},'',location.pathname+location.search);shownRoute=readRoute();syncRoute();
};
function followHistory(){
  const previousIndex=historyIndex;
  const freshEntry=history.state?.tableIndex==null;
  const next=readRoute(), period=rankFromHash();
  // A new fragment after Back can replace the entry we would otherwise return to.
  if(freshEntry&&previousIndex<shownRoute.index)shownRoute.pruned=true;
  if(next.index===shownRoute.index&&next.url===shownRoute.url&&!shownRoute.pruned){
    if(leaveDialog.open)leaveDialog.close();
    resume();return;
  }
  function follow(){
    if(period&&screen==='game'&&next.index===shownRoute.index+1&&!next.state.fromTable){
      history.replaceState({...next.state,fromTable:true},'');
      next.state=history.state;
    }
    shownRoute=next;
    if(!period&&!next.state.tableRound&&s.hasRoundEntry){
      abandonRound();$('start').focus();
    }
    syncRoute();
  }
  if(roundActive()&&(period?screen==='game':!next.state.tableRound&&s.hasRoundEntry)){
    askToLeave(!!period,follow,()=>{
      if(!shownRoute.pruned&&shownRoute.index!==next.index)history.go(shownRoute.index-next.index);
      else{pushRoute(shownRoute.state,shownRoute.url);resume()}
    });
  }else{
    if(leaveDialog.open)leaveDialog.close();
    follow();
  }
}
window.addEventListener('popstate',followHistory);
window.addEventListener('hashchange',followHistory);

function finish(){
  window.removeEventListener('beforeunload',warnBeforeUnload);
  s.phase='done';cancelGrip();s.aim=null;stopVoice();hud();tone(590);tone(810,.1);
  $('order-caption').hidden=true;
  roundScreen='result';showScreen('result');
  $('result-title').focus({preventScroll:true});
  drawReceipt($('receipt-dish'));
  $('result-name').textContent=s.displayName;
  $('final-score').textContent=formatScore(s.score);
  $('save-retry').hidden=true;$('next-goal').hidden=true;$('best-lines').hidden=true;
  $('result-status').textContent=session?'점수를 저장하는 중…':'연습판 점수예요. 순위표에는 올라가지 않아요.';
  if(!session)return;
  const round=s, ticket=session.ticket;
  async function submit(){
    $('save-retry').hidden=true;$('result-status').textContent='점수를 저장하는 중…';
    try{
      const data=await api('finish',{ticket,moves:round.moves});
      if(s!==round)return;
      const dayLabel=data.day===koreanDay()?'오늘':data.day;
      $('best-label').textContent=dayLabel+' 최고';$('rank-label').textContent=dayLabel+' 순위';
      $('personal-best').textContent=formatScore(data.me.score)+'점';$('personal-rank').textContent=data.me.rank+'위';
      $('result-status').textContent=round.score<data.me.score?'순위표에는 이 별명의 최고점이 올라가요.':'순위표에 반영했어요.';
      $('best-lines').hidden=false;
      if(data.target){
        $('next-goal').textContent=data.target.rank
          ? '최고 기록보다 '+formatScore(data.target.gap)+'점 더 받으면 공동 '+data.target.rank+'위예요.'
          : '다음 목표 '+formatScore(data.target.score)+'점';
        $('next-goal').hidden=false;
      }
    }catch{
      if(s!==round)return;
      $('result-status').textContent='점수를 저장하지 못했어요.';
      $('save-retry').hidden=false;
    }
  }
  const saveRound=()=>{pendingScore=submit()};
  $('save-retry').onclick=saveRound;saveRound();
}
nickname.oninput=()=>{
  showTag('','');
  if(nickname.getAttribute('aria-invalid')==='true')setNicknameError(nicknameProblem(nickname.value));
};
window.addEventListener('pageshow',event=>{
  if(event.persisted&&roundActive()){
    if(leaveDialog.open)leaveDialog.close();
    abandonRound();rankPeriod=null;shownRoute=readRoute();syncRoute();
  }
  if(event.persisted&&roundScreen==='lobby'){
    nickname.value='';showTag('','');setNicknameError();
    if(document.activeElement===nickname)nickname.blur();
  }
});
$('random-name').onclick=drawName;
$('entry-form').onsubmit=e=>{e.preventDefault();start()};
$('replay').onclick=start;
$('rename').onclick=()=>{roundScreen='lobby';showScreen('lobby');nickname.focus();nickname.select()};
modal.addEventListener('cancel',e=>{e.preventDefault();closeDialog()});
$('help').onclick=help;$('pause').onclick=pauseGame;
$('sound').onclick=()=>{
  sound=!sound;save('sound',sound?'on':'off');
  if(!sound)stopVoice();
  else{unlockSound();if(screen==='game'&&s.phase==='play'&&!modal.open)say(s.order);else tone(570)}
  soundState();
};
window.addEventListener('pagehide',()=>music.pause());
document.addEventListener('visibilitychange',()=>{if(document.hidden&&screen==='game')pauseGame()});
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape')return;
  if(leaveDialog.open){e.preventDefault();$('leave-stay').click()}
  else if(!siteMenu.hidden){e.preventDefault();setSiteMenu(false);menuButton.focus()}
  else if(!modal.open&&screen==='game'){e.preventDefault();pauseGame()}
});
prepare(koreanDay());soundState();hud();syncRoute();requestAnimationFrame(frame);
