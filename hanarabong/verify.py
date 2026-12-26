"""Run against the started learner site with a Python environment that has Playwright."""
import argparse
import json
import sys
import tempfile
import wave
from pathlib import Path
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hanarabong.catalog import AUDIO, eligible_questions, learner_question

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://127.0.0.1:8766')
parser.add_argument('--screenshots', type=Path, default=Path(tempfile.gettempdir()) / 'hanarabong-check')
args = parser.parse_args()
args.screenshots.mkdir(parents=True, exist_ok=True)
rows = json.load(urlopen(args.url + '/api/questions'))
catalog = {q['id']: q for q in rows}
assert rows == [learner_question(q) for q in eligible_questions()]
assert len({q['answer'] for q in rows}) >= 10
for q in rows:
    assert set(q['optionMeanings']) == set(q['options']) and all(q['optionMeanings'].values())
    assert q['optionMeanings'][q['answer']] == q['meaning']
for name in {q['audio'] for q in rows}:
    with wave.open(str(AUDIO / Path(name).name), 'rb') as wav:
        assert wav.getnframes() > wav.getframerate() / 4
    with urlopen(Request(args.url + name, headers={'Range':'bytes=0-43'})) as response:
        assert response.status == 206 and response.read()[:4] == b'RIFF'


def playing(page, q):
    page.wait_for_function("""url => {
        const a = document.querySelector('#voice');
        return a.src.endsWith(url) && a.currentTime > 0 && a.duration > 0;
    }""", arg=q['audio'])


def positions(page):
    return page.locator('.option, #prompt').evaluate_all(
        '(els) => els.map(e => [e.getBoundingClientRect().x, e.getBoundingClientRect().y])')


def open_chapter(page, name):
    toggle = page.locator('#chapter-toggle')
    if toggle.is_visible():
        toggle.click()
    page.get_by_role('link', name=name, exact=True).click()


def start_easy_round(page, label='10문제 시작하기'):
    page.get_by_role('button', name=label).click()
    picker = page.get_by_role('dialog', name='난이도 선택')
    assert picker.get_by_role('button', name='보통, 잠김').is_disabled()
    assert picker.get_by_role('button', name='어려움, 잠김').is_disabled()
    picker.get_by_role('button', name='쉬움').click()
    page.locator('#countdown-number').wait_for()
    assert page.locator('.question-sheet').count() == 0
    assert page.locator('#quiz-music').evaluate('a => a.paused && a.currentTime === 0')
    page.locator('.question-sheet').wait_for()


def finish_quiz_guide(page, last_button):
    guide = page.get_by_role('dialog', name='놀이 방법')
    previous = guide.get_by_role('button', name='이전', exact=True)
    forward = guide.get_by_role('button', name='다음', exact=True)
    assert previous.is_disabled()
    images = set()
    for step in range(1, 5):
        assert guide.locator('.guide-count').inner_text() == f'{step} / 4'
        picture = guide.get_by_role('img')
        assert picture.get_attribute('alt') and picture.evaluate('async el => {await el.decode(); return el.naturalWidth > 0}')
        images.add(picture.get_attribute('src'))
        if step == 2:
            previous.press('Enter')
            assert previous.is_disabled()
            forward.press('Enter')
        if step < 4:
            forward.press('Enter')
    assert len(images) == 4
    guide.get_by_role('button', name=last_button, exact=True).press('Enter')
    guide.wait_for(state='hidden')


