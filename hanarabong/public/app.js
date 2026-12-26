'use strict';

const $ = (selector, parent = document) => parent.querySelector(selector);
const icon = name => `<svg class="icon" aria-hidden="true"><use href="#${name}"/></svg>`;
const escapeHTML = value => String(value).replace(/[&<>"']/g, char => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[char]));
const pocket = window.hanarabongPocket;
const mediaURL = path => pocket?.media[path] || path;
const audio = $('#voice');
const music = $('#quiz-music');
const musicMute = $('#music-mute');
const musicVolume = $('#music-volume');
const dialog = $('#dialog');
const game = $('#game');
const gamePage = $('#game-page');
const notice = $('#notice');
const welcome = $('#welcome');
const translationPage = $('#translation-page');
const explorePage = $('#explore-page');
const chapterNav = $('#chapter-nav');
const chapterToggle = $('#chapter-toggle');
const gamesNav = $('.games-nav');
const gamesToggle = $('#games-toggle');
const compactHeader = matchMedia('(max-width: 800px)');
let activeChapter = 'quiz';
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
let catalog = [];
let round = null;
let pending = null;
let countdownTick = null;
let soundOn = true;
let activeVoice = null;
let noticeTimer;
const questionMs = 30_000;
let timer = null;
let soundContext;
let cueOutput;
let musicGain;
let lastMusicVolume = musicVolume.defaultValue;
const cues = {
  count3: [[392, 0, .15]],
  count2: [[493.9, 0, .15]],
  count1: [[587.3, 0, .20]],
  correct: [[784, 0, .10], [1046.5, .075, .15]],
  wrong: [[392, 0, .14], [293.7, .12, .21]],
  warning: [[880, 0, .09]],
  urgent: [[988, 0, .075], [988, .15, .075]]
};
try {
  soundOn = localStorage.getItem('hanarabong.sound') !== 'off';
  const saved = localStorage.getItem('hanarabong.musicVolume');
  if (saved !== null && /^(100|[1-9]?\d)$/.test(saved)) {
    musicVolume.value = saved;
    if (saved !== '0') lastMusicVolume = saved;
  }
  if (localStorage.getItem('hanarabong.musicMuted') === 'on') musicVolume.value = '0';
} catch {}

function announce(message) {
  clearTimeout(noticeTimer);
  notice.textContent = message;
  notice.hidden = false;
  noticeTimer = setTimeout(() => { notice.hidden = true; }, 3800);
}

async function loadCatalog(signal) {
  if (pocket) {
    catalog = pocket.questions;
  } else {
    const response = await fetch('/api/questions', {cache: 'no-store', signal});
    if (!response.ok) throw new Error('catalog');
    catalog = await response.json();
  }
  document.querySelectorAll('[data-word]').forEach(card => {
    card.hidden = !catalog.some(q => q.id === card.dataset.word);
  });
  $('.vocabulary').hidden = !$('.word-card:not([hidden])');
  return catalog;
}

// The original quiz groups equivalent answers before drawing, then shuffles each question's options.
function shuffled(items) {
  const result = [...items];
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

function drawQuestions(pool) {
  const byAnswer = new Map();
  for (const question of pool) {
    const answer = question.answer.trim().normalize('NFC');
    if (!byAnswer.has(answer)) byAnswer.set(answer, []);
    byAnswer.get(answer).push(question);
  }
  if (byAnswer.size < 10) return [];
  return shuffled(byAnswer.values()).slice(0, 10).map(variants => {
    const question = variants[Math.floor(Math.random() * variants.length)];
    return {...question, options: shuffled(question.options)};
  });
}

function syncSound() {
  const button = $('#sound-toggle');
  button.setAttribute('aria-pressed', String(soundOn));
  button.setAttribute('aria-label', `배경음악과 효과음, 자동 낭독 ${soundOn ? '켜짐' : '꺼짐'}`);
  button.innerHTML = icon(soundOn ? 'sound' : 'mute') + `<span>소리 ${soundOn ? '켜짐' : '꺼짐'}</span>`;
  syncMusic();
}

function syncMusic() {
  const level = Number(musicVolume.value);
  const percent = (soundOn ? level : 0) + '%';
  musicMute.disabled = !soundOn;
  musicMute.setAttribute('aria-pressed', String(!soundOn || level === 0));
  musicMute.title = !soundOn ? '전체 소리 꺼짐' : level === 0 ? '배경음악 음소거 해제' : '배경음악 음소거';
  musicVolume.disabled = !soundOn;
  musicVolume.style.setProperty('--level', percent);
  musicVolume.setAttribute('aria-valuetext', soundOn ? percent : '소리 꺼짐');
  $('#music-level').textContent = soundOn ? percent : '꺼짐';

  const inQuiz = round && !round.countdown && !game.hidden && round.index < round.questions.length;
  if (!soundOn || level === 0 || activeChapter !== 'quiz' || !inQuiz || dialog.open) {
    music.pause();
    return;
  }
  const volume = level / 100;
  if (musicGain) musicGain.gain.value = volume;
  else music.volume = volume;
  if (music.paused) music.play().catch(error => {
    if (error.name !== 'AbortError' && !game.hidden) announce('배경음악을 재생하려면 음량을 다시 조절해 주세요.');
  });
}

function setMusicVolume(value) {
  musicVolume.value = value;
  const muted = value === '0';
  if (!muted) lastMusicVolume = value;
  try {
    localStorage.setItem('hanarabong.musicVolume', lastMusicVolume);
    localStorage.setItem('hanarabong.musicMuted', muted ? 'on' : 'off');
  } catch {}
  syncMusic();
}

musicMute.addEventListener('click', () => setMusicVolume(musicVolume.value === '0' ? lastMusicVolume : '0'));
musicVolume.addEventListener('input', () => setMusicVolume(musicVolume.value));

// Unlock the shared audio device from a tap before playback is needed.
function enableQuizAudio() {
  const Context = window.AudioContext || window.webkitAudioContext;
  if (!soundOn || !Context) return;
  try {
    soundContext ||= new Context();
    if (soundContext.state !== 'running') soundContext.resume().catch(() => {});
    // Use a gain node so the music slider also works on mobile audio devices.
    if (!musicGain) {
      const gain = soundContext.createGain();
      soundContext.createMediaElementSource(music).connect(gain).connect(soundContext.destination);
      musicGain = gain;
    }
  } catch { /* The visible timer and answer feedback also work without an audio device. */ }
}

function stopCue() {
  cueOutput?.disconnect();
  cueOutput = null;
}

function playCue(kind) {
  stopCue();
  if (!soundOn || !soundContext || soundContext.state === 'closed') return;
  cueOutput = soundContext.createGain();
  cueOutput.connect(soundContext.destination);
  const start = soundContext.currentTime;
  for (const [frequency, offset, duration] of cues[kind]) {
    const tone = soundContext.createOscillator();
    const envelope = soundContext.createGain();
    const at = start + offset;
    tone.type = kind === 'wrong' ? 'triangle' : 'sine';
    tone.frequency.value = frequency;
    envelope.gain.setValueAtTime(.0001, at);
    envelope.gain.exponentialRampToValueAtTime(kind === 'correct' ? .065 : .10, at + .012);
    envelope.gain.exponentialRampToValueAtTime(.0001, at + duration);
    tone.connect(envelope).connect(cueOutput);
    tone.onended = () => { tone.disconnect(); envelope.disconnect(); };
    tone.start(at);
    tone.stop(at + duration);
  }
}

function syncPlayback() {
  document.querySelectorAll('[data-listen]').forEach(button => {
    const playing = activeVoice === button.dataset.listen && !audio.paused;
    $('use', button)?.setAttribute('href', playing ? '#pause' : '#sound');
    button.setAttribute('aria-pressed', String(Boolean(playing)));
    button.dataset.listenLabel ||= button.getAttribute('aria-label');
    button.setAttribute('aria-label', playing ? '문장 낭독 멈추기' : button.dataset.listenLabel);
    const label = $('.audio-label', button);
    if (label) label.textContent = playing ? '멈추기' : button.dataset.label;
  });
}

function stopVoice() {
  activeVoice = null;
  audio.pause();
  audio.removeAttribute('src');
  audio.load();
  syncPlayback();
}

async function playVoice(q) {
  if (!q) return;
  if (activeVoice === q.id && !audio.paused) { stopVoice(); return; }
  audio.pause();
  activeVoice = q.id;
  audio.src = mediaURL(q.audio);
  try { await audio.play(); }
  catch (error) {
    if (error.name !== 'AbortError' && activeVoice === q.id) {
      activeVoice = null;
      announce('듣기 버튼을 눌러 문장을 다시 들어보세요.');
    }
  }
  syncPlayback();
}

audio.addEventListener('play', syncPlayback);
audio.addEventListener('pause', syncPlayback);
audio.addEventListener('ended', () => { activeVoice = null; syncPlayback(); });

function listenButton(q, label = '할망 목소리 듣기') {
  return `<button class="small-button" data-listen="${escapeHTML(q.id)}" data-label="${label}" aria-label="${escapeHTML(q.sentence)} 듣기" aria-pressed="false">${icon('sound')}<span class="audio-label">${label}</span></button>`;
}

function showDialog(content) {
  pauseTimer();
  pauseCountdown();
  music.pause();
  stopVoice();
  $('#dialog-content').innerHTML = content;
  if (!dialog.open) dialog.showModal();
}
dialog.addEventListener('close', () => {
  stopVoice();
  if (!dialog.open) {
    pending?.abort();
    if (roundInProgress() && !atRoundEntry()) {
      restoreRoundEntry();
      return;
    }
    resumeQuiz();
  }
});
dialog.addEventListener('click', event => {
  if (event.target !== dialog) return;
  const rect = dialog.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
});

const quizGuide = [
  {image: 'read', title: '빈칸 읽기',
   alt: '제주어 문장 ‘오늘랑 우리 밭디 ? 심거 줍서.’ 아래에 표준어 뜻이 있고, 단서인 ‘마늘’에 밑줄이 그어져 있어요.',
   text: '표준어 뜻을 읽고 빈칸에 들어갈 제주어를 떠올려 보세요.'},
  {image: 'choose', title: '낱말 고르기',
   alt: '제한 시간은 한 문제에 30초예요. 마지막 5초에는 소리가 켜져 있으면 매초 알림음이 울려요. 다섯 개의 보기 아래에 ‘할망의 힌트’가 있어요.',
   text: '보기에서 낱말을 고르세요. 헷갈리면 ‘할망의 힌트’를 눌러 보세요.'},
  {image: 'listen', title: '정답 듣기',
   alt: '빈칸을 ‘마농’으로 채운 문장 아래에 ‘할망 목소리 듣기’와 ‘다음 문제’ 버튼이 있어요.',
   text: '소리를 켜 두면 정답을 맞혔을 때 할망이 문장을 읽어 줘요.'},
  {image: 'review', title: '틀린 표현 복습하기',
   alt: '10문제 중 9문제를 맞힌 결과 화면. 시간이 다 된 ‘누게 있수과?’ 옆에 ‘다시 듣기’ 버튼이 있어요.',
   text: '틀렸거나 시간이 다 된 문장은 여기서 다시 들을 수 있어요.'}
];

function showHelp() {
  showDialog(`<section class="quiz-guide">
    <h2 id="dialog-title">놀이 방법</h2>
    <img class="guide-image" width="720" height="448" alt="">
    <div aria-live="polite" aria-atomic="true">
      <div class="guide-heading"><h3></h3><span class="guide-count"></span></div>
      <p class="guide-caption"></p>
    </div>
    <div class="guide-buttons"><button class="sub-button guide-prev" type="button">이전</button>
      <button class="primary guide-next" type="button">다음</button></div>
  </section>`);
  const guide = $('.quiz-guide', dialog);
  const previous = $('.guide-prev', guide), next = $('.guide-next', guide);
  const finishLabel = roundInProgress() ? '이어서 풀기' : round ? '결과로 돌아가기' : '알겠어요';
  let index = 0;
  function showStep() {
    const step = quizGuide[index], image = $('.guide-image', guide);
    image.alt = step.alt;
    image.src = mediaURL(`assets/quiz-guide-${step.image}.webp`);
    $('h3', guide).textContent = step.title;
    $('.guide-count', guide).textContent = `${index + 1} / ${quizGuide.length}`;
    $('.guide-caption', guide).textContent = step.text;
    if (index === 0 && document.activeElement === previous) next.focus();
    previous.disabled = index === 0;
    next.textContent = index === quizGuide.length - 1 ? finishLabel : '다음';
  }
  previous.onclick = () => { index--; showStep(); };
  next.onclick = () => {
    if (index === quizGuide.length - 1) dialog.close();
    else { index++; showStep(); }
  };
  showStep();
  next.focus({preventScroll:true});
}

function showWord(q) {
  const art = {'JEJU-008':'wave', 'JEJU-010':'garlic', 'JEJU-011':'tree'}[q.id];
  showDialog(`<span class="word-art ${art}" aria-hidden="true"></span><h2 id="dialog-title">${escapeHTML(q.answer)}</h2><span>${escapeHTML(q.meaning)}</span><p class="sample">${escapeHTML(q.sentence)}</p><p>${escapeHTML(q.standard)}</p>${listenButton(q)}`);
}

function showDifficulty() {
  pending?.abort();
  pending = null;
  showDialog(`<h2 id="dialog-title">난이도 선택</h2>
    <p class="difficulty-intro" role="status">한 판에 10문제, 문제당 30초예요.</p>
    <div class="difficulty-list">
      <button type="button" class="level-easy" data-action="easy">쉬움 ${icon('arrow')}</button>
      <button type="button" disabled aria-label="보통, 잠김">보통 ${icon('lock')}</button>
      <button type="button" disabled aria-label="어려움, 잠김">어려움 ${icon('lock')}</button>
    </div>`);
  $('[data-action="easy"]', dialog).focus();
}

function pauseCountdown() {
  clearTimeout(countdownTick);
  countdownTick = null;
}

function resumeCountdown() {
  if (!round?.countdown || countdownTick !== null || dialog.open || document.hidden || activeChapter !== 'quiz') return;
  countdownTick = setTimeout(() => {
    countdownTick = null;
    round.countdown--;
    if (round.countdown) showBeat();
    else {
      renderQuestion();
      syncMusic();
    }
  }, 1000);
}

function showBeat() {
  const digit = document.createElement('span');
  digit.textContent = round.countdown;
  $('#countdown-number').replaceChildren(digit);
  if (!document.hidden) playCue('count' + round.countdown);
  resumeCountdown();
}

async function startRound(button) {
  if (pending) return;
  enableQuizAudio();
  const request = new AbortController();
  pending = request;
  const status = $('.difficulty-intro', dialog);
  status.textContent = '문제를 불러오는 중이에요.';
  music.preload = 'auto';
  music.currentTime = 0;
  button.setAttribute('aria-busy', 'true');
  try {
    const questions = drawQuestions(await loadCatalog(request.signal));
    if (request.signal.aborted || !dialog.open || !dialog.contains(button) || chapterFromHash() !== 'quiz') return;
    if (!questions.length) {
      status.textContent = '문제로 낼 낱말이 아직 10개가 안 돼요. 잠시 뒤 다시 시도해 주세요.';
      return;
    }
    dialog.close();
    stopVoice();
    // The first Back from a game returns to the quiz start screen, whichever tab opened it.
    let entry = round?.entry;
    if (!entry || !atRoundEntry()) {
      history.pushState({quizHistoryIndex: historyIndex + 1}, '');
      readHistoryEntry();
      entry = {index: historyIndex, url: location.href, followsWelcome: true};
    }
    round = {questions, index: 0, answers: [], hint: false, countdown: 3, entry};
    window.addEventListener('beforeunload', confirmPageLeave);
    welcome.hidden = true;
    game.hidden = false;
    $('.game-head', game).hidden = true;
    gamePage.innerHTML = `<section class="book-sheet countdown-sheet"><h1>낱말 퀴즈</h1>
      <div id="countdown-number" role="status" aria-live="polite" aria-atomic="true"></div></section>`;
    document.title = '낱말 퀴즈 · 하나라봉';
    syncHeader();
    focusPage($('h1', gamePage));
    showBeat();
  } catch {
    if (!request.signal.aborted) status.textContent = '문제를 불러오지 못했어요. 연결을 확인하고 ‘쉬움’을 다시 눌러 주세요.';
  } finally {
    if (pending === request) pending = null;
    button.removeAttribute('aria-busy');
  }
}

function resetQuiz() {
  window.removeEventListener('beforeunload', confirmPageLeave);
  pending?.abort();
  pauseCountdown();
  stopTimer();
  stopCue();
  stopVoice();
  if (dialog.open) dialog.close();
  round = null;
  music.pause();
  game.hidden = true;
  gamePage.replaceChildren();
  welcome.hidden = false;
  syncHeader();
  document.title = '하나라봉 · 할망의 제주어 낱말책';
  window.scrollTo(0, 0);
  $('.start').focus({preventScroll:true});
}

function goHome() {
  const backToWelcome = round?.entry.followsWelcome && atRoundEntry();
  resetQuiz();
  if (chapterFromHash() !== 'quiz') location.hash = 'quiz';
  else if (backToWelcome) history.back();
}

function companion(mood = 'idle') {
  const alt = {idle:'문제 곁에서 기다리는 제주 할망', happy:'정답을 맞혀 기뻐하는 할망', hint:'힌트를 건네는 할망', sad:'아쉬운 표정을 짓는 할망'}[mood];
  const filename = {idle:'halmang_idle.png', happy:'halmang_happy.gif', hint:'halmang_hint.webp', sad:'halmang_sad.webp'}[mood];
  const still = mood === 'idle' ? '' : `<source media="(prefers-reduced-motion: reduce)" srcset="${mediaURL(`assets/halmang_${mood}_still.png`)}">`;
  return `<div class="portrait"><picture>${still}<img src="${mediaURL('assets/' + filename)}" alt="${alt}" width="512" height="640"></picture></div><figcaption>제주 할망</figcaption>`;
}

function displayMood(mood) {
  const figure = $('.companion', game);
  figure.innerHTML = companion(mood);
  if (mood !== 'happy') return;
  const seal = document.createElement('span');
  seal.className = 'answer-seal';
  seal.setAttribute('aria-hidden', 'true');
  seal.textContent = '정답';
  figure.append(seal);
  if (reduced.matches) return;
  const burst = document.createElement('span');
  burst.className = 'confetti';
  burst.setAttribute('aria-hidden','true');
  const colors = ['#e9a238','#83945f','#d77b49','#f1c95c'];
  for (let i = 0; i < 16; i++) {
    const part = document.createElement('i');
    const angle = Math.PI + Math.PI * i / 15;
    const radius = figure.offsetWidth * (.42 + (i % 4) * .08);
    part.style.setProperty('--x', Math.cos(angle) * radius + 'px');
    part.style.setProperty('--y', Math.sin(angle) * radius - 22 + 'px');
    part.style.setProperty('--turn', (i % 2 ? -1 : 1) * (75 + 10*i) + 'deg');
    part.style.setProperty('--color', colors[i % 4]);
    burst.append(part);
  }
  figure.append(burst);
  setTimeout(() => burst.remove(), 950);
}

function renderTrail() {
  $('.trail', game).innerHTML = round.questions.map((q, i) => {
    const picked = round.answers[i];
    const state = picked !== undefined ? (picked === q.answer ? 'done' : 'miss') : (i === round.index ? 'current' : '');
    const earned = picked === q.answer && i === round.index;
    return `<i class="${state}${earned ? ' collected' : ''}"></i>`;
  }).join('');
}

function sentenceMarkup(q, filled = false) {
  const [before, after] = q.prompt.split('____').map(escapeHTML);
  const word = filled ? `<span class="filled">${escapeHTML(q.answer)}</span>` : '<span class="blank" aria-label="빈칸">?</span>';
  return before + word + after;
}

function focusPage(title) {
  title.tabIndex = -1;
  title.focus({preventScroll:true});
  window.scrollTo(0,0);
}

function stopTimer() {
  if (timer) clearInterval(timer.interval);
  timer = null;
}

function updateTimer() {
  if (!timer || timer.deadline === null) return;
  const left = Math.max(0, timer.deadline - performance.now());
  const seconds = Math.ceil(left / 1000);
  if (timer.seconds !== seconds) {
    timer.seconds = seconds;
    timer.label.textContent = seconds + '초';
    if (seconds > 0 && seconds <= 5) {
      timer.element.classList.add('urgent');
      playCue(seconds <= 2 ? 'urgent' : 'warning');
    }
  }
  const fraction = reduced.matches ? seconds / (questionMs / 1000) : left / questionMs;
  timer.fill.style.transform = `scaleX(${fraction})`;
  if (left === 0) finishAnswer(null);
}

function pauseTimer() {
  if (!timer || timer.deadline === null) return;
  updateTimer();
  if (!timer) return;
  timer.remaining = Math.max(0, timer.deadline - performance.now());
  timer.deadline = null;
  clearInterval(timer.interval);
  stopCue();
}

function resumeTimer() {
  if (!timer || timer.deadline !== null || activeChapter !== 'quiz' || dialog.open) return;
  timer.deadline = performance.now() + timer.remaining;
  timer.interval = setInterval(updateTimer, 100);
  updateTimer();
}

document.addEventListener('visibilitychange', () => {
  if (document.hidden) pauseCountdown();
  else { resumeCountdown(); updateTimer(); }
});

function renderQuestion() {
  const q = round.questions[round.index];
  document.title = `${round.index + 1}번째 문제 · 하나라봉`;
  const prompt = sentenceMarkup(q);
  $('.game-head', game).hidden = false;
  $('.page-count b', game).textContent = round.index + 1;
  gamePage.innerHTML = `<article class="book-sheet question-sheet" data-question="${escapeHTML(q.id)}">
  <div class="question-top"><div class="question-copy"><p class="category">${icon('stone-grandfather')}${escapeHTML(q.category)}</p>
  <div class="prompt-stack"><span class="sizer" aria-hidden="true">${prompt}</span><span class="sizer" aria-hidden="true">${sentenceMarkup(q,true)}</span><h1 id="prompt">${prompt}</h1></div>
  <p class="standard-line"><span>표준어</span>${escapeHTML(q.standard)}</p></div>
  <figure class="companion">${companion()}</figure></div>
  <div class="question-timer"><div class="timer-caption"><span>${icon('clock')} 남은 시간</span><strong role="timer" aria-label="남은 시간">30초</strong></div><div class="timer-track" aria-hidden="true"><div class="timer-fill"></div></div></div>
  <h2 class="options-heading" id="options-title">빈칸에 들어갈 낱말은?</h2><div class="options" role="group" aria-labelledby="options-title">
  ${q.options.map((word, i) => `<button class="option" data-choice="${i}"><span class="option-num" aria-hidden="true">${i+1}</span><span class="option-word">${escapeHTML(word)}</span><span class="option-state"></span></button>`).join('')}</div>
  <div class="assistance"><button class="hint-button" data-action="hint" aria-expanded="false" aria-controls="hint-text">${icon('hint')} 할망의 힌트</button><p id="hint-text" class="hint-box" hidden>${escapeHTML(q.hint)}</p></div>
  <div id="feedback" aria-live="polite"></div></article>`;
  renderTrail();
  focusPage($('#prompt'));
  const element = $('.question-timer', game);
  timer = {element, fill: $('.timer-fill', element), label: $('[role=timer]', element),
           deadline: null, remaining: questionMs};
  resumeTimer();
}

function hint() {
  if (!round || round.answers[round.index] !== undefined) return;
  round.hint = !round.hint;
  $('.hint-button').setAttribute('aria-expanded', String(round.hint));
  $('#hint-text').hidden = !round.hint;
  displayMood(round.hint ? 'hint' : 'idle');
}

function choose(index) {
  if (!timer || timer.deadline === null) return;
  enableQuizAudio();
  // Check the deadline even if rendering or background-tab throttling delayed a tick.
  updateTimer();
  if (!timer) return;
  const picked = round.questions[round.index].options[index];
  if (picked !== undefined) finishAnswer(picked);
}

function finishAnswer(picked) {
  if (!timer) return;
  stopTimer();
  const q = round.questions[round.index];
  round.answers[round.index] = picked;
  const right = picked === q.answer;
  playCue(right ? 'correct' : 'wrong');
  $('#prompt').innerHTML = sentenceMarkup(q, true);
  $('.assistance').hidden = true;
  document.querySelectorAll('.option').forEach((button,i) => {
    const word = q.options[i], correct = word === q.answer, wrong = !correct && word === picked;
    button.setAttribute('aria-disabled','true');
    button.tabIndex = -1;
    if (correct || wrong) {
      button.classList.add(correct ? 'correct' : 'wrong');
      $('.option-num',button).innerHTML = icon(correct ? 'check' : 'close');
      $('.option-state',button).textContent = correct ? '정답' : '내가 고른 답';
    }
  });
  displayMood(right ? 'happy' : 'sad');
  renderTrail();
  const title = right ? '정답이에요!' : picked === null ? '시간이 다 됐어요.' : '다시 한번 읽어봐요.';
  const chosenLine = picked !== null && !right
    ? `<div><dt>내가 고른 답</dt><dd><b>${escapeHTML(picked)}</b> (${escapeHTML(q.optionMeanings[picked])})</dd></div>` : '';
  $('#feedback').innerHTML = `<section class="feedback"><strong class="feedback-title stamp-in ${right ? '' : 'missed'}">${icon(right ? 'check' : 'look-back')}${title}</strong>
  <dl class="answer-meanings">${chosenLine}<div><dt>정답</dt><dd><b>${escapeHTML(q.answer)}</b> (${escapeHTML(q.meaning)})</dd></div></dl>
  <div class="actions">${listenButton(q)}<button class="primary" data-action="next">${round.index === 9 ? '결과 보기' : '다음 문제'} ${icon('arrow')}</button></div></section>`;
  if (right && soundOn) playVoice(q);
}

function next() {
  if (!round || round.answers[round.index] === undefined) return;
  stopCue();
  stopVoice();
  round.index++;
  round.hint = false;
  if (round.index === round.questions.length) renderResults();
  else renderQuestion();
}

function renderResults() {
  window.removeEventListener('beforeunload', confirmPageLeave);
  music.pause();
  $('.game-head', game).hidden = true;
  const answers = round.questions.map((q, i) => ({
    q, number: i + 1, correct: round.answers[i] === q.answer, timeout: round.answers[i] === null
  }));
  const missed = answers.filter(answer => !answer.correct);
  const score = answers.length - missed.length;
  const marks = answers.map(({number, correct, timeout}) =>
    `<li class="${correct ? 'right-mark' : 'miss-mark'}" aria-label="${number}번 ${correct ? '정답' : timeout ? '시간 초과' : '오답'}">${number}</li>`).join('');
  const review = missed.map(({q, number, timeout}) => `
    <article class="review-item">
      <div class="review-copy"><div class="review-number">${number}번 ${timeout ? '<small class="timeout-tag">시간 초과</small>' : ''}</div>
        <h3>${sentenceMarkup(q, true)}</h3><p>${escapeHTML(q.standard)}</p></div>
      ${listenButton(q, '다시 듣기')}
    </article>`).join('');
  document.title = '낱말 퀴즈 결과 · 하나라봉';
  gamePage.innerHTML = `<article class="book-sheet results-sheet">
    <header class="quiz-report">
      <div><h1>낱말 퀴즈 결과</h1><p class="quiz-total">${answers.length}문제 중</p>
        <p class="score">${score}<span>문제 정답</span></p></div>
      <img class="grading-portrait" src="${mediaURL('assets/halmang_happy_still.png')}" alt="">
    </header>
    <ol class="quiz-marks" aria-label="문제별 결과">${marks}</ol>
    <div class="review-head">${missed.length ? `<h2>다시 볼 표현 <small>${missed.length}개</small></h2>` : '<h2 class="perfect">모두 맞혔어요!</h2>'}
      <div class="quiz-result-actions">
        <button class="primary" data-action="start">${icon('again')}다시 풀기</button>
        ${pocket ? '' : `<a class="small-button" href="doksaegi.html">할망의 밥상으로 ${icon('arrow')}</a>`}
      </div>
    </div>
    ${review}
  </article>`;
  focusPage($('h1', game));
}

document.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  const action = button.dataset.action;
  if (action === 'sound') {
    soundOn = !soundOn;
    try { localStorage.setItem('hanarabong.sound', soundOn ? 'on' : 'off'); } catch {}
    if (soundOn) enableQuizAudio();
    else { stopCue(); stopVoice(); }
    syncSound();
  } else if (action === 'help') showHelp();
  else if (action === 'start') showDifficulty();
  else if (action === 'easy') startRound(button);
  else if (action === 'game-menu') showGameMenu();
  else if (action === 'hint') hint();
  else if (action === 'next') next();
  else if (action === 'close') dialog.close();
  else if (action === 'home') goHome();
  else if (action === 'leave-page') {
    resetQuiz();
    updateChapter();
  }
  else if (button.dataset.choice !== undefined) choose(Number(button.dataset.choice));
  else if (button.dataset.word || button.dataset.listen) {
    const id = button.dataset.word || button.dataset.listen;
    try {
      if (!catalog.length) await loadCatalog();
      if (activeChapter !== 'quiz') return;
      const q = round?.questions.find(item => item.id === id) || catalog.find(item => item.id === id);
      if (!q) { announce('지금은 이 문장을 열 수 없어요.'); return; }
      if (button.dataset.word) showWord(q);
      else playVoice(q);
    } catch { announce('문장을 불러오지 못했어요. 잠시 뒤 다시 눌러주세요.'); }
  }
});

function showGameMenu(followNavigation = false) {
  if (!round) return goHome();
  const unfinished = round.index < round.questions.length;
  const stay = unfinished && activeChapter === 'quiz' ? '이어서 풀기' : '취소';
  const note = unfinished ? '<p>다음에 시작하면 첫 문제부터 다시 풀어요.</p>' : '';
  showDialog(`<h2 id="dialog-title">퀴즈에서 나갈까요?</h2>${note}<div class="dialog-actions"><button class="sub-button" data-action="close">${stay}</button><button class="small-button" data-action="${followNavigation ? 'leave-page' : 'home'}">나가기</button></div>`);
}

$('#home-link').addEventListener('click', event => {
  event.preventDefault();
  showGameMenu();
});

const examples = [...translationPage.querySelectorAll('.suggestion')];
const sourceBox = $('#source-example');
const targetBox = $('#target-example');
const sourceLanguage = $('#source-language');
const targetLanguage = $('#target-language');
const swapButton = $('#swap-languages');
const statusLine = $('#translation-message');
const translationDots = $('#translation-dots');
const evidenceBox = $('#word-evidence');
const submitButton = $('.translation-submit');
const resetButton = $('#translation-reset');
const submitPercent = $('.submit-percent', submitButton);
const meter = $('#translation-progress');
const jejuListen = $('#jeju-listen');
const listenLabel = $('.listen-label', jejuListen);
const speechMessage = $('#speech-message');
const languageNames = {jeju: '제주 사투리', standard: '표준어'};
let activeExample = null;
let sourceIsStandard = true;
let translationRequest = null;
let completionTimer;
let speechRequest = null;
let speechNotice = '';
let clips = [];
let clipIndex = 0;
const offlineNote = '새 문장 번역과 음성 합성은 서버판에서 이용할 수 있어요.';

function refreshControls() {
  const empty = !sourceBox.value.trim();
  const translating = !!translationRequest;
  $('#source-count').textContent = sourceBox.value.length + ' / 300자';
  submitButton.disabled = empty || sourceBox.value.length > sourceBox.maxLength || translating;
  resetButton.disabled = !sourceBox.value && !targetBox.textContent;
  submitButton.setAttribute('aria-busy', String(translating));
  swapButton.toggleAttribute('data-cancel', translating);
  swapButton.title = translating ? '번역 취소'
    : targetLanguage.textContent + '에서 ' + sourceLanguage.textContent + '로 번역 방향 바꾸기';
  swapButton.setAttribute('aria-label', swapButton.title);
  $('use', swapButton).setAttribute('href', translating ? '#close' : '#swap');
  translationDots.hidden = !translating;
  const playing = audio.src === clips[clipIndex] && !audio.paused && !audio.error;
  const preparing = !!speechRequest;
  jejuListen.disabled = preparing || (sourceIsStandard ? !targetBox.textContent : empty);
  $('use', jejuListen).setAttribute('href', playing ? '#pause' : '#sound');
  listenLabel.textContent = preparing ? '낭독 준비 중' : languageNames.jeju + (playing ? ' 멈추기' : ' 듣기');
  listenLabel.classList.toggle('with-loading-dots', preparing);
  jejuListen.setAttribute('aria-busy', String(preparing));
  jejuListen.setAttribute('aria-pressed', String(playing));
  const reading = playing && audio.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA;
  const message = preparing ? '할망이 읽을 준비를 하고 있어요' : reading ? '할망 읽는 중' : speechNotice;
  if (speechMessage.textContent !== message) speechMessage.textContent = message;
  speechMessage.classList.toggle('with-loading-dots', preparing);
}

function showProgress(value = null, stage = '') {
  clearTimeout(completionTimer);
  meter.hidden = value === null;
  meter.value = value ?? 0;
  submitButton.toggleAttribute('data-progress', value !== null);
  submitButton.style.setProperty('--fraction', meter.value / 100);
  submitPercent.hidden = value === null;
  submitPercent.textContent = value === null ? '' : (value === 100 ? '' : '약 ') + value + '%';
  const message = stage.replace(/[.⋯…]+$/, '');
  if (message && statusLine.textContent !== message) statusLine.textContent = message;
  if (value === 100) completionTimer = setTimeout(() => showProgress(), 1400);
}

function cancelTranslation() {
  showProgress();
  if (translationRequest) {
    translationRequest.abort();
    translationRequest = null;
    statusLine.textContent = '';
  }
}

function clearSentenceAudio() {
  speechRequest?.abort();
  speechRequest = null;
  if (clips.length) {
    stopVoice();
    if (!pocket) clips.forEach(url => URL.revokeObjectURL(url));
  }
  clips = [];
  clipIndex = 0;
  speechNotice = '';
}

function refreshLanguages() {
  const source = sourceIsStandard ? 'standard' : 'jeju';
  const target = sourceIsStandard ? 'jeju' : 'standard';
  sourceLanguage.textContent = languageNames[source];
  targetLanguage.textContent = languageNames[target];
  const jejuHeading = sourceIsStandard ? targetLanguage : sourceLanguage;
  if (jejuHeading.nextElementSibling !== jejuListen) jejuHeading.after(jejuListen);
  const jejuStatus = sourceIsStandard ? $('#result-speech-status') : $('#speech-status');
  if (speechMessage.parentElement !== jejuStatus) jejuStatus.append(speechMessage);
  swapButton.classList.toggle('reversed', !sourceIsStandard);
  for (const card of examples) {
    card.setAttribute('aria-pressed', String(card === activeExample));
    $('use', card).setAttribute('href', card === activeExample ? '#check' : '#arrow');
    for (const line of card.querySelectorAll('[data-lang]')) line.hidden = line.dataset.lang !== source;
  }
  if (activeExample) {
    sourceBox.value = activeExample.querySelector('[data-lang=' + source + ']').textContent;
    targetBox.textContent = activeExample.querySelector('[data-lang=' + target + ']').textContent;
    statusLine.textContent = '제주특별자치도 생활방언에 실린 문장이에요.';
  }
  refreshControls();
}

function clearEntry() {
  cancelTranslation();
  clearSentenceAudio();
  targetBox.textContent = '';
  showEvidence([]);
  statusLine.textContent = pocket ? offlineNote : '';
}

function showEvidence(entries, inputWord = '') {
  const list = $('ul', evidenceBox);
  list.replaceChildren();
  const meanings = new Set();
  for (const entry of entries) {
    // Book examples cite a whole sentence pair. Only lexical entries belong here.
    if (entry.headword) continue;
    const word = entry.variants?.includes(inputWord) ? inputWord : entry.je;
    const meaning = entry.sense || entry.ko;
    if (word && meaning) meanings.add(`${word} — ${meaning}`);
  }
  for (const meaning of meanings) {
    const item = document.createElement('li');
    item.textContent = meaning;
    list.append(item);
  }
  evidenceBox.hidden = meanings.size === 0;
}

function showTranslation(result) {
  targetBox.textContent = result.text;
  const inputWord = result.kind === 'word' && !sourceIsStandard
    ? sourceBox.value.normalize('NFC').trim().replace(/[.。]+$/, '').trim() : '';
  showEvidence(result.evidence || [], inputWord);
  if (result.kind === 'unverified') {
    statusLine.textContent = result.reason === 'source_copy'
      ? '다시 번역해도 표준어 문장이 그대로 남았어요. 다른 표현으로 바꿔 다시 시도해 보세요.'
      : '번역문에서 원문의 뜻과 말투를 확인하기 어려워요. 표현을 바꿔 다시 시도해 보세요.';
    if (result.reason === 'mixed_word' && result.evidence?.length) {
      const {je} = result.evidence[0];
      const meanings = [...new Set(result.evidence.filter(e => e.je === je).map(e => e.ko))];
      statusLine.textContent = `문장의 뜻을 확인하기 어려워요. ‘${je}’의 사전 풀이(${meanings.join(' / ')})를 보고 의도한 표준어를 적어 주세요.`;
    }
    showProgress();
    return;
  }
  statusLine.textContent = '번역 완료!';
  showProgress(100);
}

function resetEntry() {
  activeExample = null;
  sourceBox.value = '';
  clearEntry();
  statusLine.textContent = '';
  refreshLanguages();
}

resetButton.addEventListener('click', () => {
  resetEntry();
  sourceBox.focus({preventScroll: true});
});

sourceBox.addEventListener('input', () => {
  activeExample = null;
  clearEntry();
  refreshLanguages();
});
for (const card of examples) {
  card.addEventListener('click', () => {
    clearEntry();
    activeExample = card;
    refreshLanguages();
  });
}
swapButton.addEventListener('click', () => {
  if (translationRequest) {
    cancelTranslation();
    statusLine.textContent = '번역을 취소했어요.';
    refreshControls();
    return;
  }
  const previousSource = sourceBox.value;
  const previousResult = targetBox.textContent;
  clearEntry();
  sourceIsStandard = !sourceIsStandard;
  if (previousResult && !activeExample) {
    sourceBox.value = previousResult;
    targetBox.textContent = previousSource;
    statusLine.textContent = previousResult.length > sourceBox.maxLength
      ? '다시 번역하려면 입력 문장을 300자 이내로 줄여 주세요.' : '원문과 번역문의 위치를 바꿨어요.';
  }
  refreshLanguages();
});

async function requestSentence(path, body, signal) {
  let response;
  try {
    response = await fetch('/api/' + path, {method: 'POST', headers: {'Content-Type': 'application/json',
      'Accept': path === 'translate' ? 'text/event-stream' : 'audio/wav'},
      body: JSON.stringify(body), signal});
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error('서버에 연결할 수 없어요. 연결을 확인하고 다시 눌러 주세요.');
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error || '요청을 처리하지 못했어요. 잠시 후 다시 눌러 주세요.');
  }
  return response;
}

