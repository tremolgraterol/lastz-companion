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

        # Reconciliacion de oleadas 'base': si Bob estaba en ola 1 pero NO
        # en ola 2 (reinicio del watch), se cierra su sesion (no fantasma 'on')
        td2 = tempfile.mkdtemp()
        try:
            db.log_presence(td2, '2026-12-21T20:00:00', 'u1', 'Ana', 'base')
            db.log_presence(td2, '2026-12-21T20:00:00', 'u2', 'Bob', 'base')
            # Ola 2: 10 min despues solo sigue Ana -> Bob se desconecto
            db.log_presence(td2, '2026-12-21T20:10:00', 'u1', 'Ana', 'base')
            # Semana previa para probar acumulado total > semanal
            db.log_presence(td2, '2026-12-18T10:00:00', 'u2', 'Bob', 'conecto')
            db.log_presence(td2, '2026-12-18T12:00:00', 'u2', 'Bob', 'desconecto')
            p2 = dashboard.live_presence(td2, semana='2026-W52')
            self.assertEqual(p2['Ana']['estado'], 'on')
            self.assertEqual(p2['Bob']['estado'], 'off')
            self.assertEqual(p2['Bob']['min_sem'], 10)
            self.assertEqual(p2['Bob']['min_total'], 130)
            self.assertEqual(p2['Bob']['ses_total'], 2)
        finally:
            import shutil
            shutil.rmtree(td2, ignore_errors=True)

    def test_live_vs_empty_ok(self):
        import dashboard
        self.assertEqual(dashboard.live_vs(self.dir), {})

    def test_member_metrics_and_multi_week_report(self):
        import dashboard
        # W51 (2026-12-20)
        db.save_member_metrics(
            self.dir, '2026-12-20T18:00:00', '2026-12-20',
            [('u1', 'Leader', 5, 30, 173800000, 1700000, 500, 12000, 1, 0),
             ('u2', 'My Farm', 2, 24, 50000000, 10000, 100, 2000, 0, 0)])
        db.save_vs(self.dir, '2026-12-20T18:00:00', '2026-12-20',
                   'prep', [('mia', 1, 'Leader', 500000)])
        # W52 (2026-12-21)
        db.save_member_metrics(
            self.dir, '2026-12-21T20:00:00', '2026-12-21',
            [('u1', 'Leader', 5, 30, 175000000, 1800000, 900, 15000, 1, 0)])
        db.save_vs(self.dir, '2026-12-21T20:00:00', '2026-12-21',
                   'vehiculo', [('mia', 1, 'Leader', 3160895)])
        # segundo snapshot mismo dia/tema no duplica ni pisa con viejo
        db.save_vs(self.dir, '2026-12-21T21:00:00', '2026-12-21',
                   'vehiculo', [('mia', 1, 'Leader', 3200000)])

        wks = db.available_weeks(self.dir)
        self.assertIn('2026-W52', wks)
        self.assertIn('2026-W51', wks)

        f51, r51 = dashboard.live_report(self.dir, '2026-W51')
        self.assertEqual(f51, '2026-12-20')
        by51 = {r['nombre']: r for r in r51}
        self.assertEqual(by51['Leader']['poder'], 173800000)
        self.assertEqual(by51['Leader']['contrib_sem'], 12000)
        self.assertEqual(by51['Leader']['vs_sem'], 500000)
        self.assertTrue(by51['My Farm']['farm'])

        f52, r52 = dashboard.live_report(self.dir, '2026-W52')
        self.assertEqual(f52, '2026-12-21')
        by52 = {r['nombre']: r for r in r52}
        self.assertEqual(by52['Leader']['poder'], 175000000)
        self.assertEqual(by52['Leader']['matanzas'], 1800000)
        self.assertEqual(by52['Leader']['vs_sem'], 3200000)

    def test_import_historial_csv(self):
        import csv
        import dashboard
        hdir = os.path.join(self.dir, 'historial', '2026-12-04')
        os.makedirs(hdir, exist_ok=True)
        for fn, val in (('poder.csv', 95000000), ('matanzas.csv', 450000),
                        ('diario.csv', 1500), ('semanal.csv', 22000)):
            with open(os.path.join(hdir, fn), 'w', newline='',
                      encoding='utf-8-sig') as f:
                w = csv.writer(f)
                w.writerow(['rank', 'nombre', 'valor'])
                w.writerow([1, 'PlayerOne', val])
        wks = dashboard.available_weeks(self.dir)
        self.assertIn('2026-W49', wks)
        fecha, rows = dashboard.live_report(self.dir, '2026-W49')
        self.assertEqual(fecha, '2026-12-04')
        self.assertEqual(rows[0]['nombre'], 'PlayerOne')
        self.assertEqual(rows[0]['poder'], 95000000)
        self.assertEqual(rows[0]['matanzas'], 450000)
        self.assertEqual(rows[0]['contrib_sem'], 22000)

    def test_effort_score_formula_and_4w_vs(self):
        import dashboard
        # 5 semanas de VS (W48..W52): para W52 solo suman W49+W50+W51+W52 (4 sem)
        for dia, wscore_top, wscore_low in (
            ('2026-11-26', 9999999, 0),   # W48 -> fuera de ventana de 4 sem
            ('2026-12-03', 1000, 100),    # W49
            ('2026-12-10', 2000, 200),    # W50
            ('2026-12-17', 3000, 300),    # W51
            ('2026-12-21', 4000, 400),    # W52 (actual)
        ):
            db.save_vs(self.dir, dia + 'T12:00:00', dia, 'dia',
                       [('mia', 1, 'Top', wscore_top),
                        ('mia', 2, 'Low', wscore_low),
                        ('mia', 3, 'Departed', 5000)])
        db.save_member_metrics(
            self.dir, '2026-12-21T12:00:00', '2026-12-21',
            [('u1', 'Top', 5, 30, 150000000, 2000000, 1000, 25000, 1, 0),
             ('u2', 'Low', 1, 20, 40000000, 10000, 100, 500, 0, 0)])

        _, rows = dashboard.live_report(self.dir, '2026-W52')
        by = {r['nombre']: r for r in rows}
        # Ex-miembros solo presentes en VS se filtran cuando existe roster
        self.assertNotIn('Departed', by)
        # 4 semanas exactas: 1000+2000+3000+4000 = 10000 (W48 excluida)
        self.assertEqual(by['Top']['vs_4w'], 10000)
        self.assertEqual(by['Low']['vs_4w'], 1000)
        self.assertEqual(by['Top']['vs_4w_wks'], 4)
        # Mejor=100 en los 4 parametros -> raw=400*30=12000, score_hq=100.0
        self.assertEqual(by['Top']['score_raw'], 12000.0)
        self.assertEqual(by['Top']['score_hq'], 100.0)
        # Peor=1 en los 4 parametros -> raw=4*20=80, score_hq=0.7
        self.assertEqual(by['Low']['score_raw'], 80.0)
        self.assertEqual(by['Low']['score_hq'], round(80.0 * 100.0 / 12000.0, 1))
        # Score general tambien ordena Top > Low en escala 0..100
        self.assertGreater(by['Top']['score'], by['Low']['score'])

    def test_general_tracking_deltas_presence_and_states(self):
        import datetime as dt
        import dashboard
        now_ms = int(dt.datetime.now().timestamp() * 1000)
        off4d_ms = now_ms - 4 * 86400 * 1000
        # Dia 1 (baseline) y Dia 2 (actual) en W52
        db.save_member_metrics(
            self.dir, '2026-12-21T10:00:00', '2026-12-21',
            [('u1', 'BurnedFighter', 4, 27, 110_000_000, 200_000, 5000, 60000, 1, 0),
             ('u2', 'AFKUser', 3, 25, 90_000_000, 30_000, 0, 0, 1, 0),
             ('u3', 'ShortCarry', 3, 26, 100_000_000, 100_000, 4000, 50000, 0, now_ms),
             ('u4', 'Quitter', 1, 23, 35_000_000, 20_000, 0, 0, 0, off4d_ms),
             ('u5', 'Alpha Farm', 1, 25, 80_000_000, 50_000, 1000, 10000, 0, now_ms)])
        db.save_member_metrics(
            self.dir, '2026-12-22T10:00:00', '2026-12-22',
            [('u1', 'BurnedFighter', 4, 27, 95_000_000, 215_000, 12000, 100000, 1, 0),
             ('u2', 'AFKUser', 3, 25, 90_000_000, 30_000, 0, 0, 1, 0),
             ('u3', 'ShortCarry', 3, 26, 104_000_000, 101_000, 10000, 85000, 0, now_ms),
             ('u4', 'Quitter', 1, 23, 32_000_000, 20_000, 0, 0, 0, off4d_ms),
             ('u5', 'Alpha Farm', 1, 25, 81_000_000, 50_000, 2000, 15000, 0, now_ms),
             ('u6', 'NewWhale', 5, 30, 170_000_000, 1_500_000, 8000, 8000, 1, 0)])
        db.save_vs(self.dir, '2026-12-22T10:00:00', '2026-12-22', 'dia',
                   [('mia', 1, 'BurnedFighter', 18_000_000),
                    ('mia', 2, 'ShortCarry', 12_000_000),
                    ('mia', 3, 'NewWhale', 5_000_000),
                    ('mia', 4, 'AFKUser', 0),
                    ('mia', 5, 'Quitter', 0)])
        # Presencia: AFKUser conectado 4h sin producir; ShortCarry solo 45 min
        db.log_presence(self.dir, '2026-12-21T10:00:00', 'u2', 'AFKUser', 'conecto')
        db.log_presence(self.dir, '2026-12-21T14:00:00', 'u2', 'AFKUser', 'desconecto')
        db.log_presence(self.dir, '2026-12-21T10:00:00', 'u3', 'ShortCarry', 'conecto')
        db.log_presence(self.dir, '2026-12-21T10:45:00', 'u3', 'ShortCarry', 'desconecto')

        _, rows = dashboard.live_report(self.dir, '2026-W52')
        by = {r['nombre']: r for r in rows}

        # AFKUser conectado 4h con 0 produccion -> 0 puntos y estado 'sin_aporte'
        self.assertEqual(by['AFKUser']['min_sem'], 240)
        self.assertEqual(by['AFKUser']['score'], 0.0)
        self.assertEqual(by['AFKUser']['estado_key'], 'sin_aporte')

        # BurnedFighter perdio -15M pero hizo +15k kills + VS top -> guerra, score alto
        self.assertEqual(by['BurnedFighter']['delta_poder'], -15_000_000)
        self.assertEqual(by['BurnedFighter']['delta_kills'], 15_000)
        self.assertEqual(by['BurnedFighter']['motivo_poder'], 'guerra')
        self.assertGreaterEqual(by['BurnedFighter']['score'], 75.0)

        # Quitter perdio -3M sin actividad y 4d off -> abandono + inactivo
        self.assertEqual(by['Quitter']['delta_poder'], -3_000_000)
        self.assertEqual(by['Quitter']['motivo_poder'], 'abandono')
        self.assertEqual(by['Quitter']['estado_key'], 'inactivo')

        # NewWhale no existia en baseline -> nuevo protegido, deltas en 0 (no inflados)
        self.assertTrue(by['NewWhale']['nuevo'])
        self.assertEqual(by['NewWhale']['delta_poder'], 0)
        self.assertEqual(by['NewWhale']['delta_kills'], 0)
        self.assertEqual(by['NewWhale']['estado_key'], 'nuevo')

        # Alpha Farm separada como granja
        self.assertEqual(by['Alpha Farm']['estado_key'], 'farm')

        # ShortCarry con solo 45 min online y gran aporte -> eficiente con score alto
        self.assertEqual(by['ShortCarry']['min_sem'], 45)
        self.assertGreaterEqual(by['ShortCarry']['score'], 60.0)
        self.assertEqual(by['ShortCarry']['estado_key'], 'eficiente')

        # KPI counts para barra de Informes
        import reports
        kcnt = reports.report_kpi_counts(rows)
        self.assertEqual(kcnt['total'], 6)
        self.assertEqual(kcnt['farm'], 1)
        self.assertEqual(kcnt['nuevo'], 1)
        self.assertEqual(kcnt['inactivo'], 1)
        self.assertEqual(kcnt['sin_aporte'], 1)
        self.assertEqual(kcnt['eficiente'], 1)
        self.assertEqual(kcnt['perdida_poder'], 2)  # BurnedFighter + Quitter

        # KPIs personales con posicion DENTRO DE LA ALIANZA (nunca global)
        pk = reports.player_kpis(self.dir, 'ShortCarry', semana='2026-W52')
        self.assertTrue(pk['found'])
        self.assertEqual(pk['poder_n'], 6)
        self.assertEqual(pk['poder_rank'], 2)   # NewWhale(170M) > ShortCarry(104M)
        self.assertEqual(pk['kills_rank'], 3)   # NewWhale(1.5M) > BurnedFighter(215K) > ShortCarry(101K)
        self.assertEqual(pk['contrib_rank'], 2) # BurnedFighter(100K) > ShortCarry(85K)
        self.assertEqual(pk['vs_sem_rank'], 2)  # BurnedFighter(18M) > ShortCarry(12M)
        self.assertEqual(pk['vs_today_rank'], 2)
        self.assertEqual(pk['vs_today_n'], 5)   # 5 filas en 'mia' del duelo
        self.assertEqual(pk['vs_today_dia'], '2026-12-22')
        self.assertEqual(len(pk['vs_today_top5']), 3)  # solo >0 en el duelo
        self.assertEqual(pk['vs_today_top5'][0][1], 'BurnedFighter')
        self.assertEqual(pk['counts']['total'], 6)
        self.assertEqual(pk['score_n'], 5)      # 5 cuentas principales (sin farm)
        self.assertEqual(pk['score_rank'], 2)   # BurnedFighter > ShortCarry