def check_quiz_navigation(browser, url, offline=False):
    context = browser.new_context(offline=offline, viewport={'width': 390, 'height': 844})
    page = context.new_page()
    page.goto(url)
    original_url = page.url
    page.get_by_role('button', name='놀이 방법').click()
    finish_quiz_guide(page, '알겠어요')
    exit_dialog = page.get_by_role('dialog', name='퀴즈에서 나갈까요?')
    stay = exit_dialog.get_by_role('button', name='이어서 풀기')
    leave = exit_dialog.get_by_role('button', name='나가기', exact=True)
    page.get_by_role('button', name='10문제 시작하기').click()
    page.get_by_role('button', name='쉬움').click()
    page.locator('#countdown-number').wait_for()
    page.go_back()
    exit_dialog.wait_for()
    assert page.evaluate('countdownTick === null && music.paused')
    page.keyboard.press('Escape')
    page.locator('.question-sheet').wait_for()
    question = page.locator('.question-sheet').get_attribute('data-question')
    page.locator('.hint-button').click()
    page.evaluate("location.hash = 'explore/handam'")
    exit_dialog.wait_for()
    assert page.evaluate('timer.deadline === null && music.paused')
    stay.click()
    page.wait_for_url(original_url)
    page.wait_for_function('() => timer.deadline !== null')
    assert page.locator('.question-sheet').get_attribute('data-question') == question
    assert page.locator('#hint-text').is_visible()
    page.go_forward()
    leave.click()
    page.get_by_role('heading', name='애월 한담 카페거리', exact=True).wait_for()
    assert page.evaluate('round === null && timer === null && music.paused')
    open_chapter(page, '제주어 게임')
    start_easy_round(page)
    page.go_back()
    leave.click()
    page.locator('#welcome').wait_for()
    assert page.url.endswith('#quiz') and page.locator('#explore-page').is_hidden()
    page.go_back()
    page.get_by_role('heading', name='애월 한담 카페거리', exact=True).wait_for()
    open_chapter(page, '제주어 게임')
    welcome_index = page.evaluate('history.state.quizHistoryIndex')
    for button in ('게임 나가기', '메뉴'):
        start_easy_round(page)
        page.get_by_role('button', name=button, exact=True).click()
        leave.click()
        page.locator('#welcome').wait_for()
        page.wait_for_function('index => history.state.quizHistoryIndex === index', arg=welcome_index)
        assert page.url.endswith('#quiz') and page.locator('#explore-page').is_hidden()
    start_easy_round(page)
    prompts = []

    def handle_unload(prompt):
        prompts.append(prompt.type)
        if len(prompts) == 1:
            prompt.dismiss()
        else:
            prompt.accept()

    page.on('dialog', handle_unload)
    with page.expect_event('dialog'):
        page.evaluate('setTimeout(() => location.reload(), 0)')
    page.wait_for_function('() => document.querySelector(".question-sheet") && timer.deadline !== null')
    assert prompts == ['beforeunload'] and page.locator('.question-sheet').is_visible()
    page.reload()
    page.locator('#welcome').wait_for()
    page.reload()
    assert prompts == ['beforeunload', 'beforeunload']
    if not offline:
        start_easy_round(page)
        destination = 'https://destination.test/after-quiz'
        page.route(destination, lambda route: route.fulfill(content_type='text/html', body='<title>도착</title>'))
        page.goto(destination)
        assert page.url == destination and prompts == ['beforeunload'] * 3
        page.go_back()
        page.locator('#welcome').wait_for()
    context.close()
    print(f'Quiz countdown, Back, Forward, deep links, cancellation and reload (offline={offline}): passed')


def check_music(browser, url, offline=False):
    context = browser.new_context(offline=offline, viewport={'width': 390, 'height': 844})
    page = context.new_page()
    page.goto(url)
    track = page.locator('#quiz-music')
    slider = page.get_by_role('slider', name='배경음악 음량')
    mute = page.get_by_role('button', name='배경음악 음소거', exact=True)
    assert track.evaluate('a => a.paused') and not slider.is_visible()
    track.evaluate("""a => {
        const play = a.play.bind(a);
        a.play = () => {
            window.firstMusicPlay ??= {time: a.currentTime, question: !!document.querySelector('.question-sheet')};
            return play();
        };
    }""")
    start_easy_round(page)
    page.wait_for_function('() => music.currentTime > 0 && music.duration > 0')
    assert page.evaluate('window.firstMusicPlay') == {'time': 0, 'question': True}
    assert slider.input_value() == '25'
    assert track.evaluate('a => a.loop')
    if offline:
        assert track.evaluate('a => a.currentSrc.startsWith("blob:")')
    track.evaluate('a => { a.currentTime = a.duration - .3; }')
    page.wait_for_function('() => !music.paused && music.currentTime > 0 && music.currentTime < 2')
    slider.press('Home')
    assert track.evaluate('a => a.paused')
    assert page.locator('#sound-toggle').get_attribute('aria-pressed') == 'true'
    slider.press('ArrowRight')
    assert page.locator('#music-level').inner_text() == '1%'
    page.wait_for_function('() => !music.paused && Math.abs(musicGain.gain.value - .01) < .0001')
    mute.click()
    assert mute.get_attribute('aria-pressed') == 'true' and slider.input_value() == '0'
    assert track.evaluate('a => a.paused') and page.locator('#sound-toggle').get_attribute('aria-pressed') == 'true'
    mute.press('Space')
    assert mute.get_attribute('aria-pressed') == 'false' and slider.input_value() == '1'
    page.locator('#sound-toggle').click()
    assert track.evaluate('a => a.paused') and slider.is_disabled() and mute.is_disabled()
    page.locator('#sound-toggle').click()
    page.wait_for_function('() => !music.paused')
    assert slider.input_value() == '1'
    assert page.locator('#chapter-nav').is_hidden()
    page.evaluate("location.hash = 'translate'")
    exit_dialog = page.get_by_role('dialog', name='퀴즈에서 나갈까요?')
    exit_dialog.wait_for()
    assert track.evaluate('a => a.paused')
    exit_dialog.get_by_role('button', name='이어서 풀기').click()
    page.wait_for_function('() => !music.paused')
    page.locator('#home-link').click()
    page.get_by_role('button', name='나가기', exact=True).click()
    assert track.evaluate('a => a.paused')
    page.reload()
    start_easy_round(page)
    assert slider.input_value() == '1'
    mute.click()
    page.once('dialog', lambda prompt: prompt.accept())
    page.reload()
    start_easy_round(page)
    mute.wait_for()
    assert track.evaluate('a => a.paused') and slider.input_value() == '0'
    mute.click()
    page.wait_for_function('() => !music.paused && Math.abs(musicGain.gain.value - .01) < .0001')
    context.close()
    print(f'Quiz music looping, volume, mute, navigation and saved setting (offline={offline}): passed')