async function receiveTranslation(response, signal) {
  if (!response.headers.get('Content-Type')?.includes('text/event-stream')) return response.json();
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    while (!signal.aborted) {
      const {done, value} = await reader.read();
      if (done || signal.aborted) break;
      buffer += decoder.decode(value, {stream: true});
      const events = buffer.split('\n\n');
      buffer = events.pop();
      for (const event of events) {
        if (!event.startsWith('data: ')) continue;
        const update = JSON.parse(event.slice(6));
        if (update.error) throw new Error(update.error);
        if (update.result) return update.result;
        showProgress(update.progress, update.stage);
      }
    }
    throw new Error('번역 연결이 끊겼어요. 다시 눌러 주세요.');
  } finally { reader.releaseLock(); }
}

async function translateEntry() {
  const text = sourceBox.value.trim();
  if (submitButton.disabled || !text || translationRequest) return;
  if (sourceIsStandard) clearSentenceAudio();
  showEvidence([]);
  if (pocket) {
    const [source, target] = sourceIsStandard ? ['standard', 'sentence'] : ['sentence', 'standard'];
    const key = s => s.normalize('NFC').replace(/\s+/g, ' ').trim().replace(/\s+([,.?!])/g, '$1').replace(/\.+$/, '').trim();
    const term = key(text);
    const word = pocket.words.find(w => sourceIsStandard ? w.ko === term : w.je === term || w.variants?.includes(term));
    const match = pocket.questions.find(q => key(q[source]) === term);
    if (word) showTranslation({kind: 'word', text: sourceIsStandard ? word.je : word.ko, evidence: [word]});
    else if (match) showTranslation({kind: 'corpus', text: match[target]});
    else { targetBox.textContent = ''; statusLine.textContent = offlineNote; showProgress(); }
    refreshControls();
    return;
  }
  const request = translationRequest = new AbortController();
  targetBox.textContent = '';
  showProgress(0, '자료를 찾아 문장을 번역하고 있어요');
  refreshControls();
  try {
    const response = await requestSentence('translate', {text, direction: sourceIsStandard ? 'ko-je' : 'je-ko'}, request.signal);
    const result = await receiveTranslation(response, request.signal);
    if (request.signal.aborted) return;
    showTranslation(result);
  } catch (error) {
    if (!request.signal.aborted) { showProgress(); statusLine.textContent = error.message; }
  } finally {
    if (translationRequest === request) { translationRequest = null; refreshControls(); }
  }
}
submitButton.addEventListener('click', translateEntry);
sourceBox.addEventListener('keydown', event => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !event.isComposing) {
    event.preventDefault();
    translateEntry();
  }
});

