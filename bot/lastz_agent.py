"""lastz-agent: orquestador y CLI de automatizacion de Last Z (puente Lua/Frida).

Modulos de negocio separados:
  config.py         — rutas, config.json/local, idioma, tech_names y KB
  lua_scripts.py    — payloads Lua inyectados en el cliente del juego
  transport.py      — transporte Frida <-> Lua IPC y notificaciones Windows
  chatbot.py        — RAG por secciones, deteccion multilingue, responder y LLM
  alliance_data.py  — briefings/alertas VS, feed de noticias y presencia_report
  db.py             — persistencia local SQLite (WAL)

Uso:
  python -u lastz_agent.py install    # (re)instala el listener en el juego
  python -u lastz_agent.py test       # verifica conexion
  python -u lastz_agent.py status     # donaciones, correo pendiente, ciencia
  python -u lastz_agent.py helpall    # Ayudar a todos (alianza)
  python -u lastz_agent.py watch [s]  # vigilante: ayuda+radar auto cada N seg (def 60)
  python -u lastz_agent.py donate     # dona a tecnologia de alianza (todas las disponibles)
  python -u lastz_agent.py mail       # pide lista de correo y reclama recompensas pendientes
  python -u lastz_agent.py radar      # reclama recompensas de eventos de radar terminados
  python -u lastz_agent.py chat [room] [n]   # lee ultimos n msgs (rooms: alliance, r4r5)
  python -u lastz_agent.py say [room] <txt>  # envia al chat (def alliance)
  python -u lastz_agent.py chatbot [--auto]  # vigila alliance+r4r5, sugiere o responde
  python -u lastz_agent.py news [--msg]      # feed oficial de noticias (codes incl.)
  python -u lastz_agent.py announce <txt>    # publica en el tablon Anuncio (R4+)
  python -u lastz_agent.py vote "pregunta" "opt1;opt2" [horas]  # votacion nativa
  python -u lastz_agent.py exec "..." # ejecuta Lua arbitrario en el juego
  python -u lastz_agent.py do "..."   # LLM genera+ejecuta Lua (usa game_api.md)
  python -u lastz_agent.py serve      # sesion interactiva (lua por stdin)
"""
import collections
import csv
import datetime
import json
import os
import sys
import time

try:
    import db as _db
except Exception:
    _db = None

import chatbot as _chatbot
import reports as _reports
from alliance_data import (
    NEWS_URL,
    VS_ALERTS,
    VS_TIPS,
    _NEWS_LABEL,
    _lastzgg_code_message,
    _lastzgg_fetch_codes,
    _lastzgg_fetch_lucky_rose,
    _lastzgg_rose_message,
    _news_fetch,
    _news_message,
    _overlap_min,
    _sessions,
    presencia_report,
    vs_due_slot,
)
from chatbot import (
    DO_SYSTEM,
    KB,
    LLM_SYSTEM_POST,
    LLM_SYSTEM_PRE,
    _KB_ALIAS,
    _KB_ASCII,
    _KB_BUDGET,
    _KB_STOP,
    _PROBLEM,
    _detect_lang,
    _kb_has_topic,
    _kb_select,
    _kb_tokens,
    build_live_context,
    detect_officer_directive,
    draft_officer_message,
    llm_answer,
    llm_do,
    needs_answer,
)
from config import (
    AGENT_JS,
    BASE_DIR,
    BUNDLE_DIR,
    CFG,
    CMD_FILE,
    FROZEN,
    GAME_API_DOC,
    GAME_PROC,
    LMS,
    LMS_MODEL,
    TECH_NAMES_FILE,
    _NO_WIN,
    _RANK_DIR,
    _bot_lang,
    _data_file,
    _load_config,
    reload_config_if_changed,
    _load_game_knowledge,
    _lua_literal,
    _tech_names,
)
from lua_scripts import (
    LUA_APPLY_DUMP,
    LUA_APPLY_REQ,
    LUA_DISMISS_REWARD,
    LUA_DONATE_ONE,
    LUA_DONATER_DUMP,
    LUA_GIFT_CHECK,
    LUA_HEAL,
    LUA_HELPALL,
    LUA_HOOK_QUEUES,
    LUA_MAIL_CLAIM,
    LUA_MAIL_FETCH,
    LUA_MEMBERS_DUMP,
    LUA_PRESENCE,
    LUA_RADAR_CLAIM,
    LUA_SCIENCE_DUMP,
    LUA_STATUS,
    LUA_SU_FN,
    LUA_UI_BUSY,
    LUA_USER_LOOKUP_READ,
    LUA_USER_LOOKUP_SEND,
    LUA_VS_DUMP,
    LUA_VS_OFFICIAL_DUMP,
    LUA_VS_RANK_REQ,
    LUA_WATCH_CLAIMS,
    LUA_WATCH_QUEUES,
)
from transport import FridaTransport

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def responder(text, sender, context=None, force=False, me='',
              live_context=None, has_live_evidence=None):
    """Wrapper compatible: respeta monkeypatch en lastz_agent.llm_answer."""
    return _chatbot.responder(
        text, sender, context=context, force=force, llm_fn=llm_answer,
        me=me, live_context=live_context, has_live_evidence=has_live_evidence)