def check_round(browser, width, height, reduced=False, perfect=False):
    mode = 'reduce' if reduced else 'no-preference'
    context = browser.new_context(viewport={'width':width,'height':height}, reduced_motion=mode)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('response', lambda r: errors.append(f'{r.status} {r.url}') if r.status >= 400 else None)
    page.goto(args.url)
    page.evaluate('document.fonts.ready')
    start = page.get_by_role('button', name='10문제 시작하기')
    assert page.get_by_role('heading',name='혼저 옵서', exact=True).is_visible()
    assert page.locator('.welcome-halmang').evaluate('async e => { await e.decode(); return e.currentSrc; }').endswith(
        'happy_still.png' if reduced else 'happy.gif')
    assert start.bounding_box()['y'] + start.bounding_box()['height'] <= height
    page.screenshot(path=args.screenshots / f'home-{width}.png', full_page=True)
    assert page.locator('.welcome-copy .translation').inner_text() == '어서 오십시오'
    assert page.locator('.welcome-copy .intro').inner_text() == '할망과 같이 퀴즈를 풀며 제주어를 익혀요'
    assert page.locator('.welcome-copy').get_by_role('button').count() == 1
    assert page.locator('#voice').evaluate('a => a.paused && !a.hasAttribute("src")')
    chapter_toggle = page.locator('#chapter-toggle')
    if chapter_toggle.is_visible():
        chapter_toggle.click()
    else:
        page.get_by_role('link', name='제주어 게임', exact=True).hover()
    assert page.get_by_role('link', name='할망의 밥상', exact=True).is_visible()
    page.get_by_role('link', name='낱말 퀴즈', exact=True).click()
    page.get_by_role('button', name='놀이 방법').click()
    assert page.get_by_role('dialog').is_visible()
    page.keyboard.press('Escape')
    for card in page.locator('[data-word]').all():
        q = catalog[card.get_attribute('data-word')]
        card.click()
        assert page.locator('dialog .sample').inner_text() == q['sentence']
        page.locator('dialog [data-listen]').click()
        playing(page, q)
        page.get_by_role('button',name='닫기', exact=True).click()
    start_easy_round(page)
    assert page.locator('#chapter-nav').is_hidden() and page.locator('#round-menu').is_visible()
    page.get_by_role('button', name='게임 나가기').click()
    assert page.get_by_role('dialog', name='퀴즈에서 나갈까요?').is_visible()
    page.get_by_role('button', name='이어서 풀기').click()
    missed, words = [], set()
    for i in range(10):
        page.wait_for_selector('.question-sheet')
        q = catalog[page.locator('.question-sheet').get_attribute('data-question')]
        assert q['answer'] not in words and set(q['options']) == set(page.locator('.option-word').all_inner_texts())
        words.add(q['answer'])
        assert page.locator('#prompt').inner_text() == q['prompt'].replace('____','?')
        assert page.locator('.standard-line').inner_text().endswith(q['standard'])
        assert page.locator('.page-count b').inner_text() == str(i + 1)
        assert page.locator('.portrait img').evaluate('async e => {await e.decode(); return e.currentSrc}').endswith('halmang_idle.png')
        if i in (0,1):
            page.get_by_role('button',name='할망의 힌트').click()
            assert page.locator('#hint-text').inner_text() == q['hint']
            src = page.locator('.portrait img').evaluate('async el => { await el.decode(); return el.currentSrc; }')
            assert src.endswith('hint_still.png' if reduced else 'hint.webp')
            if i == 1:
                page.get_by_role('button',name='할망의 힌트').click()
                assert not page.locator('#hint-text').is_visible()
        right = perfect or i % 3 != 1
        choice = q['answer'] if right else next(w for w in q['options'] if w != q['answer'])
        choice_button = page.locator('.option').filter(has=page.get_by_text(choice,exact=True))
        choice_button.scroll_into_view_if_needed()
        before = positions(page)
        choice_button.click()
        assert before == positions(page), (width, q['id'], before, positions(page))
        assert page.locator('#prompt').inner_text() == q['sentence']
        mood = 'happy' if right else 'sad'
        assert page.locator('.portrait img').evaluate('async el => { await el.decode(); return el.currentSrc; }').endswith(
            mood + ('_still.png' if reduced else '.gif' if right else '.webp'))
        assert page.locator('.correct .option-state').inner_text() == '정답'
        if not right:
            missed.append(q)
            assert page.locator('.wrong .option-state').inner_text() == '내가 고른 답'
            assert page.locator('.wrong .option-word').inner_text() == choice
            assert page.locator('.answer-meanings dd').all_inner_texts() == [
                f"{choice} ({q['optionMeanings'][choice]})", f"{q['answer']} ({q['meaning']})"]
            assert page.locator('#voice').evaluate('a => a.paused')
            page.locator('.actions [data-listen]').click()
        playing(page, q)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        if i == 1: page.screenshot(path=args.screenshots / f'answer-{width}.png',full_page=True)
        page.locator('[data-action=next]').click()
    assert page.locator('.score').inner_text().startswith(str(10-len(missed)))
    page.get_by_role('button', name='놀이 방법').click()
    finish_quiz_guide(page, '결과로 돌아가기')
    assert page.locator('#quiz-music').evaluate('a => a.paused')
    assert page.locator('.review-item h3').all_inner_texts() == [q['sentence'] for q in missed]
    assert page.locator('.review-item p').all_inner_texts() == [q['standard'] for q in missed]
    if missed:
        page.locator('.review-item [data-listen]').first.click()
        playing(page, missed[0])
    else:
        assert page.locator('.perfect').is_visible()
    page.screenshot(path=args.screenshots / f'results-{width}.png',full_page=True)
    start_easy_round(page, '다시 풀기')
    page.locator('.question-sheet').wait_for()
    assert page.locator('.page-count b').inner_text() == '1'
    page.locator('#sound-toggle').click()
    q = catalog[page.locator('.question-sheet').get_attribute('data-question')]
    page.locator('.option').filter(has=page.get_by_text(q['answer'],exact=True)).click()
    assert page.locator('#voice').evaluate('a => a.paused && !a.hasAttribute("src")')
    page.locator('#home-link').click()
    page.get_by_role('button',name='나가기',exact=True).click()
    assert start.is_visible() and not errors, errors
    context.close()
    print(f'{width}×{height}, motion={mode}, score={10-len(missed)}/10: passed')