class TestChatbotFilters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # CI corre solo con stdlib (sin frida instalado)
        import types
        if not sys.modules.get('frida'):
            try:
                import frida  # noqa: F401
            except ImportError:
                sys.modules['frida'] = types.ModuleType('frida')

    def test_detect_lang_multilingual(self):
        import lastz_agent as la
        self.assertEqual(
            la._detect_lang("Pour le canyon clash vous aligner 1 ou 2 equipes?"),
            'frances')
        self.assertEqual(
            la._detect_lang("C'est vrai que bella de blood rose apparait la semaine prochaine?"),
            'frances')
        self.assertEqual(
            la._detect_lang("Y a quelqu'un qui veux qu'on echange nos codes d'invitation?"),
            'frances')
        self.assertEqual(la._detect_lang("Baby Kim? She will not join"), 'ingles')
        self.assertEqual(la._detect_lang("ты добрался ?"), 'ruso')
        self.assertEqual(la._detect_lang("영웅지원 하고 가세요~!!!"), 'coreano')
        self.assertEqual(la._detect_lang("Vỗ tay chào đón chiến hữu mới"), 'vietnamita')
        self.assertEqual(la._detect_lang("cuando se gastan los badges?"), 'espanol')

    def test_social_chat_ignored_and_game_questions_allowed(self):
        import lastz_agent as la
        called = []
        orig_llm = la.llm_answer
        la.llm_answer = lambda text, sender, context=None, timeout=60: (
            called.append(text) or 'LLM_OK')
        try:
            # Charlas sociales y preguntas personales de progreso -> silencio (ni KB ni LLM)
            for msg in (
                "estás ahí?",
                "You're here already?? Hahaha",
                "Baby Kim? She will not join 😅",
                "how do you feel kae",
                "ты добрался ?",
                "Les amis mon point faible dans le jeu c'est les recherches technologiques . Vous en etes ou vous?",
                "where are you guys at with research?",
                "Trem, show me your tech?",
                "en qué nivel vas de investigación?",
            ):
                self.assertIsNone(la.responder(msg, 'User'), f"no debio responder: {msg}")
            self.assertEqual(called, [])
            # Guard de idioma: rechaza salida en espanol para pregunta en frances/ingles
            import chatbot as _cb
            self.assertTrue(_cb._lang_mismatch('frances', 'Yo estoy en el nivel 18 con el Peace Shield listo'))
            self.assertFalse(_cb._lang_mismatch('frances', "Pour les recherches, priorise Peace Shield d'abord."))
            self.assertFalse(_cb._lang_mismatch('espanol', 'Prioriza Peace Shield primero.'))

            # Preguntas en frances NO disparan el KB fijo en espanol (van al LLM en frances)
            r_inv = la.responder(
                "Y a quelqu'un qui veux qu'on echange nos codes d'invitation?",
                'PlayerFR')
            self.assertEqual(r_inv, 'LLM_OK')
            r_fr = la.responder(
                "Pour le canyon clash vous aligner 1 ou 2 equipes?", 'PlayerFR')
            self.assertEqual(r_fr, 'LLM_OK')
            r_bella = la.responder(
                "C'est vrai que bella de blood rose apparait la semaine prochaine?",
                'PlayerFR')
            self.assertEqual(r_bella, 'LLM_OK')
            # Preguntas reales en frances SIN '?' (ej. enlace/duracion Alliance Recognition)
            r_ar1 = la.responder(
                "Quelqu'un a le lien pour voir la durée des recherches pour reconnaissance alliance",
                'PlayerFR')
            self.assertEqual(r_ar1, 'LLM_OK')
            r_ar2 = la.responder(
                "Je trouve le cout en badges mais pas les durées",
                'PlayerFR')
            self.assertEqual(r_ar2, 'LLM_OK')
            # Pregunta sobre paliers/recompensas del evento Navidad en frances
            r_xmas = la.responder(
                "Le maximum c'est 5000 metres. Mais on n'a aucune recompense ? Il n'y a pas de paliers?",
                'PlayerFR')
            self.assertEqual(r_xmas, 'LLM_OK')
            # Espanol claro del KB sigue respondiendo rapido
            r_es = la.responder("como funciona el radar?", 'User')
            self.assertIn('radar', r_es.lower())

            # Temporada 2 Everfrost Era: RAG recupera las secciones verificadas de S2
            kb_txt = _cb._load_game_knowledge()
            sel_glory = _cb._kb_select(kb_txt, "como se gana gloria personal en season 2?")
            self.assertIn('Everfrost Era', sel_glory)
            self.assertIn('first kills', sel_glory)
            sel_spear = _cb._kb_select(kb_txt, "how do I get Super Fuel in Spear Forging?")
            self.assertIn('Super Fuel', sel_spear)
            self.assertIn('saquear', sel_spear)
            sel_ac = _cb._kb_select(kb_txt, "requisitos para AC2 en everfrost?")
            self.assertIn('40 miembros', sel_ac)
        finally:
            la.llm_answer = orig_llm