// A generated translation can be longer than the 300-character input limit.
function speechParts(text) {
  const parts = [];
  while (text.length > 300) {
    const lastSpace = text.lastIndexOf(' ', 300);
    const end = lastSpace > 0 ? lastSpace : 300;
    parts.push(text.slice(0, end));
    text = text.slice(end).trimStart();
  }
  if (text) parts.push(text);
  return parts;
}

async function playSentencePart() {
  const url = clips[clipIndex];
  activeVoice = null;
  if (audio.src !== url) audio.src = url;
  try { await audio.play(); }
  catch (error) {
    if (clips[clipIndex] === url && error.name !== 'AbortError') speechNotice = '듣기를 다시 눌러 재생해 주세요.';
  }
  refreshControls();
}

async function readSentence() {
  const text = (sourceIsStandard ? targetBox.textContent : sourceBox.value).trim();
  if (!text || speechRequest) return;
  speechNotice = '';
  if (clips.length && audio.src === clips[clipIndex] && !audio.paused) {
    audio.pause();
    audio.currentTime = 0;
    clipIndex = 0;
    return;
  }
  if (!clips.length && pocket) {
    const q = pocket.questions.find(item => item.sentence === text);
    const url = pocket.media[q?.audio];
    if (!url) { speechNotice = offlineNote; refreshControls(); return; }
    clips.push(url);
  }
  if (!clips.length) {
    const request = speechRequest = new AbortController();
    refreshControls();
    try {
      for (const part of speechParts(text)) {
        const response = await requestSentence('speech', {text: part}, request.signal);
        const wav = await response.blob();
        if (request.signal.aborted) return;
        clips.push(URL.createObjectURL(wav));
      }
    } catch (error) {
      if (!request.signal.aborted) {
        clearSentenceAudio();
        speechNotice = error.message;
        refreshControls();
      }
      return;
    } finally {
      if (speechRequest === request) { speechRequest = null; refreshControls(); }
    }
  }
  await playSentencePart();
}
jejuListen.addEventListener('click', readSentence);
audio.addEventListener('ended', () => {
  if (audio.src !== clips[clipIndex]) return;
  if (clipIndex + 1 < clips.length) {
    clipIndex++;
    playSentencePart();
  } else clipIndex = 0;
});
for (const event of ['playing', 'ended', 'pause', 'emptied', 'error']) audio.addEventListener(event, refreshControls);