def check_timer(browser):
    page = browser.new_page(viewport={'width':390,'height':844})
    page.clock.install()
    page.add_init_script("""window.playedNotes = [];
        const start = OscillatorNode.prototype.start;
        OscillatorNode.prototype.start = function(...args) {
            playedNotes.push(this.frequency.value);
            return start.apply(this, args);
        };""")
    page.goto(args.url)
    start_easy_round(page)
    page.wait_for_selector('.option')
    label = page.get_by_role('timer')
    assert [round(note) for note in page.evaluate('playedNotes.splice(0)')] == [392, 494, 587]
    assert label.inner_text() == '30초'
    page.clock.fast_forward(10_000)
    assert label.inner_text() == '20초'
    scale = page.locator('.timer-fill').evaluate("el => parseFloat(el.style.transform.slice('scaleX('.length))")
    assert .62 < scale < .69
    page.get_by_role('button', name='놀이 방법').click()
    paused = label.inner_text()
    page.clock.fast_forward(40_000)
    assert label.inner_text() == paused and not page.locator('.feedback').count()
    finish_quiz_guide(page, '이어서 풀기')
    page.wait_for_function('() => timer?.deadline != null && !document.querySelector("dialog").open')
    page.clock.run_for(120)
    page.clock.fast_forward(15_000)
    assert label.inner_text() == '5초'
    warning = page.evaluate('playedNotes.slice()')
    assert len(warning) == 1
    page.get_by_role('button', name='놀이 방법').click()
    page.clock.fast_forward(3000)
    assert label.inner_text() == '5초' and page.evaluate('playedNotes') == warning
    page.keyboard.press('Escape')
    page.wait_for_function('() => timer?.deadline != null && !document.querySelector("dialog").open')
    for seconds in (4, 3, 2, 1):
        page.clock.fast_forward(1000)
        assert label.inner_text() == f'{seconds}초'
        notes = page.evaluate('playedNotes.slice()')
        count = 2 if seconds <= 2 else 1
        assert len(notes) == len(warning) + count
        assert all(note > warning[0] if seconds <= 2 else note == warning[0] for note in notes[-count:])
        warning = notes
    page.clock.fast_forward(1050)
    assert label.inner_text() == '0초'
    assert page.locator('.feedback-title').inner_text() == '시간이 다 됐어요.'
    assert page.locator('.correct').count() == 1 and not page.locator('.wrong').count()
    wrong = page.evaluate('playedNotes.slice()')[len(warning):]
    assert wrong and wrong != warning
    expired = page.locator('.question-sheet').get_attribute('data-question')
    page.locator('.option').first.evaluate('el => el.click()')
    assert page.locator('.feedback-title').inner_text() == '시간이 다 됐어요.'
    for i in range(1,10):
        page.locator('[data-action=next]').click()
        assert label.inner_text() == '30초'
        if i == 1:
            page.clock.fast_forward(28_050)
            assert label.inner_text() == '2초'
            before_answer = page.evaluate('playedNotes.slice()')
        elif i == 2:
            page.locator('#sound-toggle').click()
            page.clock.fast_forward(25_050)
            page.clock.run_for(4000)
        q = catalog[page.locator('.question-sheet').get_attribute('data-question')]
        page.locator('.option').filter(has=page.get_by_text(q['answer'],exact=True)).click()
        frozen = label.inner_text()
        page.clock.fast_forward(31_000)
        assert label.inner_text() == frozen
        if i == 1:
            correct = page.evaluate('playedNotes.slice()')[len(before_answer):]
            assert correct == [784, 1046.5]
    assert page.evaluate('playedNotes') == before_answer + correct
    page.locator('[data-action=next]').click()
    assert page.locator('.score').inner_text().startswith('9')
    assert page.locator('.timeout-tag').inner_text() == '시간 초과'
    assert page.locator('.review-item h3').all_inner_texts() == [catalog[expired]['sentence']]
    page.close()
    print('Countdown, all five warning ticks, final double beeps, pause, mute and answer cutoff: passed')


