"""Tests del nucleo de datos: db.py (SQLite), kofi.py (webhook.site)
y dashboard.live_presence/live_vs. Sin frida ni juego — solo stdlib."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'bot'))

import db
import kofi


class TestDB(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_presence_roundtrip(self):
        db.log_presence(self.dir, '2026-12-21T10:00:00', 'u1', 'Ana', 'base')
        db.log_presence(self.dir, '2026-12-21T11:00:00', 'u1', 'Ana',
                        'desconecto')
        ev = db.presence_events(self.dir)
        self.assertIn('u1', ev)
        self.assertEqual([e[2] for e in ev['u1']], ['base', 'desconecto'])

    def test_vs_scores_latest_per_day(self):
        rows = [('mia', 1, 'Ana', 100), ('mia', 2, 'Bob', 50),
                ('rival', 1, 'Foe', 999)]
        db.save_vs(self.dir, '2026-12-21T10:00:00', '2026-12-21',
                   'Lunes', rows)
        # segundo snapshot mismo dia+tema -> pisa al primero
        rows2 = [('mia', 1, 'Ana', 300)]
        db.save_vs(self.dir, '2026-12-21T11:00:00', '2026-12-21',
                   'Lunes', rows2)
        # otro dia
        db.save_vs(self.dir, '2026-12-22T10:00:00', '2026-12-22',
                   'Martes', [('mia', 1, 'Ana', 10)])
        got = db.vs_scores(self.dir, '2026-W52')
        # 2026-12-21 y 22 son W52 -> Ana = 300 (ultimo del 21) + 10 (22)
        self.assertEqual(got.get('Ana'), 310)
        self.assertNotIn('Foe', got)   # rival no cuenta

    def test_kofi_dedup(self):
        events = [
            {'message_id': 'm1', 'type': 'Tip', 'amount': '3',
             'currency': 'USD', 'from_name': 'A', 'message': '',
             'url': '', 'is_public': True, 'tier_name': None,
             'is_subscription_payment': None,
             'verification_token': 'tok', 'ts': 't1'},
            {'message_id': 'm2', 'type': 'Commission', 'amount': '1',
             'currency': 'USD', 'from_name': 'B', 'message': '',
             'url': '', 'is_public': False, 'tier_name': 'Gold',
             'is_subscription_payment': True,
             'verification_token': 'tok', 'ts': 't2'},
            {'message_id': 'm3', 'type': 'Raro', 'amount': '9',
             'currency': 'USD', 'from_name': 'C', 'message': '',
             'url': '', 'is_public': True, 'tier_name': None,
             'is_subscription_payment': None,
             'verification_token': 'tok', 'ts': 't3'},
        ]
        orig = kofi.fetch_events
        kofi.fetch_events = lambda token, per_page=50: events
        try:
            nuevos = kofi.poll(self.dir, 'tok', verify='tok')
            self.assertEqual(len(nuevos), 2)      # m3 tipo raro fuera
            self.assertEqual(kofi.poll(self.dir, 'tok', verify='tok'),
                             [])                   # dedup
            # verify incorrecto -> nada
            kofi.fetch_events = lambda token, per_page=50: [
                dict(events[0], message_id='m9',
                     verification_token='otro')]
            self.assertEqual(kofi.poll(self.dir, 'tok', verify='tok'), [])
        finally:
            kofi.fetch_events = orig


class TestDashboardData(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_live_presence_base_events(self):
        import dashboard
        # 'base' abre sesion igual que 'conecto' (fix b2b490e)
        db.log_presence(self.dir, '2999-01-01T00:00:00', 'u1', 'Ana',
                        'base')
        pres = dashboard.live_presence(self.dir)
        self.assertEqual(pres['Ana']['estado'], 'on')

    def test_live_vs_empty_ok(self):
        import dashboard
        self.assertEqual(dashboard.live_vs(self.dir), {})


if __name__ == '__main__':
    unittest.main()
