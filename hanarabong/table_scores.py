"""Daily scores for the local chopstick game. All visitors play the same KST day."""
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATABASE = Path(os.getenv('HANARABONG_TABLE_DB') or Path(__file__).with_name('runtime') / 'table-scores.sqlite3')
KST = timezone(timedelta(hours=9))


def day_now():
    return datetime.now(KST).date().isoformat()


def ensure_nickname_scores(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='nickname_best'").fetchone():
        return
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("""CREATE TABLE IF NOT EXISTS nickname_best (
            day TEXT NOT NULL, name TEXT NOT NULL, player TEXT NOT NULL, score INTEGER NOT NULL,
            combo INTEGER, steals INTEGER, achieved REAL, PRIMARY KEY(day,name))""")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='best'").fetchone():
            # Older databases kept one best per device. Keep the highest surviving
            # record for each name, using the earliest achievement to break ties.
            db.execute("""INSERT OR IGNORE INTO nickname_best (day,name,player,score,combo,steals,achieved)
                SELECT day,name,player,score,combo,steals,achieved FROM best
                ORDER BY score DESC, achieved, player""")


def round_name(db, player, name, tag):
    """Called within the start transaction so competing draws cannot claim the same name."""
    if tag is None:
        base, _, suffix = name.rpartition('#')
        if base and db.execute('SELECT 1 FROM drawn_names WHERE base=? AND tag=? AND player<>?',
                               (base, suffix, player)).fetchone():
            raise ValueError('이미 뽑힌 별명이에요. 다른 별명을 쓰거나 새로 뽑아 주세요.')
        return name
    if not isinstance(tag, str) or not re.fullmatch('[0-9]{4}', tag):
        raise ValueError('별명 번호를 다시 뽑아 주세요.')
    existing = db.execute('SELECT tag FROM drawn_names WHERE player=? AND base=?', (player, name)).fetchone()
    if existing:
        return f"{name}#{existing['tag']}"
    prefix = name + '#'
    used = {row[0] for row in db.execute("""
        SELECT tag FROM drawn_names WHERE base=?
        UNION SELECT substr(name,-4) FROM nickname_best WHERE substr(name,1,length(name)-4)=? AND player<>?
        UNION SELECT substr(name,-4) FROM rounds WHERE substr(name,1,length(name)-4)=? AND player<>?
    """, (name, prefix, player, prefix, player))}
    if tag in used:
        available = [f'{i:04d}' for i in range(10000) if f'{i:04d}' not in used]
        if not available:
            raise ValueError('이 별명의 번호가 다 찼어요. 다른 별명을 뽑아 주세요.')
        tag = secrets.choice(available)
    db.execute('INSERT INTO drawn_names VALUES (?,?,?)', (player, name, tag))
    return prefix + tag


def scoreboard(db, day, name, period='today', page=1, legacy_pages=None):
    if period == 'today':
        source = "SELECT * FROM nickname_best WHERE day = ?"
        params = (day,)
    elif period == 'all':
        source = """SELECT * FROM (
            SELECT nickname_best.*, ROW_NUMBER() OVER (
                PARTITION BY name ORDER BY score DESC, achieved, day
            ) AS personal_order FROM nickname_best
        ) WHERE personal_order = 1"""
        params = ()
    else:
        raise ValueError('순위 기간을 확인해 주세요.')
    rows = [dict(row) for row in db.execute(f"""
        WITH entries AS ({source})
        SELECT name, score, combo, steals, name = ? AS mine,
               RANK() OVER (ORDER BY score DESC) AS rank
        FROM entries ORDER BY score DESC, achieved, name
    """, (*params, name))]
    me = next((row for row in rows if row['mine']), None)
    target = None
    if me:
        higher = next((row for row in reversed(rows) if row['score'] > me['score']), None)
        target = ({'rank': higher['rank'], 'score': higher['score'], 'gap': higher['score'] - me['score']}
                  if higher else {'rank': None, 'score': me['score'] + 100, 'gap': 100})
    total_pages = max(1, (len(rows) + 9) // 10)
    page = min(page, total_pages)
    start, end = (page - 1) * 10, page * 10
    if legacy_pages is not None:  # Previously opened clients append batches of twenty.
        start, end = 0, legacy_pages * 20
    return {'day': day, 'period': period, 'rows': rows[start:end], 'hasMore': len(rows) > end,
            'page': page, 'totalPages': total_pages,
            'me': me, 'players': len(rows), 'target': target}


def table_request(action, player, data):
    if not re.fullmatch(r'[a-f0-9]{32}', player or ''):
        if action != 'board':
            raise ValueError('플레이어 정보를 확인할 수 없어요.')
        player = ''
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE, timeout=8)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS rounds
            (token TEXT PRIMARY KEY, player TEXT, day TEXT, name TEXT, started REAL, done INTEGER DEFAULT 0)""")
        ensure_nickname_scores(db)
        day = day_now()
        now = time.time()
        if action == 'board':
            legacy = 'pages' in data and 'page' not in data
            page = str(data.get('pages' if legacy else 'page', 1))
            if not re.fullmatch(r'[1-9][0-9]{0,8}', page):
                raise ValueError('순위표 페이지를 확인해 주세요.')
            name = data.get('name', '')
            if not name and player:
                previous = db.execute('SELECT name FROM rounds WHERE player=? AND done=1 ORDER BY started DESC LIMIT 1',
                                      (player,)).fetchone()
                if not previous:
                    previous = db.execute('SELECT name FROM nickname_best WHERE player=? ORDER BY achieved DESC LIMIT 1',
                                          (player,)).fetchone()
                name = previous['name'] if previous else ''
            return scoreboard(db, day, name, data.get('period', 'today'), int(page),
                              int(page) if legacy else None)
        if action == 'start':
            name = data.get('name')
            if not isinstance(name, str) or not name.strip() or len(name.strip()) > 12 or not name.isprintable():
                raise ValueError('별명은 1~12자로 적어 주세요.')
            db.execute('BEGIN IMMEDIATE')
            db.execute("""CREATE TABLE IF NOT EXISTS drawn_names (
                player TEXT NOT NULL, base TEXT NOT NULL, tag TEXT NOT NULL,
                PRIMARY KEY(player,base), UNIQUE(base,tag))""")
            name = round_name(db, player, name.strip(), data.get('tag'))
            token = secrets.token_urlsafe(24)
            db.execute('DELETE FROM rounds WHERE started < ?', (now - 86400,))
            db.execute('INSERT INTO rounds(token, player, day, name, started) VALUES (?,?,?,?,?)',
                       (token, player, day, name, now))
            return {'day': day, 'ticket': token, 'name': name}

        ticket = data.get('ticket')
        if not isinstance(ticket, str):
            raise ValueError('시작한 판을 확인할 수 없어요.')
        db.execute('BEGIN IMMEDIATE')
        run = db.execute('SELECT * FROM rounds WHERE token = ? AND player = ?', (ticket, player)).fetchone()
        if not run or now - run['started'] < 39 or now - run['started'] >= 86400:
            raise ValueError('이 판의 기록을 확인할 수 없어요.')
        if not run['done']:
            moves = data.get('moves')
            if not isinstance(moves, list) or len(moves) > 220:
                raise ValueError('집기 기록이 올바르지 않아요.')
            score = combo = longest = steals = 0
            for move in moves:
                if move == 'miss':
                    combo = 0
                elif move in ('hit', 'steal'):
                    combo += 1
                    longest = max(longest, combo)
                    score += min(200, 50 + 50 * combo)
                    if move == 'steal':
                        score += 100
                        steals += 1
                else:
                    raise ValueError('집기 기록이 올바르지 않아요.')
            db.execute("""INSERT INTO nickname_best (day,player,name,score,combo,steals,achieved) VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(day, name) DO UPDATE SET player=excluded.player, score=excluded.score,
                combo=excluded.combo, steals=excluded.steals, achieved=excluded.achieved
                WHERE excluded.score > nickname_best.score""",
                       (run['day'], player, run['name'], score, longest, steals, now))
            db.execute('UPDATE rounds SET done = 1 WHERE token = ?', (ticket,))
        return scoreboard(db, run['day'], run['name'])