def check_translation(browser, width):
    page = browser.new_page(viewport={'width':width,'height':844})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(args.url + '/#translate')
    cards = page.locator('.suggestion')
    submit = page.locator('.translation-submit')
    source = page.locator('#source-example')
    result = page.locator('#target-example')
    listen = page.get_by_role('button', name='제주 사투리 듣기', exact=True)
    reset = page.get_by_role('button', name='초기화', exact=True)
    assert cards.count() == 3 and page.locator('.suggestion[aria-pressed=true]').count() == 0
    assert source.get_attribute('placeholder') == '번역할 문장을 적어주세요'
    assert not source.input_value() and not result.inner_text()
    assert submit.is_disabled() and reset.is_disabled() and listen.is_disabled()
    assert page.locator('#source-language').inner_text() == '표준어'
    assert page.locator('#target-language').inner_text() == '제주 사투리'
    assert page.locator('.sentence-listen').count() == 1
    pairs = {q['standard']: q['sentence'] for q in rows}
    for card in cards.all():
        card.click()
        sentence = page.locator('#source-example').input_value()
        source.click()
        assert source.input_value() == sentence
        assert page.locator('#target-example').inner_text() == pairs[sentence]
        assert page.locator('.target-page #jeju-listen').is_visible()
        assert submit.inner_text() == '번역하기'
        page.locator('#swap-languages').click()
        assert page.locator('#source-example').input_value() == pairs[sentence]
        assert page.locator('#target-example').inner_text() == sentence
        assert page.locator('#source-language').inner_text() == '제주 사투리'
        assert page.locator('.source-page #jeju-listen').is_visible()
        assert submit.inner_text() == '번역하기'
        page.locator('#swap-languages').click()
    reset.click()
    assert not source.input_value() and reset.is_disabled() and source.evaluate('e => document.activeElement === e')
    assert submit.is_disabled() and listen.is_disabled() and not result.inner_text()
    check_word_lookup(page)
    for original, translated in [
            ('학교 동산에 동백꽃 많이 피었더라', '학교 동산에 동백고장 하영 피어서라'),
            ('건 어떵 허는 거꽈?', '그건 어떻게 하는 겁니까?')]:
        source.fill(original)
        with page.expect_response('**/api/translate') as response:
            submit.click()
        assert response.value.headers['content-type'].startswith('text/event-stream')
        page.wait_for_function("s => document.querySelector('#target-example').textContent === s", arg=translated)
        assert page.locator('#translation-status').inner_text() == '번역 완료!'
        page.locator('#swap-languages').click()
        assert source.input_value() == translated and result.inner_text() == original
    novel = '할망이영 바당에 강 저녁 먹을 거우다.' if width == 390 else '내일은 어머니와 함께 바다에 가고 싶어요.'
    if width == 390:
        page.locator('#swap-languages').click()
    source.fill(novel)
    language = page.locator('#source-language').inner_text()
    swap = page.locator('#swap-languages')
    with page.expect_response('**/api/translate'):
        submit.click()
    cancel = page.get_by_role('button', name='번역 취소', exact=True)
    assert cancel.is_enabled() and cancel.locator('use').get_attribute('href') == '#close'
    cancel.click()
    assert source.input_value() == novel and page.locator('#source-language').inner_text() == language
    assert not result.inner_text() and page.locator('#translation-message').inner_text() == '번역을 취소했어요.'
    assert page.locator('#translation-dots').is_hidden() and page.locator('#translation-progress').is_hidden()
    assert submit.is_enabled() and swap.locator('use').get_attribute('href') == '#swap'
    page.evaluate(r"""() => {
      window.readings = [];
      const label = document.querySelector('.submit-percent');
      new MutationObserver(records => {
        for (const record of records) for (const node of record.addedNodes) {
          const number = node.textContent.match(/(\d+)%/);
          if (number) readings.push(Number(number[1]));
        }
      }).observe(label, {childList:true});
    }""")
    with page.expect_response('**/api/translate', timeout=210_000) as response:
        submit.click()
        assert cancel.is_enabled() and swap.locator('use').get_attribute('href') == '#close'
        assert page.locator('#translation-dots').is_visible()
    page.wait_for_function("() => document.querySelector('#target-example').textContent.length > 0", timeout=210_000)
    readings = page.evaluate('readings')
    assert readings == sorted(readings) and readings[0] == 0 and readings[-1] == 100 and any(40 < r < 96 for r in readings), readings
    assert swap.is_enabled() and swap.locator('use').get_attribute('href') == '#swap'
    assert page.locator('#translation-dots').is_hidden()
    assert page.locator('#translation-status').inner_text() == '번역 완료!'
    with page.expect_response('**/api/speech', timeout=180_000) as response:
        listen.click()
    expected_jeju = novel if width == 390 else result.inner_text()
    assert response.value.request.post_data_json == {'text':expected_jeju}
    assert response.value.ok and response.value.headers['content-type'] == 'audio/wav'
    page.wait_for_function("() => {const a=document.querySelector('#voice');return a.src.startsWith('blob:') && a.currentTime>0 && a.duration>0}")
    status = page.locator('#speech-status' if width == 390 else '#result-speech-status')
    assert status.inner_text() == '할망 읽는 중'
    assert page.get_by_role('button', name='표준어 듣기').count() == 0
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=args.screenshots / f'translation-{width}.png', full_page=True)
    page.wait_for_function("() => document.querySelector('#voice').ended && !document.querySelector('#speech-message').textContent")
    language = page.locator('#source-language').inner_text()
    reset.click()
    assert page.locator('#source-language').inner_text() == language
    assert not source.input_value() and not result.inner_text()
    assert page.locator('#voice').evaluate('a => a.paused && !a.hasAttribute("src")')
    source.fill('새 입력')
    page.locator('#translation-title').hover()
    source.click()
    assert source.input_value() == '새 입력'
    assert not result.inner_text() and not page.locator('#voice').get_attribute('src')
    open_chapter(page, '제주어 게임')
    start_easy_round(page)
    page.locator('.option').first.wait_for()
    question_id = page.locator('.question-sheet').get_attribute('data-question')
    assert page.locator('#chapter-nav').is_hidden()
    page.evaluate("location.hash = 'translate'")
    exit_dialog = page.get_by_role('dialog', name='퀴즈에서 나갈까요?')
    exit_dialog.wait_for()
    assert page.evaluate('timer.deadline === null')
    exit_dialog.get_by_role('button', name='이어서 풀기').click()
    page.wait_for_function("() => location.hash === '#quiz' && timer.deadline !== null")
    assert page.locator('.question-sheet').get_attribute('data-question') == question_id
    page.evaluate("history.forward()")
    exit_dialog.get_by_role('button', name='나가기', exact=True).click()
    page.locator('#translation-page').wait_for()
    page.go_back()
    page.locator('#welcome').wait_for()
    assert page.evaluate('round === null && timer === null')
    assert not errors, errors
    page.close()
    print(f'{width}px · Standard Korean first, JIT / AI Hub, Qwen3 translation, Jeju-only playback, quiz resume: passed')


