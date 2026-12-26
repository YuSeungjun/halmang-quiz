"""A drawn name belongs to the same player across rounds and ranking periods."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from hanarabong import table_scores


class DrawnNamesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = patch.object(table_scores, 'DATABASE', Path(directory.name) / 'scores.sqlite')
        db.start()
        self.addCleanup(db.stop)
        self.players = [f'{i:032x}' for i in range(3)]

    def start(self, player, name='귤밭고양이', tag=None):
        return table_scores.table_request('start', player, {'name': name, 'tag': tag})

    def finish(self, player, name, moves):
        run = self.start(player, name)
        with sqlite3.connect(table_scores.DATABASE) as db:
            db.execute('UPDATE rounds SET started=started-45 WHERE token=?', (run['ticket'],))
        return table_scores.table_request('finish', player, {'ticket': run['ticket'], 'moves': moves})

    def test_best_per_name_on_shared_device_and_across_devices(self):
        first, second, _ = self.players
        self.finish(first, '첫손님', ['hit', 'hit'])
        board = self.finish(first, '새손님', ['hit'])
        self.assertEqual([(r['name'], r['score']) for r in board['rows']], [('첫손님', 250), ('새손님', 100)])
        self.assertEqual(board['me']['name'], '새손님')
        self.assertEqual(self.finish(second, '새손님', ['miss'])['me']['score'], 100)
        self.assertEqual(self.finish(second, '새손님', ['steal', 'hit'])['me']['score'], 350)
        for period in ('today', 'all'):
            board = table_scores.table_request('board', first, {'period': period, 'name': '첫손님'})
            self.assertEqual(board['players'], 2)
            self.assertEqual((board['me']['rank'], board['me']['name']), (2, '첫손님'))

    def test_ten_per_page_and_one_time_migration(self):
        with sqlite3.connect(table_scores.DATABASE) as db:
            db.execute('CREATE TABLE best (day,player,name,score,combo,steals,achieved, PRIMARY KEY(day,player))')
            day = table_scores.day_now()
            rows = [(day, f'{i:032x}', f'사촌{i:02}', 1000 - i // 2, 2, 0, i) for i in range(23)]
            rows.extend([(day, 'a'*32, '사촌03', 900, 1, 0, 80), ('2000-01-01', 'f'*32, '사촌22', 2000, 1, 0, 1)])
            db.executemany('INSERT INTO best VALUES(?,?,?,?,?,?,?)', rows)
        seen = []
        for number, expected in [(1, 10), (2, 10), (3, 3), (4, 3)]:
            board = table_scores.table_request('board', self.players[0], {'page': number, 'name': '사촌22'})
            self.assertEqual((len(board['rows']), board['totalPages'], board['players']), (expected, 3, 23))
            self.assertEqual(board['me']['rank'], 23)
            self.assertEqual(board['page'], min(3, number))
            if number <= 3:
                seen.extend(r['name'] for r in board['rows'])
        self.assertEqual(seen, [f'사촌{i:02}' for i in range(23)])
        all_time = table_scores.table_request('board', self.players[0], {'period': 'all', 'name': '사촌22'})
        self.assertEqual((all_time['me']['score'], all_time['me']['rank'], all_time['players']), (2000, 1, 23))
        with sqlite3.connect(table_scores.DATABASE) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM best').fetchone()[0], len(rows))

    def test_concurrent_draw_and_replay(self):
        with ThreadPoolExecutor(2) as pool:
            rounds = list(pool.map(lambda p: self.start(p, tag='0042'), self.players[:2]))
        names = [r['name'] for r in rounds]
        self.assertIn('귤밭고양이#0042', names)
        self.assertNotEqual(*names)
        with sqlite3.connect(table_scores.DATABASE) as db:
            db.execute('UPDATE rounds SET started=started-45')
        for player, run in zip(self.players, rounds):
            board = table_scores.table_request('finish', player, {'ticket': run['ticket'], 'moves': ['hit']})
            self.assertEqual(board['me']['name'], run['name'])
            self.assertEqual(self.start(player, tag='9999')['name'], run['name'])
        board = table_scores.table_request('board', self.players[0], {'period': 'all'})
        self.assertEqual({r['name'] for r in board['rows']}, set(names))
        with self.assertRaises(ValueError):
            self.start(self.players[2], names[0])

    def test_previous_names_and_custom_names(self):
        old = self.start(self.players[0], '노루#0001')
        with sqlite3.connect(table_scores.DATABASE) as db:
            db.execute('UPDATE rounds SET started=started-45')
        table_scores.table_request('finish', self.players[0], {'ticket': old['ticket'], 'moves': ['hit']})
        draw = self.start(self.players[1], '노루', '0001')
        self.assertNotEqual(draw['name'], '노루#0001')
        board = table_scores.table_request('board', self.players[0], {})
        self.assertEqual(board['me']['name'], '노루#0001')
        for player in self.players:
            self.assertEqual(self.start(player, '노루')['name'], '노루')


if __name__ == '__main__':
    unittest.main()