let quizTitle = document.title;
function setGamesOpen(open) {
  gamesToggle.setAttribute('aria-expanded', String(open));
}

function closeNavigation() {
  chapterToggle.setAttribute('aria-expanded', 'false');
  setGamesOpen(false);
}

function syncHeader() {
  closeNavigation();
  const playing = activeChapter === 'quiz' && !!round;
  chapterNav.hidden = playing;
  chapterToggle.hidden = playing;
  $('#round-menu').hidden = !playing;
  $('#quiz-settings').hidden = activeChapter !== 'quiz' && !compactHeader.matches;
}

compactHeader.addEventListener('change', syncHeader);
chapterToggle.addEventListener('click', () => {
  chapterToggle.setAttribute('aria-expanded', String(chapterToggle.getAttribute('aria-expanded') !== 'true'));
});
gamesToggle.addEventListener('click', () => setGamesOpen(gamesToggle.getAttribute('aria-expanded') !== 'true'));
gamesNav.addEventListener('pointerenter', event => {
  if (event.pointerType === 'mouse' && !compactHeader.matches) setGamesOpen(true);
});
gamesNav.addEventListener('pointerleave', () => {
  if (!$('#games-list').contains(document.activeElement)) setGamesOpen(false);
});
gamesNav.addEventListener('keydown', event => {
  if (event.key !== 'ArrowDown' || compactHeader.matches) return;
  event.preventDefault();
  setGamesOpen(true);
  $('#games-list a').focus();
});
gamesNav.addEventListener('focusout', event => {
  if (!gamesNav.contains(event.relatedTarget)) setGamesOpen(false);
});
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  if (chapterToggle.getAttribute('aria-expanded') === 'true') {
    closeNavigation();
    chapterToggle.focus();
  } else if (gamesToggle.getAttribute('aria-expanded') === 'true') {
    setGamesOpen(false);
    gamesToggle.focus();
  }
});
document.addEventListener('pointerdown', event => {
  if (!chapterNav.contains(event.target) && !chapterToggle.contains(event.target)) closeNavigation();
});
$('.mast').addEventListener('focusout', event => {
  if (!chapterNav.contains(event.relatedTarget) && !chapterToggle.contains(event.relatedTarget)) closeNavigation();
});
chapterNav.addEventListener('click', event => {
  const link = event.target.closest('a');
  if (!link) return;
  closeNavigation();
  if (link.hash === location.hash || (!location.hash && link.hash === '#quiz')) {
    const heading = document.querySelector('main > section:not([hidden]) h1');
    if (heading) focusPage(heading);
  }
});

