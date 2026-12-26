const baseLandscape = CITY.seasons.find(item => item.id === 'clear') || CITY.seasons[0];
const landscapes = [baseLandscape, ...(CITY.occasions || [])];
let season = baseLandscape.id, overviewCamera;
let playing = !smallerMotion, time = 0, movie = 0, view = 'cine';

const picker = $('landscapes');
for (const landscape of landscapes) {
  const option = $('landscape-option').content.cloneNode(true);
  const base = landscape === baseLandscape;
  const radio = option.querySelector('input');
  radio.value = landscape.id;
  radio.checked = base;
  option.querySelector('.landscape-label').textContent = base ? '기본 풍경' : landscape.label;
  picker.append(option);
}
picker.hidden = landscapes.length < 2;
$('landscape-label').hidden = picker.hidden;
picker.addEventListener('change', event => selectSeason(event.target.value));

const hintToggle = $('hint-toggle');
hintToggle.addEventListener('click', () => {
  const expanded = hintToggle.getAttribute('aria-expanded') === 'true';
  hintToggle.setAttribute('aria-expanded', String(!expanded));
});

function selectSeason(id) {
  const landscape = landscapes.find(item => item.id === id) || baseLandscape;
  overviewCamera = landscape.camera || iso;
  if (season !== landscape.id) {
    season = landscape.id;
    time = 0;
    generation++;
    if (!CITY.keepLandscapeView) setView('cine', false);
  }
  for (const radio of picker.querySelectorAll('input')) radio.checked = radio.value === season;
  const note = landscape.note;
  $('note').textContent = note?.text || '';
  if (note?.source && note.url) {
    const source = document.createElement('a');
    source.href = note.url;
    source.target = '_blank';
    source.rel = 'noopener';
    source.textContent = note.source + ' ↗';
    $('note').append(' ', source);
  }
  redraw();
}