def check_word_lookup(page):
    source = page.locator('#source-example')
    result = page.locator('#target-example')
    evidence = page.locator('#word-evidence')
    source.fill('할아버지')
    page.locator('.translation-submit').click()
    evidence.get_by_text('하르방 — 할아버지', exact=True).wait_for()
    assert evidence.locator('li').all_inner_texts() == ['하르방 — 할아버지']
    assert evidence.get_by_role('link').count() == 0
    assert result.inner_text() == '하르방'
    page.locator('#swap-languages').click()
    assert evidence.is_hidden()
    source.fill('하르버지')
    page.locator('.translation-submit').click()
    evidence.get_by_text('하르버지 — 할아버지', exact=True).wait_for()
    assert evidence.get_by_role('link').count() == 0
    assert result.inner_text() == '할아버지'
    page.locator('#swap-languages').click()
    page.locator('#translation-reset').click()
    assert not result.inner_text() and evidence.is_hidden()


def check_offline_translation(browser):
    context = browser.new_context(offline=True, viewport={'width':360,'height':800})
    page = context.new_page()
    page.goto(Path(__file__).with_name('하나라봉.html').resolve().as_uri() + '#translate')
    assert not page.locator('#source-example').input_value()
    page.locator('.suggestion').first.click()
    for _ in range(2):
        page.get_by_role('button', name='제주 사투리 듣기', exact=True).click()
        page.wait_for_function("() => document.querySelector('#voice').currentTime > 0")
        page.locator('#swap-languages').click()
    page.locator('#source-example').fill('어서 오십시오')
    page.locator('.translation-submit').click()
    assert page.locator('#target-example').inner_text() == '혼저 옵서.'
    page.locator('#swap-languages').click()
    page.locator('#source-example').fill('오늘 새로 쓴 문장이에요.')
    page.locator('.translation-submit').click()
    page.get_by_role('button', name='제주 사투리 듣기', exact=True).click()
    assert all('서버판' in page.locator(selector).inner_text() for selector in ('#translation-status','#speech-status'))
    page.locator('#swap-languages').click()
    check_word_lookup(page)
    context.close()
    print('Offline exact pair lookup, Jeju-only recordings before and after swap, server-only guidance: passed')