class TestDomainModules(unittest.TestCase):
    """Verifica que los modulos de negocio son independientes (sin Frida/Tk)
    y mantienen compatibilidad con lastz_agent y dashboard."""

    def test_domain_modules_standalone(self):
        import config
        import lua_scripts
        import chatbot
        import alliance_data
        import reports

        # config + lua_scripts
        self.assertIn('llm_enabled', config.CFG)
        self.assertTrue(lua_scripts.LUA_WATCH_CLAIMS)
        self.assertIn('GetResDonateRestCount', lua_scripts.LUA_WATCH_CLAIMS)
        self.assertIn('AlScienceNumFresh', lua_scripts.LUA_WATCH_CLAIMS)
        self.assertIn('CanDonateScience', lua_scripts.LUA_WATCH_CLAIMS)
        self.assertTrue(lua_scripts.LUA_MEMBERS_DUMP)

        # chatbot funciona directo sin pasar por lastz_agent
        self.assertEqual(chatbot._detect_lang('cuando se gastan los badges?'), 'espanol')
        self.assertIn('radar', chatbot.responder('como funciona el radar?', 'U').lower())

        # alliance_data: formateo de gift code en noticias oficiales
        msg = alliance_data._news_message(
            {'title': 'Regalo'},
            {'content': 'Código: ABC123 - 25 de diciembre'})
        self.assertIn('ABC123', msg)
        self.assertIn('last-z.com/giftCenter', msg)

        # alliance_data: 3 recordatorios diarios VS (00:00, 08:00, 16:00) sin duplicados ni rafagas
        import datetime as dt
        d0 = dt.datetime(2026, 12, 23, 3, 15)
        self.assertEqual(alliance_data.vs_due_slot(d0, [0, 8, 16], []), '2026-12-23:0')
        self.assertIsNone(alliance_data.vs_due_slot(d0, [0, 8, 16], ['2026-12-23:0']))
        d8 = dt.datetime(2026, 12, 23, 10, 0)
        self.assertEqual(alliance_data.vs_due_slot(d8, [0, 8, 16], []), '2026-12-23:8')
        d16 = dt.datetime(2026, 12, 23, 18, 30)
        self.assertEqual(alliance_data.vs_due_slot(d16, [0, 8, 16], ['2026-12-23:0', '2026-12-23:8']), '2026-12-23:16')
        self.assertIsNone(alliance_data.vs_due_slot(d16, [0, 8, 16], ['2026-12-23:16']))

        # reports: re-export identico en dashboard
        import dashboard
        self.assertIs(dashboard.live_report, reports.live_report)
        self.assertIs(dashboard.live_presence, reports.live_presence)

    def test_chat_report_triggers_and_officer_gate(self):
        import datetime as dt
        import shutil
        import reports
        td = tempfile.mkdtemp(prefix='lastz_chatrep_')
        try:
            now_ms = int(dt.datetime.now().timestamp() * 1000)
            off5d = now_ms - 5 * 86400 * 1000
            db.save_member_metrics(
                td, '2026-12-21T10:00:00', '2026-12-21',
                [('u1', 'BossR5', 5, 30, 170_000_000, 500_000, 10000, 80000, 1, 0),
                 ('u2', 'OficialR4', 4, 27, 110_000_000, 200_000, 5000, 60000, 1, 0),
                 ('u3', 'MemberR3', 3, 25, 90_000_000, 30_000, 0, 0, 1, 0),
                 ('u4', 'GhostR1', 1, 22, 35_000_000, 10_000, 0, 0, 0, off5d)])
            db.save_member_metrics(
                td, '2026-12-22T10:00:00', '2026-12-22',
                [('u1', 'BossR5', 5, 30, 172_000_000, 505_000, 12000, 100000, 1, 0),
                 ('u2', 'OficialR4', 4, 27, 98_000_000, 210_000, 9000, 85000, 1, 0),
                 ('u3', 'MemberR3', 3, 25, 90_000_000, 30_000, 0, 0, 1, 0),
                 ('u4', 'GhostR1', 1, 22, 31_000_000, 10_000, 0, 0, 0, off5d)])
            db.save_vs(td, '2026-12-22T10:00:00', '2026-12-22', 'dia',
                       [('mia', 1, 'BossR5', 15_000_000),
                        ('mia', 2, 'OficialR4', 12_000_000)])
            db.log_presence(td, '2026-12-21T10:00:00', 'u3', 'MemberR3', 'conecto')
            db.log_presence(td, '2026-12-21T13:00:00', 'u3', 'MemberR3', 'desconecto')

            # Permisos: solo R4/R5
            self.assertTrue(reports.is_officer(td, 'BossR5'))
            self.assertTrue(reports.is_officer(td, 'OficialR4'))
            self.assertFalse(reports.is_officer(td, 'MemberR3'))
            self.assertFalse(reports.is_officer(td, 'GhostR1'))
            self.assertFalse(reports.is_officer(td, 'Desconocido'))

            # Todos los comandos producen chunks <= 255 chars y sin prefijo '!'
            for cmd in ('!reporte', '!report', '!top', '!vs',
                        '!sinaporte', '!nooutput', '!bajas', '!loss',
                        '!inactivos', '!inactive',
                        '!jugador BossR5', '!player OficialR4',
                        '!comandos', '!cmds', '!metodo', '!method', '!formula'):
                self.assertTrue(reports.is_report_cmd(cmd))
                chunks = reports.format_chat_report(td, cmd)
                self.assertTrue(chunks, f'sin salida para {cmd}')
                for ch in chunks:
                    self.assertLessEqual(len(ch), 255, f'muy largo ({len(ch)}): {ch}')
                    self.assertFalse(ch.startswith('!'))

            # Encabezado autoexplicativo de !top y formula exacta en !metodo
            top_txt = ' '.join(reports.format_chat_report(td, '!top'))
            self.assertIn('Score (0-100', top_txt)
            met_es = ' '.join(reports.format_chat_report(td, '!metodo'))
            self.assertIn('85%', met_es)
            self.assertIn('15%', met_es)
            self.assertEqual(reports.normalize_report_cmd('metodo', allow_bare=True), '!metodo')
            self.assertEqual(reports.normalize_report_cmd('formula!', allow_bare=False), '!formula')
            # RAG de KB: "top de que es? poder?" debe cargar primero la seccion de Reportes y comandos
            import chatbot as _cb
            import config as _cfg
            kb_sel = _cb._kb_select(_cfg._load_game_knowledge(), 'top de que es? poder?')
            self.assertIn('## Reportes y comandos del bot', kb_sel)
            self.assertIn('85% Producción real', kb_sel)

            # Contenido esperado
            sa_txt = ' '.join(reports.format_chat_report(td, '!sinaporte'))
            self.assertIn('MemberR3', sa_txt)
            loss_txt = ' '.join(reports.format_chat_report(td, '!bajas'))
            self.assertIn('OficialR4', loss_txt)
            self.assertIn('Guerra', loss_txt)
            self.assertIn('GhostR1', loss_txt)
            self.assertIn('Aband', loss_txt)
            ina_txt = ' '.join(reports.format_chat_report(td, '!inactivos'))
            self.assertIn('GhostR1', ina_txt)
            pl_txt = reports.format_chat_report(td, '!jugador BossR5')[0]
            self.assertIn('R5·HQ30', pl_txt)
            self.assertIn('172.0M(+2.0M)', pl_txt)
            self.assertIn('505.0K(+5.0K)', pl_txt)
            self.assertIsNone(reports.format_chat_report(td, 'hola equipo'))

            # Ex-miembro: estaba el 2026-12-21, ya no esta el 2026-12-22 -> consultable en historico
            db.save_member_metrics(
                td, '2026-12-21T10:00:00', '2026-12-21',
                [('u9', 'MovedPlayer', 2, 25, 73_700_000, 28_000, 0, 11_040, 0, 0)])
            db.save_vs(td, '2026-12-21T10:00:00', '2026-12-21', 'dia',
                       [('mia', 50, 'MovedPlayer', 946_950)])
            ex_list = reports.former_members_report(td)
            self.assertEqual([x['nombre'] for x in ex_list], ['MovedPlayer'])
            self.assertEqual(ex_list[0]['vs_sem'], 946_950)
            ex_es = reports.format_chat_report(td, '!jugador MovedPlayer')[0]
            self.assertIn('Ex(12-21)', ex_es)
            self.assertIn('73.7M', ex_es)
            self.assertIn('947.0K', ex_es)
            ex_en = reports.format_chat_report(td, '!player MovedPlayer')[0]
            self.assertIn('Former(12-21)', ex_en)
            # Ficha detallada + timeline + resumen copiable
            det = reports.player_detail(td, ex_list[0], lang='en')
            self.assertEqual(det['nombre'], 'MovedPlayer')
            self.assertEqual(det['uid'], 'u9')
            self.assertEqual(len(det['metrics']), 1)
            self.assertEqual(len(det['vs']), 1)
            self.assertIn('MovedPlayer', det['summary'])
            self.assertIn('2026-12-21', det['full_text'])

            # Duelo de hoy (!duel / !vs today / !vs hoy) + totales mia vs rival
            today_s = dt.date.today().isoformat()
            db.save_vs(td, today_s + 'T11:00:00', today_s, 'Building',
                       [('mia', 1, 'BossR5', 18_500_000),
                        ('mia', 2, 'OficialR4', 11_200_000),
                        ('rival', 1, 'EnemyOne', 22_000_000)])
            vt = db.vs_today(td, today_s)
            self.assertIsNotNone(vt)
            self.assertEqual(vt['mia_total'], 29_700_000)
            self.assertEqual(vt['rival_total'], 22_000_000)
            # Dia siguiente (hora juego UTC adelantada a fecha local) -> vs_today() devuelve el mas reciente
            tom_s = (dt.date.today() + dt.timedelta(days=1)).isoformat()
            db.save_vs(td, tom_s + 'T00:10:00', tom_s, 'crecimiento',
                       [('mia', 1, 'BossR5', 500_000), ('rival', 1, 'EnemyOne', 300_000)])
            vt_latest = db.vs_today(td)
            self.assertEqual(vt_latest['dia'], tom_s)
            self.assertEqual(vt_latest['mia_total'], 500_000)
            # Limpiar fila futura para no alterar las aserciones de hoy abajo
            con_tmp = db.connect(td)
            con_tmp.execute('DELETE FROM vs_snapshots WHERE dia=?', (tom_s,))
            con_tmp.commit()
            con_tmp.close()
            for cmd in ('!duel', '!duelo', '!vs today', '!vs hoy', '!duel 5'):
                self.assertTrue(reports.is_report_cmd(cmd))
                self.assertTrue(reports.is_public_report_cmd(cmd))
                ch = reports.format_chat_report(td, cmd)
                self.assertTrue(ch)
                joined = ' '.join(ch)
                self.assertIn('BossR5', joined)
                self.assertIn('29.7M', joined)
                self.assertIn('22.0M', joined)
                for c in ch:
                    self.assertLessEqual(len(c), 255)

            # Permisos publicos vs gestion
            self.assertTrue(reports.is_public_report_cmd('!vs'))
            for priv in ('!reporte', '!top', '!sinaporte', '!bajas',
                         '!inactivos', '!jugador BossR5', '!comandos'):
                self.assertFalse(reports.is_public_report_cmd(priv))

            # Deteccion en lenguaje natural sin '!'
            self.assertEqual(
                reports.detect_natural_report_cmd("So, if I want today's duel rankings?"),
                '!vs today')
            self.assertEqual(
                reports.detect_natural_report_cmd("¿cómo va el duelo de hoy?"),
                '!vs hoy')
            self.assertEqual(
                reports.detect_natural_report_cmd("what are today's duel scores?"),
                '!vs today')
            self.assertEqual(
                reports.detect_natural_report_cmd("show me the weekly duel rankings"),
                '!vs week')
            self.assertEqual(
                reports.detect_natural_report_cmd("who is inactive?"),
                '!inactive')
            self.assertEqual(
                reports.detect_natural_report_cmd("¿quién está sin aporte?"),
                '!sinaporte')
            self.assertEqual(
                reports.detect_natural_report_cmd("who lost power this week?"),
                '!loss')

            # Variantes humanas reales (ej. en r4r5: "Reporte!", "reporte", "@Officer reporte")
            self.assertEqual(reports.normalize_report_cmd('Reporte!'), '!reporte')
            self.assertEqual(reports.normalize_report_cmd('¡Reporte!'), '!reporte')
            self.assertEqual(reports.normalize_report_cmd('/reporte'), '!reporte')
            self.assertEqual(reports.normalize_report_cmd('Sin aporte!'), '!sinaporte')
            self.assertEqual(reports.normalize_report_cmd('reporte', allow_bare=True), '!reporte')
            self.assertIsNone(reports.normalize_report_cmd('reporte', allow_bare=False))
            self.assertEqual(
                reports.normalize_report_cmd(
                    '<color=#f88722><link=abc><u>@Officer</u></link> </color>reporte',
                    allow_bare=True),
                '!reporte')
            self.assertIsNone(reports.normalize_report_cmd('en este momento!', allow_bare=True))
            self.assertIsNone(reports.normalize_report_cmd('buen día con todos!', allow_bare=True))
            self.assertIsNone(
                reports.normalize_report_cmd(
                    '<color=#f88722><link=abc><u>@Officer</u></link> </color>no funciona 🙃',
                    allow_bare=True))

            # Charla casual -> None (cero falsos positivos)
            for casual in (
                "today's duel is crazy",
                "nice duel today guys",
                "I scored 5M in duel today",
                "is today's duel science?",
                "good morning everyone",
                "!vs today",
            ):
                self.assertIsNone(
                    reports.detect_natural_report_cmd(casual),
                    f'falso positivo para: {casual}')
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_science_advisor_priorities(self):
        import reports
        raw = '\n'.join([
            'HQ\t26',
            '1\t1.0000\t1\t1\t1\tNuevo Hogar',
            '6\t1.0000\t1\t5\t2\tConstrucción de Refugio',
            '7\t1.0000\t1\t8\t3\tTropas de Élite',
            '22\t0.3881\t1\t8\t4\tEntrenamiento de héroes',
            '8\t0.7333\t1\t14|6;100\t5\tGestión de la Sede General',
            '9\t0.2349\t1\t16|7;100\t6\tEstrategias Militares',
            '10\t0.1944\t1\t18|9;15\t7\tAsedio para Tomar',
            '11\t0.0000\t0\t18|9;45\t8\tEscudo de Paz',
            '4\t0.5574\t1\t10|1;50\t12\tReconocimiento de la alianza',
            '5\t0.2000\t1\t10|1;50\t13\tAlianza Totalmente Armada',
        ])
        parsed = reports.parse_science_dump(raw)
        self.assertEqual(parsed['hq'], 26)
        self.assertAlmostEqual(parsed['tabs']['4']['pro'], 55.7)
        self.assertEqual(parsed['tabs']['4']['name'], 'Reconocimiento de la alianza')

        # Martes (solo recursos): recomienda Gestión de la Sede General hoy y guardar insignias para miércoles
        adv_tue = reports.science_advice(parsed['tabs'], hq_level=26, weekday=1, lang='es')
        self.assertFalse(adv_tue['is_badge_day'])
        txt_tue = ' '.join(adv_tue['recommendations'])
        self.assertIn('Gestión de la Sede General', txt_tue)
        self.assertIn('Reconocimiento de la alianza', txt_tue)
        by_tue = {r['tab_id']: r for r in adv_tue['rows']}
        self.assertEqual(by_tue[8]['status_key'], 'priority')
        self.assertEqual(by_tue[11]['status_key'], 'locked')
        self.assertEqual(by_tue[10]['status_key'], 'hold')
        self.assertEqual(by_tue[5]['status_key'], 'hold')

        # Miércoles (insignias): prioriza Reconocimiento de la alianza (tab 4), Entrenamiento héroes (<50%) y Estrategias Militares (->45%)
        adv_wed = reports.science_advice(parsed['tabs'], hq_level=26, weekday=2, lang='en')
        self.assertTrue(adv_wed['is_badge_day'])
        by_wed = {r['tab_id']: r for r in adv_wed['rows']}
        self.assertEqual(by_wed[4]['status_key'], 'priority')
        self.assertEqual(by_wed[22]['status_key'], 'priority')
        self.assertEqual(by_wed[9]['status_key'], 'priority')
        self.assertEqual(by_wed[10]['status_key'], 'hold')

    def test_former_member_current_location_and_player_card(self):
        import shutil
        import reports
        td = tempfile.mkdtemp(prefix='lastz_formerloc_')
        try:
            # Dia 1: ActiveOne y MovedPlayer estaban en la alianza
            db.save_member_metrics(
                td, '2026-12-22T10:00:00', '2026-12-22',
                [('1001', 'ActiveOne', 4, 27, 120_000_000, 300_000, 1000, 60000, 1, 0),
                 ('2002', 'MovedPlayer', 3, 25, 85_000_000, 150_000, 500, 35000, 0, 0),
                 ('csv:legacy', 'OldLegacy', 0, 0, 70_000_000, 40_000, 0, 12000, 0, 0)])
            # Dia 2: solo queda ActiveOne -> MovedPlayer y OldLegacy pasan a ex-miembros
            db.save_member_metrics(
                td, '2026-12-25T10:00:00', '2026-12-25',
                [('1001', 'ActiveOne', 4, 27, 121_000_000, 305_000, 1200, 62000, 1, 0)])

            # Guardamos ubicacion actual de MovedPlayer (con rename + nueva alianza)
            self.assertTrue(db.save_former_location(
                td, '2002', nombre_now='MovedRenamed', al_abbr='ALLY',
                al_name='Friendly Ally', rango=3, nivel=26,
                poder=88_000_000, matanzas=155_000, server_id=123, ban_type=0))
            # csv: legacy no debe guardarse
            self.assertFalse(db.save_former_location(td, 'csv:legacy', al_abbr='XXX'))

            locs = db.former_locations(td)
            self.assertIn('2002', locs)
            self.assertEqual(locs['2002']['al_abbr'], 'ALLY')

            import i18n
            prev_lang = i18n._LANG
            try:
                i18n._LANG = 'es'
                f_es = reports.former_members_report(td)
                by_nm = {r['nombre']: r for r in f_es}
                self.assertEqual(by_nm['MovedPlayer']['estado_lbl'], 'Ex (12-22)')
                self.assertEqual(by_nm['MovedPlayer']['cur_ally_abbr'], 'ALLY')
                self.assertEqual(by_nm['OldLegacy']['estado_lbl'], 'Ex (12-22)')

                i18n._LANG = 'en'
                f_en = reports.former_members_report(td)
                by_en = {r['nombre']: r for r in f_en}
                self.assertEqual(by_en['MovedPlayer']['estado_lbl'], 'Former (12-22)')

                # Ficha de jugador incluye ubicacion actual + rename
                det = reports.player_detail(td, by_nm['MovedPlayer'], lang='es')
                self.assertIsNotNone(det)
                self.assertIn('[ALLY] Friendly Ally', det['cur_location'])
                self.assertIn('MovedRenamed', det['cur_location'])
                self.assertIn('[ALLY]', det['summary'])

                # Comando de chat !jugador / !player incluye destino actual
                chunks = reports.format_chat_report(td, '!player MovedPlayer', default_lang='en')
                self.assertTrue(chunks)
                self.assertIn('[ALLY]', chunks[0])

                # _former_loc_tick del agente procesa 1 ex-miembro real y guarda en DB
                import lastz_agent as la
                orig_rd = la._RANK_DIR
                la._RANK_DIR = td
                try:
                    ag = la.LastZAgent()
                    db.save_member_metrics(
                        td, '2026-12-22T10:00:00', '2026-12-22',
                        [('3003', 'SecondEx', 2, 24, 60_000_000, 10_000, 0, 5000, 0, 0)])
                    ag.lookup_user = lambda uid, wait=1.2: dict(
                        uid=str(uid), nombre_now='SecondEx', al_abbr='NEW',
                        al_name='New Alliance', rango=2, nivel=24,
                        poder=61_000_000, matanzas=10_500, server_id=123, ban_type=0)
                    ag._former_loc_tick({})
                    locs2 = db.former_locations(td)
                    self.assertIn('3003', locs2)
                    self.assertEqual(locs2['3003']['al_abbr'], 'NEW')
                finally:
                    la._RANK_DIR = orig_rd
            finally:
                i18n._LANG = prev_lang
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_daily_report_by_weekday_and_consolidated(self):
        import shutil
        import reports
        td = tempfile.mkdtemp(prefix='lastz_daily_')
        try:
            # Semana 2026-W52:
            # Lun 2026-12-21 (Vehiculo), Mar 2026-12-22 (Edificios), Mie 2026-12-23 (Ciencia)
            db.save_member_metrics(
                td, '2026-12-21T20:00:00', '2026-12-21',
                [('u1', 'SciAce', 4, 27, 100_000_000, 100_000, 5_000, 10_000, 1, 0),
                 ('u2', 'BuildKing', 3, 26, 90_000_000, 80_000, 4_000, 9_000, 1, 0),
                 ('u3', 'Slacker', 2, 24, 70_000_000, 20_000, 0, 0, 1, 0)])
            db.save_member_metrics(
                td, '2026-12-22T20:00:00', '2026-12-22',
                [('u1', 'SciAce', 4, 27, 101_000_000, 100_000, 6_000, 16_000, 1, 0),
                 ('u2', 'BuildKing', 3, 26, 96_000_000, 80_000, 9_000, 18_000, 1, 0),
                 ('u3', 'Slacker', 2, 24, 70_000_000, 20_000, 0, 0, 1, 0)])
            db.save_member_metrics(
                td, '2026-12-23T20:00:00', '2026-12-23',
                [('u1', 'SciAce', 4, 27, 104_000_000, 102_000, 11_000, 27_000, 1, 0),
                 ('u2', 'BuildKing', 3, 26, 96_000_000, 80_000, 2_000, 20_000, 1, 0),
                 ('u3', 'Slacker', 2, 24, 69_000_000, 20_000, 0, 0, 1, 0)])

            # VS por dia: Martes gana BuildKing; Miercoles arrasa SciAce; Jueves solo VS (sin member_metrics)
            db.save_vs(td, '2026-12-22T20:00:00', '2026-12-22', 'edificios',
                       [('mia', 1, 'BuildKing', 25_000_000),
                        ('mia', 2, 'SciAce', 5_000_000),
                        ('rival', 1, 'EnemyA', 20_000_000)])
            db.save_vs(td, '2026-12-23T20:00:00', '2026-12-23', 'ciencia',
                       [('mia', 1, 'SciAce', 40_000_000),
                        ('mia', 2, 'BuildKing', 4_000_000),
                        ('rival', 1, 'EnemyA', 30_000_000)])
            db.save_vs(td, '2026-12-24T20:00:00', '2026-12-24', 'heroes',
                       [('mia', 1, 'BuildKing', 12_000_000),
                        ('rival', 1, 'EnemyA', 10_000_000)])

            # Presencia separada por dia: Slacker estuvo 2h el miercoles sin aportar
            db.log_presence(td, '2026-12-22T10:00:00', 'u2', 'BuildKing', 'conecto')
            db.log_presence(td, '2026-12-22T12:00:00', 'u2', 'BuildKing', 'desconecto')
            db.log_presence(td, '2026-12-23T10:00:00', 'u1', 'SciAce', 'conecto')
            db.log_presence(td, '2026-12-23T11:00:00', 'u1', 'SciAce', 'desconecto')
            db.log_presence(td, '2026-12-23T14:00:00', 'u3', 'Slacker', 'conecto')
            db.log_presence(td, '2026-12-23T16:00:00', 'u3', 'Slacker', 'desconecto')

            # 1) Agenda de los 7 dias de la semana con actividades y disponibilidad real
            sched_es = reports.week_days_schedule(td, '2026-W52', lang='es')
            self.assertEqual(len(sched_es), 7)
            self.assertEqual(sched_es[0]['theme'], 'Vehículo')
            self.assertEqual(sched_es[2]['theme'], 'Ciencia')
            self.assertTrue(sched_es[2]['has_vs'])
            self.assertTrue(sched_es[2]['has_metrics'])
            self.assertTrue(sched_es[2]['has_presence'])
            self.assertTrue(sched_es[3]['has_vs'])
            self.assertFalse(sched_es[3]['has_metrics'])
            self.assertFalse(sched_es[6]['has_data'])
            self.assertIn('(—)', sched_es[6]['label'])

            sched_en = reports.week_days_schedule(td, '2026-W52', lang='en')
            self.assertEqual(sched_en[2]['theme'], 'Science')
            self.assertEqual(sched_en[5]['theme'], 'Combat')

            # 2) Miercoles (Ciencia): deltas 1-dia (22 -> 23), contrib_dia y VS solo de ese dia
            f_wed, r_wed = reports.live_report(td, '2026-W52', fecha='2026-12-23')
            self.assertEqual(f_wed, '2026-12-23')
            by_w = {r['nombre']: r for r in r_wed}
            self.assertEqual(by_w['SciAce']['period_mode'], 'day')
            self.assertEqual(by_w['SciAce']['fecha_base'], '2026-12-22')
            self.assertEqual(by_w['SciAce']['delta_poder'], 3_000_000)   # 104M - 101M
            self.assertEqual(by_w['SciAce']['delta_kills'], 2_000)
            self.assertEqual(by_w['SciAce']['contrib_view'], 11_000)     # contrib_dia, no 27k sem
            self.assertEqual(by_w['SciAce']['vs_view'], 40_000_000)      # solo miercoles
            self.assertEqual(by_w['SciAce']['vs_sem'], 45_000_000)       # acumulado semanal intacto
            self.assertEqual(by_w['SciAce']['min_dia'], 60)              # 1h miercoles
            self.assertEqual(by_w['SciAce']['period_vs_team'], 44_000_000)
            self.assertEqual(by_w['SciAce']['period_vs_rival'], 30_000_000)
            self.assertEqual(by_w['BuildKing']['min_dia'], 0)            # las 2h fueron el martes
            self.assertGreater(by_w['SciAce']['score'], by_w['BuildKing']['score'])
            self.assertEqual(by_w['Slacker']['estado_key'], 'sin_aporte')
            self.assertEqual(by_w['Slacker']['motivo_poder'], 'abandono')

            # Ficha de jugador en modo diario refleja etiquetas/valores del dia
            det_w = reports.player_detail(td, by_w['SciAce'], lang='es')
            self.assertIn('VS día 40,000,000', det_w['summary'])
            self.assertIn('Contrib 11,000', det_w['summary'])

            # 3) Martes (Edificios): gana BuildKing en su dia (+6M poder, 25M VS)
            f_tue, r_tue = reports.live_report(td, '2026-W52', fecha='2026-12-22')
            self.assertEqual(f_tue, '2026-12-22')
            by_t = {r['nombre']: r for r in r_tue}
            self.assertEqual(by_t['BuildKing']['vs_view'], 25_000_000)
            self.assertEqual(by_t['BuildKing']['delta_poder'], 6_000_000)
            self.assertEqual(by_t['BuildKing']['min_dia'], 120)
            self.assertGreater(by_t['BuildKing']['score'], by_t['SciAce']['score'])

            # 4) Jueves (solo VS, sin member_metrics): no hereda contribucion ni deltas de miercoles
            f_thu, r_thu = reports.live_report(td, '2026-W52', fecha='2026-12-24')
            self.assertEqual(f_thu, '2026-12-24')
            by_th = {r['nombre']: r for r in r_thu}
            self.assertEqual(by_th['BuildKing']['vs_view'], 12_000_000)
            self.assertEqual(by_th['BuildKing']['contrib_view'], 0)
            self.assertEqual(by_th['BuildKing']['delta_poder'], 0)

            # 5) Domingo sin datos -> lista vacia limpia
            f_sun, r_sun = reports.live_report(td, '2026-W52', fecha='2026-12-27')
            self.assertEqual(f_sun, '2026-12-27')
            self.assertEqual(r_sun, [])

            # 6) Consolidado semanal (fecha=None) mantiene la suma completa de la semana
            _, r_wk = reports.live_report(td, '2026-W52')
            by_wk = {r['nombre']: r for r in r_wk}
            self.assertEqual(by_wk['SciAce']['period_mode'], 'week')
            self.assertEqual(by_wk['SciAce']['vs_view'], 45_000_000)
            self.assertEqual(by_wk['BuildKing']['vs_view'], 41_000_000)
            self.assertEqual(by_wk['SciAce']['contrib_view'], 27_000)

            # 7) Comandos de chat por dia de la semana / actividad (!duelo, !vs, !reporte)
            self.assertEqual(reports.normalize_report_cmd('duelo miercoles', allow_bare=True), '!duelo miercoles')
            self.assertEqual(reports.normalize_report_cmd('reporte martes', allow_bare=True), '!reporte martes')
            d_wed = ' '.join(reports.format_chat_report(td, '!duelo miercoles'))
            self.assertIn('2026-12-23', d_wed)
            self.assertIn('Ciencia', d_wed)
            self.assertIn('SciAce(40.0M)', d_wed)
            d_tue = ' '.join(reports.format_chat_report(td, '!vs tue'))
            self.assertIn('2026-12-22', d_tue)
            self.assertIn('Buildings', d_tue)
            self.assertIn('BuildKing(25.0M)', d_tue)
            rep_wed = ' '.join(reports.format_chat_report(td, '!reporte ciencia'))
            self.assertIn('2026-12-23', rep_wed)
            self.assertIn('Ciencia', rep_wed)
            self.assertIn('SciAce(40.0M)', rep_wed)
            d_empty = ' '.join(reports.format_chat_report(td, '!duelo domingo'))
            self.assertIn('2026-12-27', d_empty)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_svs_save_week_and_config_hot_reload(self):
        import datetime as dt
        import json
        import shutil
        import config
        import lastz_agent as la

        td = tempfile.mkdtemp(prefix='lastz_cfg_')
        orig_base = config.BASE_DIR
        orig_cfg = dict(config.CFG)
        try:
            config.BASE_DIR = td
            cfg_path = os.path.join(td, 'config.json')
            with open(cfg_path, 'w', encoding='utf-8') as f:
                json.dump({'svs_save_week': False, 'vs_day_speedups': True,
                           'heal_speedup': True, 'vs_briefing': True}, f)
            config.reload_config_if_changed(force=True)
            self.assertFalse(config.CFG['svs_save_week'])

            ag = la.LastZAgent()
            # Miercoles (weekday 2) con modo normal -> incluye cola 6 (ciencia) + cola 3 (hospital)
            ag._game_now = lambda: dt.datetime(2026, 12, 23, 10, 0, tzinfo=dt.timezone.utc)
            plan_norm = ag._su_plan_lua()
            self.assertIn('[3]={4}', plan_norm)
            self.assertIn('[6]={1,3,6,7}', plan_norm)

            # Activar svs_save_week en disco -> reload_config_if_changed muta CFG in-place
            with open(cfg_path, 'w', encoding='utf-8') as f:
                json.dump({'svs_save_week': True, 'vs_day_speedups': True,
                           'heal_speedup': True, 'vs_briefing': True}, f)
            # asegurar mtime distinto en sistemas con resolucion baja
            st = os.stat(cfg_path)
            os.utime(cfg_path, (st.st_atime + 2, st.st_mtime + 2))
            chg = config.reload_config_if_changed()
            self.assertEqual(chg.get('svs_save_week'), True)
            self.assertTrue(config.CFG['svs_save_week'])

            # En svs_save_week: mantiene curas hospital [3]={4}, pausa speedups VS de Mie/Vie
            plan_save_wed = ag._su_plan_lua()
            self.assertIn('[3]={4}', plan_save_wed)
            self.assertNotIn('[6]=', plan_save_wed)
            ag._game_now = lambda: dt.datetime(2026, 12, 25, 10, 0, tzinfo=dt.timezone.utc)
            plan_save_fri = ag._su_plan_lua()
            self.assertIn('[3]={4}', plan_save_fri)
            self.assertNotIn("['*']=", plan_save_fri)
        finally:
            config.BASE_DIR = orig_base
            config.CFG.clear()
            config.CFG.update(orig_cfg)
            config._CFG_MTIMES = config._cfg_mtimes()
            shutil.rmtree(td, ignore_errors=True)

    def test_sunday_vs_settlement_and_zero_score_rank(self):
        import shutil
        import reports
        td = tempfile.mkdtemp(prefix='lastz_sun_')
        try:
            db.save_member_metrics(
                td, '2026-12-27T06:00:00', '2026-12-27',
                [('u1', 'Ace', 4, 27, 120_000_000, 200_000, 1000, 60000, 1, 0),
                 ('u2', 'Hero', 3, 26, 90_000_000, 100_000, 500, 40000, 1, 0)])
            # Lun ganado (con filas duplicadas heredadas en rival/mia -> deben dedup ambos lados)
            db.save_vs(td, '2026-12-21T20:00:00', '2026-12-21', 'vehiculo',
                       [('mia', 1, 'Ace', 50_000_000), ('mia', 2, 'Hero', 30_000_000),
                        ('mia', 1, 'Ace', 50_000_000), ('mia', 2, 'Hero', 30_000_000),
                        ('rival', 1, 'Foe', 60_000_000), ('rival', 1, 'Foe', 60_000_000)])
            db.save_vs(td, '2026-12-22T20:00:00', '2026-12-22', 'edificios',
                       [('mia', 1, 'Hero', 25_000_000), ('mia', 2, 'Ace', 15_000_000),
                        ('rival', 1, 'Foe', 55_000_000)])
            db.save_vs(td, '2026-12-27T06:00:00', '2026-12-27', 'prep',
                       [('mia', 1, 'Ace', 0), ('mia', 2, 'Hero', 0),
                        ('rival', 1, 'Foe', 0)])

            pk = reports.player_kpis(td, 'Hero', semana='2026-W52')
            self.assertEqual(pk['vs_today'], 0)
            self.assertEqual(pk['vs_today_rank'], 0)  # nunca rango falso para 0
            self.assertTrue(pk['vs_is_settlement'])
            ws = pk['vs_week_summary']
            self.assertIsNotNone(ws)
            self.assertEqual(ws['days_won'], 1)
            self.assertEqual(ws['days_lost'], 1)
            self.assertEqual(ws['mia_total'], 120_000_000)
            self.assertEqual(ws['rival_total'], 115_000_000)
            self.assertEqual(ws['top5'][0][1], 'Ace')
            self.assertEqual(ws['top5'][0][2], 65_000_000)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_week_rollover_no_ghost_members_and_roster_fallback(self):
        """Al cruzar a una nueva semana ISO UTC (ej. W53) antes del primer
        member_metrics de esa semana:
          1) Se puebla el roster activo desde la ultima foto reciente (sin '—'
             en rango/HQ/poder/matanzas).
          2) vs_4w NO filtra ex-miembros de semanas anteriores en 'Todos'."""
        import shutil
        import reports
        td = tempfile.mkdtemp(prefix='lastz_roll_')
        try:
            # Semana W51: habia un ex-miembro que puntuo en VS
            db.save_vs(td, '2026-12-18T18:00:00', '2026-12-18', 'crecimiento',
                       [('mia', 1, 'OldExMember', 40_000_000),
                        ('mia', 2, 'ActiveA', 30_000_000)])
            # Domingo W52 (2026-12-27): solo quedan ActiveA y ActiveB en la alianza
            db.save_member_metrics(
                td, '2026-12-27T22:45:00', '2026-12-27',
                [('u1', 'ActiveA', 4, 28, 130_000_000, 400_000, 2000, 50000, 1, 0),
                 ('u2', 'ActiveB', 3, 26, 95_000_000, 180_000, 1000, 30000, 0, 0)])
            # Lunes W53 UTC (2026-12-28): ya llego VS de W53, aun no hay member_metrics en W53
            db.save_vs(td, '2026-12-27T22:48:00', '2026-12-28', 'vehiculo',
                       [('mia', 1, 'ActiveA', 2_700_000),
                        ('mia', 2, 'ActiveB', 0)])

            _, rows = reports.live_report(td, '2026-W53')
            names = [r['nombre'] for r in rows]
            self.assertEqual(len(rows), 2)
            self.assertNotIn('OldExMember', names)
            by_nm = {r['nombre']: r for r in rows}
            self.assertEqual(by_nm['ActiveA']['rango'], 4)
            self.assertEqual(by_nm['ActiveA']['nivel'], 28)
            self.assertEqual(by_nm['ActiveA']['poder'], 130_000_000)
            self.assertEqual(by_nm['ActiveA']['matanzas'], 400_000)
            self.assertEqual(by_nm['ActiveA']['vs_sem'], 2_700_000)
            self.assertEqual(by_nm['ActiveA']['vs_4w'], 32_700_000)
            self.assertEqual(by_nm['ActiveA']['contrib_sem'], 0)
            self.assertGreater(by_nm['ActiveA']['score'], by_nm['ActiveB']['score'])

            # Proteccion contra reset domingo noche: MAX(contrib_sem) semanal +
            # preservacion dentro del mismo dia en save_member_metrics
            db.save_member_metrics(
                td, '2026-12-26T20:00:00', '2026-12-26',
                [('u1', 'ActiveA', 4, 28, 129_000_000, 395_000, 3000, 95_000, 1, 0),
                 ('u2', 'ActiveB', 3, 26, 94_000_000, 179_000, 1500, 62_000, 0, 0)])
            # Simula sobrescritura tardia del domingo con 0 tras reset semanal
            db.save_member_metrics(
                td, '2026-12-27T23:15:00', '2026-12-27',
                [('u1', 'ActiveA', 4, 28, 130_000_000, 400_000, 0, 0, 1, 0),
                 ('u2', 'ActiveB', 3, 26, 95_000_000, 180_000, 0, 0, 0, 0)])
            _, w52 = db.member_metrics_for_week(td, '2026-W52')
            by52 = {m['uid']: m for m in w52}
            self.assertEqual(by52['u1']['contrib_sem'], 95_000)
            self.assertEqual(by52['u2']['contrib_sem'], 62_000)
            # En el mismo dia 2026-12-27, save_member_metrics tampoco bajo de 2000->0
            self.assertEqual(by52['u1']['contrib_dia'], 2000)

            # Respaldo semanal atomico de SQLite (ranking/backups/lastz_YYYY-Www.db)
            bp = db.backup_weekly(td, semana='2026-W52', min_interval_sec=0)
            self.assertIsNotNone(bp)
            self.assertTrue(os.path.exists(bp))
            bkps = db.list_backups(td)
            self.assertTrue(any(fn == 'lastz_2026-W52.db' for fn, _, _, _ in bkps))
            # Mutar la BD y restaurar desde el respaldo -> crea safety backup y recupera datos
            db.save_member_metrics(
                td, '2026-12-26T22:00:00', '2026-12-26',
                [('u9', 'MutatedOnly', 1, 10, 1_000_000, 0, 0, 0, 0, 0)])
            ok_r, safety_p = db.restore_backup(td, bp)
            self.assertTrue(ok_r)
            self.assertTrue(os.path.exists(safety_p))
            _, restored = db.member_metrics_for_day(td, '2026-12-26')
            self.assertEqual({m['uid'] for m in restored}, {'u1', 'u2'})
            # Archivo invalido es rechazado limpiamente
            bad_f = os.path.join(td, 'not_a_db.db')
            with open(bad_f, 'w', encoding='utf-8') as f:
                f.write('corrupt')
            ok_bad, _ = db.restore_backup(td, bad_f)
            self.assertFalse(ok_bad)
        finally:
            shutil.rmtree(td, ignore_errors=True)


