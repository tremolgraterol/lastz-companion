"""intel_tab.py — Pestana 100% aislada 'Intel' para lastz-companion (Last Z Radar API).

Sin dependencias de Frida, chatbot ni procesos del juego: funciona incluso con
Survival.exe cerrado. Consume unicamente https://api.lastzradar.com/v1 con la
API key privada guardada en config.local.json + cache SQLite (intel_cache.db).
"""
import datetime as dt
import os
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import webbrowser

from i18n import _
import intel_radar as ir


class IntelTab(ttk.Frame):
    """Pestana aislada de inteligencia de servidores vecinos, alianzas y ballenas."""

    def __init__(self, parent, base_dir, rank_dir, get_my_server=None):
        super().__init__(parent)
        self.base_dir = base_dir
        self.rank_dir = rank_dir
        self._get_my_server = get_my_server or (lambda: 0)
        self.cache = ir.IntelCache(rank_dir)
        self._stop_ev = threading.Event()
        self._busy = False
        self._sort_col = 'power'
        self._sort_rev = True
        self._rows = []

        self._build_ui()
        self._load_initial_state()

    # ---------------- Construccion UI ----------------
    def _build_ui(self):
        # Fila 1: Cabecera de servidores + escaneo + cuota + SvS + API key
        top = ttk.Frame(self)
        top.pack(fill='x', padx=8, pady=(8, 4))

        ttk.Label(top, text=_('Servidores:')).pack(side='left')
        self.var_servers = tk.StringVar()
        ent_s = ttk.Entry(top, textvariable=self.var_servers, width=16)
        ent_s.pack(side='left', padx=(4, 6))
        ent_s.bind('<Return>', lambda _e: self._start_scan())

        self.btn_scan = ttk.Button(
            top, text=_('Escanear servidores'), command=self._start_scan)
        self.btn_scan.pack(side='left', padx=2)
        self.btn_stop = ttk.Button(
            top, text=_('Detener'), command=self._stop_scan, state='disabled')
        self.btn_stop.pack(side='left', padx=2)

        ttk.Button(top, text=_('Cuota'), command=self._check_quota).pack(
            side='left', padx=(8, 2))
        ttk.Button(top, text='🌐 SvS', command=self._open_svs).pack(
            side='left', padx=2)
        ttk.Button(top, text=_('🔑 API Key'), command=self._open_key_dialog).pack(
            side='left', padx=2)

        self.lbl_quota = tk.Label(
            top, text=_('Sin API key'), bg='#21252b', fg='#e5c07b',
            font=('Segoe UI', 9, 'bold'), padx=8, pady=3)
        self.lbl_quota.pack(side='right', padx=(4, 0))

        # Fila 2: Busquedas rapidas (1 req) + filtro local + exportar
        bar2 = ttk.Frame(self)
        bar2.pack(fill='x', padx=8, pady=(2, 4))

        ttk.Label(bar2, text=_('Alianza (1 req):')).pack(side='left')
        self.var_q_srv = tk.StringVar()
        ttk.Entry(bar2, textvariable=self.var_q_srv, width=5).pack(
            side='left', padx=(4, 2))
        self.var_q_ally = tk.StringVar()
        e_al = ttk.Entry(bar2, textvariable=self.var_q_ally, width=13)
        e_al.pack(side='left', padx=(0, 3))
        e_al.bind('<Return>', lambda _e: self._lookup_alliance())
        ttk.Button(bar2, text=_('Buscar'), command=self._lookup_alliance).pack(
            side='left', padx=(0, 10))

        ttk.Label(bar2, text=_('Jugador (1 req):')).pack(side='left')
        self.var_q_plr = tk.StringVar()
        e_pl = ttk.Entry(bar2, textvariable=self.var_q_plr, width=14)
        e_pl.pack(side='left', padx=(4, 3))
        e_pl.bind('<Return>', lambda _e: self._lookup_player())
        ttk.Button(bar2, text=_('Buscar'), command=self._lookup_player).pack(
            side='left', padx=(0, 8))

        ttk.Button(bar2, text=_('Exportar HTML'),
                   command=self._export_html).pack(side='right', padx=2)
        ttk.Button(bar2, text=_('Exportar CSV'),
                   command=self._export_csv).pack(side='right', padx=2)

        # Fila 3: Resumen rapido de servidores en cache (tarjetas clicables)
        self.srv_strip = tk.Frame(self, bg='#282c34')
        self.srv_strip.pack(fill='x', padx=8, pady=(2, 4))

        # Fila 4: Filtros locales sobre la cache
        flt = ttk.Frame(self)
        flt.pack(fill='x', padx=8, pady=(0, 4))
        ttk.Label(flt, text=_('Ver servidor:')).pack(side='left')
        self.var_flt_srv = tk.StringVar(value=_('Todos'))
        self.cmb_flt_srv = ttk.Combobox(
            flt, textvariable=self.var_flt_srv, width=10, state='readonly',
            values=[_('Todos')])
        self.cmb_flt_srv.pack(side='left', padx=(4, 10))
        self.cmb_flt_srv.bind('<<ComboboxSelected>>', lambda _e: self._refresh_table())

        ttk.Label(flt, text=_('Filtrar:')).pack(side='left')
        self.var_flt_txt = tk.StringVar()
        self.var_flt_txt.trace_add('write', lambda *_: self._refresh_table())
        ttk.Entry(flt, textvariable=self.var_flt_txt, width=20).pack(
            side='left', padx=(4, 10))

        self.lbl_count = ttk.Label(flt, text='', foreground='#7f848e')
        self.lbl_count.pack(side='left', padx=4)

        ttk.Label(
            flt,
            text=_('Doble clic en alianza -> Dossier + Escuadrones'),
            foreground='#7f848e', font=('Segoe UI', 8),
        ).pack(side='right')

        # Tabla principal de alianzas
        cols = ('pos', 'srv', 'tag', 'name', 'power', 'members',
                'hq30', 'hq28', 'top', 'kills', 'leader', 'age')
        hdrs = {
            'pos': '#', 'srv': _('Srv'), 'tag': 'Tag', 'name': _('Alianza'),
            'power': _('Poder'), 'members': _('Miemb.'),
            'hq30': 'HQ30+', 'hq28': 'HQ28+', 'top': _('Top Ballena'),
            'kills': _('Matanzas'), 'leader': _('Líder'), 'age': _('Caché'),
        }
        wids = {
            'pos': 36, 'srv': 52, 'tag': 62, 'name': 170, 'power': 82,
            'members': 66, 'hq30': 56, 'hq28': 56, 'top': 84, 'kills': 82,
            'leader': 125, 'age': 56,
        }
        anc = {
            'pos': 'center', 'srv': 'center', 'tag': 'center', 'name': 'w',
            'power': 'e', 'members': 'center', 'hq30': 'center', 'hq28': 'center',
            'top': 'e', 'kills': 'e', 'leader': 'w', 'age': 'center',
        }
        wrap = ttk.Frame(self)
        wrap.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        self.tv = ttk.Treeview(wrap, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            self.tv.heading(c, text=hdrs[c],
                            command=lambda col=c: self._sort_by(col))
            self.tv.column(c, width=wids[c], anchor=anc[c], stretch=(c == 'name'))
        sb_y = ttk.Scrollbar(wrap, orient='vertical', command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb_y.set)
        sb_y.pack(side='right', fill='y')
        self.tv.pack(side='left', fill='both', expand=True)
        self.tv.bind('<Double-1>', self._on_open_selected)
        self.tv.bind('<Button-3>', self._on_right_click)

        # Barra inferior de estado y progreso
        foot = ttk.Frame(self)
        foot.pack(fill='x', padx=8, pady=(0, 6))
        self.pb = ttk.Progressbar(foot, mode='determinate', length=180)
        self.pb.pack(side='left', padx=(0, 8))
        self.lbl_status = ttk.Label(
            foot, text=_('Listo · API oficial Last Z Radar (separado del bot)'),
            foreground='#7f848e')
        self.lbl_status.pack(side='left', fill='x', expand=True)

    # ---------------- Estado inicial y cliente ----------------
    def _client(self):
        cfg = ir.load_local_intel_cfg(self.base_dir)
        return ir.RadarClient(api_key=cfg['lastzradar_api_key'], rank_dir=self.rank_dir)

    def _load_initial_state(self):
        cfg = ir.load_local_intel_cfg(self.base_dir)
        srvs = cfg.get('intel_servers', '')
        if not srvs:
            my_s = self._get_my_server()
            if my_s:
                srvs = ir.default_server_range_for(my_s)
        self.var_servers.set(srvs)
        my_s = self._get_my_server()
        if my_s and not self.var_q_srv.get():
            self.var_q_srv.set(str(my_s))
        self._update_quota_badge(self.cache.get_meta('quota'), bool(cfg['lastzradar_api_key']))
        self._refresh_table()

    def sync_default_server(self):
        """Rellena servidor por defecto una vez disponible _me del estado."""
        my_s = self._get_my_server()
        if not my_s:
            return
        if not self.var_servers.get().strip():
            self.var_servers.set(ir.default_server_range_for(my_s))
        if not self.var_q_srv.get().strip():
            self.var_q_srv.set(str(my_s))

    def _update_quota_badge(self, q, has_key=True):
        if not has_key:
            self.lbl_quota.config(text=_('Sin API key'), fg='#e06c75')
            return
        if isinstance(q, dict) and q.get('limit'):
            tier = 'PRO' if q.get('pro') else 'Free'
            rem = q.get('remaining', '?')
            lim = q.get('limit', '?')
            col = '#98c379' if (isinstance(rem, int) and rem > 100) else '#e5c07b'
            self.lbl_quota.config(text='%s · %s/%s' % (tier, rem, lim), fg=col)
        else:
            self.lbl_quota.config(text=_('API key lista'), fg='#61afef')

    def _set_busy(self, busy, status_text=None):
        self._busy = busy
        self.btn_scan.config(state='disabled' if busy else 'normal')
        self.btn_stop.config(state='normal' if busy else 'disabled')
        if not busy:
            self.pb['value'] = 0
        if status_text is not None:
            self.lbl_status.config(text=status_text)

    # ---------------- Tabla y orden ----------------
    def _sort_by(self, col):
        if self._sort_col == col:
            self._sort_rev = not self._sort_rev
        else:
            self._sort_col = col
            self._sort_rev = col not in ('srv', 'tag', 'name', 'leader')
        self._refresh_table()

    def _refresh_table(self):
        sums = self.cache.server_summaries()
        srv_vals = [_('Todos')] + ['#%d' % s['server'] for s in sums]
        self.cmb_flt_srv['values'] = srv_vals
        if self.var_flt_srv.get() not in srv_vals:
            self.var_flt_srv.set(_('Todos'))

        # Reconstruir franja de tarjetas por servidor
        for w in self.srv_strip.winfo_children():
            w.destroy()
        if not sums:
            tk.Label(
                self.srv_strip,
                text=_('Sin datos en caché aún — configura tu API key gratuita y escanea servidores o busca una alianza (1 req).'),
                bg='#21252b', fg='#7f848e', font=('Segoe UI', 9),
                padx=10, pady=6, anchor='w',
            ).pack(fill='x')
        else:
            for s in sums[:12]:
                sv = s['server']
                active = (self.var_flt_srv.get() == ('#%d' % sv))
                bg = '#2c3848' if active else '#21252b'
                fg_t = '#61afef' if active else '#e5c07b'
                card = tk.Frame(self.srv_strip, bg=bg, bd=1, relief='solid',
                                highlightbackground='#3e4451', cursor='hand2')
                card.pack(side='left', padx=(0, 5), pady=2)
                lbl1 = tk.Label(
                    card, text='#%d · %s' % (sv, ir.fmt_power(s['total_power'])),
                    bg=bg, fg=fg_t, font=('Segoe UI', 9, 'bold'), padx=6, pady=1)
                lbl1.pack(anchor='w')
                lbl2 = tk.Label(
                    card,
                    text='%d al · %d HQ30' % (s['cached_alliances'], s['hq30_total']),
                    bg=bg, fg='#abb2bf', font=('Segoe UI', 8), padx=6, pady=1)
                lbl2.pack(anchor='w', pady=(0, 2))
                def _pick(_e, target='#%d' % sv):
                    cur = self.var_flt_srv.get()
                    self.var_flt_srv.set(_('Todos') if cur == target else target)
                    self._refresh_table()
                for w in (card, lbl1, lbl2):
                    w.bind('<Button-1>', _pick)

        flt_s = self.var_flt_srv.get()
        srvs = [int(flt_s.lstrip('#'))] if flt_s.startswith('#') else None
        q = self.var_flt_txt.get().strip()
        rows = self.cache.list_alliances(servers=srvs, search=q, limit=500)

        key_map = {
            'pos': lambda r: r['power'],
            'srv': lambda r: r['server'],
            'tag': lambda r: r['tag'].lower(),
            'name': lambda r: r['name'].lower(),
            'power': lambda r: r['power'],
            'members': lambda r: r['member_count'],
            'hq30': lambda r: r['hq30_count'],
            'hq28': lambda r: r['hq28_plus'],
            'top': lambda r: r['top_power'],
            'kills': lambda r: r['total_kills'],
            'leader': lambda r: r['leader'].lower(),
            'age': lambda r: r['fetched_at'],
        }
        rows.sort(key=key_map.get(self._sort_col, key_map['power']),
                  reverse=self._sort_rev)
        self._rows = rows

        self.tv.delete(*self.tv.get_children())
        for i, a in enumerate(rows, 1):
            self.tv.insert(
                '', 'end', iid=a['id'],
                values=(
                    i, '#%d' % a['server'], a['tag'], a['name'],
                    ir.fmt_power(a['power']),
                    '%d/%d' % (a['member_count'], a['max_members']),
                    a['hq30_count'], a['hq28_plus'],
                    ir.fmt_power(a['top_power']),
                    ir.fmt_power(a['total_kills']),
                    a['leader'], ir.fmt_age(a['fetched_at']),
                ),
            )
        self.lbl_count.config(
            text=_('%d alianzas en caché (%d servidores)') % (len(rows), len(sums)))

    # ---------------- Acciones de red (hilo en segundo plano) ----------------
    def _ensure_key(self):
        cli = self._client()
        if not cli.has_key():
            self._open_key_dialog()
            cli = self._client()
        return cli if cli.has_key() else None

    def _check_quota(self):
        cli = self._ensure_key()
        if not cli:
            return
        self.lbl_status.config(text=_('Consultando cuota en api.lastzradar.com...'))
        def work():
            try:
                q = cli.quota()
                st = cli.status()
                msg = _('API OK · updates=%s · restantes=%s/%s (reset %s)') % (
                    'ON' if st.get('updates') else 'off',
                    q.get('remaining', '?'), q.get('limit', '?'),
                    q.get('resets', '00:00 UTC'))
                self.after(0, lambda: (
                    self._update_quota_badge(q, True),
                    self.lbl_status.config(text=msg),
                ))
            except Exception as e:
                self.after(0, lambda err=str(e): self.lbl_status.config(
                    text=_('Error cuota: %s') % err))
        threading.Thread(target=work, daemon=True).start()

    def _start_scan(self):
        if self._busy:
            return
        cli = self._ensure_key()
        if not cli:
            return
        spec = self.var_servers.get().strip()
        servers = ir.parse_server_range(spec)
        if not servers:
            messagebox.showinfo(
                _('Intel'),
                _('Indica uno o más servidores (ej: 100-110 o 101, 102).'))
            return
        # Guardar rango preferido en config.local.json
        try:
            ir.save_local_intel_cfg(self.base_dir, intel_servers=spec)
        except Exception:
            pass
        self._stop_ev.clear()
        self._set_busy(True, _('Iniciando escaneo de %d servidor(es)...') % len(servers))

        def on_prog(done, total, msg, q):
            pct = int(100 * done / max(1, total))
            self.after(0, lambda: (
                self.pb.configure(value=pct),
                self.lbl_status.config(text=msg),
                self._update_quota_badge(q, True),
                self._refresh_table() if (done % 15 == 0 or done == total) else None,
            ))

        def work():
            try:
                res = cli.scan_servers(
                    servers, max_age_sec=86400, reserve_quota=25,
                    progress_cb=on_prog, stop_event=self._stop_ev)
                note = _('Escaneo listo: %d nuevas · %d desde caché · %d errores') % (
                    res['fetched'], res['cached_hits'], res['errors'])
                if res.get('stopped_quota'):
                    note += _(' · pausado por reserva de cuota (retoma mañana sin perder avance)')
                elif self._stop_ev.is_set():
                    note += _(' · detenido por el usuario')
                self.after(0, lambda: (
                    self._set_busy(False, note),
                    self._update_quota_badge(res.get('quota'), True),
                    self._refresh_table(),
                ))
            except Exception as e:
                self.after(0, lambda err=str(e): self._set_busy(
                    False, _('Error escaneando: %s') % err))

        threading.Thread(target=work, daemon=True).start()

    def _stop_scan(self):
        self._stop_ev.set()
        self.lbl_status.config(text=_('Deteniendo escaneo...'))

    def _lookup_alliance(self):
        cli = self._ensure_key()
        if not cli:
            return
        q = self.var_q_ally.get().strip()
        srv_txt = self.var_q_srv.get().strip()
        if not q:
            messagebox.showinfo(_('Buscar alianza'), _('Escribe un tag o nombre de alianza.'))
            return
        self.lbl_status.config(text=_('Buscando alianza "%s"...') % q)
        def work():
            try:
                if srv_txt.isdigit() and len(q) <= 6:
                    ally, from_c = cli.get_alliance(int(srv_txt), q, max_age_sec=3600)
                else:
                    ally = cli.search_alliance_name(q)
                    from_c = False
                if isinstance(ally, dict) and ally.get('ambiguous'):
                    matches = ally.get('matches') or []
                    txt = '\n'.join(
                        'Srv #%s [%s] %s' % (m.get('server', '?'), m.get('tag', '?'), m.get('name', '?'))
                        for m in matches[:12] if isinstance(m, dict)
                    ) or _('Varios resultados — especifica el número de servidor.')
                    self.after(0, lambda: (
                        self.lbl_status.config(text=_('Múltiples coincidencias para "%s"') % q),
                        messagebox.showinfo(_('Coincidencias'), txt),
                    ))
                    return
                if not isinstance(ally, dict) or not ally.get('id'):
                    self.after(0, lambda: self.lbl_status.config(
                        text=_('No se encontró la alianza "%s".') % q))
                    return
                self.after(0, lambda a=ally, c=from_c: (
                    self._update_quota_badge(cli.last_quota, True),
                    self._refresh_table(),
                    self.lbl_status.config(
                        text=_('Alianza [%s] %s (%s)') % (
                            a.get('tag', ''), a.get('name', ''),
                            _('caché') if c else 'API')),
                    self._open_alliance_dossier(a['id']),
                ))
            except Exception as e:
                self.after(0, lambda err=str(e): self.lbl_status.config(
                    text=_('Error buscando alianza: %s') % err))
        threading.Thread(target=work, daemon=True).start()

    def _lookup_player(self):
        cli = self._ensure_key()
        if not cli:
            return
        q = self.var_q_plr.get().strip()
        srv_txt = self.var_q_srv.get().strip()
        if not q:
            messagebox.showinfo(_('Buscar jugador'), _('Escribe un nombre exacto o UID.'))
            return
        self.lbl_status.config(text=_('Buscando jugador "%s"...') % q)
        def work():
            try:
                if q.isdigit() and len(q) >= 8:
                    plr, _c = cli.get_player(q, max_age_sec=3600)
                else:
                    srv = int(srv_txt) if srv_txt.isdigit() else None
                    plr = cli.get_player_by_name(q, server=srv)
                if isinstance(plr, dict) and plr.get('ambiguous'):
                    matches = plr.get('matches') or []
                    txt = '\n'.join(
                        'Srv #%s · %s (UID %s)' % (m.get('server', '?'), m.get('name', '?'), m.get('uid', ''))
                        for m in matches[:12] if isinstance(m, dict)
                    ) or _('Varios jugadores coinciden — pon el servidor.')
                    self.after(0, lambda: messagebox.showinfo(_('Coincidencias'), txt))
                    return
                if not isinstance(plr, dict) or not plr.get('uid'):
                    self.after(0, lambda: self.lbl_status.config(
                        text=_('No se encontró el jugador "%s".') % q))
                    return
                self.after(0, lambda p=plr: (
                    self._update_quota_badge(cli.last_quota, True),
                    self.lbl_status.config(text=_('Jugador cargado: %s') % p.get('name', '')),
                    self._open_player_card(p),
                ))
            except Exception as e:
                self.after(0, lambda err=str(e): self.lbl_status.config(
                    text=_('Error buscando jugador: %s') % err))
        threading.Thread(target=work, daemon=True).start()

    # ---------------- Acciones web / export / API key ----------------
    def _open_svs(self):
        flt_s = self.var_flt_srv.get()
        srv = int(flt_s.lstrip('#')) if flt_s.startswith('#') else (self._get_my_server() or None)
        webbrowser.open(ir.svs_web_url(srv))

    def _export_csv(self):
        if not self._rows:
            messagebox.showinfo(_('Exportar CSV'), _('No hay alianzas en tabla para exportar.'))
            return
        out_dir = os.path.join(self.rank_dir, 'intel')
        os.makedirs(out_dir, exist_ok=True)
        fn = 'intel_alliances_%s.csv' % dt.datetime.now().strftime('%Y-%m-%d_%H%M')
        p = filedialog.asksaveasfilename(
            initialdir=out_dir, initialfile=fn,
            defaultextension='.csv', filetypes=[('CSV', '*.csv')])
        if not p:
            return
        ir.export_alliances_csv(self._rows, p)
        self.lbl_status.config(text=_('Exportado CSV: %s') % os.path.basename(p))

    def _export_html(self):
        if not self._rows:
            messagebox.showinfo(_('Exportar HTML'), _('No hay alianzas en caché para exportar.'))
            return
        out_dir = os.path.join(self.rank_dir, 'intel')
        os.makedirs(out_dir, exist_ok=True)
        fn = 'intel_report_%s.html' % dt.datetime.now().strftime('%Y-%m-%d_%H%M')
        p = os.path.join(out_dir, fn)
        flt_s = self.var_flt_srv.get()
        srvs = [int(flt_s.lstrip('#'))] if flt_s.startswith('#') else None
        sums = self.cache.server_summaries(servers=srvs)
        ir.export_intel_html(self._rows, sums, p)
        self.lbl_status.config(text=_('Informe HTML generado: %s') % fn)
        try:
            webbrowser.open('file:///' + p.replace('\\', '/'))
        except Exception:
            pass

    def _open_key_dialog(self):
        win = tk.Toplevel(self)
        win.title(_('Last Z Radar — API Key (privada)'))
        win.configure(bg='#282c34')
        win.resizable(False, False)
        win.transient(self.winfo_toplevel())
        win.grab_set()

        cfg = ir.load_local_intel_cfg(self.base_dir)
        v_key = tk.StringVar(value=cfg['lastzradar_api_key'])
        v_srvs = tk.StringVar(value=self.var_servers.get() or cfg['intel_servers'])
        shown = {'v': False}

        f = ttk.Frame(win, padding=14)
        f.pack(fill='both', expand=True)
        ttk.Label(
            f,
            text=_('Se guarda SOLO en config.local.json (privado, nunca en el repo).'),
            foreground='#7f848e',
        ).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 8))

        ttk.Label(f, text='API Key (lz_...):').grid(row=1, column=0, sticky='w', pady=3)
        ent = ttk.Entry(f, textvariable=v_key, width=38, show='•')
        ent.grid(row=1, column=1, padx=4, pady=3)
        def toggle():
            shown['v'] = not shown['v']
            ent.config(show='' if shown['v'] else '•')
        ttk.Button(f, text='👁', width=3, command=toggle).grid(row=1, column=2, pady=3)

        ttk.Label(f, text=_('Servidores vecinos:')).grid(row=2, column=0, sticky='w', pady=3)
        ttk.Entry(f, textvariable=v_srvs, width=24).grid(row=2, column=1, sticky='w', padx=4, pady=3)

        lbl_msg = ttk.Label(f, text='', foreground='#61afef')
        lbl_msg.grid(row=3, column=0, columnspan=3, sticky='w', pady=(6, 4))

        btns = ttk.Frame(f)
        btns.grid(row=4, column=0, columnspan=3, sticky='ew', pady=(6, 0))
        def do_test():
            k = v_key.get().strip()
            if not k:
                lbl_msg.config(text=_('Pega tu API key primero.'), foreground='#e06c75')
                return
            lbl_msg.config(text=_('Probando...'), foreground='#e5c07b')
            def w():
                try:
                    q = ir.RadarClient(api_key=k, rank_dir=self.rank_dir).quota()
                    tier = 'PRO' if q.get('pro') else 'Free'
                    msg = 'OK (%s) · %s/%s' % (tier, q.get('remaining', '?'), q.get('limit', '?'))
                    win.after(0, lambda: (
                        lbl_msg.config(text=msg, foreground='#98c379'),
                        self._update_quota_badge(q, True),
                    ))
                except Exception as e:
                    win.after(0, lambda err=str(e): lbl_msg.config(
                        text=err, foreground='#e06c75'))
            threading.Thread(target=w, daemon=True).start()

        def do_save():
            k = v_key.get().strip()
            s = v_srvs.get().strip()
            ir.save_local_intel_cfg(self.base_dir, api_key=k, intel_servers=s)
            if s:
                self.var_servers.set(s)
            self._update_quota_badge(self.cache.get_meta('quota'), bool(k))
            self.lbl_status.config(text=_('API key guardada en config.local.json.'))
            win.destroy()

        ttk.Button(btns, text=_('Guardar'), command=do_save).pack(side='left')
        ttk.Button(btns, text=_('Probar cuota'), command=do_test).pack(side='left', padx=6)
        ttk.Button(
            btns, text=_('Obtener API key gratis ↗'),
            command=lambda: webbrowser.open('https://api.lastzradar.com/'),
        ).pack(side='right')

    # ---------------- Dossier de Alianza + Ficha de Jugador ----------------
    def _on_open_selected(self, _e=None):
        sel = self.tv.selection()
        if sel:
            self._open_alliance_dossier(sel[0])

    def _on_right_click(self, ev):
        iid = self.tv.identify_row(ev.y)
        if not iid:
            return
        self.tv.selection_set(iid)
        a = self.cache.get_alliance(iid, max_age_sec=0)
        if not a:
            return
        menu = tk.Menu(self, tearoff=0, bg='#2c313a', fg='#abb2bf')
        menu.add_command(label=_('Abrir dossier'),
                         command=lambda: self._open_alliance_dossier(iid))
        menu.add_command(label=_('Copiar resumen'),
                         command=lambda: self._copy_alliance_summary(a))
        menu.add_command(label=_('Abrir en LastZRadar ↗'),
                         command=lambda: webbrowser.open(
                             ir.alliance_web_url(a['server'], a['id'])))
        menu.add_command(label=_('SvS del servidor #%d ↗') % a['server'],
                         command=lambda: webbrowser.open(ir.svs_web_url(a['server'])))
        menu.tk_popup(ev.x_root, ev.y_root)

    def _copy_alliance_summary(self, alliance, enriched_map=None):
        txt = ir.format_alliance_summary(alliance, enriched_map=enriched_map)
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.lbl_status.config(
            text=_('Resumen de [%s] copiado al portapapeles.') % alliance.get('tag', ''))

    def _open_alliance_dossier(self, alliance_id):
        ally = self.cache.get_alliance(alliance_id, max_age_sec=0)
        if not ally:
            return
        win = tk.Toplevel(self)
        win.title('[%s] %s — Srv #%d' % (ally['tag'], ally['name'], ally['server']))
        win.geometry('880x600')
        win.configure(bg='#282c34')

        hdr = tk.Frame(win, bg='#21252b', padx=12, pady=10)
        hdr.pack(fill='x', padx=8, pady=(8, 4))
        tk.Label(
            hdr,
            text='[%s] %s   ·   Server #%d' % (ally['tag'], ally['name'], ally['server']),
            bg='#21252b', fg='#61afef', font=('Segoe UI', 13, 'bold'),
        ).pack(anchor='w')
        tk.Label(
            hdr,
            text=_('Poder: %s  |  Miembros: %d/%d  |  HQ30+: %d  |  HQ28+: %d  |  Matanzas: %s  |  Líder: %s') % (
                ir.fmt_power(ally['power']), ally['member_count'], ally['max_members'],
                ally['hq30_count'], ally['hq28_plus'], ir.fmt_power(ally['total_kills']),
                ally['leader'] or '—'),
            bg='#21252b', fg='#abb2bf', font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(3, 0))

        act = ttk.Frame(win)
        act.pack(fill='x', padx=8, pady=4)
        lbl_d = ttk.Label(act, text='', foreground='#7f848e')

        members = sorted(
            [m for m in (ally.get('members') or []) if isinstance(m, dict)],
            key=lambda m: int(m.get('power') or 0),
            reverse=True,
        )
        uids = [str(m.get('uid') or '') for m in members if m.get('uid')]
        enriched = {'map': self.cache.get_players_map(uids)}

        cols = ('pos', 'name', 'rank', 'hq', 'power', 'kills', 'sq1', 'shield', 'loc')
        hdrs = {
            'pos': '#', 'name': _('Jugador'), 'rank': _('Rango'), 'hq': 'HQ',
            'power': _('Poder'), 'kills': _('Matanzas'),
            'sq1': _('Escuadrón #1'), 'shield': _('Escudo'), 'loc': _('Coords / Visita'),
        }
        wids = {'pos': 36, 'name': 170, 'rank': 50, 'hq': 46, 'power': 86,
                'kills': 86, 'sq1': 92, 'shield': 74, 'loc': 120}
        wrap = ttk.Frame(win)
        wrap.pack(fill='both', expand=True, padx=8, pady=4)
        tv = ttk.Treeview(wrap, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            tv.heading(c, text=hdrs[c])
            tv.column(c, width=wids[c],
                      anchor=('e' if c in ('power', 'kills', 'sq1')
                              else 'w' if c == 'name' else 'center'),
                      stretch=(c == 'name'))
        sb = ttk.Scrollbar(wrap, orient='vertical', command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)

        def render_roster():
            tv.delete(*tv.get_children())
            emap = enriched['map']
            for i, m in enumerate(members, 1):
                uid = str(m.get('uid') or '')
                ep = emap.get(uid) or {}
                sq = ep.get('squads') or []
                top_sq = max((int(s.get('power') or 0) for s in sq if isinstance(s, dict)), default=0)
                sh_txt = '🛡 ON' if ep.get('shield_active') else ('off' if ep else '—')
                loc_obj = m.get('location') if isinstance(m.get('location'), dict) else {}
                if ep.get('visiting') or loc_obj.get('visiting'):
                    loc_txt = '✈ Srv #%s' % (ep.get('loc_server') or loc_obj.get('server') or '?')
                elif m.get('x') is not None:
                    loc_txt = '%s, %s' % (m.get('x'), m.get('y'))
                else:
                    loc_txt = '—'
                tv.insert(
                    '', 'end', iid=uid or ('row_%d' % i),
                    values=(
                        i, m.get('name', '?'), 'R%s' % m.get('rank', ''),
                        m.get('hq_level', ''), ir.fmt_power(m.get('power', 0)),
                        ir.fmt_power(m.get('kills', 0)),
                        ir.fmt_power(top_sq) if top_sq else '—',
                        sh_txt, loc_txt,
                    ),
                )

        render_roster()

        def enrich(n):
            cli = self._ensure_key()
            if not cli:
                return
            lbl_d.config(text=_('Cargando escuadrones del Top %d...') % n)
            def work():
                try:
                    cli.enrich_alliance_whales(
                        ally['id'], top_n=n, max_age_sec=21600,
                        progress_cb=lambda d, t, msg, q: win.after(
                            0, lambda: (lbl_d.config(text=msg), self._update_quota_badge(q, True))))
                    enriched['map'] = self.cache.get_players_map(uids)
                    win.after(0, lambda: (
                        render_roster(),
                        lbl_d.config(text=_('Top %d enriquecido (doble clic en un jugador para ver escuadrones).') % n),
                    ))
                except Exception as e:
                    win.after(0, lambda err=str(e): lbl_d.config(text=_('Error: %s') % err))
            threading.Thread(target=work, daemon=True).start()

        def do_csv():
            out_dir = os.path.join(self.rank_dir, 'intel')
            os.makedirs(out_dir, exist_ok=True)
            fn = 'roster_s%d_%s.csv' % (ally['server'], ally['tag'] or ally['id'][:8])
            p = filedialog.asksaveasfilename(
                parent=win, initialdir=out_dir, initialfile=fn,
                defaultextension='.csv', filetypes=[('CSV', '*.csv')])
            if p:
                ir.export_roster_csv(ally, p, enriched_map=enriched['map'])
                lbl_d.config(text=_('CSV guardado: %s') % os.path.basename(p))

        def on_dbl_member(_e):
            sel = tv.selection()
            if not sel:
                return
            uid = sel[0]
            if uid.startswith('row_'):
                return
            p = enriched['map'].get(uid)
            if p:
                self._open_player_card(p)
                return
            cli = self._ensure_key()
            if not cli:
                return
            lbl_d.config(text=_('Cargando ficha y escuadrones (1 req)...'))
            def w():
                try:
                    plr, _c = cli.get_player(uid, max_age_sec=3600)
                    enriched['map'] = self.cache.get_players_map(uids)
                    win.after(0, lambda: (
                        self._update_quota_badge(cli.last_quota, True),
                        render_roster(),
                        lbl_d.config(text=''),
                        self._open_player_card(plr) if plr else None,
                    ))
                except Exception as e:
                    win.after(0, lambda err=str(e): lbl_d.config(text=_('Error: %s') % err))
            threading.Thread(target=w, daemon=True).start()

        tv.bind('<Double-1>', on_dbl_member)

        ttk.Button(act, text=_('Enriquecer Top 5 (5 req)'),
                   command=lambda: enrich(5)).pack(side='left', padx=2)
        ttk.Button(act, text=_('Top 10'),
                   command=lambda: enrich(10)).pack(side='left', padx=2)
        ttk.Button(act, text=_('Copiar resumen'),
                   command=lambda: self._copy_alliance_summary(ally, enriched['map'])
                   ).pack(side='left', padx=4)
        ttk.Button(act, text=_('Exportar CSV'), command=do_csv).pack(side='left', padx=2)
        ttk.Button(act, text='🌐 LastZRadar',
                   command=lambda: webbrowser.open(
                       ir.alliance_web_url(ally['server'], ally['id']))
                   ).pack(side='right', padx=2)
        ttk.Button(act, text='🌐 SvS',
                   command=lambda: webbrowser.open(ir.svs_web_url(ally['server']))
                   ).pack(side='right', padx=2)
        lbl_d.pack(side='left', padx=8)

    def _open_player_card(self, p):
        win = tk.Toplevel(self)
        win.title('%s — Srv #%s' % (p.get('name', '?'), p.get('server', '?')))
        win.geometry('760x560')
        win.configure(bg='#282c34')

        hdr = tk.Frame(win, bg='#21252b', padx=12, pady=10)
        hdr.pack(fill='x', padx=8, pady=(8, 4))
        tag = ('[%s] ' % p['alliance_tag']) if p.get('alliance_tag') else ''
        tk.Label(
            hdr,
            text='%s%s   ·   HQ%s · VIP %s · Srv #%s' % (
                tag, p.get('name', '?'), p.get('hq_level', '?'),
                p.get('vip', '?'), p.get('server', '?')),
            bg='#21252b', fg='#c678dd', font=('Segoe UI', 13, 'bold'),
        ).pack(anchor='w')

        sh_str = '🛡 ON' if p.get('shield_active') else 'off'
        if p.get('shield_active') and p.get('shield_ends_at'):
            try:
                rem_m = max(0, (int(p['shield_ends_at']) - int(time.time())) // 60)
                sh_str = '🛡 ON (%dh %dm)' % (rem_m // 60, rem_m % 60)
            except Exception:
                pass
        vis_str = (' · ✈ Visiting Srv #%s' % p['loc_server']) if p.get('visiting') else ''
        tk.Label(
            hdr,
            text=_('Poder: %s (pico %s)  |  Matanzas: %s  |  Perdidas: %s  |  W/L: %s/%s  |  Escudo: %s%s') % (
                ir.fmt_power(p.get('power', 0)), ir.fmt_power(p.get('max_power', 0)),
                ir.fmt_power(p.get('kills', 0)), ir.fmt_power(p.get('troops_lost', 0)),
                p.get('battles_won', 0), p.get('battles_lost', 0), sh_str, vis_str),
            bg='#21252b', fg='#abb2bf', font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(3, 0))

        # Desglose de poder
        br = tk.Frame(win, bg='#282c34')
        br.pack(fill='x', padx=8, pady=4)
        for lbl, key, col in (
            (_('Ejército'), 'army_power', '#e06c75'),
            (_('Héroes'), 'hero_power', '#e5c07b'),
            (_('Vehículo'), 'vehicle_power', '#61afef'),
            (_('Tech'), 'science_power', '#98c379'),
            (_('Edificios'), 'building_power', '#c678dd'),
        ):
            c = tk.Frame(br, bg='#21252b', padx=10, pady=6)
            c.pack(side='left', fill='x', expand=True, padx=2)
            tk.Label(c, text=lbl, bg='#21252b', fg='#7f848e',
                     font=('Segoe UI', 8)).pack()
            tk.Label(c, text=ir.fmt_power(p.get(key, 0)), bg='#21252b', fg=col,
                     font=('Segoe UI', 11, 'bold')).pack()

        prev = p.get('previous_names') or []
        if prev:
            tk.Label(
                win,
                text=_('Nombres anteriores: ') + ', '.join(str(x) for x in prev[:10]),
                bg='#282c34', fg='#7f848e', font=('Segoe UI', 9), anchor='w',
            ).pack(fill='x', padx=10, pady=(2, 2))

        # Escuadrones
        ttk.Label(win, text=_('Escuadrones detectados (hasta 4):'),
                  font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=10, pady=(6, 2))
        txt = tk.Text(win, wrap='word', font=('Consolas', 9),
                      bg='#21252b', fg='#abb2bf', relief='flat', padx=10, pady=8)
        sb = ttk.Scrollbar(win, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y', padx=(0, 8), pady=(0, 8))
        txt.pack(fill='both', expand=True, padx=(8, 0), pady=(0, 8))

        squads = p.get('squads') or []
        if not squads:
            txt.insert('end', _('Sin escuadrones registrados en Last Z Radar para este comandante.\n'))
        else:
            for idx, sq in enumerate(squads, 1):
                if not isinstance(sq, dict):
                    continue
                txt.insert(
                    'end',
                    '━━ Squad #%d  |  Power: %s  |  Troops: %s/%s ━━\n' % (
                        idx, ir.fmt_power(sq.get('power', 0)),
                        sq.get('troops', '?'), sq.get('troops_max', '?')),
                )
                tts = sq.get('troop_types') or []
                if tts:
                    t_str = ', '.join(
                        '%s T%s x%s' % (t.get('name', '?'), t.get('tier', '?'), t.get('count', 0))
                        for t in tts if isinstance(t, dict)
                    )
                    txt.insert('end', '  Troops: %s\n' % t_str)
                heroes = sq.get('heroes') or []
                if heroes:
                    h_str = ' | '.join(
                        '%s Lv%s (%s)' % (h.get('name', '?'), h.get('level', '?'), ir.fmt_power(h.get('power', 0)))
                        for h in heroes if isinstance(h, dict)
                    )
                    txt.insert('end', '  Heroes: %s\n' % h_str)
                txt.insert('end', '\n')
        txt.config(state='disabled')

        foot = ttk.Frame(win)
        foot.pack(fill='x', padx=8, pady=(0, 8))
        ttk.Button(
            foot, text='🌐 LastZRadar Profile ↗',
            command=lambda: webbrowser.open(
                ir.player_web_url(p.get('server', 0), p.get('uid', ''))),
        ).pack(side='left')
        ttk.Button(foot, text=_('Cerrar'), command=win.destroy).pack(side='right')