def check_map_labels(page):
    initial_viewport = page.viewport_size
    page.locator('#atlas-map:not([data-arrival]) .atlas-pin').first.wait_for()
    page.evaluate('document.fonts.ready')
    for width in (320, 390, 580, 821, 1440):
        page.set_viewport_size({'width': width, 'height': 900})
        page.locator('#atlas-map').scroll_into_view_if_needed()
        problems = page.locator('#atlas-spots a').evaluate_all('''links => {
            const map = document.querySelector('#atlas-map').getBoundingClientRect();
            const boxes = links.map(link => link.getBoundingClientRect());
            return links.filter((link, i) => {
                const box = boxes[i];
                const dot = link.querySelector('.pin-dot').getBoundingClientRect();
                const atDot = document.elementFromPoint(dot.x, dot.y);
                return atDot?.closest('a') !== link ||
                    box.left < map.left || box.right > map.right || box.top < map.top || box.bottom > map.bottom ||
                    boxes.some((other, j) => i !== j && box.left < other.right && box.right > other.left &&
                        box.top < other.bottom && box.bottom > other.top);
            }).map(link => link.textContent);
        }''')
        assert not problems, (width, problems)
    page.set_viewport_size(initial_viewport)


def check_atlas(browser, url, offline=False):
    context = browser.new_context(offline=offline, viewport={'width': 390, 'height': 844},
                                  reduced_motion='no-preference')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url + '#explore')
    check_map_labels(page)
    refresh = page.get_by_role('button', name='추천 장소 새로고침')
    places = page.locator('#atlas-places a')
    pins = page.locator('#atlas-spots a').evaluate_all('(links) => links.map(link => link.hash)')
    before = places.all_text_contents()
    refresh.click()
    page.wait_for_function("name => document.querySelector('#atlas-places a').textContent !== name", arg=before[0])
    after = places.all_text_contents()
    recommended = places.evaluate_all('(links) => links.map(link => link.hash)')
    assert len(recommended) == len(set(recommended)) == min(len(pins), 5)
    assert set(recommended).issubset(pins) and after[0] != before[0]
    assert page.locator('#atlas-spots a').count() == len(pins)
    locations = [
        ('iho', '이호테우 말등대', '하얀 말등대', '이호테우축제', '테우', '항구 전경'),
        ('gwandeok', '관덕정', '관덕정 마루', '탐라국 입춘굿', '낭쉐', '관아 전경'),
        ('seongeup', '성읍마을', '초가 마당', '초가 지붕잇기', '집줄', '마을 전경'),
        ('jeongbang', '정방폭포', '폭포 물줄기', '정방탐승', '배를 띄우고', '폭포 전경'),
        ('seongsan', '성산일출봉', '정상 전망대', '해돋이', '수평선', '일출봉 전경'),
        ('handam', '애월 한담 카페거리', '바닷가 테라스', '한담 노을', '서쪽 바다', '카페거리 전경'),
        ('hyeopjae', '협재해수욕장', '비양도 바라보기', '여름 해수욕장', '파라솔', '해변 전경'),
        ('hallim', '한림공원', '쌍용굴 입구', '수국축제', '초여름', '공원 전경'),
        ('hallasan', '한라산', '정상에서', '눈 덮인 백록담', '하얀 능선', '백록담 전경'),
        ('yongmeori', '용머리해안', '절벽의 지층', '밀물', '바윗길', '해안 전경'),
    ]
    for key, title, close_view, event, detail, overview in locations:
        page.locator('.pin-' + key + ' .pin-flag').click()
        page.get_by_role('heading', level=1, name=title).wait_for()
        city = page.frame_locator(f'iframe[title="{title} 포켓시티"]')
        city.locator('#loading').wait_for(state='hidden')
        help_button = city.get_by_role('button', name='조작법')
        assert city.locator('#hint').is_hidden()
        help_button.click()
        assert city.locator('#hint').is_visible()
        help_button.click()
        assert city.locator('#hint').is_hidden()
        city.get_by_role('button', name=close_view, exact=True).click()
        assert city.locator('#viewName').text_content() == close_view
        canvas = city.locator('#fig')
        canvas.focus()
        canvas.press('ArrowLeft')
        assert city.locator('#viewName').text_content() == '자유 시점'
        city.get_by_role('button', name='확대', exact=True).click()
        assert city.get_by_role('heading', name=title).count() == 0
        assert page.locator('.atlas-credit').is_hidden()
        extent = {'seongsan': '1,080 × 1,080 m', 'hallasan': '1,000 × 1,000 m'}.get(key, '200 × 200 m')
        assert extent == city.locator('.metric').inner_text().strip()
        for weather in ('맑은 날', '장맛비'):
            assert city.get_by_text(weather, exact=True).count() == 0
        base = city.get_by_role('radio', name='기본 풍경')
        assert base.is_checked()
        city.get_by_role('radio', name=event).check()
        assert detail in city.locator('#note').inner_text()
        if key == 'hallasan':
            assert city.locator('#viewName').text_content() == '자유 시점'
            city.get_by_role('button', name='위에서', exact=True).click()
        else:
            assert city.get_by_role('button', name=overview).get_attribute('aria-pressed') == 'true'
        base.check()
        assert base.is_checked()
        if key == 'hallasan':
            assert city.get_by_role('button', name='위에서', exact=True).get_attribute('aria-pressed') == 'true'
        before = places.all_text_contents()
        refresh.click()
        page.wait_for_function("name => document.querySelector('#atlas-places a').textContent !== name", arg=before[0])
        current = page.locator('#atlas-places a[aria-current="location"]')
        matching = page.locator(f'#atlas-places a[href="#explore/{key}"]')
        assert current.all_text_contents() == matching.all_text_contents()
        assert city.get_by_role('radio', name='기본 풍경').is_checked()
        page.go_back()
        page.locator('#atlas-map').wait_for()
        assert page.locator('#atlas-detail iframe').count() == 0
        assert page.locator('.atlas-clouds').is_hidden()
    open_chapter(page, '제주어 게임')
    start_easy_round(page)
    page.locator('.question-sheet').wait_for()
    assert page.locator('#chapter-nav').is_hidden()
    page.evaluate("location.hash = 'explore'")
    page.get_by_role('dialog', name='퀴즈에서 나갈까요?').get_by_role('button', name='나가기', exact=True).click()
    page.locator('#atlas-map[data-arrival="playing"] .atlas-clouds').wait_for()
    assert page.evaluate('timer === null && music.paused')
    open_chapter(page, '문장 번역')
    page.locator('#translation-title').wait_for()
    open_chapter(page, '제주 둘러보기')
    page.locator('#atlas-map[data-arrival="playing"] .atlas-clouds').wait_for()
    page.locator('.pin-seongeup .pin-flag').click()
    page.get_by_role('heading', level=1, name='성읍마을').wait_for()
    open_chapter(page, '제주어 게임')
    page.locator('#welcome').wait_for()
    assert page.evaluate('round === null')
    assert not errors, errors
    context.close()
    print(f'Island map, {len(locations)} miniatures, rotation, history and quiz exit (offline={offline}): passed')