class TestChatbotLiveContext(unittest.TestCase):
    """Tests del skill de contexto pre-respuesta, filtro @mencion, gate
    anti-alucinacion de estado/horario y limpieza de spinner LM Studio."""

    def test_live_context_retrieves_older_tyrant_and_blocks_hallucination(self):
        import chatbot
        # 1) Sin evidencia en historial ni anuncios -> preguntas de estado/horario = silencio
        empty_hist = [
            ('PlayerA', 'hola gente', '08:10'),
            ('PlayerB', 'todo bien', '08:12'),
            ('PlayerC', 'ya fue el tirano? lo poneis a horas distintas?', '08:15'),
        ]
        called = []
        mock_llm = lambda text, sender, context=None, live_context=None: (
            called.append((text, live_context)) or 'RESPUESTA')
        self.assertIsNone(chatbot.responder(
            'ya fue el tirano? lo poneis a horas distintas?', 'PlayerC',
            context=empty_hist, llm_fn=mock_llm))
        self.assertEqual(called, [])

        # 2) Con evidencia hace 20 mensajes (fuera de los ultimos 10) -> skill
        #    recupera menciones previas con timestamp y dispara LLM con CONTEXTO EN VIVO
        long_hist = [
            ('Leader', '<color=#f88722>@All </color>30 seconds to Tyrant', '07:14'),
            ('Leader', 'The golden number at Tyrant is 750mn, 38 got it this time.', '07:31'),
        ] + [('Other%d' % i, 'charla de arena #%d' % i, '07:%02d' % (35 + i))
             for i in range(18)] + [
            ('PlayerC', 'ya fue el tirano? lo poneis a horas distintas?', '08:40'),
        ]
        ctx_txt, has_ev, stats = chatbot.build_live_context(
            'ya fue el tirano? lo poneis a horas distintas?',
            history=long_hist,
            announcements=['Tyrant runs at 16:00 UTC every 2 days'],
            game_now='Mon 2026-12-28 08:40 (UTC-2)',
            sender='PlayerC',
        )
        self.assertTrue(has_ev)
        self.assertGreaterEqual(stats['hits'], 2)
        self.assertIn('[07:14] Leader: @All 30 seconds to Tyrant', ctx_txt)
        self.assertIn('Tyrant runs at 16:00 UTC', ctx_txt)
        ans = chatbot.responder(
            'ya fue el tirano? lo poneis a horas distintas?', 'PlayerC',
            context=long_hist, llm_fn=mock_llm,
            live_context=ctx_txt, has_live_evidence=has_ev)
        self.assertEqual(ans, 'RESPUESTA')
        self.assertEqual(len(called), 1)
        self.assertIn('CONTEXTO EN VIVO', called[0][1])

        # 3) Repregunta corta ("cual es la hora normalmente?") sin evidencia -> silencio
        called.clear()
        followup_no_ev = [
            ('PlayerC', 'el tirano ya paso', '08:41'),
            ('PlayerC', 'cual es la hora normalmente? para estar atento', '08:42'),
        ]
        # El propio mensaje anterior de PlayerC sobre tirano cuenta solo si aporta dato,
        # pero con historial vacio de anuncios y sin menciones de otro -> probar con otro tema sin evidencia:
        self.assertIsNone(chatbot.responder(
            'a que hora ponen el canyon hoy?', 'PlayerC',
            context=[('PlayerA', 'buenos dias', '08:00')], llm_fn=mock_llm))
        self.assertEqual(called, [])

    def test_directed_mention_filter_and_lms_loader_cleanup(self):
        import chatbot
        # Mencion explicita a otro jugador -> ignorado
        msg_other = (
            '<color=#3982c6><link=eyJ1aWQiOiIxIn0=><u>@OtherUser</u></link> </color>'
            'did you read the mail stated SvS: 792 ?')
        self.assertTrue(chatbot._directed_to_other(msg_other, me='MyNick'))
        self.assertIsNone(chatbot.responder(msg_other, 'Leader', me='MyNick'))
        # @All NO se ignora
        msg_all = '<color=#f88722>@All </color>como funciona el radar?'
        self.assertFalse(chatbot._directed_to_other(msg_all, me='MyNick'))
        self.assertIn('radar', chatbot.responder(msg_all, 'Leader', me='MyNick').lower())
        # @MiNick NO se ignora
        msg_me = '<color=#3982c6><link=eyJ1aWQiOiIyIn0=><u>@MyNick</u></link> </color>como funciona el radar?'
        self.assertFalse(chatbot._directed_to_other(msg_me, me='MyNick'))
        self.assertIn('radar', chatbot.responder(msg_me, 'Leader', me='MyNick').lower())

        # Limpieza de spinner "Loading qwen/qwen3.5-9b 0% ⠋ ..."
        noisy = (
            '\x1b[2KLoading qwen/qwen3.5-9b 0% ⠋ '
            'Loading qwen/qwen3.5-9b 52% ⠙ '
            'Loading qwen/qwen3.5-9b 100% ⠹\n'
            'Sí, el Tirano ya fue a las 07:14 hora del juego.'
        )
        self.assertEqual(
            chatbot._clean_lms_output(noisy),
            'Sí, el Tirano ya fue a las 07:14 hora del juego.')

    def test_gift_code_extraction_and_news_seen_persistence(self):
        import json
        import alliance_data
        import lastz_agent as la

        # Formato nuevo oficial ("Código de canje: LOOTNOW")
        msg_es = alliance_data._news_message(
            {'title': 'Código especial del sitio web oficial'},
            {'content': '¡Aquí tienes el Código del Martes!\n\n'
                        'Código de canje: LOOTNOW\n'
                        'Período de validez: 22 de diciembre, 00:00 - 29 de diciembre, 00:00'})
        self.assertIn('Gift code: LOOTNOW', msg_es)
        self.assertIn('exp 29 de diciembre', msg_es)

        # Formato en ingles ("Redemption code: NEWYEAR26")
        msg_en = alliance_data._news_message(
            {'title': 'Official Special Code'},
            {'content': 'Redemption code: NEWYEAR26\nValid: Dec 29 - Jan 5'})
        self.assertIn('Gift code: NEWYEAR26', msg_en)
        self.assertIn('exp Jan 5', msg_en)

        # _watch_state_load preserva news_seen aunque cambie de dia
        td = tempfile.mkdtemp()
        try:
            st_path = os.path.join(td, '.watch_state.json')
            with open(st_path, 'w', encoding='utf-8') as f:
                json.dump({'date': '2020-01-01', 'news_seen': ['id1', 'id2'],
                           'vs_slots_done': ['2020-01-01:0'], 'vsme': 999}, f)
            a = la.LastZAgent.__new__(la.LastZAgent)
            a._WATCH_STATE = st_path
            loaded = a._watch_state_load()
            self.assertEqual(loaded.get('news_seen'), ['id1', 'id2'])
            self.assertEqual(loaded.get('vs_slots_done'), ['2020-01-01:0'])
            self.assertNotIn('vsme', loaded)
        finally:
            import shutil
            shutil.rmtree(td, ignore_errors=True)

    def test_snapshot_cadence_and_post_donate_force_cooldown(self):
        import time as _time
        import lastz_agent as la

        a = la.LastZAgent.__new__(la.LastZAgent)
        calls = {'rank': 0, 'sci': 0}
        a.rank_export = lambda quiet=True: (calls.__setitem__('rank', calls['rank'] + 1) or 10)
        a.science_snapshot = lambda st=None: (calls.__setitem__('sci', calls['sci'] + 1) or {'tabs': {}})
        a._watch_state_save = lambda st: None
        a._game_now = lambda: __import__('datetime').datetime(2026, 12, 28, 12, 0)

        now = _time.time()
        # Reciente (<10min) sin force -> no corre
        st = {'rank_snap_ts': now - 300, 'tech_ts': now - 300}
        a._rank_snapshot(st, force=False)
        self.assertEqual(calls, {'rank': 0, 'sci': 0})

        # Con force tras donar (>2min desde ultimo) -> refresca rank, NO tech (<30min)
        a._rank_snapshot(st, force=True)
        self.assertEqual(calls, {'rank': 1, 'sci': 0})

        # Segundo force inmediato (<2min cooldown anti-spam) -> bloqueado
        a._rank_snapshot(st, force=True)
        self.assertEqual(calls, {'rank': 1, 'sci': 0})

        # Tras >10min en rank y >30min en tech -> corren ambos
        st['rank_snap_ts'] = now - 650
        st['tech_ts'] = now - 1900
        a._rank_snapshot(st, force=False)
        self.assertEqual(calls, {'rank': 2, 'sci': 1})

    def test_connect_ro_and_dashboard_degraded_guard(self):
        import sqlite3
        import dashboard
        td = tempfile.mkdtemp()
        try:
            db.save_member_metrics(
                td, '2026-12-28T10:00:00', '2026-12-28',
                [('u1', 'PlayerA', 4, 27, 100_000_000, 50_000, 1200, 29160, 1, 0)])
            con = db.connect_ro(td)
            try:
                # connect_ro es estrictamente solo lectura (no bloquea escritores WAL)
                with self.assertRaises(sqlite3.OperationalError):
                    con.execute("INSERT INTO meta(k,v) VALUES('x','y')")
            finally:
                con.close()
            # Guard anti-parpadeo en auto-refresh del Informe
            good = [{'poder': 100, 'contrib_sem': 29160, 'vs_sem': 5000, 'min_sem': 60}]
            self.assertTrue(dashboard.App._rows_degraded(good, []))
            self.assertTrue(dashboard.App._rows_degraded(
                good, [{'poder': 100, 'contrib_sem': 0, 'vs_sem': 5000, 'min_sem': 60}]))
            self.assertTrue(dashboard.App._rows_degraded(
                good, [{'poder': 100, 'contrib_sem': 29160, 'vs_sem': 0, 'min_sem': 60}]))
            self.assertFalse(dashboard.App._rows_degraded(
                good, [{'poder': 101, 'contrib_sem': 29280, 'vs_sem': 5100, 'min_sem': 61}]))

            # _game_now aplica Hora del Apocalipsis (UTC-2): a las 00:08 UTC sigue
            # siendo 22:08 del dia anterior (evita duplicar VS antes del reset 02:00 UTC)
            import datetime as _dt
            import lastz_agent as la
            a = la.LastZAgent.__new__(la.LastZAgent)
            a._srv_ts = 1e18
            a._srv_delta = 0.0
            g = a._game_now()
            self.assertEqual(g.utcoffset(), _dt.timedelta(hours=-2))

            # Proteccion monotonica en db.save_vs: nunca pisar un dia acumulado
            # (ej. 224M / 30 jugadores) con un reset parcial (10M / 4 jugadores)
            big_rows = [('mia', i, 'P%d' % i, 5_000_000) for i in range(1, 31)]
            self.assertTrue(db.save_vs(
                td, '2026-12-28T20:00:00', '2026-12-28', 'vehiculo', big_rows))
            reset_rows = [('mia', i, 'P%d' % i, 1_000_000) for i in range(1, 5)]
            self.assertFalse(db.save_vs(
                td, '2026-12-28T21:54:00', '2026-12-28', 'vehiculo', reset_rows))
            # Dia 2 nuevo -> suma ambos dias en vs_scores y en player_kpis.vs_week_summary
            day2_rows = [('mia', 1, 'P1', 800_000), ('rival', 1, 'R1', 2_000_000)]
            self.assertTrue(db.save_vs(
                td, '2026-12-28T22:30:00', '2026-12-29', 'edificios', day2_rows))
            sc_w = db.vs_scores(td, '2026-W53')
            self.assertEqual(sc_w['P1'], 5_800_000)
            import reports as _rep
            db.save_member_metrics(
                td, '2026-12-28T22:30:00', '2026-12-29',
                [('u1', 'P1', 4, 27, 100_000_000, 50_000, 1000, 10000, 1, 0)])
            kp = _rep.player_kpis(td, 'P1')
            self.assertEqual(kp['vs_sem'], 5_800_000)
            self.assertIsNotNone(kp['vs_week_summary'])
            self.assertEqual(kp['vs_week_summary']['n_days'], 2)
            self.assertEqual(kp['vs_week_summary']['mia_total'], 150_800_000)

            # Alias S2 Everfrost para preguntas directas sin decir 'season 2'
            import chatbot as _cb
            import config as _cfg
            kb_txt = _cfg._load_game_knowledge()
            for q_s2 in (
                'what does the elk give?',
                'what does the mammoth give?',
                'what is lotus used for?',
                'will the windmill and lumberyard remain?',
            ):
                self.assertTrue(_cb._kb_has_topic(kb_txt, q_s2), f'missing topic: {q_s2}')

            # Fix 'however' != 'how', retoricas de oficiales y limpieza Markdown **
            self.assertFalse(_cb.needs_answer(
                "however you cannot attack hqs in the battle except the warlord's",
                sender='Leader'))
            self.assertFalse(_cb.needs_answer(
                "So, did everyone get confused there with the glory war?",
                sender='Leader'))
            self.assertFalse(_cb.needs_answer(
                "who can i kick now?", sender='Officer'))
            self.assertTrue(_cb.needs_answer(
                "how does the radar work?", sender='Member'))
            self.assertEqual(
                _cb._clean_lms_output("We are in **SvS Save Week** with `LOOTNOW`."),
                "We are in SvS Save Week with LOOTNOW.")

            # Vocativo sin @ dirigido a otro jugador reciente ('Cabri que es de ese...?')
            ctx_voc = [
                ('CabriLocu', 'ahora que daragh nos ha dejado', '10:30'),
                ('Kratos0007', 'jaja', '10:31'),
            ]
            self.assertFalse(_cb.needs_answer(
                'Cabri que es de ese que te robaba? Si con escudo?',
                sender='Juan', me='Tr3w0L', context=ctx_voc))
            # Pero si me llaman a MI por nombre, SI responde
            self.assertTrue(_cb.needs_answer(
                'Tr3w0L como funciona el radar?',
                sender='Juan', me='Tr3w0L', context=ctx_voc))
            # Rechazo de respuestas tipo "No puedo responder eso, pero..."
            self.assertTrue(bool(_cb._REFUSAL_RE.search(
                'No puedo responder eso, pero recuerda que reforzar no rompe escudo.')))
            self.assertTrue(bool(_cb._REFUSAL_RE.search(
                "I can't confirm your specific alliance setup.")))
        finally:
            import shutil
            shutil.rmtree(td, ignore_errors=True)