function chapterFromHash() {
  const [chapter] = location.hash.slice(1).split('/');
  return chapter === 'translate' || chapter === 'explore' ? chapter : 'quiz';
}

function updateChapter() {
  const chapter = chapterFromHash();
  const changedChapter = chapter !== activeChapter;
  if (!changedChapter && chapter !== 'explore') return;
  if (activeChapter === 'quiz') {
    quizTitle = document.title;
    pending?.abort();
    pauseCountdown();
    pauseTimer();
    stopCue();
    stopVoice();
  } else if (activeChapter === 'translate') {
    cancelTranslation();
    clearSentenceAudio();
    refreshControls();
  } else if (activeChapter === 'explore' && changedChapter) {
    jejuAtlas.closeScene();
  }
  activeChapter = chapter;
  const quiz = chapter === 'quiz';
  translationPage.hidden = chapter !== 'translate';
  explorePage.hidden = chapter !== 'explore';
  welcome.hidden = !quiz || !!round;
  game.hidden = !quiz || !round;
  syncHeader();
  syncMusic();
  $('.footer small').textContent = chapter === 'translate' && !pocket ? 'JIT · AI Hub · 제주특별자치도 생활방언'
    : chapter === 'explore' ? '할망과 함께 둘러보는 제주' : '제주특별자치도 생활방언 자료를 바탕으로 만들었어요.';
  for (const link of chapterNav.querySelectorAll(':scope > a, .games-nav > a')) {
    if (link.hash === '#' + chapter) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  if (dialog.open) dialog.close();
  if (chapter === 'explore') {
    const place = jejuAtlas.showPlace(location.hash.split('/')[1], changedChapter);
    document.title = (place || '제주 둘러보기') + ' · 하나라봉';
    focusPage($('#atlas-title'));
  } else if (chapter === 'translate') {
    document.title = '문장 번역 · 하나라봉';
    focusPage($('#translation-title'));
  } else {
    document.title = round ? quizTitle : '하나라봉 · 할망의 제주어 낱말책';
    focusPage($('h1', round ? game : welcome));
    resumeCountdown();
    resumeTimer();
    if (!catalog.length) loadCatalog().catch(() => {});
  }
}

$('.skip').addEventListener('click', event => {
  event.preventDefault();
  $('#main').focus();
});
// Keep browser Back/Forward intact when the player dismisses the exit dialog.
let historyIndex = history.state?.quizHistoryIndex ?? -1;
let historyURL = location.href;
function readHistoryEntry() {
  const browserIndex = window.navigation?.currentEntry?.index;
  historyIndex = browserIndex >= 0 ? browserIndex : history.state?.quizHistoryIndex ?? historyIndex + 1;
  if (history.state?.quizHistoryIndex !== historyIndex) {
    history.replaceState({...history.state, quizHistoryIndex: historyIndex}, '');
  }
  historyURL = location.href;
}
function roundInProgress() {
  return round && round.index < round.questions.length;
}
function atRoundEntry() {
  return historyIndex === round.entry.index && location.href === round.entry.url;
}
function resumeQuiz() {
  resumeCountdown();
  resumeTimer();
  syncMusic();
}
function restoreRoundEntry() {
  // A fresh address entered after going Back can replace the forward history.
  if (round.entry.pruned) {
    history.pushState({quizHistoryIndex: historyIndex + 1}, '', round.entry.url);
    readHistoryEntry();
    round.entry.index = historyIndex;
    round.entry.pruned = false;
    round.entry.followsWelcome = false;
    resumeQuiz();
    return;
  }
  const offset = round.entry.index - historyIndex;
  if (offset) history.go(offset);
  else {
    history.replaceState(history.state, '', round.entry.url);
    handleChapterNavigation();
  }
}
function handleChapterNavigation() {
  const previousIndex = historyIndex;
  const previousURL = historyURL;
  const newEntry = history.state?.quizHistoryIndex == null;
  readHistoryEntry();
  if (historyIndex === previousIndex && historyURL === previousURL) return;
  if (roundInProgress()) {
    if (newEntry && previousIndex < round.entry.index) round.entry.pruned = true;
    if (historyIndex === round.entry.index - 1 && historyURL !== round.entry.url) round.entry.followsWelcome = false;
    if (!atRoundEntry()) showGameMenu(true);
    else if (dialog.open) dialog.close();
    else resumeQuiz();
  } else {
    if (round?.entry.followsWelcome && historyIndex === round.entry.index - 1 && historyURL === round.entry.url) resetQuiz();
    updateChapter();
  }
}
function confirmPageLeave(event) {
  event.preventDefault();
  event.returnValue = true;
  pauseTimer();
  pauseCountdown();
  stopCue();
  stopVoice();
  music.pause();
  // Browser confirmation blocks this task. Resume if the player stays.
  setTimeout(resumeQuiz, 0);
}
window.addEventListener('pagehide', event => {
  if (event.persisted && roundInProgress()) { resetQuiz(); updateChapter(); }
});
readHistoryEntry();
window.addEventListener('popstate', handleChapterNavigation);
window.addEventListener('hashchange', handleChapterNavigation);
refreshLanguages();
syncHeader();
updateChapter();
syncSound();
if (activeChapter === 'quiz') loadCatalog().catch(() => { /* Starting a round or opening a card will retry. */ });