def check_uncontested_eggs(browser, url):
    """Both contests must have an AI winner if the player leaves the board alone."""
    page = browser.new_page()
    try:
        page.route('**/api/table/start', lambda route: route.abort())
        page.goto(url.rstrip('/') + '/doksaegi.html')
        nickname = page.locator('#nickname')
        assert nickname.input_value() == ''
        page.evaluate("""() => {
            localStorage.setItem('ds-profile', JSON.stringify({name:'귤밭고양이',tag:'0427'}));
            localStorage.setItem('ds-name', '귤밭고양이');
        }""")
        page.locator('#random-name').click()
        page.reload()
        assert nickname.input_value() == ''
        assert page.locator('#name-tag').is_hidden()
        assert nickname.get_attribute('placeholder') == '닉네임을 입력하세요'
        page.locator('#start').click()
        assert nickname.get_attribute('aria-invalid') == 'true'
        assert page.locator('#nickname-error').inner_text() == '닉네임 입력하세요.'
        assert nickname.evaluate('e => e === document.activeElement')
        page.locator('#random-name').click()
        assert nickname.input_value() and not page.locator('#nickname-error').inner_text()
        nickname.press('Enter')
        page.locator('#countdown').wait_for()
        assert page.locator('#seconds').inner_text() == '40'
        assert not nickname.is_visible()
        page.go_back()
        leave = page.get_by_role('dialog', name='밥상에서 나갈까요?')
        leave.wait_for()
        count = page.locator('#count').inner_text()
        page.wait_for_timeout(1100)
        assert page.locator('#count').inner_text() == count
        leave.get_by_role('button', name='이어서 하기').click()
        page.locator('#seconds', has_text='38').wait_for()
        assert page.locator('#order-caption').is_visible()
        page.locator('#ranks').click()
        page.get_by_role('dialog', name='순위표를 볼까요?').get_by_role('button', name='순위표 보기').click()
        page.locator('#rank-all').click()
        assert page.locator('#ranking').is_visible()
        page.locator('#rank-back').click()
        page.locator('#game').wait_for()
        for _ in range(2):
            page.locator('#order', has_text='마지막 독새기!').wait_for()
            page.locator('.rival-seat.won').wait_for(timeout=2500)
            assert page.locator('#order').inner_text() != '마지막 독새기!'
            assert page.locator('#caption-word').inner_text() == page.locator('#order').inner_text()
            assert page.locator('#score').inner_text() == '0'
    finally:
        page.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(args=['--no-sandbox'])
    check_uncontested_eggs(browser, args.url)
    check_quiz_navigation(browser, args.url)
    check_quiz_navigation(browser, Path(__file__).with_name('하나라봉.html').resolve().as_uri(), offline=True)
    check_atlas(browser, args.url)
    check_atlas(browser, Path(__file__).with_name('하나라봉.html').resolve().as_uri(), offline=True)
    check_music(browser, args.url)
    check_music(browser, Path(__file__).with_name('하나라봉.html').resolve().as_uri(), offline=True)
    check_translation(browser, 390)
    check_translation(browser, 1440)
    check_offline_translation(browser)
    check_timer(browser)
    check_round(browser, 1440, 900)
    check_round(browser, 390, 844, reduced=True)
    check_round(browser, 320, 568, reduced=True, perfect=True)
    browser.close()
print(f"{len(rows)} eligible questions, {len({q['audio'] for q in rows})} sentence recordings: passed")