class TestIntelRadar(unittest.TestCase):
    """Tests aislados del modulo Intel (Last Z Radar API + cache SQLite + export)."""

    def test_range_parser_and_private_cfg(self):
        import intel_radar as ir
        import tempfile, shutil
        self.assertEqual(ir.parse_server_range('100-103, 110'), [100, 101, 102, 103, 110])
        self.assertEqual(ir.parse_server_range('505-503'), [503, 504, 505])
        self.assertEqual(ir.parse_server_range(''), [])
        self.assertEqual(ir.default_server_range_for(200), '196-206')
        self.assertEqual(ir.fmt_power(1_520_000_000), '1.52B')
        self.assertEqual(ir.fmt_power(173_400_000), '173.4M')

        td = tempfile.mkdtemp(prefix='lz_intel_cfg_')
        try:
            # Guarda API key SOLO en config.local.json, nunca en config.json
            with open(os.path.join(td, 'config.json'), 'w', encoding='utf-8') as f:
                f.write('{"lang":"en"}')
            ir.save_local_intel_cfg(td, api_key='lz_test_secret_123', intel_servers='100-105')
            cfg = ir.load_local_intel_cfg(td)
            self.assertEqual(cfg['lastzradar_api_key'], 'lz_test_secret_123')
            self.assertEqual(cfg['intel_servers'], '100-105')
            with open(os.path.join(td, 'config.json'), encoding='utf-8') as f:
                self.assertNotIn('lz_test_secret_123', f.read())
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_cache_scan_and_exporters(self):
        import intel_radar as ir
        import intel_tab as _it  # debe importar sin Frida ni juego abierto
        import tempfile, shutil, time
        self.assertTrue(hasattr(_it, 'IntelTab'))
        td = tempfile.mkdtemp(prefix='lz_intel_db_')
        try:
            cli = ir.RadarClient(api_key='lz_dummy', rank_dir=td)
            sample_a = {
                'id': 'ally_abc', 'server': 501, 'tag': 'TST', 'name': 'Test Force',
                'power': 2_500_000_000, 'member_count': 3, 'max_members': 100,
                'leader': {'name': 'BossOne'}, 'gift_level': 18, 'language': 'en',
                'ranks': [{'board': 'alliance_power', 'pos': 3, 'value': 2_500_000_000}],
                'updated_at': int(time.time()) - 7200,
                'members': [
                    {'uid': '1001', 'name': 'BossOne', 'rank': 5, 'hq_level': 30,
                     'power': 210_000_000, 'kills': 5_000_000, 'x': 120, 'y': 340},
                    {'uid': '1002', 'name': 'FighterTwo', 'rank': 4, 'hq_level': 28,
                     'power': 150_000_000, 'kills': 2_000_000, 'x': 121, 'y': 341},
                    {'uid': '1003', 'name': 'MidThree', 'rank': 3, 'hq_level': 25,
                     'power': 90_000_000, 'kills': 500_000, 'x': 122, 'y': 342},
                ],
            }
            sample_p = {
                'uid': '1001', 'name': 'BossOne', 'server': 501, 'x': 120, 'y': 340,
                'power': 210_000_000, 'max_power': 220_000_000, 'kills': 5_000_000,
                'hq_level': 30, 'vip': 14, 'updated_at': int(time.time()) - 3600,
                'alliance': {'id': 'ally_abc', 'tag': 'TST'},
                'power_by_source': {'army': 120_000_000, 'heroes': 45_000_000,
                                    'vehicle': 20_000_000, 'science': 15_000_000,
                                    'buildings': 10_000_000},
                'shield': {'active': True, 'ends_at': int(time.time()) + 7200},
                'squads': [{'power': 42_000_000, 'troops': 656, 'troops_max': 656,
                            'troop_types': [{'name': 'Berserk Shooter', 'tier': 9, 'count': 656}],
                            'heroes': [{'name': 'Alpha', 'level': 150, 'power': 9_000_000,
                                        'faction': 'Wings of Dawn', 'rarity': 'Legendary',
                                        'hero_class': 'damage'}]}],
                'previous_names': ['OldBoss'],
            }
            cli.cache.save_server_index(501, ['ally_abc'], player_count=3200)
            cli.cache.save_server_index(502, ['ally_xyz'], player_count=3100)
            cli.cache.save_alliance(sample_a)
            cli.cache.save_player(sample_p)

            rows = cli.cache.list_alliances(servers=[501])
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['srv_rank'], 3)
            self.assertEqual(rows[0]['hq_max'], 30)
            self.assertEqual(rows[0]['hq_compact'], '1·1·1·0')
            self.assertEqual((rows[0]['hive_x'], rows[0]['hive_y']), (121, 341))
            self.assertEqual(rows[0]['leader'], 'BossOne')

            # server_summaries incluye servidores indexados aunque tengan 0 alianzas
            sums = cli.cache.server_summaries(include_indexed=True)
            self.assertEqual([s['server'] for s in sums], [501, 502])
            self.assertEqual(sums[0]['known_players'], 3200)
            self.assertEqual(sums[1]['cached_alliances'], 0)

            # Resumen de tropas + faccion + coordenadas + URL mapa
            p_cached = cli.cache.get_player('1001', max_age_sec=0)
            self.assertIn('T9 Berserk Shooter', p_cached['squad_summary']['troop_label'])
            self.assertIn('1×WoD', p_cached['squad_summary']['short_label'])
            self.assertEqual(ir.format_game_coords(120, 340), 'X:120 Y:340')
            self.assertEqual(ir.map_web_url(501, 120, 340), 'https://lastzradar.com/map?server=501&x=120&y=340')

            # Exportadores CSV, HTML y resumen de texto
            csv_p = ir.export_alliances_csv(rows, os.path.join(td, 'a.csv'))
            self.assertTrue(os.path.exists(csv_p))
            ally_full = cli.cache.get_alliance('ally_abc', max_age_sec=0)
            emap = cli.cache.get_players_map(['1001'])
            rcsv = ir.export_roster_csv(ally_full, os.path.join(td, 'r.csv'), emap)
            self.assertTrue(os.path.exists(rcsv))
            html_p = ir.export_intel_html(rows, sums, os.path.join(td, 'rep.html'))
            with open(html_p, encoding='utf-8') as f:
                h = f.read()
            self.assertIn('Test Force', h)
            self.assertIn('/svs?map=501', h)
            self.assertIn('X:121 Y:341', h)
            summary = ir.format_alliance_summary(ally_full, emap)
            self.assertIn('Sq1 42.0M', summary)
            self.assertIn('T9 Berserk Shooter', summary)

            # Smoke test real de widgets Tkinter (IntelTab + Dossier + Ficha)
            try:
                import tkinter as tk
                root = tk.Tk()
                root.withdraw()
                tab = _it.IntelTab(root, td, td, get_my_server=lambda: 501)
                tab.sync_default_server()
                tab._refresh_table()
                tab._open_alliance_dossier('ally_abc')
                tab._open_player_card(cli.cache.get_player('1001', max_age_sec=0))
                tab._open_applicants_window()
                root.update_idletasks()
                root.destroy()
            except Exception as e:
                if 'no display' not in str(e).lower():
                    raise
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_applicant_screening_cross_reference(self):
        import intel_radar as ir
        import db as _db
        import tempfile, shutil, json, time
        td = tempfile.mkdtemp(prefix='lz_screen_')
        try:
            # Crear lastz.db con un ex-miembro que se fue hace dias y cambio de nombre
            con = _db.connect(td, run_migrate=True)
            con.execute(
                "INSERT INTO member_metrics(fecha,uid,nombre,rango,nivel,poder,matanzas,contrib_dia,contrib_sem,online,offline_ms,ts) "
                "VALUES ('2026-12-20','9001','OldNick',2,25,95000000,12000,0,0,0,0,'2026-12-20T12:00:00')"
            )
            con.execute(
                "INSERT INTO member_metrics(fecha,uid,nombre,rango,nivel,poder,matanzas,contrib_dia,contrib_sem,online,offline_ms,ts) "
                "VALUES ('2026-12-29','9999','CurrentGuy',4,28,150000000,500000,500,25000,1,0,'2026-12-29T12:00:00')"
            )
            con.commit()
            con.close()

            # Guardar pending_applies.json simulando lectura del watch
            with open(os.path.join(td, 'pending_applies.json'), 'w', encoding='utf-8') as f:
                json.dump({'ts': int(time.time()), 'count': 1, 'applicants': [
                    {'uid': '9001', 'name': 'FreshRenamed', 'power': 75_000_000, 'hq': 26, 'kills': 15_000, 'server': 501}
                ]}, f)
            pa = ir.load_pending_applies(td)
            self.assertEqual(pa['count'], 1)

            # Historial local detecta al ex-miembro por UID aunque cambio de nombre
            lh = ir.lookup_local_history(td, uid='9001', names=['FreshRenamed', 'OldNick'])
            self.assertIsNotNone(lh)
            self.assertTrue(lh['is_ex_member'])
            self.assertEqual(lh['last_name'], 'OldNick')

            # Evaluacion con Radar (caida de poder + rename + ex-miembro sin aporte -> RED)
            radar_p = {
                'uid': '9001', 'name': 'FreshRenamed', 'server': 501,
                'power': 75_000_000, 'max_power': 110_000_000, 'kills': 15_000,
                'hq_level': 26, 'alliance_tag': 'RIV',
                'army_power': 15_000_000, 'hero_power': 5_000_000,
                'vehicle_power': 5_000_000, 'science_power': 10_000_000,
                'building_power': 40_000_000,
                'previous_names': ['OldNick'],
                'raw': {'alliance': {'tag': 'RIV', 'name': 'Rival Clan', 'rank': 2}},
            }
            ev = ir.evaluate_applicant(player=radar_p, local_hist=lh, game_info=pa['applicants'][0])
            self.assertEqual(ev['verdict'], 'red')
            rep = ir.format_screening_report(ev)
            self.assertIn('EX-MIEMBRO', rep)
            self.assertIn('OldNick', rep)
            self.assertIn('[RIV]', rep)

            # Perfil limpio y fuerte -> GREEN
            good_p = {
                'uid': '8888', 'name': 'StrongFighter', 'server': 501,
                'power': 160_000_000, 'max_power': 162_000_000, 'kills': 1_500_000,
                'hq_level': 29, 'army_power': 80_000_000, 'hero_power': 35_000_000,
                'vehicle_power': 15_000_000, 'science_power': 15_000_000,
                'building_power': 15_000_000, 'previous_names': [], 'raw': {},
            }
            ev2 = ir.evaluate_applicant(player=good_p, local_hist=None)
            self.assertEqual(ev2['verdict'], 'green')

            # Eficiencia: cache fria 30 dias para alianzas pequenas + cruce 0-req en rosters cacheados
            cli = ir.RadarClient(api_key='', rank_dir=td)
            cli.cache.save_alliance({
                'id': 'tiny_1', 'server': 501, 'tag': 'TIN', 'name': 'Tiny Dead',
                'power': 80_000_000, 'member_count': 3, 'max_members': 100, 'members': [],
            })
            cli.cache.save_alliance({
                'id': 'big_1', 'server': 501, 'tag': 'BIG', 'name': 'Big Rival',
                'power': 8_000_000_000, 'member_count': 95, 'max_members': 100,
                'members': [{'uid': '7777', 'name': 'CachedWhale', 'rank': 4, 'hq_level': 29,
                             'power': 180_000_000, 'kills': 900_000, 'x': 210, 'y': 410}],
            })
            # Simular que ambas tienen 48h de antiguedad
            old_ts = int(time.time()) - 48 * 3600
            with cli.cache._conn() as c2:
                c2.execute('UPDATE alliances SET fetched_at=?', (old_ts,))
            # La pequena sigue fresca (TTL 30d), la grande ya expiro (TTL 24h)
            self.assertTrue(cli.cache.is_alliance_fresh('tiny_1', hot_ttl=86400, cold_ttl=2592000))
            self.assertFalse(cli.cache.is_alliance_fresh('big_1', hot_ttl=86400, cold_ttl=2592000))

            # Cruce 0-req encuentra al jugador dentro de la alianza cacheada sin API key
            ev_off = ir.screen_applicant(cli, td, name='CachedWhale', server=501, use_api=False)
            self.assertTrue(ev_off.get('from_alliance_cache'))
            self.assertEqual(ev_off['prev_ally_tag'], 'BIG')
            self.assertEqual(ev_off['hq'], 29)

            # Clasificadores de color por amenaza S2 (servidor y alianza)
            self.assertEqual(ir.classify_alliance_threat({'power': 14_000_000_000, 'hq30_count': 2}), 'S')
            self.assertEqual(ir.classify_alliance_threat({'power': 11_000_000_000, 'hq30_count': 1}), 'A')
            self.assertEqual(ir.classify_alliance_threat({'power': 6_000_000_000, 'hq30_count': 0}), 'B')
            self.assertEqual(ir.classify_alliance_threat({'power': 2_000_000_000, 'hq30_count': 0}), 'C')
            stiers = ir.compute_server_tiers(cli.cache)
            self.assertIn(501, stiers)
            # Sin HQ30 (0/30 pts) pero maximo en poder/HQ27-29/kills -> 70.0 -> Tier A
            self.assertEqual(stiers[501]['tier'], 'A')

            # Sistema de temas de temporada (img/themes/s2_everfrost + classic)
            import themes as _th
            all_t = _th.list_themes()
            tids = [t['id'] for t in all_t]
            self.assertIn('classic', tids)
            self.assertIn('s2_everfrost', tids)
            s2 = _th.get_theme('s2_everfrost')
            self.assertTrue(os.path.exists(s2['banner_path']))
            self.assertTrue(os.path.exists(s2['hero_path']))
            _th.save_ui_theme_id('s2_everfrost', td)
            self.assertEqual(_th.read_ui_theme_id(td), 's2_everfrost')
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_lastzgg_gift_codes_lucky_rose_and_kb(self):
        import datetime as _dt
        import alliance_data as ad
        import chatbot as cb

        sample_codes_html = (
            '<html><script type="application/ld+json">'
            '{"@context":"https://schema.org","@graph":[{"@type":"ItemList","itemListElement":['
            '{"@type":"ListItem","name":"DAILYFUEL","description":"Working Last Z gift code (special). First seen 2026-12-28. Expires 2027-01-04."},'
            '{"@type":"ListItem","name":"OLDEXP","description":"Working Last Z gift code (weekly). First seen 2026-12-01. Expires 2026-12-10."},'
            '{"@type":"ListItem","name":"EXPIRED2","description":"Expired weekly Last Z gift code. First seen 2026-11-01."},'
            '{"@type":"ListItem","name":"INPLAINSIGHT","description":"Working Last Z gift code (lifetime). First seen 2026-07-27."}'
            ']}]}</script></html>'
        )
        parsed = ad._parse_lastzgg_gift_codes(sample_codes_html, today=_dt.date(2026, 12, 31))
        names = [c['code'] for c in parsed]
        self.assertIn('DAILYFUEL', names)
        self.assertIn('INPLAINSIGHT', names)
        self.assertNotIn('OLDEXP', names)
        self.assertNotIn('EXPIRED2', names)
        by_name = {c['code']: c for c in parsed}
        self.assertFalse(by_name['DAILYFUEL']['is_lifetime'])
        self.assertTrue(by_name['INPLAINSIGHT']['is_lifetime'])
        self.assertIn('DAILYFUEL', ad._lastzgg_code_message(by_name['DAILYFUEL']))

        sample_rose_html = (
            '<html><table><tr><th>Week Of</th><th>Lucky #</th><th>Reward</th><th>Duration</th><th>Updated</th></tr>'
            '<tr><td>28 Dec 2026</td><td>1</td><td>+20% Construction Speed</td><td>24h</td><td>28 Dec 2026</td></tr>'
            '</table></html>'
        )
        rose = ad._parse_lastzgg_lucky_rose(sample_rose_html)
        self.assertIsNotNone(rose)
        self.assertEqual(rose['week'], '28 Dec 2026')
        self.assertEqual(rose['number'], 1)
        self.assertIn('Construction', rose['reward'])
        self.assertIn('1 Yellow Rose', ad._lastzgg_rose_message(rose))

        # Nuevas guias en game_knowledge.md son recuperadas por _kb_select
        kb_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'bot', 'game_knowledge.md')
        kb_txt = open(kb_path, encoding='utf-8').read()
        self.assertIn('Lucky Rose', cb._kb_select(kb_txt, 'how does lucky rose yellow roses work?'))
        self.assertIn('Migration Score', cb._kb_select(kb_txt, 'como funciona la migracion de estado?'))
        self.assertIn('Volcano War', cb._kb_select(kb_txt, 'when is volcano war battle day?'))
        self.assertIn('Dinosaur Origin', cb._kb_select(kb_txt, 'que heroes hay en season 3 dinosaur origin?'))

    def test_lua_anti_spam_and_ui_guards(self):
        import lua_scripts as ls
        # 1. Queue finish exige state~=0 y endTime>0 (evita spam en slots inactivos)
        for script in (ls.LUA_WATCH_QUEUES, ls.LUA_HOOK_QUEUES, ls.LUA_HEAL):
            self.assertIn('~= 0', script)
            self.assertIn('> 0', script)
        self.assertIn('__qfin_hist', ls.LUA_WATCH_QUEUES)
        # 2. LUA_DISMISS_REWARD usa lista blanca estricta (sin wildcard sobre *Panel)
        self.assertIn('local allow =', ls.LUA_DISMISS_REWARD)
        self.assertIn('UICommonRewardPopUp', ls.LUA_DISMISS_REWARD)
        self.assertIn('UIGiftPackageRewardGet', ls.LUA_DISMISS_REWARD)
        self.assertNotIn("s:match('Reward')", ls.LUA_DISMISS_REWARD)
        self.assertNotIn("s:match('PopUp')", ls.LUA_DISMISS_REWARD)
        # 3. LUA_UI_BUSY detecta paneles interactivos pero ignora HUD pasivo
        self.assertIn('MainUI_SU=1', ls.LUA_UI_BUSY)
        self.assertIn('UIChatNew=1', ls.LUA_UI_BUSY)
        self.assertIn("'Rally'", ls.LUA_UI_BUSY)
        self.assertIn("'Boss'", ls.LUA_UI_BUSY)
        # 4. LUA_WATCH_CLAIMS soporta modo silencioso, dedup de correo y throttle de gifts
        self.assertIn('QUIET_PLACEHOLDER', ls.LUA_WATCH_CLAIMS)
        self.assertIn('__mail_sig', ls.LUA_WATCH_CLAIMS)
        self.assertIn('__gift_fetch_ts', ls.LUA_WATCH_CLAIMS)
        self.assertIn('if #ids > 0 or hnum > 0 then', ls.LUA_WATCH_CLAIMS)
        # Jamas iterar pairs(g.mails / g.mailDict) en XLua (~800 mails = ~21s freeze en main thread)
        self.assertNotIn('pairs(g.mails', ls.LUA_WATCH_CLAIMS)
        self.assertNotIn('pairs(g.mailDict', ls.LUA_WATCH_CLAIMS)
        self.assertNotIn('pairs(g.mails', ls.LUA_MAIL_CLAIM)
        self.assertNotIn('pairs(g.mailDict', ls.LUA_MAIL_CLAIM)

        # 5. watch_alive reconoce heartbeat silencioso aunque el log tenga >90s sin ruido
        import shutil
        import time
        import dashboard as dash
        td = tempfile.mkdtemp()
        old_hb, old_log, old_lk = dash.WATCH_HB, dash.LOG, dash.WORKER_LOCK
        try:
            dash.WATCH_HB = os.path.join(td, 'hb')
            dash.LOG = os.path.join(td, 'log')
            dash.WORKER_LOCK = os.path.join(td, 'lk')
            with open(dash.LOG, 'w', encoding='utf-8') as f:
                f.write('old\n')
            stale = time.time() - 300
            os.utime(dash.LOG, (stale, stale))
            self.assertFalse(dash.watch_alive())
            with open(dash.WATCH_HB, 'w', encoding='utf-8') as f:
                f.write(str(int(time.time())))
            self.assertTrue(dash.watch_alive())
            self.assertLess(dash.watch_last_age(), 5)
        finally:
            dash.WATCH_HB, dash.LOG, dash.WORKER_LOCK = old_hb, old_log, old_lk
            shutil.rmtree(td, ignore_errors=True)

        # 6. config_gui._SYNC_LOCAL_KEYS incluye svs_save_week para sobrevivir updates
        import config_gui as cg
        self.assertIn('svs_save_week', cg._SYNC_LOCAL_KEYS)
        self.assertIn('vs_briefing', cg._SYNC_LOCAL_KEYS)
        self.assertIn('donate_gold_cap', cg._SYNC_LOCAL_KEYS)

        # 7. Hospital dinamico (1h por tier real) + reglas seguras de aceleradores
        self.assertIn('ArmyTemplateManager', ls.LUA_SU_FN)
        self.assertIn('__heal_pick_batch', ls.LUA_SU_FN)
        self.assertIn('__heal_calibrate', ls.LUA_SU_FN)
        self.assertIn('GetServerTime', ls.LUA_SU_FN)
        self.assertIn('reserve_mins', ls.LUA_SU_FN)
        self.assertIn('wait_help_secs', ls.LUA_SU_FN)
        self.assertIn('max_su_mins', ls.LUA_SU_FN)
        self.assertNotIn('[107207]=100', ls.LUA_WATCH_QUEUES)
        self.assertNotIn('[107207]=100', ls.LUA_HOOK_QUEUES)
        # SendCallHelp debe incluir q.type (arg 4 real: al.call.help uuid, 1, type, itemId)
        for script in (ls.LUA_WATCH_QUEUES, ls.LUA_HOOK_QUEUES, ls.LUA_HEAL):
            self.assertIn('tonumber(q.type) or 3, q.itemId', script)
            self.assertNotIn('SendCallHelp, hlp, q.uuid, 1, q.itemId)', script)
        # Ayuda instantanea a aliados tambien dispara en SetHelpNum (push.al.help.new)
        self.assertIn('__hhook_setnum_v1', ls.LUA_HOOK_QUEUES)
        self.assertIn("emit('evh'", ls.LUA_WATCH_CLAIMS)

    def test_norm_key_collision_preserves_distinct_uids_and_vs_official(self):
        import shutil
        import db as _db
        import reports as _rep
        td = tempfile.mkdtemp()
        try:
            # Dos jugadores reales distintos cuyo nombre solo difiere en espacio:
            # antes colisionaban en _norm_key() y se borraba 1 miembro del roster.
            _db.save_member_metrics(
                td, '2027-01-01T12:00:00', '2027-01-01',
                [('1000000000000102', 'Alpha One', 3, 27, 114431229, 759540, 2000, 26040, 0, 0),
                 ('1000000000000103', 'AlphaOne', 3, 27, 125966364, 242083, 1500, 20000, 0, 0),
                 ('1000000000000101', 'Commander', 4, 26, 106834348, 119507, 8880, 96660, 1, 0)])
            _, rows = _rep.live_report(td, '2026-W53')
            self.assertEqual(len(rows), 3)
            uids = {r['uid'] for r in rows}
            self.assertEqual(uids, {'1000000000000102', '1000000000000103', '1000000000000101'})
            pk = _rep.player_kpis(td, 'Commander', semana='2026-W53')
            self.assertEqual(pk['poder_rank'], 3)
            self.assertEqual(pk['poder_n'], 3)
            self.assertEqual(pk['kills_rank'], 3)
            self.assertEqual(pk['kills_n'], 3)

            # Auto-sanacion de arrastre VS envenenado (force=True)
            _db.save_vs(td, '2026-12-31T22:28:00', '2026-12-31', 'heroes',
                        [('mia', 1, 'Commander', 3208411), ('rival', 1, 'Foe', 696549387)])
            _db.save_vs(td, '2026-12-31T23:14:00', '2027-01-01', 'crecimiento',
                        [('mia', 1, 'Commander', 3208411), ('rival', 1, 'Foe', 696549387)])
            # Sin force, un valor menor queda bloqueado por proteccion monotonica
            self.assertFalse(_db.save_vs(
                td, '2027-01-01T16:00:00', '2027-01-01', 'crecimiento',
                [('mia', 1, 'Commander', 1115137), ('rival', 1, 'Foe', 211163764)]))
            # Con force=True (al detectar arrastre duplicado), reemplaza y sana el dia
            self.assertTrue(_db.save_vs(
                td, '2027-01-01T16:00:00', '2027-01-01', 'crecimiento',
                [('mia', 1, 'Commander', 1115137), ('rival', 1, 'Foe', 211163764)],
                force=True))
            vt = _db.vs_today(td)
            self.assertEqual(vt['mia_total'], 1115137)

            # Ranking Semanal y Torneo oficial (vs_official) prevalecen sobre sumas parciales
            _db.save_vs_official(
                td, '2027-01-01T16:05:00', '2026-W53', 'week',
                [('1000000000000101', 'Commander', 50, 7758298),
                 ('1000000000000102', 'Alpha One', 10, 15000000),
                 ('1000000000000103', 'AlphaOne', 12, 14000000)])
            _db.save_vs_official(
                td, '2027-01-01T16:05:00', '2026-W53', 'tournament',
                [('1000000000000101', 'Commander', 34, 23370100)])
            self.assertEqual(_db.vs_scores(td, '2026-W53')['Commander'], 7758298)
            sc4, nw4 = _db.vs_scores_4weeks(td, '2026-W53')
            self.assertEqual(sc4['Commander'], 23370100)
            self.assertEqual(nw4, 4)
            _, rows2 = _rep.live_report(td, '2026-W53')
            by_u = {r['uid']: r for r in rows2}
            self.assertEqual(by_u['1000000000000102']['vs_sem'], 15000000)
            self.assertEqual(by_u['1000000000000103']['vs_sem'], 14000000)
            self.assertEqual(by_u['1000000000000101']['vs_sem'], 7758298)
            self.assertEqual(by_u['1000000000000101']['vs_4w'], 23370100)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_r5_directive_assistant_and_permissions(self):
        import collections
        import shutil
        import config
        import chatbot as cb
        import db as _db
        import lastz_agent as la
        import reports as _rep

        # 1) _lua_literal escapa saltos de linea, backslashes y comillas simples
        lit = config._lua_literal("Line 1 'quoted'\nLine 2\\path\r\nLine 3")
        self.assertNotIn('\n', lit)
        self.assertNotIn('\r', lit)
        self.assertIn("\\n", lit)
        self.assertIn("\\'quoted\\'", lit)
        self.assertIn("\\\\path", lit)

        # 2) Deteccion multi-mensaje real en sala r4r5 (R5 da orden y luego delega a Skynet)
        hist = collections.deque([
            ('LeaderR5', 'Draft a message for all these guys, T8s on the grass and T9s on the mud.', '04:01'),
            ('LeaderR5', 'Someone take this responsibility or delegate to a trusted R3', '04:02'),
            ('LeaderR5', '@All', '04:03'),
            ('LeaderR5', 'Can Skynet do this?', '04:04'),
        ], maxlen=50)
        ev = cb.detect_officer_directive(
            'Can Skynet do this?', history=hist, sender='LeaderR5',
            aliases=('skynet', 'bot'))
        self.assertIsNotNone(ev)
        self.assertEqual(ev['action'], 'direct')
        self.assertEqual(ev['channel'], 'both')
        self.assertIn('T8s on the grass', ev['instruction'])
        self.assertIn('T9s on the mud', ev['instruction'])

        # Sin falsos positivos en charla normal
        self.assertIsNone(cb.detect_officer_directive(
            'That would be superb', history=hist, sender='LeaderR5'))
        self.assertIsNone(cb.detect_officer_directive(
            'Skynet is cool', history=hist, sender='LeaderR5'))
        empty_hist = collections.deque([('LeaderR5', 'Good morning everyone!', '04:00')])
        self.assertIsNone(cb.detect_officer_directive(
            'Can Skynet do this?', history=empty_hist, sender='LeaderR5'))

        # Comandos explicitos !mail / !announce / !draft
        ev_lit = cb.detect_officer_directive('!mail SvS Orders | T8 grass, T9 mud')
        self.assertEqual(ev_lit['action'], 'direct')
        self.assertEqual(ev_lit['channel'], 'mail')
        self.assertTrue(ev_lit['literal'])
        self.assertEqual(ev_lit['title'], 'SvS Orders')
        self.assertEqual(ev_lit['body'], 'T8 grass, T9 mud')

        # 3) Redactor con LLM mock (incluyendo limpieza de Markdown crudo) y fallback deterministico
        def _fake_llm(_sys, _prompt):
            return (
                'TITLE: **SvS Battlefield Positioning**\n'
                'ANNOUNCE: SvS Positioning: **T8s** take the grass, **T9s** take the mud. '
                'Hold formation and coordinate rallies.\n'
                'BODY: SvS Positioning Orders:\n'
                '*   **T8s (HQ24-26):** Position on the grass.\n'
                '*   **T9s (HQ27+):** Position on the mud.\n'
                'Stay alert and watch shields!'
            )

        d_llm = cb.draft_officer_message(
            ev['instruction'], context=hist,
            roster_summary='Alliance roster (98 members): 51 HQ27+ (T9/T10), 46 HQ24-26 (T8)',
            llm_fn=_fake_llm)
        self.assertEqual(d_llm['title'], 'SvS Battlefield Positioning')
        self.assertNotIn('**', d_llm['title'] + d_llm['announce'] + d_llm['body'])
        self.assertIn('T8s', d_llm['announce'])
        self.assertIn('- T9s (HQ27+):', d_llm['body'])
        # Verificar que las 3 invocaciones a LMS cierran stdin para no colgar pythonw
        with open(os.path.join(os.path.dirname(__file__), '..', 'bot', 'chatbot.py'),
                  encoding='utf-8') as f_cb:
            cb_src = f_cb.read()
        self.assertEqual(cb_src.count('stdin=subprocess.DEVNULL'), 3)

        d_fb = cb.draft_officer_message(
            ev['instruction'], llm_fn=lambda _s, _p: '')
        self.assertIsNotNone(d_fb)
        self.assertIn('T8s on the grass', d_fb['body'])
        self.assertNotIn('Draft a message', d_fb['body'])

        # 4) Matriz de permisos end-to-end en LastZAgent._handle_r5_directive
        td = tempfile.mkdtemp(prefix='lastz_r5_')
        orig_rank = la._RANK_DIR
        orig_r5_on = config.CFG.get('r5_assistant', True)
        orig_r5_auto = config.CFG.get('r5_auto_send', True)
        try:
            la._RANK_DIR = td
            config.CFG['r5_assistant'] = True
            config.CFG['r5_auto_send'] = True
            _db.save_member_metrics(
                td, '2027-01-02T02:00:00', '2027-01-02',
                [('1001', 'LeaderR5', 5, 30, 180000000, 1800000, 5000, 50000, 1, 0),
                 ('1002', 'BotOwner', 4, 26, 106000000, 120000, 8000, 90000, 1, 0),
                 ('1003', 'OfficerR4', 4, 27, 130000000, 300000, 6000, 70000, 1, 0),
                 ('1004', 'MemberR3', 3, 25, 80000000, 50000, 2000, 20000, 1, 0)])
            self.assertEqual(_rep.member_rank(td, 'LeaderR5'), 5)
            self.assertEqual(_rep.member_rank(td, 'OfficerR4'), 4)
            self.assertEqual(_rep.member_rank(td, 'MemberR3'), 3)
            self.assertIn('2 HQ27+', _rep.roster_tier_summary(td))

            ag = la.LastZAgent()
            sent_mail = []
            sent_ann = []
            sent_chat = []
            toasts = []
            ag.alliance_mail = lambda t, b, mail_type=None: (sent_mail.append((t, b)), 'true 1')[1]
            ag.announce = lambda txt: (sent_ann.append(txt), 'true nil')[1]
            ag.chat_send = lambda txt, room='alliance': (sent_chat.append((room, txt)), 'true nil')[1]
            ag._toast = lambda title, msg: toasts.append((title, msg))

            state = {'ally': 'TestAlliance|TST|4/100|LeaderR5'}
            history = {'r4r5': hist}

            # 4a) R5 delega a Skynet -> auto-envia Correo + Anuncio, confirma en r4r5 y muestra toast
            handled = ag._handle_r5_directive(
                'r4r5', 'LeaderR5', 'Can Skynet do this?', 'BotOwner',
                'auto', history, state, llm_fn=_fake_llm)
            self.assertTrue(handled)
            self.assertEqual(len(sent_mail), 1)
            self.assertEqual(len(sent_ann), 1)
            self.assertEqual(len(toasts), 1)
            self.assertEqual(sent_mail[0][0], 'SvS Battlefield Positioning')
            self.assertTrue(any('Sent Alliance Mail + Announcement' in m for _, m in sent_chat))

            # Cooldown anti-doble envio (<60s): un 2do disparo inmediato no duplica el mail
            ag._handle_r5_directive(
                'r4r5', 'LeaderR5', 'Can Skynet do this?', 'BotOwner',
                'auto', history, state, llm_fn=_fake_llm)
            self.assertEqual(len(sent_mail), 1)

            # 4b) R4 (no R5 ni owner) pide mensaje -> SOLO borrador pendiente, NO envia mail
            state.pop('_r5_last_send_ts', None)
            sent_chat.clear()
            handled_r4 = ag._handle_r5_directive(
                'r4r5', 'OfficerR4',
                'Skynet send mail: everyone shield up before SvS reset!',
                'BotOwner', 'auto', history, state, llm_fn=_fake_llm)
            self.assertTrue(handled_r4)
            self.assertEqual(len(sent_mail), 1)  # sin cambios
            self.assertIn('_r5_pending_draft', state)
            self.assertEqual(state['_r5_pending_draft']['title'], 'SvS Battlefield Positioning')

            # R4 intenta aprobar su propio borrador -> rechazado en ingles (solo R5 o owner)
            sent_chat.clear()
            ag._handle_r5_directive(
                'r4r5', 'OfficerR4', '!send mail', 'BotOwner',
                'auto', history, state, llm_fn=_fake_llm)
            self.assertEqual(len(sent_mail), 1)
            self.assertIn('_r5_pending_draft', state)
            self.assertTrue(any('Only R5' in m for _, m in sent_chat))

            # R5 aprueba el borrador pendiente -> se publica Correo y limpia borrador
            sent_chat.clear()
            ag._handle_r5_directive(
                'r4r5', 'LeaderR5', '!send mail', 'BotOwner',
                'auto', history, state, llm_fn=_fake_llm)
            self.assertEqual(len(sent_mail), 2)
            self.assertNotIn('_r5_pending_draft', state)
            self.assertTrue(any('Sent Alliance Mail' in m for _, m in sent_chat))

            # 4c) Miembro R3 es ignorado completamente
            state.pop('_r5_last_send_ts', None)
            self.assertFalse(ag._handle_r5_directive(
                'r4r5', 'MemberR3', '!mail Hack | Free gems', 'BotOwner',
                'auto', history, state, llm_fn=_fake_llm))
            self.assertEqual(len(sent_mail), 2)

            # 4d) Sala alliance nunca dispara ordenes R5
            self.assertFalse(ag._handle_r5_directive(
                'alliance', 'LeaderR5', '!mail Test | Hello', 'BotOwner',
                'auto', history, state, llm_fn=_fake_llm))
            self.assertEqual(len(sent_mail), 2)
        finally:
            la._RANK_DIR = orig_rank
            config.CFG['r5_assistant'] = orig_r5_on
            config.CFG['r5_auto_send'] = orig_r5_auto
            shutil.rmtree(td, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