class LastZAgent(FridaTransport):
    """Orquestador de rutinas del juego sobre FridaTransport."""

    # --- progreso VS por semana: general + por jugador ---------------
    VS_DAY_NAME = {0: 'vehiculo', 1: 'edificios', 2: 'ciencia',
                   3: 'heroes', 4: 'crecimiento', 5: 'combate', 6: 'prep'}

    ROOMS = {
        'alliance': 'ChatInterface.getAllianceRoomId()',
        'r4r5': 'ChatManager2.Instance.Room.r4r5RoomId',
    }

    LUA_MEMBERS_DUMP = LUA_MEMBERS_DUMP
    LUA_DONATER_DUMP = LUA_DONATER_DUMP
    LUA_PRESENCE = LUA_PRESENCE
    PRESENCE_LOG = os.path.join(_RANK_DIR, 'presencia_log.csv')
    _WATCH_STATE = os.path.join(_RANK_DIR, '.watch_state.json')
    _WATCH_HB = os.path.join(os.environ.get('TEMP', '.'), 'lastz_watch.hb')

    def _touch_watch_hb(self):
        """Heartbeat silencioso cada tick (~15s) para que el dashboard sepa
        que watch esta vivo aunque no haya eventos que imprimir al log."""
        try:
            with open(self._WATCH_HB, 'w', encoding='utf-8') as f:
                f.write('%d\n' % int(time.time()))
        except OSError:
            pass

    def _donate_lua(self):
        return LUA_DONATE_ONE.replace(
            'GOLD_CAP_PLACEHOLDER', str(int(CFG.get('donate_gold_cap', 0))))

    def _parse_vs_packed(self, raw):
        def _parse(seg):
            rows = []
            for it in seg.split(';'):
                nm, _, sc = it.rpartition('=')
                if nm:
                    rows.append((nm.strip(), int(sc) if sc.isdigit() else 0))
            rows.sort(key=lambda x: -x[1])
            return rows
        parts = (raw or '').split('||')
        mine = _parse(parts[0][2:]) if parts[0].startswith('M|') else []
        foe = _parse(parts[1][2:]) if len(parts) > 1 \
            and parts[1].startswith('F|') else []
        return mine, foe

    def _write_vs_day_files(self, day_date, tema, mine, foe, force=False):
        iso = day_date.isocalendar()
        wdir = os.path.join(_RANK_DIR, 'vs',
                            '%04d-W%02d' % (iso[0], iso[1]))
        os.makedirs(wdir, exist_ok=True)
        db_rows = (
            [('mia', i, nm, sc) for i, (nm, sc) in enumerate(mine, 1)]
            + [('rival', i, nm, sc) for i, (nm, sc) in enumerate(foe, 1)]
        )
        if _db:
            ok_save = _db.save_vs(
                _RANK_DIR,
                datetime.datetime.now().isoformat(timespec='seconds'),
                str(day_date), tema, db_rows, force=force)
            if ok_save is False:
                return False
        fcsv = os.path.join(wdir, '%s_%s.csv' % (day_date, tema))
        with open(fcsv, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['alianza', 'pos', 'nombre', 'score'])
            for i, (nm, sc) in enumerate(mine, 1):
                w.writerow(['mia', i, nm, sc])
            for i, (nm, sc) in enumerate(foe, 1):
                w.writerow(['rival', i, nm, sc])
            w.writerow(['total_mia', '', '', sum(s for _, s in mine)])
            w.writerow(['total_rival', '', '', sum(s for _, s in foe)])

        rj = os.path.join(wdir, 'resumen.json')
        res = {}
        if os.path.exists(rj):
            try:
                with open(rj, encoding='utf-8') as f:
                    res = json.load(f)
            except Exception:
                res = {}
        res[str(day_date)] = {
            'tema': tema,
            'mia': sum(s for _, s in mine), 'rival': sum(s for _, s in foe),
            'n_mia': len(mine), 'n_rival': len(foe),
            'top_mia': mine[0] if mine else None,
            'top_rival': foe[0] if foe else None,
            'ts': int(time.time())}
        with open(rj, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        return True

    def _vs_official_sync(self, state, now, force=False):
        """Sincroniza rankings oficiales del servidor (al.battle.rank.info):
          - modo 3: cierres finales exactos de dias pasados de esta semana (Lun..ayer)
          - modo 1: Ranking Semanal oficial (exacto al juego)
          - modo 2: Ranking del Torneo oficial (4 semanas, exacto al juego)
        Corre cada ~30 min solo cuando el usuario no esta en un panel interactivo."""
        if not force and time.time() - float(state.get('vs_off_ts', 0)) \
                < float(CFG.get('vs_official_secs', 1800)):
            return
        state['vs_off_ts'] = time.time()
        iso = now.isocalendar()
        semana = '%04d-W%02d' % (iso[0], iso[1])
        mon = now.date() - datetime.timedelta(days=now.weekday())
        ts_iso = datetime.datetime.now().isoformat(timespec='seconds')

        # 1) Cierres finales de dias pasados (Lun..ayer, max dia 6 = Sabado)
        past_days = min(now.weekday(), 6)
        if past_days > 0:
            self.exec(LUA_VS_RANK_REQ.replace('MODE_PLACEHOLDER', '3'))
            time.sleep(1.2)
            healed = 0
            for d_idx in range(1, past_days + 1):
                raw = self.exec(
                    LUA_VS_OFFICIAL_DUMP
                    .replace('MODE_PLACEHOLDER', '3')
                    .replace('DAY_PLACEHOLDER', str(d_idx))) or ''
                if '||' not in raw:
                    continue
                mine, foe = self._parse_vs_packed(raw)
                m_tot = sum(s for _, s in mine)
                if not mine or m_tot <= 0:
                    continue
                d_date = mon + datetime.timedelta(days=d_idx - 1)
                tema = self.VS_DAY_NAME.get(d_date.weekday(), '?')
                need = True
                if _db:
                    try:
                        _, _, cur_m, cur_r = _db.vs_scores_for_day(
                            _RANK_DIR, str(d_date))
                        if cur_m == m_tot and cur_r == sum(s for _, s in foe):
                            need = False
                    except Exception:
                        pass
                if need and self._write_vs_day_files(
                        d_date, tema, mine, foe, force=True):
                    healed += 1
            if healed:
                print('[watch] VS oficial: %d dias previos sincronizados' % healed,
                      flush=True)

        # 2) Ranking Semanal (1) y Torneo 4 semanas (2)
        for mode, kind in ((1, 'week'), (2, 'tournament')):
            self.exec(LUA_VS_RANK_REQ.replace('MODE_PLACEHOLDER', str(mode)))
            time.sleep(1.0)
            raw = self.exec(
                LUA_VS_OFFICIAL_DUMP
                .replace('MODE_PLACEHOLDER', str(mode))
                .replace('DAY_PLACEHOLDER', '0')) or ''
            rows = []
            for ln in raw.splitlines():
                f = ln.split('\t')
                if len(f) >= 3 and f[1].strip():
                    try:
                        sc = int(float(f[2] or 0))
                    except ValueError:
                        sc = 0
                    rows.append((f[0].strip(), f[1].strip(), sc))
            if rows and _db:
                rows.sort(key=lambda x: -x[2])
                db_rows = [(u, nm, i, sc) for i, (u, nm, sc) in enumerate(rows, 1)]
                _db.save_vs_official(_RANK_DIR, ts_iso, semana, kind, db_rows)
        self._watch_state_save(state)

    def _vs_snapshot(self, state, now, busy=False):
        """Cada ~5min vuelca el ranking VS del dia a ranking/vs/ y SQLite.
        Cuando el usuario no esta en un panel interactivo, pide al.battle.rank.info 0
        para evitar leer cache vieja del dia anterior tras el reset."""
        if time.time() - float(state.get('vs_snap_ts', 0)) \
                < float(CFG.get('vs_snap_secs', 300)):
            return
        if not busy:
            self.exec(LUA_VS_RANK_REQ.replace('MODE_PLACEHOLDER', '0'))
            time.sleep(1.0)
        r = self.exec(LUA_VS_DUMP) or ''
        if '||' not in r:
            return
        state['vs_snap_ts'] = time.time()

        mine, foe = self._parse_vs_packed(r)
        if not mine and not foe:
            return
        mine_tot = sum(s for _, s in mine)
        foe_tot = sum(s for _, s in foe)
        prev_day = (now.date() - datetime.timedelta(days=1)).isoformat()
        prev_mia = prev_foe = 0
        if _db:
            try:
                _, _, prev_mia, prev_foe = _db.vs_scores_for_day(_RANK_DIR, prev_day)
            except Exception:
                prev_mia = prev_foe = 0
        # Guard anti-arrastre (SIN limite de 35min!): dos dias consecutivos de
        # ~100 jugadores nunca comparten exactamente el mismo total mia+rival.
        if mine_tot > 0 and prev_mia > 0 and mine_tot == prev_mia and (
                prev_foe == 0 or foe_tot == prev_foe):
            return

        # Guard anti-reset prematuro (23:30-23:59) + auto-sanacion si el dia
        # actual tenia un arrastre duplicado de ayer (cur_mia == prev_mia).
        force_save = False
        if _db and mine_tot >= 0:
            try:
                cur_d = str(now.date())
                _, _, cur_mia, cur_foe = _db.vs_scores_for_day(_RANK_DIR, cur_d)
                is_poisoned = (cur_mia > 0 and prev_mia > 0
                               and cur_mia == prev_mia
                               and (prev_foe == 0 or cur_foe == prev_foe))
                if is_poisoned and mine_tot != prev_mia:
                    force_save = True
                elif cur_mia > 0 and mine_tot < int(cur_mia * 0.85):
                    if now.hour == 23 and now.minute >= 30:
                        now = now + datetime.timedelta(hours=1)
                    else:
                        return
            except Exception:
                pass

        tema = self.VS_DAY_NAME.get(now.weekday(), '?')
        if self._write_vs_day_files(now.date(), tema, mine, foe, force=force_save):
            self._watch_state_save(state)
        if not busy:
            try:
                self._vs_official_sync(state, now)
            except Exception as e:
                print('[watch] vs_official err: %s' % e, flush=True)

    def _ui_busy(self):
        """Devuelve el nombre del panel interactivo abierto ('' si el usuario
        esta libre en la base/mapa/chat). 100% lectura en RAM local."""
        r = (self.exec(LUA_UI_BUSY) or '').strip()
        return '' if r.startswith('ERR') else r

    def _claims_lua(self, quiet=False):
        res_ok = (time.time() - getattr(self, '_res_last', 0)
                  >= CFG.get('res_collect_secs', 3600))
        return (LUA_WATCH_CLAIMS
                .replace('QUIET_PLACEHOLDER', 'true' if quiet else 'false')
                .replace('GOLD_CAP_PLACEHOLDER',
                         str(int(CFG.get('donate_gold_cap', 0))))
                .replace('RADAR_SAVE_PLACEHOLDER',
                         'true' if self._radar_save_day() else 'false')
                .replace('RES_GATE_PLACEHOLDER',
                         'true' if res_ok else 'false')
                .replace('ALERTS_PLACEHOLDER',
                         'true' if CFG.get('attack_alerts', True) else 'false')
                .replace('MARCH_PLACEHOLDER',
                         'true' if CFG.get('radar_march', True) else 'false'))

    def _game_now(self):
        """Hora DEL JUEGO (Hora del Apocalipsis = UTC-2, reset 02:00 UTC)
        — NO la hora local del PC ni UTC+0."""
        now = time.time()
        if now - self._srv_ts > 300:
            try:
                d = float(self.exec(
                    "return tostring(UITimeManagerInstance.serverDeltaTime)")
                    or 0)
                self._srv_delta = d
            except Exception:
                pass
            self._srv_ts = now
        off_h = float(CFG.get('game_utc_offset', -2))
        tz = datetime.timezone(datetime.timedelta(hours=off_h))
        return datetime.datetime.fromtimestamp(now + self._srv_delta, tz)

    def _radar_save_day(self):
        """Jueves y domingo (hora del JUEGO) los FINISHED del radar se guardan."""
        return (CFG.get('radar_save_days', True)
                and self._game_now().weekday() in (3, 6))

    def _su_plan_lua(self):
        """Tabla Lua {tipo_cola -> {type2s a probar}} segun el dia VS.
        En modo svs_save_week solo mantiene curas del hospital (heal_speedup),
        sin gastar speedups automaticos de Miercoles/Viernes."""
        plan = {}
        if CFG.get('heal_speedup', True):
            plan[3] = (4,)
        if CFG.get('vs_day_speedups', True) and not CFG.get('svs_save_week', False):
            wd = self._game_now().weekday()
            if wd == 2:
                plan[6] = (1, 3, 6, 7)
            elif wd == 4:
                plan['*'] = (1, 3, 6, 7)
        rows = []
        for qt, t2s in plan.items():
            k = "'*'" if qt == '*' else str(qt)
            rows.append('[%s]={%s}' % (k, ','.join(str(t) for t in t2s)))
        return '{%s}' % ','.join(rows)

    def _heal_cfg_lua(self):
        return (
            '{batch_mins=%d,wait_help_secs=%d,reserve_mins=%d,max_su_mins=%d}'
            % (
                int(CFG.get('heal_batch_mins', 60)),
                int(CFG.get('heal_su_wait_help_secs', 120)),
                int(CFG.get('heal_su_reserve_mins', 360)),
                int(CFG.get('heal_su_max_mins', 60)),
            )
        )

    def _su_lua(self, code):
        return (code
                .replace('HEAL_CFG_PLACEHOLDER', self._heal_cfg_lua())
                .replace('HEAL_SU_PLACEHOLDER',
                         'true' if CFG.get('heal_speedup', True) else 'false')
                .replace('SU_PLAN_PLACEHOLDER', self._su_plan_lua()))

    def _apply_snapshot(self, state, force=False):
        """Snapshot solo-lectura de solicitudes pendientes -> ranking/pending_applies.json.
        Nunca acepta ni rechaza solicitudes — solo alimenta la ventana Intel."""
        now_t = time.time()
        cad = int(CFG.get('apply_snap_secs', 180))
        if not force and now_t - state.get('apply_snap_ts', 0) < cad:
            return
        state['apply_snap_ts'] = int(now_t)
        r = self.exec(LUA_APPLY_REQ)
        if not r or r.startswith('ERR'):
            return
        time.sleep(1.2)
        raw = self.exec(LUA_APPLY_DUMP)
        if raw is None or raw.startswith('ERR'):
            return
        applies = []
        for line in raw.splitlines():
            f = line.split('\t')
            if len(f) < 7:
                continue
            uid, nm = f[0].strip(), f[1].strip()
            if not nm:
                continue
            try:
                pwr = int(float(f[2] or 0))
                hq = int(float(f[3] or 0))
                kil = int(float(f[4] or 0))
                srv = int(float(f[5] or 0))
                ts = int(float(f[6] or 0))
            except ValueError:
                pwr = hq = kil = srv = ts = 0
            applies.append({
                'uid': uid, 'name': nm, 'power': pwr, 'hq': hq,
                'kills': kil, 'server': srv, 'apply_ts': ts,
            })
        os.makedirs(_RANK_DIR, exist_ok=True)
        fp = os.path.join(_RANK_DIR, 'pending_applies.json')
        tmp = fp + '.tmp'
        payload = {'ts': int(now_t), 'count': len(applies), 'applicants': applies}
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, fp)
        prev_cnt = state.get('apply_count')
        if prev_cnt != len(applies):
            state['apply_count'] = len(applies)
            self._watch_state_save(state)
            if applies:
                print('[watch] solicitudes pendientes: %d (solo lectura -> Intel)'
                      % len(applies), flush=True)

    def _kofi_check(self, state):
        """Polling de donaciones Ko-fi (via webhook.site)."""
        token = CFG.get('kofi_token', '')
        if not token:
            return
        now = time.time()
        if now < float(state.get('kofi_next', 0)):
            return
        state['kofi_next'] = now + float(CFG.get('kofi_poll_secs', 900))
        try:
            import kofi
            nuevos = kofi.poll(_RANK_DIR, token,
                               verify=CFG.get('kofi_verify', ''))
        except Exception as e:
            print('[watch] kofi err: %s' % e, flush=True)
            return
        for ev in nuevos:
            monto = '%s %s' % (ev.get('amount') or '?',
                               ev.get('currency') or '')
            nombre = ev.get('from_name') or '?'
            print('[kofi] %s %s — %s' % (ev.get('type'), nombre, monto),
                  flush=True)
            self._toast('KO-FI', '%s donó %s' % (nombre, monto))
            if CFG.get('kofi_thanks'):
                msg = ev.get('message') or ''
                txt = ('¡Gracias %s por el apoyo! ☕ %s'
                       % (nombre, ('— ' + msg) if msg else '')).strip()
                r = self.chat_send(txt, 'alliance')
                print('[kofi] gracias: %s' % r, flush=True)

    def _request_help_list(self):
        """Pide al server 'al.show.help' para poblar otherHelpInfoList."""
        self.exec("SFSNetwork.SendMessage(MsgDefines.AllianceShowHelp) "
                  "return 'ok'")
        time.sleep(1.5)

    def donate_all(self):
        for i in range(25):
            r = self.exec(self._donate_lua(), timeout=15)
            print(f'  donate[{i+1}]: {r}', flush=True)
            if 'agotado' in r or r.startswith('ERR'):
                break
            time.sleep(0.8)

    def mail_claim(self):
        print(' ', self.exec(LUA_MAIL_FETCH), flush=True)
        time.sleep(4)
        print(' ', self.exec(LUA_MAIL_CLAIM, timeout=30), flush=True)

    def _room_lua(self, room):
        return self.ROOMS.get(room, self.ROOMS['alliance'])

    def chat_send(self, text, room='alliance'):
        lua = ("local rid=%s "
               "local mgr=ChatInterface.getRoomMgr(rid) "
               "local m=mgr:CreateChatMessage({}) "
               "m.msg=%s m.roomId=rid m.media='' "
               "local ok,e=pcall(function() ChatManager2.Instance.Ctrl:OnChatSendMsg(m) end) "
               "return tostring(ok)..' '..tostring(e)") % (self._room_lua(room), _lua_literal(text))
        return self.exec(lua)

    def announce(self, text):
        """Publica en el tablon Anuncio de la alianza (R4+)."""
        lua = ("local m=DataCenter.AllianceAnnouncementManager "
               "local ok,e=pcall(m.SendUpdateAllianceNotice,m,{type=0,content=%s}) "
               "return tostring(ok)..' '..tostring(e)") % _lua_literal(text)
        return self.exec(lua)

    def alliance_mail(self, title, body, mail_type=None):
        """Envia un correo masivo de alianza (R4=111, R5=112) via MsgDefines.MailSend."""
        t_lit = _lua_literal((title or 'Alliance Notice')[:60])
        b_lit = _lua_literal((body or '')[:700])
        if mail_type is None:
            mt_lua = ("(tostring(ab.leaderUid or '')~='' and "
                      "tostring(ab.leaderUid)==tostring(LuaEntry.Player.uid) "
                      "and 112 or 111)")
        else:
            mt_lua = str(int(mail_type))
        lua = (
            "local ab=DataCenter.AllianceBaseDataManager and "
            "DataCenter.AllianceBaseDataManager.allianceBaseData "
            "if not ab or not ab.uid then return 'ERR no alliance' end "
            "local mtype=%s "
            "local ok,e=pcall(SFSNetwork.SendMessage,MsgDefines.MailSend,"
            "'',%s,%s,ab.uid,'',os.time(),mtype) "
            "return tostring(ok)..' '..tostring(e)"
        ) % (mt_lua, t_lit, b_lit)
        return self.exec(lua)

    def chat_read(self, n=10, room='alliance'):
        lua = ("local rd=ChatInterface.getRoomData(%s) "
               "local out={} "
               "for i=math.max(1,#rd.msgs-%d),#rd.msgs do "
               "local m=rd.msgs[i] "
               "out[#out+1]='['..tostring(m.seqId)..'] '..tostring(m.senderName)..': '..tostring(m.msg):sub(1,80) "
               "end return table.concat(out,'\\n')") % (self._room_lua(room), n)
        return self.exec(lua)

    def chat_new(self, last_seq, room='alliance'):
        """Devuelve (ultimo_seq, [ (sender, msg) ]) de mensajes nuevos.
        Tope de 25 msgs y 5500 chars para nunca superar el limite de 8192B
        de Debug.Log en agent/index.ts (evita bucle infinito de reattach)."""
        lua = ("local rd=ChatInterface.getRoomData(%s) "
               "if not rd or not rd.msgs then return tostring(%d) end "
               "local out={} local last=%d local tot=0 "
               "for i=#rd.msgs,1,-1 do local m=rd.msgs[i] "
               "if not m or type(m.seqId)~='number' or m.seqId<=last then break end "
               "local txt=tostring(m.msg or ''):gsub('[\\r\\n\\t]+',' '):sub(1,200) "
               "local row=tostring(m.seqId)..'\\t'..tostring(m.senderName or ''):gsub('[\\r\\n\\t]+',' ')..'\\t'..txt "
               "if #out>=25 or tot+#row>5500 then break end "
               "out[#out+1]=row tot=tot+#row+1 "
               "end "
               "local top=rd.msgs[#rd.msgs] "
               "return tostring((top and type(top.seqId)=='number') and top.seqId or last)..'\\n'..table.concat(out,'\\n')") % (self._room_lua(room), last_seq, last_seq)
        r = self.exec(lua)
        if r.startswith('ERR'):
            return last_seq, []
        parts = r.split('\n', 1)
        try:
            new_seq = int(parts[0])
        except ValueError:
            return last_seq, []
        msgs = []
        if len(parts) > 1:
            for line in parts[1].split('\n'):
                f = line.split('\t')
                if len(f) == 3:
                    msgs.append((f[1], f[2]))
        return new_seq, list(reversed(msgs))

    def _fmt_game_hhmm(self, server_ts=0):
        """Convierte serverTime (s o ms) a 'HH:MM' en hora del juego."""
        try:
            ts = float(server_ts or 0)
            if ts > 1e11:
                ts /= 1000.0
            if ts > 1e9:
                off = float(CFG.get('game_utc_offset', -2))
                dt_g = datetime.datetime.fromtimestamp(
                    ts, datetime.timezone.utc) + datetime.timedelta(hours=off)
                return dt_g.strftime('%H:%M')
        except Exception:
            pass
        return self._game_now().strftime('%H:%M')

    def chat_seed_history(self, room='alliance', limit=150):
        """Precarga hasta `limit` mensajes recientes de la sala en chunks
        seguros (<5000B c/u) con hora de juego: [(sender, text, hhmm), ...]."""
        out = []
        chunk = 25
        # Leer desde el final hacia atras en bloques pequenos
        lua_len = (
            "local rd=ChatInterface.getRoomData(%s) "
            "return tostring(rd and rd.msgs and #rd.msgs or 0)"
            % self._room_lua(room))
        r_len = self.exec(lua_len)
        try:
            total = int(r_len)
        except Exception:
            return []
        if total <= 0:
            return []
        start_idx = max(1, total - limit + 1)
        pos = start_idx
        while pos <= total:
            end_i = min(total, pos + chunk - 1)
            lua = (
                "local rd=ChatInterface.getRoomData(%s) "
                "if not rd or not rd.msgs then return '' end "
                "local out={} local tot=0 "
                "for i=%d,%d do local m=rd.msgs[i] "
                "if m then "
                "local txt=tostring(m.msg or ''):gsub('[\\r\\n\\t]+',' '):sub(1,180) "
                "local sn=tostring(m.senderName or ''):gsub('[\\r\\n\\t]+',' ') "
                "local st=tostring(m.serverTime or 0) "
                "local row=st..'\\t'..sn..'\\t'..txt "
                "if tot+#row>4800 then break end "
                "out[#out+1]=row tot=tot+#row+1 end end "
                "return table.concat(out,'\\n')"
                % (self._room_lua(room), pos, end_i))
            res = self.exec(lua)
            if res and not res.startswith('ERR'):
                for line in res.splitlines():
                    f = line.split('\t')
                    if len(f) == 3 and f[2].strip():
                        out.append((f[1], f[2], self._fmt_game_hhmm(f[0])))
            pos = end_i + 1
        return out

    def fetch_alliance_notices(self, ttl=120):
        """Lee anuncios vigentes del tablon de la alianza (cacheado `ttl` s)."""
        now_t = time.time()
        cached = getattr(self, '_notices_cache', None)
        if cached and (now_t - cached[0]) < ttl:
            return cached[1]
        lua = (
            "local items={} local seen={} "
            "local function add(s,ts) "
            "if type(s)~='string' then return end "
            "s=s:gsub('[\\r\\n\\t]+',' '):gsub('^%s+',''):gsub('%s+$','') "
            "if #s<4 or seen[s] then return end "
            "seen[s]=true items[#items+1]={ts=tonumber(ts) or 0, s=s:sub(1,240)} end "
            "local function scan(t) "
            "if type(t)~='table' then return end "
            "for _,v in pairs(t) do "
            "if type(v)=='table' then "
            "local ts=v.updateTime or v.createTime or v.time or v.timestamp or 0 "
            "add(v.content,ts) add(v.notice,ts) add(v.announcement,ts) add(v.title,ts) "
            "end end end "
            "pcall(function() "
            "local am=DataCenter and DataCenter.AllianceAnnouncementManager "
            "if am then "
            "for _,k in ipairs({'allAnnouncement','noticeList','announcementList',"
            "'allNotice','allianceNoticeList','allVoteAnnouncement'}) do "
            "scan(am[k]) end "
            "add(am.notice,0) add(am.content,0) "
            "end end) "
            "pcall(function() "
            "local ad=DataCenter and DataCenter.AllianceDataManager "
            "local info=ad and (ad.allianceInfo or ad.myAllianceInfo) "
            "if info then add(info.announcement,0) add(info.notice,0) add(info.intro,0) end "
            "end) "
            "table.sort(items, function(a,b) return a.ts>b.ts end) "
            "local out={} local tot=0 "
            "for _,it in ipairs(items) do "
            "if #out>=5 or tot+#it.s>1200 then break end "
            "out[#out+1]=it.s tot=tot+#it.s end "
            "return table.concat(out,'\\n')"
        )
        res = self.exec(lua)
        notices = []
        if res and not res.startswith('ERR'):
            notices = [ln.strip() for ln in res.splitlines() if ln.strip()]
        self._notices_cache = (now_t, notices)
        return notices

    def _gather_chat_context(self, room, question, sender, hist):
        """Skill de contexto pre-respuesta: asegura historial largo, lee
        anuncios vigentes, hora del juego y tema VS/SvS antes del LLM."""
        if len(hist) < 30:
            seeded = self.chat_seed_history(room, limit=150)
            if seeded:
                # Preservar orden cronologico sin duplicar los ultimos recibidos
                tail = list(hist)
                seen_tail = {(it[0], it[1]) for it in tail}
                merged = [it for it in seeded if (it[0], it[1]) not in seen_tail]
                merged.extend(tail)
                hist.clear()
                hist.extend(merged[-hist.maxlen:])
        notices = self.fetch_alliance_notices()
        gnow = self._game_now()
        off = float(CFG.get('game_utc_offset', -2))
        game_now_str = '%s (UTC%+.0f)' % (gnow.strftime('%a %Y-%m-%d %H:%M'), off)
        extra_facts = []
        tip = VS_TIPS.get(_bot_lang(), VS_TIPS['en']).get(gnow.weekday())
        if tip:
            extra_facts.append('Dia VS hoy: %s' % tip)
        if CFG.get('svs_save_week', False):
            extra_facts.append(
                'Modo activo: SvS Save Week (semana de ahorro, no gastar items/camiones innecesarios).')
        ctx_text, has_ev, stats = build_live_context(
            question,
            history=hist,
            announcements=notices,
            game_now=game_now_str,
            extra_facts=extra_facts,
            sender=sender,
        )
        print('[ctx@%s] tema=%s | hits=%d anuncios=%d evidencia=%s'
              % (room, ','.join(stats['topics']) or '-', stats['hits'],
                 stats['announcements'], has_ev), flush=True)
        return ctx_text, has_ev

    def rank_export(self, outdir=None, quiet=False):
        """Las 4 tablas del ranking de alianza + roster, sin capturas;
        persiste el snapshot completo en SQLite (member_metrics) usando la
        fecha del JUEGO (hora Apocalipsis ~UTC) para alinear con vs_snapshots."""
        try:
            fecha = self._game_now().date().isoformat()
        except Exception:
            fecha = datetime.date.today().isoformat()
        outdir = outdir or os.path.join(_RANK_DIR, 'historial', fecha)
        os.makedirs(outdir, exist_ok=True)
        roster_csv = os.path.join(_RANK_DIR, 'miembros_todos.csv')

        mems = []
        for ln in (self.exec(self.LUA_MEMBERS_DUMP) or '').splitlines():
            p = ln.split('\t')
            if len(p) >= 8:
                mems.append(p)
        if not mems:
            return 0

        def _num(v):
            try:
                return int(float(v or 0))
            except Exception:
                return 0

        def write_rank(path, rows, key_idx, name_idx=1):
            rows = sorted(rows, key=lambda p: -_num(p[key_idx]))
            with open(path, 'w', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                w.writerow(['rank', 'nombre', 'valor'])
                for i, p in enumerate(rows, 1):
                    w.writerow([i, p[name_idx], _num(p[key_idx])])
            return len(rows)

        n_pow = write_rank(os.path.join(outdir, 'poder.csv'), mems, 3)
        n_kil = write_rank(os.path.join(outdir, 'matanzas.csv'), mems, 4)

        now = time.time()
        with open(roster_csv, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['nombre', 'nivel', 'poder_M', 'ultima_conexion'])
            for p in sorted(mems, key=lambda p: -_num(p[3])):
                if p[6] == '1':
                    conn = 'En linea'
                else:
                    dt_s = max(0, now - _num(p[7]) / 1000)
                    if dt_s < 3600:
                        conn = 'Hace %dmin' % (dt_s // 60)
                    elif dt_s < 86400:
                        conn = 'Hace %dh' % (dt_s // 3600)
                    else:
                        conn = '%dd' % (dt_s // 86400)
                w.writerow([p[1], p[5], p[3], conn])

        def donater(msgdef, fname):
            self.exec("pcall(SFSNetwork.SendMessage, MsgDefines.%s) return 'ok'"
                      % msgdef)
            time.sleep(2)
            rows = [ln.split('\t') for ln in
                    (self.exec(self.LUA_DONATER_DUMP) or '').splitlines()
                    if '\t' in ln]
            n = write_rank(os.path.join(outdir, fname), rows, 1, 0)
            by_name = {r[0]: _num(r[1]) for r in rows if r[0]}
            return n, by_name

        n_dia, dia_map = donater('DailyAllianceDonaterRank', 'diario.csv')
        n_sem, sem_map = donater('WeekAllianceDonaterRank', 'semanal.csv')

        if _db:
            ts_iso = datetime.datetime.now().isoformat(timespec='seconds')
            db_rows = [
                (p[0], p[1], _num(p[2]), _num(p[5]), _num(p[3]), _num(p[4]),
                 dia_map.get(p[1], 0), sem_map.get(p[1], 0),
                 1 if p[6] == '1' else 0, _num(p[7]))
                for p in mems
            ]
            _db.save_member_metrics(_RANK_DIR, ts_iso, fecha, db_rows)

        if not quiet:
            print('[rank] %s: poder=%d matanzas=%d diario=%d semanal=%d roster=%d'
                  % (outdir, n_pow, n_kil, n_dia, n_sem, len(mems)), flush=True)
        return len(mems)

    def science_snapshot(self, state=None):
        """Captura privada del arbol personal de tecnologia (solo lectura en
        memoria, nunca se envia al chat). Guarda en .watch_state.json."""
        raw = self.exec(LUA_SCIENCE_DUMP, timeout=20)
        if not raw or raw.startswith('ERR'):
            return None
        parsed = _reports.parse_science_dump(raw)
        if not parsed.get('tabs'):
            return None
        if state is not None:
            state['tech_tabs'] = parsed['tabs']
            if parsed.get('hq'):
                state['tech_hq'] = parsed['hq']
            state['tech_cur'] = parsed.get('cur')
            state['tech_ts'] = time.time()
            self._watch_state_save(state)
        return parsed

    def _rank_snapshot(self, state, force=False):
        """Cada ~10min (o tras donar tech con cooldown min 2min) exporta
        poder/matanzas/contribucion diaria+semanal. El arbol personal de
        tecnologia va desacoplado cada ~30min (solo RAM local)."""
        now_t = time.time()
        age = now_t - float(state.get('rank_snap_ts', 0))
        min_gap = 120.0 if force else float(CFG.get('rank_snap_secs', 600))
        if age < min_gap:
            return
        n = self.rank_export(quiet=True)
        if n > 0:
            state['rank_snap_ts'] = time.time()
            self._watch_state_save(state)
            print('[watch] rank snapshot: %d miembros (poder/matanzas/contrib)'
                  % n, flush=True)
            if _db:
                try:
                    iso = self._game_now().date().isocalendar()
                    wk = '%04d-W%02d' % (iso[0], iso[1])
                    bp = _db.backup_weekly(_RANK_DIR, semana=wk)
                    if bp:
                        print('[watch] respaldo semanal DB: %s'
                              % os.path.basename(bp), flush=True)
                except Exception:
                    pass
        tech_age = time.time() - float(state.get('tech_ts', 0))
        if tech_age >= float(CFG.get('tech_snap_secs', 1800)):
            sc = self.science_snapshot(state)
            if sc:
                print('[watch] tech snapshot: %d ramas (privado)'
                      % len(sc['tabs']), flush=True)

    def _presence_snapshot(self):
        """-> {uid: (name, online_bool)}"""
        snap = {}
        for ln in (self.exec(self.LUA_PRESENCE) or '').splitlines():
            p = ln.split('\t')
            if len(p) == 3:
                snap[p[0]] = (p[1], p[2] == '1')
        return snap

    def _presence_log(self, uid, name, evento):
        ts = datetime.datetime.now().isoformat(timespec='seconds')
        if _db:
            _db.log_presence(_RANK_DIR, ts, uid, name, evento)
        try:
            new = not os.path.exists(self.PRESENCE_LOG)
            with open(self.PRESENCE_LOG, 'a', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                if new:
                    w.writerow(['ts', 'uid', 'nombre', 'evento'])
                w.writerow([ts, uid, name, evento])
        except PermissionError:
            if not getattr(self, '_pres_log_warned', False):
                self._pres_log_warned = True
                print('[presencia] log bloqueado (abierto en otro programa?)',
                      flush=True)

    _WATCH_PERSIST_KEYS = (
        'news_seen', 'lzgg_seen', 'vs_slots_done', 'alert_ts',
        'tech_tabs', 'tech_hq', 'tech_cur', 'tech_ts',
    )

    def _watch_state_load(self):
        try:
            with open(self._WATCH_STATE, encoding='utf-8') as f:
                s = json.load(f)
            if s.get('date') != str(datetime.date.today()):
                s = {k: s[k] for k in self._WATCH_PERSIST_KEYS if k in s}
            return s
        except Exception:
            return {}

    def _watch_state_save(self, s):
        try:
            s['date'] = str(datetime.date.today())
            with open(self._WATCH_STATE, 'w', encoding='utf-8') as f:
                json.dump(s, f)
        except Exception:
            pass

    def lookup_user(self, uid, wait=1.4):
        """Consulta el perfil actual de un jugador por UID (get.new.user.info).
        Devuelve dict con ubicacion/alianza actual o None si no responde."""
        u = str(uid or '').strip()
        if not u or not u.isdigit():
            return None
        r = self.exec(LUA_USER_LOOKUP_SEND.replace('UID_PLACEHOLDER', u))
        if not r or not r.startswith('true'):
            return None
        time.sleep(wait)
        raw = self.exec(LUA_USER_LOOKUP_READ.replace('UID_PLACEHOLDER', u))
        if raw == 'MISS':
            time.sleep(0.8)
            raw = self.exec(LUA_USER_LOOKUP_READ.replace('UID_PLACEHOLDER', u))
        if not raw or not raw.startswith('OK|'):
            return None
        p = raw.split('|')
        if len(p) < 10:
            return None

        def _i(v):
            try:
                return int(float(v))
            except Exception:
                return 0

        return dict(
            uid=u,
            nombre_now=p[1].strip(),
            al_abbr=p[2].strip(),
            al_name=p[3].strip(),
            rango=_i(p[4]),
            nivel=_i(p[5]),
            poder=_i(p[6]),
            matanzas=_i(p[7]),
            server_id=_i(p[8]),
            ban_type=_i(p[9]),
        )

    def _former_loc_tick(self, state, max_age_sec=43200):
        """Actualiza como maximo 1 ex-miembro con UID real por ciclo de watch
        (cada ~45s) si no tiene ubicacion o tiene mas de 12h. Sin rafagas."""
        if not CFG.get('former_loc_watch', True) or not _db:
            return
        former = _db.former_members(_RANK_DIR)
        if not former:
            return
        locs = _db.former_locations(_RANK_DIR)
        miss = getattr(self, '_floc_miss', None)
        if miss is None:
            miss = {}
            self._floc_miss = miss
        now = time.time()
        candidates = []
        for f in former:
            u = str(f.get('uid') or '').strip()
            if not u or not u.isdigit():
                continue
            if now - miss.get(u, 0) < 1800:
                continue
            loc = locs.get(u)
            if not loc or not loc.get('ts'):
                candidates.append((0.0, f))
            else:
                try:
                    age = now - datetime.datetime.fromisoformat(loc['ts']).timestamp()
                except Exception:
                    age = max_age_sec + 1
                if age >= max_age_sec:
                    candidates.append((1.0 / max(age, 1.0), f))
        if not candidates:
            return
        candidates.sort(key=lambda x: x[0])
        target = candidates[0][1]
        u = str(target['uid'])
        info = self.lookup_user(u, wait=1.2)
        if not info:
            miss[u] = now
            return
        _db.save_former_location(_RANK_DIR, **info)
        old_nm = target.get('nombre') or u
        abbr = info['al_abbr']
        aname = info['al_name']
        where = ('[%s] %s' % (abbr, aname)).strip() if abbr else (
            aname or ('Baneado' if info['ban_type'] else 'Sin alianza'))
        ren = (' (ahora %s)' % info['nombre_now']
               if info['nombre_now'] and info['nombre_now'].lower() != old_nm.lower()
               else '')
        srv = ' · srv %d' % info['server_id'] if info['server_id'] else ''
        print('[watch] ex-miembro: %s%s -> %s%s' % (old_nm, ren, where, srv),
              flush=True)

    def refresh_former_locations(self, ranking_dir=None, max_n=40, delay=1.5,
                                 force=False):
        """Consulta en lote la ubicacion actual de ex-miembros con UID real."""
        if not _db:
            return 0
        rdir = ranking_dir or _RANK_DIR
        former = _db.former_members(rdir)
        locs = _db.former_locations(rdir)
        now = time.time()
        real = [f for f in former if str(f.get('uid') or '').isdigit()]
        print('[exloc] %d ex-miembros con UID real (de %d totales)'
              % (len(real), len(former)), flush=True)
        done = 0
        for f in real:
            if done >= max_n:
                break
            u = str(f['uid'])
            if not force and u in locs and locs[u].get('ts'):
                try:
                    age = now - datetime.datetime.fromisoformat(locs[u]['ts']).timestamp()
                    if age < 300:
                        continue
                except Exception:
                    pass
            info = self.lookup_user(u, wait=1.2)
            done += 1
            if info:
                _db.save_former_location(rdir, **info)
                abbr = info['al_abbr']
                aname = info['al_name']
                where = ('[%s] %s' % (abbr, aname)).strip() if abbr else (
                    aname or ('Baneado' if info['ban_type'] else 'Sin alianza'))
                ren = (' -> %s' % info['nombre_now']
                       if info['nombre_now']
                       and info['nombre_now'].lower() != (f.get('nombre') or '').lower()
                       else '')
                print('  %-20s%-18s | %-28s | srv=%-4d | HQ%d | %.1fM' % (
                    f.get('nombre') or u, ren, where, info['server_id'],
                    info['nivel'], info['poder'] / 1e6), flush=True)
            else:
                print('  %-20s | MISS (sin respuesta)' % (f.get('nombre') or u),
                      flush=True)
            if done < min(max_n, len(real)):
                time.sleep(delay)
        return done

    def _news_check(self, state, chat):
        """Vigila el centro de noticias oficial (feed JSON) + LastZ.GG (gift codes/Lucky Rose)."""
        d = _news_fetch()
        if d:
            items = (d.get('latest_content') or []) + \
                (d.get('version_announce') or [])
            if 'news_seen' not in state:
                state['news_seen'] = [i.get('id') for i in items
                                      if i.get('id')][-50:]
                self._watch_state_save(state)
                print('[news] baseline: %d items' % len(state['news_seen']),
                      flush=True)
            else:
                seen = set(state['news_seen'])
                new = [i for i in items if i.get('id') and i['id'] not in seen]
                for it in new:
                    seen.add(it['id'])
                    msg = _news_message(it, _news_fetch(it['id']))
                    print('[news] %s' % msg, flush=True)
                    if chat == 'auto':
                        r = self.announce(msg)
                        print(' ', r, flush=True)
                if new:
                    state['news_seen'] = list(seen)[-60:]
                    self._watch_state_save(state)
        self._lastzgg_check(state, chat)

    def _lastzgg_check(self, state, chat):
        """Fuente complementaria (lastz.gg): detecta gift codes de Discord y Lucky Rose semanal.
        Hace baseline silencioso la primera vez para nunca spamear codigos viejos."""
        codes = _lastzgg_fetch_codes()
        rose = _lastzgg_fetch_lucky_rose()
        if not codes and not rose:
            return
        cur_keys = []
        # Solo los codigos semanales/especiales (no los lifetime antiguos)
        active_weekly = [c for c in codes if not c.get('is_lifetime')]
        for c in active_weekly:
            cur_keys.append('code:' + c['code'])
        rose_key = ('rose:%s:%d' % (rose['week'], rose['number'])) if rose else ''
        if rose_key:
            cur_keys.append(rose_key)
        if 'lzgg_seen' not in state:
            state['lzgg_seen'] = cur_keys[-60:]
            self._watch_state_save(state)
            print('[news] lastz.gg baseline: %d codes%s'
                  % (len(active_weekly), (' + Lucky Rose #%d' % rose['number']) if rose else ''),
                  flush=True)
            return
        seen = set(state['lzgg_seen'])
        dirty = False
        for c in active_weekly:
            k = 'code:' + c['code']
            if k in seen:
                continue
            seen.add(k)
            dirty = True
            msg = _lastzgg_code_message(c)
            print('[news/lastz.gg] %s' % msg, flush=True)
            if chat == 'auto':
                r = self.announce(msg)
                print(' ', r, flush=True)
        if rose and rose_key not in seen:
            seen.add(rose_key)
            dirty = True
            msg = _lastzgg_rose_message(rose)
            print('[news/lastz.gg] %s' % msg, flush=True)
            if chat == 'auto':
                r = self.announce(msg)
                print(' ', r, flush=True)
        if dirty:
            state['lzgg_seen'] = list(seen)[-80:]
            self._watch_state_save(state)

    def _handle_report_cmd(self, room, sender, text, me, chat, last_rep):
        """Disparadores de reportes en chat:
          - Comandos explicitos '!' (!reporte, !duel/!vs today, !vs, !top,
            !sinaporte, !bajas, !inactivos, !jugador, !comandos).
          - Peticiones naturales sin '!' (solo otros usuarios, nunca `me`):
            ej. "So, if I want today's duel rankings?" o "como va el duelo hoy?".
        Permisos:
          - Duelo/VS (!duel, !vs today, !vs): publico en modo auto (o siempre
            para `me` / R4-R5).
          - Reportes de gestion: solo `me` y oficiales R4/R5.
        Devuelve True si consumio el mensaje."""
        is_me = (sender == me)
        canon = _reports.normalize_report_cmd(
            text, allow_bare=(room == 'r4r5' and not is_me))
        explicit = bool(canon)
        cmd_text = canon or text
        if not explicit:
            if is_me:
                return False
            nat = _reports.detect_natural_report_cmd(text)
            if not nat:
                return False
            cmd_text = nat
        is_pub = _reports.is_public_report_cmd(cmd_text)
        is_off = is_me or _reports.is_officer(_RANK_DIR, sender)
        if not is_off and not is_pub:
            return explicit
        if chat == 'off' and not is_me:
            return explicit
        now = time.time()
        cd = 15 if is_off else 30
        if not is_me and now - last_rep.get(room, 0) < cd:
            return True
        chunks = _reports.format_chat_report(
            _RANK_DIR, cmd_text, default_lang=_bot_lang())
        if not chunks:
            return explicit
        send_live = (chat == 'auto' or (is_me and explicit))
        for idx, msg in enumerate(chunks):
            if send_live:
                print('[report->%s] %s' % (room, msg), flush=True)
                r = self.chat_send(msg, room)
                print(' ', r, flush=True)
                if idx + 1 < len(chunks):
                    time.sleep(1.2)
            else:
                print('[sugerido@%s] %s' % (room, msg), flush=True)
        if send_live:
            last_rep[room] = time.time()
        return True

    def _handle_r5_directive(self, room, sender, text, me, chat, history,
                             state, llm_fn=None):
        """Asistente de ordenes R5/R4 en la sala de oficiales (`r4r5`).

        Permisos (estrictos):
          - Publicar Correo Masivo / Anuncio final: SOLO `me` (dueno del bot) y R5.
          - R4 (no R5): solo genera borrador pendiente en `r4r5` esperando aprobacion
            de R5 o `me` (!send mail|announce|both / !cancel).
          - Cuando R5 o `me` pide redactar/enviar y `r5_auto_send=True`:
            redacta y publica directamente (sin doble envio: cooldown 60s),
            confirma en `r4r5` y muestra notificacion Windows.
        Devuelve True si consumio el mensaje."""
        if room != 'r4r5' or not CFG.get('r5_assistant', True):
            return False
        raw = (text or '').strip()
        if not raw:
            return False
        # Evitar auto-bucle con nuestras propias confirmaciones/borradores
        if sender == me and (
            raw.startswith('[') or raw.startswith('Draft ready')
            or raw.startswith('Borrador listo')
        ):
            return False

        now = time.time()
        pending = state.get('_r5_pending_draft')
        if pending and (now - float(pending.get('ts', 0))) > 900:
            state.pop('_r5_pending_draft', None)
            pending = None

        aliases = CFG.get('bot_aliases') or ['skynet', 'bot']
        ev = detect_officer_directive(
            raw,
            history=history.get(room) if isinstance(history, dict) else history,
            sender=sender,
            aliases=aliases,
            has_pending_draft=bool(pending),
        )
        if not ev:
            return False

        ally_raw = str(state.get('ally') or '')
        leader_name = ''
        if ally_raw and '|' in ally_raw:
            cand = ally_raw.split('|')[-1].strip()
            if cand and cand != '?':
                leader_name = cand

        is_me = bool(me and sender == me)
        rank = _reports.member_rank(_RANK_DIR, sender, leader_name=leader_name)
        can_publish = is_me or (rank >= 5)
        can_draft = can_publish or (rank >= 4)
        if not can_draft:
            return False
        if chat == 'off' and not is_me:
            return True

        tag = str(aliases[0]).capitalize() if aliases else 'Bot'
        send_live = (chat == 'auto' or is_me)
        if ev['action'] in ('send_pending', 'cancel_pending') and pending:
            lang_es = bool(pending.get('lang_es', False))
        else:
            lang_es = (_detect_lang(ev.get('instruction') or raw) == 'espanol')

        def _reply_r4r5(msg):
            if send_live:
                print('[r5->r4r5] %s' % msg, flush=True)
                self.chat_send(msg, 'r4r5')
            else:
                print('[r5-sugerido@r4r5] %s' % msg, flush=True)

        def _publish(channel, title, ann_txt, body_txt, req_by):
            last_pub = float(state.get('_r5_last_send_ts', 0))
            if (now - last_pub) < 60:
                print('[r5] cooldown activo (<60s) — evitando envio duplicado',
                      flush=True)
                return
            done_parts = []
            if send_live:
                if channel in ('mail', 'both'):
                    rm = self.alliance_mail(title, body_txt)
                    print('[r5->mail] %s -> %s' % (title, rm), flush=True)
                    if not str(rm).startswith('ERR'):
                        done_parts.append('Correo' if lang_es else 'Mail')
                if channel in ('announce', 'both'):
                    ra = self.announce(ann_txt)
                    print('[r5->announce] %s -> %s' % (ann_txt[:80], ra), flush=True)
                    if not str(ra).startswith('ERR'):
                        done_parts.append('Anuncio' if lang_es else 'Announcement')
                state['_r5_last_send_ts'] = time.time()
                if done_parts:
                    joined = ' + '.join(done_parts)
                    conf = (
                        '[%s] Enviado %s: "%s"' % (tag, joined, title)
                        if lang_es else
                        '[%s] Sent Alliance %s: "%s"' % (tag, joined, title)
                    )
                    _reply_r4r5(conf)
                    self._toast(
                        'R5 ORDER (%s)' % req_by,
                        '%s: %s' % (joined, title),
                    )
            else:
                print('[r5-sugerido] %s | %s | %s'
                      % (channel, title, ann_txt[:100]), flush=True)

        act = ev['action']
        if act == 'cancel_pending':
            state.pop('_r5_pending_draft', None)
            _reply_r4r5(
                '[%s] Borrador cancelado.' % tag
                if lang_es else '[%s] Draft cancelled.' % tag
            )
            return True

        if act == 'send_pending':
            if not pending:
                return True
            if not can_publish:
                _reply_r4r5(
                    '[%s] Solo R5 puede confirmar el envio masivo.' % tag
                    if lang_es else '[%s] Only R5 can approve mass publishing.' % tag
                )
                return True
            ch = ev.get('channel') or pending.get('channel') or 'both'
            state.pop('_r5_pending_draft', None)
            _publish(ch, pending['title'], pending['announce'],
                     pending['body'], sender)
            return True

        # Construir borrador (literal o via LLM local + contexto de roster)
        if ev.get('literal'):
            title = ev.get('title') or ('Orden de Alianza' if lang_es else 'Alliance Orders')
            body_txt = ev.get('body') or ''
            ann_txt = body_txt.replace('\n', ' ').strip()[:320]
            draft = {'title': title, 'announce': ann_txt, 'body': body_txt}
        else:
            roster_info = _reports.roster_tier_summary(_RANK_DIR)
            hist_room = history.get(room) if isinstance(history, dict) else history
            draft = draft_officer_message(
                ev['instruction'],
                context=hist_room,
                roster_summary=roster_info,
                llm_fn=llm_fn,
            )
        if not draft:
            return True

        ch = ev.get('channel') or 'both'
        auto_ok = (act == 'direct' and can_publish
                   and bool(CFG.get('r5_auto_send', True)))
        if auto_ok:
            state.pop('_r5_pending_draft', None)
            _publish(ch, draft['title'], draft['announce'],
                     draft['body'], sender)
            return True

        # Guardar borrador pendiente para aprobacion R5 / owner
        state['_r5_pending_draft'] = {
            'ts': now,
            'channel': ch,
            'title': draft['title'],
            'announce': draft['announce'],
            'body': draft['body'],
            'by': sender,
            'lang_es': lang_es,
        }
        prev_txt = (
            '[%s] Borrador (%s) — "%s": %s | R5 responde: !send both / !send mail / !send announce / !cancel'
            % (tag, ch, draft['title'], draft['announce'][:150])
            if lang_es else
            '[%s] Draft (%s) — "%s": %s | R5 reply: !send both / !send mail / !send announce / !cancel'
            % (tag, ch, draft['title'], draft['announce'][:150])
        )
        _reply_r4r5(prev_txt[:340])
        return True

    def watch(self, interval=45, chat='suggest', chat_interval=15,
              rooms=('alliance', 'r4r5')):
        """Daemon unico (evita colisiones de canal): claims, colas, chat, presencia."""
        me_raw = (self.exec(
            "return tostring(LuaEntry and LuaEntry.Player "
            "and LuaEntry.Player.name or '')") or '').strip()
        me = me_raw if (me_raw and not me_raw.startswith('ERR')) else ''
        presence = self._presence_snapshot()
        for uid, (name, on) in presence.items():
            if on:
                self._presence_log(uid, name, 'base')
        print('[watch] presencia: %d conectados ahora' %
              sum(1 for _, on in presence.values() if on), flush=True)
        lasts = {}
        for room in rooms:
            r = self.exec(
                "local rd=ChatInterface.getRoomData(%s) "
                "return tostring(rd and rd.msgs[#rd.msgs] and rd.msgs[#rd.msgs].seqId or 0)" % self._room_lua(room))
            lasts[room] = int(r) if r.isdigit() else 0
        print('[watch] claims cada %ss | chats %s cada %ss (mode=%s) | baselines %s'
              % (interval, '+'.join(rooms), chat_interval, chat, lasts), flush=True)
        gnow = self._game_now()
        if CFG.get('svs_save_week', False):
            print('[watch] MODO SvS SAVE WEEK ACTIVO — avisos diarios VS y '
                  'speedups automaticos pausados (escudo viernes activo)',
                  flush=True)
        else:
            tip = VS_TIPS.get(_bot_lang(), VS_TIPS['en']).get(gnow.weekday())
            if tip:
                print('[watch] hoy(%s juego): %s'
                      % (gnow.strftime('%H:%M'), tip), flush=True)
        if self._radar_save_day():
            print('[watch] radar: dia de guardado — los FINISHED se '
                  'acumulan para manana', flush=True)
        print('[watch] hooks colas: %s' % self.exec(self._su_lua(LUA_HOOK_QUEUES)),
              flush=True)
        claim_every = max(1, int(round(interval / chat_interval)))
        state = self._watch_state_load()
        last_vs_date = state.get('vs_date')
        last_alert_ts = state.get('alert_ts', 0)
        if CFG.get('news_watch', True):
            self._news_check(state, chat)
        if not state.get('tech_tabs'):
            self.science_snapshot(state)
        history = {room: collections.deque(maxlen=250) for room in rooms}
        seed_info = []
        for room in rooms:
            seeded = self.chat_seed_history(room, limit=150)
            if seeded:
                history[room].extend(seeded)
            seed_info.append('%s=%d' % (room, len(history[room])))
        print('[watch] contexto inicial: %s msgs' % ', '.join(seed_info),
              flush=True)
        last_sent = {}
        last_rep = {}
        AUTO_COOLDOWN = int(CFG.get('auto_cooldown_sec', 120))
        tick = 0
        dismiss_ticks = 0
        last_busy = ''
        self._touch_watch_hb()
        try:
            while True:
                time.sleep(chat_interval)
                tick += 1
                self._touch_watch_hb()
                # --- recarga en caliente de config.json / config.local.json ---
                cfg_changed = reload_config_if_changed()
                if cfg_changed:
                    if 'chat_mode' in cfg_changed:
                        chat = str(CFG.get('chat_mode') or chat)
                    if 'auto_cooldown_sec' in cfg_changed:
                        AUTO_COOLDOWN = int(CFG.get('auto_cooldown_sec', 120))
                    if any(k in cfg_changed for k in (
                            'heal_speedup', 'vs_day_speedups', 'svs_save_week',
                            'heal_batch_mins', 'heal_su_wait_help_secs',
                            'heal_su_reserve_mins', 'heal_su_max_mins')):
                        self.exec(self._su_lua(LUA_HOOK_QUEUES))
                    summary_chg = ', '.join(
                        '%s=%s' % (k, v) for k, v in sorted(cfg_changed.items())
                        if 'token' not in k and 'verify' not in k)
                    if summary_chg:
                        print('[watch] config recargada: %s' % summary_chg,
                              flush=True)
                # --- chats nuevos ---
                for room in rooms:
                    lasts[room], msgs = self.chat_new(lasts[room], room)
                    for sender, text in msgs:
                        if sender != me:
                            print('[%s] %s: %s' % (room, sender, text), flush=True)
                        hhmm = self._game_now().strftime('%H:%M')
                        history[room].append((sender, text, hhmm))
                        # disparadores de reporte (!reporte, !top, !sinaporte, !bajas...)
                        if self._handle_report_cmd(
                                room, sender, text, me, chat, last_rep):
                            continue
                        # asistente de ordenes R5/R4 en sala de oficiales (r4r5)
                        if self._handle_r5_directive(
                                room, sender, text, me, chat, history, state):
                            continue
                        test_cmd = (sender == me and
                                    text.lower().startswith('!bot'))
                        if (sender == me and not test_cmd) or chat == 'off':
                            continue
                        # Por defecto el LLM automatico solo responde en 'alliance'
                        # (en 'r4r5' siguen activos todos los comandos de reportes y '!bot').
                        llm_rooms = CFG.get('chat_llm_rooms', ['alliance'])
                        if not test_cmd and room not in llm_rooms:
                            continue
                        q = text[4:].strip() if test_cmd else text
                        if not needs_answer(q, sender=sender, me=me,
                                            force=test_cmd,
                                            context=history[room]):
                            continue
                        live_ctx, has_ev = self._gather_chat_context(
                            room, q, sender, history[room])
                        ans = responder(q, sender, context=history[room],
                                        force=test_cmd, me=me,
                                        live_context=live_ctx,
                                        has_live_evidence=has_ev)
                        if ans:
                            if chat == 'auto':
                                if not test_cmd and \
                                        time.time() - last_sent.get(room, 0) < AUTO_COOLDOWN:
                                    print('[auto-cooldown@%s] %s (no enviado)'
                                          % (room, ans), flush=True)
                                    continue
                                print('[chat->%s] %s' % (room, ans), flush=True)
                                r = self.chat_send(ans, room)
                                print(' ', r, flush=True)
                                if not r.startswith('ERR'):
                                    last_sent[room] = time.time()
                                    history[room].append((me, ans, hhmm))
                            else:
                                print('[sugerido@%s] %s' % (room, ans), flush=True)
                # --- presencia: transiciones on/off ---
                snap = self._presence_snapshot()
                if snap and snap != presence:
                    n_off = sum(1 for uid, (nm, on) in snap.items()
                                if not on
                                and presence.get(uid, (nm, False))[1])
                    if n_off >= 7 and self._suspect_cycles < 8:
                        self._suspect_cycles += 1
                        print('[presencia] %d offs a la vez — snapshot de '
                              'relogin ignorado (%d)' % (n_off,
                              self._suspect_cycles), flush=True)
                    else:
                        self._suspect_cycles = 0
                        for uid, (name, on) in snap.items():
                            prev = presence.get(uid)
                            if prev is None or prev[1] != on:
                                ev = 'conecto' if on else 'desconecto'
                                self._presence_log(uid, name, ev)
                                print('[presencia] %s %s (%d online)'
                                      % (name, ev, sum(
                                          1 for _, o in snap.values() if o)),
                                      flush=True)
                        presence = snap
                # --- briefing VS diario (3 recordatorios/dia: 00:00, 08:00, 16:00 juego) ---
                # En svs_save_week se pausan los tips de gastar items del VS,
                # pero se MANTIENE la alerta de escudo del viernes antes de Combate.
                save_wk = bool(CFG.get('svs_save_week', False))
                if chat == 'auto' and (CFG.get('vs_briefing', True) or save_wk):
                    now = self._game_now()
                    lang = _bot_lang()
                    if CFG.get('vs_briefing', True) and not save_wk:
                        slots_h = CFG.get('vs_reminder_hours', [0, 8, 16])
                        done_slots = list(state.get('vs_slots_done') or [])
                        slot_key = vs_due_slot(now, slots_h, done_slots)
                        if slot_key:
                            tip = VS_TIPS.get(lang, VS_TIPS['en']).get(
                                now.weekday())
                            if tip:
                                ok_send = False
                                if CFG.get('vs_as_announce', True):
                                    ra = self.announce(tip)
                                    if not ra.startswith('ERR'):
                                        ok_send = True
                                rc = self.chat_send(tip, 'alliance')
                                if not rc.startswith('ERR'):
                                    ok_send = True
                                if ok_send:
                                    done_slots.append(slot_key)
                                    state['vs_slots_done'] = done_slots[-12:]
                                    last_vs_date = str(now.date())
                                    state['vs_date'] = last_vs_date
                                    self._watch_state_save(state)
                                    print('[vs->alliance+%s] %s'
                                          % ('announce' if CFG.get('vs_as_announce', True) else 'chat', tip),
                                          flush=True)
                    al = VS_ALERTS.get(lang, VS_ALERTS['en']).get(
                        now.weekday())
                    if (al and al[0] <= now.hour < al[1]
                            and time.time() - last_alert_ts >= al[2] * 3600):
                        r = self.chat_send(al[3], 'alliance')
                        if not r.startswith('ERR'):
                            last_alert_ts = time.time()
                            state['alert_ts'] = last_alert_ts
                            self._watch_state_save(state)
                            print('[alert->alliance] %s' % al[3],
                                  flush=True)
                # --- noticias oficiales: cada ~8min ---
                if CFG.get('news_watch', True) and tick % 32 == 0:
                    self._news_check(state, chat)
                # --- colas: red de seguridad cada 4 ticks (~60s) ---
                if tick % 4 == 0:
                    qrep = self.exec(self._su_lua(LUA_WATCH_QUEUES))
                    qkv = dict(p.split('=', 1) for p in qrep.split(';')
                               if '=' in p)
                    if qkv.get('fin', '0') != '0':
                        print('[watch] colas cobradas: %s' % qkv['fin'],
                              flush=True)
                    if qkv.get('help', '0') != '0':
                        print('[watch] ayuda colas: %s pedidas'
                              % qkv['help'], flush=True)
                    if qkv.get('cure', '0') != '0':
                        print('[watch] hospital: curando=%s' % qkv['cure'],
                              flush=True)
                # --- claims consolidados ---
                busy_win = ''
                if tick % claim_every == 0:
                    busy_win = self._ui_busy()
                    if busy_win != last_busy:
                        if busy_win:
                            print('[watch] modo silencioso (panel activo: %s)'
                                  % busy_win, flush=True)
                        elif last_busy:
                            print('[watch] panel cerrado (%s) — reanudando claims'
                                  % last_busy, flush=True)
                        last_busy = busy_win
                    if not busy_win:
                        self._request_help_list()
                    rep = self.exec(self._claims_lua(quiet=bool(busy_win)))
                    kv = dict(p.split('=', 1) for p in rep.split(';')
                              if '=' in p)
                    if not busy_win and (
                        kv.get('radar', '0') != '0'
                        or kv.get('mail')
                        or kv.get('gift', '0') != '0'
                        or kv.get('fxskill', '0') != '0'
                        or kv.get('tasks', '0') != '0'
                        or kv.get('gather', '0') != '0'
                    ):
                        dismiss_ticks = 2
                    for ikey, fmt in (('ally', '[watch] ally: %s'),
                                      ('me', '[watch] me: %s'),
                                      ('pwf', '[watch] pwf: %s')):
                        v = kv.get(ikey)
                        if v and v != state.get(ikey):
                            state[ikey] = v
                            self._watch_state_save(state)
                            print(fmt % v.replace('|', ' | '), flush=True)
                    if kv.get('help', '0') != '0':
                        print('[watch] help: %s ayudadas' % kv['help'],
                              flush=True)
                    evh_raw = kv.get('evh')
                    if evh_raw and evh_raw.isdigit():
                        evh_cur = int(evh_raw)
                        evh_prev = int(state.get('_evh_last', evh_cur))
                        if evh_cur > evh_prev:
                            print('[watch] ayuda alianza (instantanea): +%d (sesion=%d)'
                                  % (evh_cur - evh_prev, evh_cur), flush=True)
                        state['_evh_last'] = evh_cur
                    acc = kv.get('acc')
                    if acc and acc.isdigit() and kv.get('helpNum') != '0':
                        prev = state.get('acc_point')
                        if prev != int(acc):
                            state['acc_point'] = int(acc)
                            self._watch_state_save(state)
                            print('[watch] moneda alianza: %s%s' % (
                                acc, (' (+%d)' % (int(acc) - prev))
                                if isinstance(prev, int) else ''), flush=True)
                    don = kv.get('donate')
                    rank_force = False
                    if don:
                        rank_force = True
                        tid = kv.get('tech', '')
                        tname = _tech_names().get(tid)
                        tag = tname or ('id nuevo — dime el nombre'
                                        if tid else '')
                        print('[watch] %s | %s' % (don, tag), flush=True)
                        if tid and tid != state.get('tech_seen'):
                            state['tech_seen'] = tid
                            self._watch_state_save(state)
                            print('[watch] tech marcada: %s%s' % (
                                tid, ' (%s)' % tname if tname else ''),
                                flush=True)
                    dn = kv.get('dnext')
                    if dn and dn.lstrip('-').isdigit() and \
                            0 < int(dn) <= 300:
                        print('[watch] proximas donaciones en ~%ds'
                              % int(dn), flush=True)
                    if kv.get('radar', '0') != '0':
                        print('[watch] radar: reclamando=%s' % kv['radar'],
                              flush=True)
                    rsaved = kv.get('radarsaved', '0')
                    if rsaved != '0':
                        if state.get('_last_radarsaved') != rsaved:
                            state['_last_radarsaved'] = rsaved
                            print('[watch] radar: %s FINISHED guardados para '
                                  'el VS de manana' % rsaved,
                                  flush=True)
                    else:
                        state.pop('_last_radarsaved', None)
                    if kv.get('mail'):
                        print('[watch] mail: %s' % kv['mail'], flush=True)
                    if kv.get('gift', '0') != '0':
                        print('[watch] gift: reclamados=%s' % kv['gift'],
                              flush=True)
                    if kv.get('fxskill', '0') != '0':
                        print('[watch] hero-fx: usados=%s (fuel/recursos)'
                              % kv['fxskill'], flush=True)
                    if kv.get('res', '0') != '0':
                        self._res_last = time.time()
                        print('[watch] recursos base: recolectados',
                              flush=True)
                    if kv.get('radarhelp', '0') != '0':
                        print('[watch] radar: ayudas enviadas=%s'
                              % kv['radarhelp'], flush=True)
                    if kv.get('tasks', '0') != '0':
                        print('[watch] tareas: reclamadas=%s' % kv['tasks'],
                              flush=True)
                    if kv.get('gather', '0') != '0':
                        print('[watch] recoleccion: recompensas=%s'
                              % kv['gather'], flush=True)
                    if kv.get('marchok', '0') != '0':
                        print('[watch] MARCHA radar: enviadas=%s'
                              % kv['marchok'], flush=True)
                    if kv.get('marchwait', '0') != '0':
                        print('[watch] marcha radar: %s eventos sin '
                              'formacion libre' % kv['marchwait'], flush=True)
                    if kv.get('inc'):
                        print('[watch] *** ATAQUE ENTRANTE: %s ***'
                              % kv['inc'], flush=True)
                        self._alert_attack(kv['inc'])
                    vsme = kv.get('vsme')
                    if vsme and vsme.lstrip('-').isdigit():
                        cur = int(vsme)
                        prev = state.get('vsme')
                        if prev is not None and cur < prev:
                            print('[watch] VS: nuevo dia — score '
                                  'reiniciado', flush=True)
                            state['vs_day_total'] = 0
                            prev = 0
                        if prev != cur or (cur == 0 and state.get('vsme') != 0):
                            if prev is None or int(prev or 0) == 0:
                                print('[watch] VS hoy: yo=%d | '
                                      'equipo=%s vs rival=%s'
                                      % (cur, kv.get('vsteam', '?'),
                                         kv.get('vsfoe', '?')), flush=True)
                                state['vs_day_total'] = cur
                            else:
                                state['vs_day_total'] = (
                                    state.get('vs_day_total', 0)
                                    + cur - int(prev))
                                print('[watch] VS: %+d pts (hoy=%d | '
                                      'equipo=%s vs rival=%s)'
                                      % (cur - int(prev), cur,
                                         kv.get('vsteam', '?'),
                                         kv.get('vsfoe', '?')), flush=True)
                            state['vsme'] = cur
                            self._watch_state_save(state)
                    try:
                        self._vs_snapshot(state, self._game_now(), busy=bool(busy_win))
                    except Exception as e:
                        print('[watch] vs_snapshot err: %s' % e, flush=True)
                    if not busy_win:
                        try:
                            if rank_force:
                                time.sleep(1.5)
                            self._rank_snapshot(state, force=rank_force)
                        except Exception as e:
                            print('[watch] rank_snapshot err: %s' % e, flush=True)
                        try:
                            self._kofi_check(state)
                        except Exception as e:
                            print('[watch] kofi err: %s' % e, flush=True)
                        try:
                            self._former_loc_tick(state)
                        except Exception as e:
                            print('[watch] former_loc err: %s' % e, flush=True)
                        try:
                            self._apply_snapshot(state)
                        except Exception as e:
                            print('[watch] apply_snapshot err: %s' % e, flush=True)
                # --- cerrar popups transitorios SOLO tras claims propios y sin panel activo ---
                if dismiss_ticks > 0:
                    dismiss_ticks -= 1
                    if not (busy_win or self._ui_busy()):
                        d = self.exec(LUA_DISMISS_REWARD)
                        if d and not d.rstrip().endswith('=0'):
                            print('[watch] popup %s' % d, flush=True)
                            dismiss_ticks = 0
        except KeyboardInterrupt:
            print('[watch] detenido', flush=True)
        finally:
            try:
                if os.path.exists(self._WATCH_HB):
                    os.remove(self._WATCH_HB)
            except OSError:
                pass

    def chatbot(self, auto=False, interval=15, rooms=('alliance', 'r4r5')):
        """Alias: solo-vigilancia de chats (mismo daemon, sin claims)."""
        self.watch(interval=999999, chat='auto' if auto else 'suggest',
                   chat_interval=interval, rooms=rooms)

    def send(self, msgname, *params):
        """Envia un MsgDefines.* — el server valida; sin riesgo si no hay nada."""
        lua = 'local p={...} local ok,e=pcall(SFSNetwork.SendMessage,MsgDefines.%s%s) return tostring(ok)' % (
            msgname, ''.join(',' + _lua_literal(p) for p in params))
        return self.exec(lua)

    def daily(self):
        """Rutina diaria completa: tareas, recompensas, recoleccion."""
        print('== 1/9 donaciones alianza ==', flush=True)
        self.donate_all()
        print('== 2/9 ayuda a aliados ==', flush=True)
        self._request_help_list()
        print(' ', self.exec(LUA_HELPALL), flush=True)
        print('== 3/9 correo ==', flush=True)
        self.mail_claim()
        print('== 4/9 quest diarias (claim-all real) ==', flush=True)
        print(' ', self.send('DailyQuestGetAllReward'), flush=True)
        print('== 5/9 actividad diaria + regalos alianza ==', flush=True)
        print(' ', self.send('TaskRewardGetDayAct'), flush=True)
        print(' ', self.send('AllianceReceiveAllGift'), flush=True)
        print('== 6/9 VIP + pase de batalla + pve ==', flush=True)
        print(' ', self.send('VipGetEveryDayReward'), flush=True)
        print(' ', self.send('ReceiveBattlePassAllReward'), flush=True)
        print(' ', self.send('PveTaskRewardGetAll'), flush=True)
        print('== 7/9 radares (claim terminados) ==', flush=True)
        print(' ', self.exec(LUA_RADAR_CLAIM), flush=True)
        print('== 8/9 recoleccion de recursos + combustible ==', flush=True)
        print(' ', self.exec(
            "local m=DataCenter.BuildManager "
            "local ok,e=pcall(function() return m:UseNewResBatchCollect() end) "
            "local hes=DataCenter.HeroEffectSkillManager local fx=0 "
            "for id,d in pairs(hes.dataDict or {}) do "
            "if hes:CanUse(id) and (tonumber(d.num) or 0)>0 then "
            "pcall(function() hes:Use(id) end) fx=fx+1 end end "
            "return 'collect='..tostring(ok)..' '..tostring(e)..' hero-fx='..fx"),
            flush=True)
        print('== 9/9 cerrar popups + estado final ==', flush=True)
        time.sleep(2)
        print(' ', self.exec(LUA_DISMISS_REWARD), flush=True)
        print(' ', self.exec(LUA_STATUS), flush=True)


def main():
    agent = LastZAgent()
    agent.attach()
    args = sys.argv[1:]
    cmd = args[0] if args else 'test'

    if cmd == 'install':
        agent.script.post({'type': 'cmd', 'code': '__install'})
        agent.ensure_installed()
        return

    if not agent.ensure_installed():
        print('ERR listener no instalado — reintenta con: python -u lastz_agent.py install')
        return

    if cmd == 'test':
        print(agent.exec('return "puente ok"'))
    elif cmd == 'status':
        print(agent.exec(LUA_STATUS))
    elif cmd == 'helpall':
        agent._request_help_list()
        print(agent.exec(LUA_HELPALL))
    elif cmd == 'donate':
        agent.donate_all()
    elif cmd == 'mail':
        agent.mail_claim()
    elif cmd == 'radar':
        print(agent.exec(LUA_RADAR_CLAIM))
    elif cmd == 'gift':
        agent.send('AllianceGiftList')
        time.sleep(2)
        print(agent.send('AllianceReceiveAllGift'))
    elif cmd == 'heal':
        print(agent.exec(agent._su_lua(LUA_HEAL)))
    elif cmd == 'daily':
        agent.daily()
    elif cmd == 'send':
        print(agent.send(args[1], *(args[2:] or ())))
    elif cmd == 'chat':
        room = args[1] if len(args) > 1 and args[1] in LastZAgent.ROOMS else 'alliance'
        n = int(args[2]) if len(args) > 2 else (int(args[1]) if len(args) > 1 and args[1].isdigit() else 10)
        print(agent.chat_read(n, room))
    elif cmd == 'say':
        room = 'alliance'
        if len(args) > 1 and args[1] in LastZAgent.ROOMS:
            room = args[1]
            args = [args[0]] + args[2:]
        print(agent.chat_send(' '.join(args[1:]), room))
    elif cmd == 'chatbot':
        agent.chatbot(auto='--auto' in args, interval=15)
    elif cmd == 'news':
        d = _news_fetch()
        if not d:
            print('ERR feed no responde')
        else:
            items = (d.get('latest_content') or []) + \
                (d.get('version_announce') or [])
            for it in items[:10]:
                print('%s | %s' % (it.get('createTime', '')[:10],
                                   it.get('title')))
            if '--msg' in args and items:
                it = items[0]
                print('--- mensaje que postearia ---')
                print(_news_message(it, _news_fetch(it['id'])))
        print('\n--- LastZ.GG Gift Codes activos ---')
        for c in _lastzgg_fetch_codes():
            tag = 'lifetime' if c.get('is_lifetime') else ('exp ' + (c.get('expires') or '?'))
            print('  %-18s | %s (%s)' % (c['code'], c['kind'], tag))
        rose = _lastzgg_fetch_lucky_rose()
        if rose:
            print('\n--- LastZ.GG Lucky Rose ---')
            print(' ', _lastzgg_rose_message(rose))
    elif cmd == 'announce':
        print(agent.announce(' '.join(args[1:])))
    elif cmd == 'sendmail':
        title = args[1] if len(args) > 1 else 'Alliance Notice'
        body = ' '.join(args[2:]) if len(args) > 2 else ''
        if not body:
            print('Uso: sendmail "<titulo>" "<cuerpo>"')
        else:
            print(agent.alliance_mail(title, body))
    elif cmd == 'vote':
        q = args[1] if len(args) > 1 else ''
        opts = [o.strip() for o in (args[2] if len(args) > 2 else 'Si;No').split(';') if o.strip()]
        dur = args[3] if len(args) > 3 else '2'
        lua_opts = '{' + ','.join(
            "{type=0,input='%s'}" % o.replace("'", ' ') for o in opts) + '}'
        print(agent.exec(
            "local ok,e=pcall(SFSNetwork.SendMessage,'update.alliance.vote',"
            "'%s',1,%s,1,%s,false) return tostring(ok)..' '..tostring(e)"
            % (q.replace("'", ' '), lua_opts, dur)))
    elif cmd == 'watch':
        iv = int(args[1]) if len(args) > 1 and args[1].isdigit() else 45
        chat = 'auto' if '--auto' in args else ('off' if '--nochat' in args else 'suggest')
        agent.watch(interval=iv, chat=chat)
    elif cmd == 'exec':
        print(agent.exec(' '.join(args[1:]), timeout=30))
    elif cmd == 'rank':
        agent.rank_export(args[1] if len(args) > 1 else None)
    elif cmd == 'exloc':
        rdir = None
        max_n = 40
        force = '--all' in args
        i = 1
        while i < len(args):
            if args[i] == '--dir' and i + 1 < len(args):
                rdir = args[i + 1]
                i += 2
            elif args[i].isdigit():
                max_n = int(args[i])
                i += 1
            else:
                i += 1
        agent.refresh_former_locations(ranking_dir=rdir, max_n=max_n,
                                       force=force)
    elif cmd == 'tech':
        st = agent._watch_state_load()
        sc = agent.science_snapshot(st)
        if not sc:
            print('Sin datos de tecnologia disponibles.')
        else:
            adv = _reports.science_advice(
                sc['tabs'], hq_level=sc.get('hq', 0),
                weekday=agent._game_now().weekday(),
                lang='es' if _bot_lang() == 'es' else 'en')
            print('===', adv['headline'], '===')
            for r in adv['recommendations']:
                print(' -', r)
            for row in adv['rows']:
                if row['pro'] > 0 or row['status_key'] == 'priority':
                    print('  %6.1f%% | %-24s | %-12s | %s'
                          % (row['pro'], row['nombre'], row['status_lbl'], row['badges_lbl']))
    elif cmd == 'presencia':
        presencia_report()
    elif cmd == 'do':
        code, res = llm_do(agent, ' '.join(args[1:]))
        print('--- codigo generado ---')
        print(code)
        print('--- resultado ---')
        print(res)
    elif cmd == 'serve':
        print('[agente] modo serve — envia lua por stdin', flush=True)
        for line in sys.stdin:
            code = line.rstrip('\n')
            if code.strip():
                print(agent.exec(code), flush=True)
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
