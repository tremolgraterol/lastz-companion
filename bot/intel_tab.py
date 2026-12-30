"""intel_tab.py — Pestana 100% aislada 'Intel' para lastz-companion (Last Z Radar API).

Sin dependencias de Frida, chatbot ni procesos del juego: funciona incluso con
Survival.exe cerrado. Consume unicamente https://api.lastzradar.com/v1 con la
API key privada guardada en config.local.json + cache SQLite (intel_cache.db).
"""
import collections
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

    def __init__(self, parent, base_dir, rank_dir, get_my_server=None, theme=None):
        super().__init__(parent)
        self.base_dir = base_dir
        self.rank_dir = rank_dir
        self._get_my_server = get_my_server or (lambda: 0)
        self.theme = theme or {
            'bg': '#282c34', 'panel': '#2c313a', 'field': '#21252b',
            'fg': '#abb2bf', 'dim': '#7f848e', 'border': '#3e4451',
            'accent': '#61afef', 'ok': '#98c379', 'warn': '#e5c07b',
            'danger': '#e06c75', 'cyan': '#56b6c2',
            'btn_bg': '#323842', 'btn_fg': '#e6edf3',
        }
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
        # Estilo compacto para botones de barra Intel (evita desborde a 960px)
        try:
            st = ttk.Style(self)
            st.configure('Intel.TButton', padding=(8, 4))
        except Exception:
            pass

        # Fila 1: Servidores + escaneo + cuota + API key + Solicitudes + badge cuota
        top = ttk.Frame(self)
        top.pack(fill='x', padx=8, pady=(8, 4))

        ttk.Label(top, text=_('Servidores:')).pack(side='left')
        self.var_servers = tk.StringVar()
        ent_s = ttk.Entry(top, textvariable=self.var_servers, width=12)
        ent_s.pack(side='left', padx=(4, 4))
        ent_s.bind('<Return>', lambda _e: self._start_scan())

        self.btn_scan = ttk.Button(
            top, text=_('Escanear'), style='Intel.TButton',
            command=self._start_scan)
        self.btn_scan.pack(side='left', padx=2)
        self.btn_comp = ttk.Button(
            top, text=_('⚡ Competitivas'), style='Intel.TButton',
            command=self._start_competitive_refresh)
        self.btn_comp.pack(side='left', padx=2)
        self.btn_stop = ttk.Button(
            top, text=_('Detener'), style='Intel.TButton',
            command=self._stop_scan, state='disabled')
        self.btn_stop.pack(side='left', padx=2)
        ttk.Button(top, text=_('Cuota'), style='Intel.TButton',
                   command=self._check_quota).pack(side='left', padx=(4, 2))
        ttk.Button(top, text=_('🔑 Key'), style='Intel.TButton',
                   command=self._open_key_dialog).pack(side='left', padx=2)
        self.btn_applies = ttk.Button(
            top, text=_('🧾 Solicitudes'), style='Intel.TButton',
            command=self._open_applicants_window)
        self.btn_applies.pack(side='left', padx=(4, 2))

        self.lbl_quota = tk.Label(
            top, text=_('Sin API key'), bg=self.theme['field'], fg='#e5c07b',
            font=('Segoe UI', 9, 'bold'), padx=8, pady=3)
        self.lbl_quota.pack(side='right', padx=(4, 0))

        # Fila 2: Busquedas rapidas (1 req) + accesos web (SvS/Estados/Comparar) + exportar
        bar2 = ttk.Frame(self)
        bar2.pack(fill='x', padx=8, pady=(2, 4))

        ttk.Label(bar2, text=_('Alianza:')).pack(side='left')
        self.var_q_srv = tk.StringVar()
        ttk.Entry(bar2, textvariable=self.var_q_srv, width=5).pack(
            side='left', padx=(3, 2))
        self.var_q_ally = tk.StringVar()
        e_al = ttk.Entry(bar2, textvariable=self.var_q_ally, width=10)
        e_al.pack(side='left', padx=(0, 3))
        e_al.bind('<Return>', lambda _e: self._lookup_alliance())
        ttk.Button(bar2, text=_('Buscar'), style='Intel.TButton',
                   command=self._lookup_alliance).pack(side='left', padx=(0, 8))

        ttk.Label(bar2, text=_('Jugador:')).pack(side='left')
        self.var_q_plr = tk.StringVar()
        e_pl = ttk.Entry(bar2, textvariable=self.var_q_plr, width=12)
        e_pl.pack(side='left', padx=(3, 3))
        e_pl.bind('<Return>', lambda _e: self._lookup_player())
        ttk.Button(bar2, text=_('Buscar'), style='Intel.TButton',
                   command=self._lookup_player).pack(side='left', padx=(0, 6))

        ttk.Button(bar2, text='HTML', style='Intel.TButton',
                   command=self._export_html).pack(side='right', padx=2)
        ttk.Button(bar2, text='CSV', style='Intel.TButton',
                   command=self._export_csv).pack(side='right', padx=2)
        ttk.Button(bar2, text=_('⚖ Comparar'), style='Intel.TButton',
                   command=lambda: webbrowser.open(ir.compare_web_url())
                   ).pack(side='right', padx=2)
        ttk.Button(bar2, text=_('🌎 Estados'), style='Intel.TButton',
                   command=self._open_all_states).pack(side='right', padx=2)
        ttk.Button(bar2, text=_('🌐 SvS'), style='Intel.TButton',
                   command=self._open_svs).pack(side='right', padx=2)

        # Fila 3: Franja de servidores (incluye indexados con 0 alianzas + clic derecho)
        self.srv_strip = tk.Frame(self, bg=self.theme['bg'])
        self.srv_strip.pack(fill='x', padx=8, pady=(2, 4))

        # Fila 4: Filtros locales sobre la cache
        flt = ttk.Frame(self)
        flt.pack(fill='x', padx=8, pady=(0, 4))
        ttk.Label(flt, text=_('Ver srv:')).pack(side='left')
        self.var_flt_srv = tk.StringVar(value=_('Todos'))
        self.cmb_flt_srv = ttk.Combobox(
            flt, textvariable=self.var_flt_srv, width=9, state='readonly',
            values=[_('Todos')])
        self.cmb_flt_srv.pack(side='left', padx=(4, 8))
        self.cmb_flt_srv.bind('<<ComboboxSelected>>', lambda _e: self._refresh_table())

        ttk.Label(flt, text=_('Filtrar:')).pack(side='left')
        self.var_flt_txt = tk.StringVar()
        self.var_flt_txt.trace_add('write', lambda *_: self._refresh_table())
        ttk.Entry(flt, textvariable=self.var_flt_txt, width=16).pack(
            side='left', padx=(4, 8))

        self.var_only_active = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            flt, text=_('Solo competitivas (≥1B / ≥25m)'),
            variable=self.var_only_active, command=self._refresh_table,
        ).pack(side='left', padx=(0, 8))

        self.lbl_count = ttk.Label(flt, text='', foreground='#7f848e')
        self.lbl_count.pack(side='left', padx=2)

        # Leyenda compacta de indicadores de color
        leg = tk.Frame(flt, bg=self.theme['bg'])
        leg.pack(side='right')
        for txt_l, fg_l in (
            ('● S(≥13B/15HQ30)', '#e06c75'),
            ('● A(≥10B)', '#e5c07b'),
            ('● B(≥5B)', '#61afef'),
            ('● C(≥1B)', '#98c379'),
            ('★ ' + _('Tu Srv'), '#c678dd'),
        ):
            tk.Label(leg, text=txt_l, bg=self.theme['bg'], fg=fg_l,
                     font=('Segoe UI', 8)).pack(side='left', padx=3)

        # Tabla principal (anchos ajustados para 960px sin recortes)
        cols = ('pos', 'srv', 'rk', 'tag', 'name', 'power', 'members',
                'hq_am', 'hq_dist', 'top', 'leader', 'age')
        hdrs = {
            'pos': '#', 'srv': _('Srv'), 'rk': 'Rk', 'tag': 'Tag',
            'name': _('Alianza'), 'power': _('Poder'), 'members': _('Miemb.'),
            'hq_am': _('HQ Ø/Mx'), 'hq_dist': _('Dist. HQ'),
            'top': _('Top'), 'leader': _('Líder'), 'age': _('Radar'),
        }
        wids = {
            'pos': 30, 'srv': 46, 'rk': 36, 'tag': 54, 'name': 142,
            'power': 74, 'members': 70, 'hq_am': 80, 'hq_dist': 102,
            'top': 70, 'leader': 110, 'age': 50,
        }
        anc = {
            'pos': 'center', 'srv': 'center', 'rk': 'center', 'tag': 'center',
            'name': 'w', 'power': 'e', 'members': 'center',
            'hq_am': 'center', 'hq_dist': 'center',
            'top': 'e', 'leader': 'w', 'age': 'center',
        }
        wrap = ttk.Frame(self)
        wrap.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        self.tv = ttk.Treeview(wrap, columns=cols, show='headings', selectmode='browse')
        self.tv.tag_configure('tier_S', foreground='#e06c75')
        self.tv.tag_configure('tier_A', foreground='#e5c07b')
        self.tv.tag_configure('tier_B', foreground='#61afef')
        self.tv.tag_configure('tier_C', foreground='#98c379')
        self.tv.tag_configure('tier_small', foreground='#7f848e')
        self.tv.tag_configure('my_srv_S', foreground='#ff7b89')
        self.tv.tag_configure('my_srv', foreground='#c678dd')
        for c in cols:
            self.tv.heading(c, text=hdrs[c],
                            command=lambda col=c: self._sort_by(col))
            self.tv.column(c, width=wids[c], anchor=anc[c], stretch=(c == 'name'))
        self._main_hdrs = hdrs
        sb_y = ttk.Scrollbar(wrap, orient='vertical', command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb_y.set)
        sb_y.pack(side='right', fill='y')
        self.tv.pack(side='left', fill='both', expand=True)
        self.tv.bind('<Double-1>', self._on_open_selected)
        self.tv.bind('<Button-3>', self._on_right_click)

        # Barra inferior de estado y progreso
        foot = ttk.Frame(self)
        foot.pack(fill='x', padx=8, pady=(0, 6))
        self.pb = ttk.Progressbar(foot, mode='determinate', length=160)
        self.pb.pack(side='left', padx=(0, 8))
        self.lbl_status = ttk.Label(
            foot,
            text=_('Listo · Doble clic en alianza -> Dossier + Tropas + Coords · Clic derecho en servidor para escanear solo ese'),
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
        self._refresh_apply_badge()
        self._refresh_table()

    def _refresh_apply_badge(self):
        try:
            data = ir.load_pending_applies(self.rank_dir)
            cnt = int(data.get('count') or 0)
            self.btn_applies.config(
                text=(_('🧾 Solicitudes (%d)') % cnt) if cnt > 0 else _('🧾 Solicitudes'))
        except Exception:
            pass
        try:
            self.after(30000, self._refresh_apply_badge)
        except Exception:
            pass

    def sync_default_server(self):
        """Rellena servidor por defecto una vez disponible _me del estado."""
        my_s = self._get_my_server()
        if not my_s:
            return
        if not self.var_servers.get().strip():
            self.var_servers.set(ir.default_server_range_for(my_s))
        if not self.var_q_srv.get().strip():
            self.var_q_srv.set(str(my_s))
        self._refresh_table()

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
        self.btn_comp.config(state='disabled' if busy else 'normal')
        self.btn_stop.config(state='normal' if busy else 'disabled')
        if not busy:
            self.pb['value'] = 0
        if status_text is not None:
            self.lbl_status.config(text=status_text)

    # ---------------- Tabla y franja de servidores ----------------
    def _sort_by(self, col):
        if self._sort_col == col:
            self._sort_rev = not self._sort_rev
        else:
            self._sort_col = col
            self._sort_rev = col not in ('srv', 'rk', 'tag', 'name', 'leader')
        self._refresh_table()

    def _refresh_table(self):
        sums = self.cache.server_summaries(include_indexed=True)
        tiers = ir.compute_server_tiers(self.cache)
        my_srv = self._get_my_server() or 0
        srv_vals = [_('Todos')] + ['#%d' % s['server'] for s in sums]
        self.cmb_flt_srv['values'] = srv_vals
        if self.var_flt_srv.get() not in srv_vals:
            self.var_flt_srv.set(_('Todos'))

        # Franja de tarjetas por servidor con indicador de color S2 (S/A/B/C + tu servidor)
        tier_colors = {
            'S': '#e06c75', 'A': '#e5c07b', 'B': '#61afef',
            'C': '#98c379', '?': '#7f848e',
        }
        for w in self.srv_strip.winfo_children():
            w.destroy()
        if not sums:
            tk.Label(
                self.srv_strip,
                text=_('Sin servidores indexados aún — pulsa Escanear (o busca 1 alianza) para empezar.'),
                bg=self.theme['field'], fg=self.theme['dim'], font=('Segoe UI', 9),
                padx=10, pady=6, anchor='w',
            ).pack(fill='x')
        else:
            for s in sums[:12]:
                sv = s['server']
                ca = s['cached_alliances']
                ka = s['known_alliances'] or ca
                ti = tiers.get(sv) or {'tier': '?', 't5_pwr': 0, 't5_h30': 0}
                t_key = ti['tier']
                t_col = tier_colors.get(t_key, '#7f848e')
                is_mine = (my_srv > 0 and sv == my_srv)
                active = (self.var_flt_srv.get() == ('#%d' % sv))
                bg = self.theme['panel'] if active else self.theme['field']
                border_col = '#c678dd' if is_mine else t_col
                card = tk.Frame(
                    self.srv_strip, bg=bg, bd=0,
                    highlightthickness=2 if (active or is_mine) else 1,
                    highlightbackground=border_col, cursor='hand2',
                )
                card.pack(side='left', padx=(0, 4), pady=2)
                # Barra superior de color del Tier S2
                bar_top = tk.Frame(card, bg=t_col, height=3)
                bar_top.pack(fill='x')
                star = '★' if is_mine else ''
                badge = (' [%s]' % t_key) if t_key != '?' else ''
                t1 = '%s#%d%s' % (star, sv, badge)
                t2 = ('%s · %d×30' % (ir.fmt_power(ti['t5_pwr']), ti['t5_h30'])
                      if ca > 0 else ('0/%d' % ka))
                lbl1 = tk.Label(
                    card, text=t1, bg=bg,
                    fg='#c678dd' if is_mine else t_col,
                    font=('Segoe UI', 8, 'bold'), padx=5, pady=1)
                lbl1.pack(anchor='w')
                lbl2 = tk.Label(
                    card, text=t2, bg=bg, fg='#abb2bf',
                    font=('Segoe UI', 7), padx=5, pady=1)
                lbl2.pack(anchor='w', pady=(0, 1))

                def _pick(_e, target='#%d' % sv):
                    cur = self.var_flt_srv.get()
                    self.var_flt_srv.set(_('Todos') if cur == target else target)
                    self._refresh_table()

                def _srv_menu(ev, server_id=sv):
                    m = tk.Menu(self, tearoff=0, bg=self.theme['panel'],
                                fg=self.theme['fg'],
                                activebackground=self.theme.get('btn_bg', self.theme['border']),
                                activeforeground='#ffffff')
                    m.add_command(
                        label=_('▶ Escanear solo servidor #%d') % server_id,
                        command=lambda: self._start_scan(override_servers=[server_id]))
                    m.add_command(
                        label=_('🌐 Ver Estado #%d (web) ↗') % server_id,
                        command=lambda: webbrowser.open(ir.state_web_url(server_id)))
                    m.add_command(
                        label=_('🌐 SvS / Emparejamiento #%d ↗') % server_id,
                        command=lambda: webbrowser.open(ir.svs_web_url(server_id)))
                    m.add_command(
                        label=_('🗺 Mapa en vivo #%d ↗') % server_id,
                        command=lambda: webbrowser.open(ir.map_web_url(server_id)))
                    m.tk_popup(ev.x_root, ev.y_root)

                for w in (card, bar_top, lbl1, lbl2):
                    w.bind('<Button-1>', _pick)
                    w.bind('<Button-3>', _srv_menu)

        flt_s = self.var_flt_srv.get()
        srvs = [int(flt_s.lstrip('#'))] if flt_s.startswith('#') else None
        q = self.var_flt_txt.get().strip()
        only_act = bool(self.var_only_active.get())
        total_in_scope = self.cache.count_alliances(servers=srvs)
        rows = self.cache.list_alliances(
            servers=srvs, search=q, limit=500,
            min_power=(1_000_000_000 if only_act else 0),
            min_members=(25 if only_act else 0),
        )

        key_map = {
            'pos': lambda r: r['power'],
            'srv': lambda r: r['server'],
            'rk': lambda r: (r['srv_rank'] or 9999),
            'tag': lambda r: r['tag'].lower(),
            'name': lambda r: r['name'].lower(),
            'power': lambda r: r['power'],
            'members': lambda r: r['member_count'],
            'hq_am': lambda r: (r['hq_avg'], r['hq_max']),
            'hq_dist': lambda r: (r['hq30_count'], r['hq_27_29'], r['hq_24_26']),
            'top': lambda r: r['top_power'],
            'leader': lambda r: r['leader'].lower(),
            'age': lambda r: (r['radar_updated_at'] or r['fetched_at']),
        }
        rows.sort(key=key_map.get(self._sort_col, key_map['power']),
                  reverse=self._sort_rev)
        self._rows = rows

        for c, base_lbl in self._main_hdrs.items():
            arrow = (' ▼' if self._sort_rev else ' ▲') if c == self._sort_col else ''
            self.tv.heading(c, text=base_lbl + arrow)

        self.tv.delete(*self.tv.get_children())
        for i, a in enumerate(rows, 1):
            rk_s = ('#%d' % a['srv_rank']) if a.get('srv_rank') else '—'
            hq_am = ('%.1f/%d' % (a['hq_avg'], a['hq_max'])) if a.get('hq_max') else '—'
            age_ts = a.get('radar_updated_at') or a.get('fetched_at')
            atier = ir.classify_alliance_threat(a)
            is_my_s = (my_srv > 0 and a['server'] == my_srv)
            row_tag = 'my_srv' if (is_my_s and atier in ('A', 'B', 'C')) else ('tier_' + atier)
            srv_lbl = ('★#%d' % a['server']) if is_my_s else ('#%d' % a['server'])
            self.tv.insert(
                '', 'end', iid=a['id'],
                values=(
                    i, srv_lbl, rk_s, a['tag'], a['name'],
                    ir.fmt_power(a['power']),
                    '%d/%d' % (a['member_count'], a['max_members']),
                    hq_am, a.get('hq_compact', '—'),
                    ir.fmt_power(a['top_power']),
                    a['leader'], ir.fmt_age(age_ts),
                ),
                tags=(row_tag,),
            )
        hidden = max(0, total_in_scope - len(rows)) if not q else 0
        cnt_txt = _('%d alianzas (%d srvs)') % (len(rows), len(sums))
        if hidden > 0:
            cnt_txt += _(' · %d pequeñas ocultas') % hidden
        self.lbl_count.config(text=cnt_txt)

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

    def _open_all_states(self):
        """Abre /states en navegador y consulta catalogo global de servidores (0 cuota)."""
        webbrowser.open(ir.states_web_url())
        def work():
            try:
                srvs = self._client().discover_all_servers()
                if srvs:
                    msg = _('Catálogo global LastZRadar: %d servidores activos (#%d – #%d) · abierto en navegador') % (
                        len(srvs), srvs[0], srvs[-1])
                    self.after(0, lambda: self.lbl_status.config(text=msg))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _start_scan(self, override_servers=None):
        if self._busy:
            return
        cli = self._ensure_key()
        if not cli:
            return
        if override_servers:
            servers = [int(s) for s in override_servers]
        else:
            spec = self.var_servers.get().strip()
            servers = ir.parse_server_range(spec)
            if not servers:
                messagebox.showinfo(
                    _('Intel'),
                    _('Indica uno o más servidores (ej: 100-110 o 101, 102).'))
                return
            try:
                ir.save_local_intel_cfg(self.base_dir, intel_servers=spec)
            except Exception:
                pass

        # Aviso previo si el rango supera 3 servidores (proteger cuota diaria)
        if not override_servers and len(servers) > 3:
            q = self.cache.get_meta('quota') or {}
            rem = int(q.get('remaining', 1000))
            est = len(servers) * 125
            go = messagebox.askyesno(
                _('Confirmar escaneo de %d servidores') % len(servers),
                _('Escanear %d servidores completos consume aprox. ~%d peticiones '
                  '(te quedan ~%d hoy; se detendrá automáticamente al llegar a 25 de reserva).\n\n'
                  'Consejo: para comparar 2 servidores específicos (ej. el tuyo y un rival), '
                  'escribe solo esos 2 números o haz clic derecho en una tarjeta de servidor.\n\n'
                  '¿Continuar con el escaneo de los %d servidores?') % (
                    len(servers), est, rem, len(servers)),
            )
            if not go:
                return

        self._stop_ev.clear()
        self._set_busy(True, _('Iniciando escaneo de %d servidor(es)...') % len(servers))

        def on_prog(done, total, msg, q):
            pct = int(100 * done / max(1, total))
            self.after(0, lambda: (
                self.pb.configure(value=pct),
                self.lbl_status.config(text=msg),
                self._update_quota_badge(q, True),
                self._refresh_table() if (done == 0 or done % 5 == 0 or done == total) else None,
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

    def _start_competitive_refresh(self):
        """Refresca SOLO alianzas competitivas (>=1B o >=25m) ya conocidas — ahorra ~82% cuota."""
        if self._busy:
            return
        cli = self._ensure_key()
        if not cli:
            return
        flt_s = self.var_flt_srv.get()
        srvs = [int(flt_s.lstrip('#'))] if flt_s.startswith('#') else (
            ir.parse_server_range(self.var_servers.get().strip()) or None)
        self._stop_ev.clear()
        self._set_busy(True, _('⚡ Refrescando solo alianzas competitivas (ahorro ~82% cuota)...'))

        def on_prog(done, total, msg, q):
            pct = int(100 * done / max(1, total))
            self.after(0, lambda: (
                self.pb.configure(value=pct),
                self.lbl_status.config(text=msg),
                self._update_quota_badge(q, True),
                self._refresh_table() if (done % 5 == 0 or done == total) else None,
            ))

        def work():
            try:
                res = cli.refresh_competitive(
                    servers=srvs, max_age_sec=21600, reserve_quota=25,
                    progress_cb=on_prog, stop_event=self._stop_ev)
                note = _('⚡ Competitivas listas: %d actualizadas · %d recientes en caché · %d errores') % (
                    res['fetched'], res['cached_hits'], res['errors'])
                if res.get('stopped_quota'):
                    note += _(' · pausado por reserva de cuota')
                self.after(0, lambda: (
                    self._set_busy(False, note),
                    self._update_quota_badge(res.get('quota'), True),
                    self._refresh_table(),
                ))
            except Exception as e:
                self.after(0, lambda err=str(e): self._set_busy(
                    False, _('Error refrescando competitivas: %s') % err))

        threading.Thread(target=work, daemon=True).start()

    def _lookup_alliance(self):
        cli = self._ensure_key()
        if not cli:
            return
        q = self.var_q_ally.get().strip()
        srv_txt = self.var_q_srv.get().strip()
        if not q:
            messagebox.showinfo(_('Buscar alianza'), _('Escribe un tag, varios separados por coma (tag1,tag2) o un nombre.'))
            return
        # Lote de tags: 'tag1, tag2, tag3' en un servidor -> solo 1 req por tag
        if ',' in q and srv_txt.isdigit():
            self.lbl_status.config(text=_('Buscando lote de tags en Srv #%s...') % srv_txt)
            def work_batch():
                try:
                    res = cli.batch_lookup_tags(
                        int(srv_txt), q, max_age_sec=3600,
                        progress_cb=lambda d, t, msg, qu: self.after(
                            0, lambda: (self.lbl_status.config(text=msg), self._update_quota_badge(qu, True))))
                    msg = _('Lote listo: %d encontradas · %d errores') % (
                        len(res['found']), len(res['errors']))
                    self.after(0, lambda: (
                        self._update_quota_badge(res.get('quota'), True),
                        self._refresh_table(),
                        self.lbl_status.config(text=msg),
                    ))
                except Exception as e:
                    self.after(0, lambda err=str(e): self.lbl_status.config(
                        text=_('Error lote tags: %s') % err))
            threading.Thread(target=work_batch, daemon=True).start()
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

    def _copy_text(self, txt, notice):
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.lbl_status.config(text=notice)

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
        sums = self.cache.server_summaries(servers=srvs, include_indexed=True)
        ir.export_intel_html(self._rows, sums, p)
        self.lbl_status.config(text=_('Informe HTML generado: %s') % fn)
        try:
            webbrowser.open('file:///' + p.replace('\\', '/'))
        except Exception:
            pass

    def _open_key_dialog(self):
        win = tk.Toplevel(self)
        win.title(_('Last Z Radar — API Key (privada)'))
        win.configure(bg=self.theme['bg'])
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
        hx, hy = a.get('hive_x'), a.get('hive_y')
        menu = tk.Menu(self, tearoff=0, bg=self.theme['panel'], fg=self.theme['fg'],
                       activebackground=self.theme.get('btn_bg', self.theme['border']),
                       activeforeground='#ffffff')
        menu.add_command(label=_('Abrir dossier'),
                         command=lambda: self._open_alliance_dossier(iid))
        menu.add_command(label=_('Copiar resumen'),
                         command=lambda: self._copy_alliance_summary(a))
        if hx is not None:
            cs = ir.format_game_coords(hx, hy)
            menu.add_command(
                label=_('📍 Copiar Hive (%s)') % cs,
                command=lambda: self._copy_text(cs, _('Hive copiado: %s') % cs))
            menu.add_command(
                label=_('🗺 Ver Hive en Mapa ↗'),
                command=lambda: webbrowser.open(ir.map_web_url(a['server'], hx, hy)))
        menu.add_command(label=_('Abrir en LastZRadar ↗'),
                         command=lambda: webbrowser.open(
                             ir.alliance_web_url(a['server'], a['id'])))
        menu.add_command(label=_('SvS del servidor #%d ↗') % a['server'],
                         command=lambda: webbrowser.open(ir.svs_web_url(a['server'])))
        menu.tk_popup(ev.x_root, ev.y_root)

    def _copy_alliance_summary(self, alliance, enriched_map=None):
        txt = ir.format_alliance_summary(alliance, enriched_map=enriched_map)
        self._copy_text(
            txt, _('Resumen de [%s] copiado al portapapeles.') % alliance.get('tag', ''))

    def _open_alliance_dossier(self, alliance_id):
        ally = self.cache.get_alliance(alliance_id, max_age_sec=0)
        if not ally:
            return
        T = self.theme
        win = tk.Toplevel(self)
        win.title('[%s] %s — Srv #%d' % (ally['tag'], ally['name'], ally['server']))
        win.geometry('980x640')
        win.configure(bg=T['bg'])

        members = sorted(
            [m for m in (ally.get('members') or []) if isinstance(m, dict)],
            key=lambda m: int(m.get('power') or 0),
            reverse=True,
        )
        hd = ally.get('hq_dist') or ir.hq_distribution(members)
        hx, hy = ally.get('hive_x'), ally.get('hive_y')
        rk_s = ('  ·  Rank #%d' % ally['srv_rank']) if ally.get('srv_rank') else ''
        age_s = ir.fmt_age(ally.get('radar_updated_at') or ally.get('fetched_at'))

        hdr = tk.Frame(win, bg=T['field'], padx=12, pady=10,
                       highlightthickness=1, highlightbackground=T['border'])
        hdr.pack(fill='x', padx=8, pady=(8, 4))
        tk.Label(
            hdr,
            text='[%s] %s   ·   Server #%d%s   ·   Radar: %s' % (
                ally['tag'], ally['name'], ally['server'], rk_s, age_s),
            bg=T['field'], fg=T['accent'], font=('Segoe UI', 12, 'bold'),
        ).pack(anchor='w')
        hive_txt = ('  |  Hive: %s' % ir.format_game_coords(hx, hy)) if hx is not None else ''
        tk.Label(
            hdr,
            text=_('Poder: %s  |  Miembros: %d/%d  |  Matanzas: %s  |  Líder: %s%s') % (
                ir.fmt_power(ally['power']), ally['member_count'], ally['max_members'],
                ir.fmt_power(ally['total_kills']), ally['leader'] or '—', hive_txt),
            bg=T['field'], fg=T['fg'], font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(3, 0))
        tk.Label(
            hdr,
            text=_('Distribución HQ (Prom %.1f · Máx %d):  %s') % (
                hd['avg'], hd['max'], hd['detail']),
            bg=T['field'], fg=T['warn'], font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w', pady=(4, 0))

        act = ttk.Frame(win)
        act.pack(fill='x', padx=8, pady=4)
        lbl_d = ttk.Label(act, text='', foreground='#7f848e')

        # Barra de filtro local en el Dossier (nombre, rango, HQ minimo)
        dflt = ttk.Frame(win)
        dflt.pack(fill='x', padx=8, pady=(0, 4))
        ttk.Label(dflt, text=_('Buscar jugador:')).pack(side='left')
        v_search = tk.StringVar()
        ttk.Entry(dflt, textvariable=v_search, width=22).pack(
            side='left', padx=(4, 10))

        ttk.Label(dflt, text=_('Rango:')).pack(side='left')
        v_rank = tk.StringVar(value=_('Todos'))
        cmb_rk = ttk.Combobox(
            dflt, textvariable=v_rank, width=7, state='readonly',
            values=[_('Todos'), 'R5', 'R4', 'R3', 'R2', 'R1'])
        cmb_rk.pack(side='left', padx=(4, 10))

        ttk.Label(dflt, text=_('HQ:')).pack(side='left')
        v_hq = tk.StringVar(value=_('Todos'))
        cmb_hq = ttk.Combobox(
            dflt, textvariable=v_hq, width=8, state='readonly',
            values=[_('Todos'), 'HQ30+', 'HQ28+', 'HQ27+', 'HQ25+', '≤24'])
        cmb_hq.pack(side='left', padx=(4, 10))

        lbl_d_cnt = ttk.Label(dflt, text='', foreground='#7f848e')
        lbl_d_cnt.pack(side='left', padx=4)

        uids = [str(m.get('uid') or '') for m in members if m.get('uid')]
        mem_by_uid = {str(m.get('uid') or ''): m for m in members if m.get('uid')}
        enriched = {'map': self.cache.get_players_map(uids)}
        sort_st = {'col': 'power', 'rev': True}

        cols = ('pos', 'name', 'rank', 'hq', 'power', 'kills', 'sq1', 'troops', 'shield', 'loc')
        hdrs = {
            'pos': '#', 'name': _('Jugador'), 'rank': _('Rango'), 'hq': 'HQ',
            'power': _('Poder'), 'kills': _('Matanzas'),
            'sq1': _('Esc. #1'), 'troops': _('Tropas / Facción (Esc. #1)'),
            'shield': _('Escudo'), 'loc': _('Coords / Mapa'),
        }
        wids = {'pos': 34, 'name': 142, 'rank': 58, 'hq': 46, 'power': 78,
                'kills': 78, 'sq1': 72, 'troops': 185, 'shield': 66, 'loc': 116}
        wrap = ttk.Frame(win)
        wrap.pack(fill='both', expand=True, padx=8, pady=4)
        tv = ttk.Treeview(wrap, columns=cols, show='headings', selectmode='browse')
        tv.tag_configure('m_whale', foreground='#e06c75')
        tv.tag_configure('m_strong', foreground='#e5c07b')
        tv.tag_configure('m_mid', foreground='#61afef')
        tv.tag_configure('m_low', foreground='#7f848e')

        def sort_roster(col):
            if sort_st['col'] == col:
                sort_st['rev'] = not sort_st['rev']
            else:
                sort_st['col'] = col
                sort_st['rev'] = col not in ('name', 'troops', 'loc')
            render_roster()

        for c in cols:
            tv.heading(c, text=hdrs[c], command=lambda col=c: sort_roster(col))
            tv.column(c, width=wids[c],
                      anchor=('e' if c in ('power', 'kills', 'sq1')
                              else 'w' if c in ('name', 'troops') else 'center'),
                      stretch=(c in ('name', 'troops')))
        sb = ttk.Scrollbar(wrap, orient='vertical', command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)

        def render_roster(*_args):
            emap = enriched['map']
            q_txt = v_search.get().strip().lower()
            rk_f = v_rank.get()
            hq_f = v_hq.get()

            enriched_rows = []
            for m in members:
                uid = str(m.get('uid') or '')
                ep = emap.get(uid) or {}
                ss = ep.get('squad_summary') or ir.summarize_player_squads(ep)
                top_sq = int(ss.get('sq1_power') or 0)
                troops_txt = ss.get('short_label') or (
                    _('sin escuadrones') if ep else _('— (doble clic)'))
                sh_val = 2 if ep.get('shield_active') else (1 if ep else 0)
                sh_txt = '🛡 ON' if ep.get('shield_active') else ('off' if ep else '—')
                loc_obj = m.get('location') if isinstance(m.get('location'), dict) else {}
                if ep.get('visiting') or loc_obj.get('visiting'):
                    loc_txt = '✈ Srv #%s' % (ep.get('loc_server') or loc_obj.get('server') or '?')
                    loc_key = (0, 0)
                elif m.get('x') is not None:
                    loc_txt = ir.format_game_coords(m.get('x'), m.get('y'))
                    loc_key = (int(m.get('x') or 0), int(m.get('y') or 0))
                else:
                    loc_txt = '—'
                    loc_key = (9999, 9999)

                nm = str(m.get('name') or '?')
                rk_n = int(m.get('rank') or 0)
                hq_n = int(m.get('hq_level') or 0)
                pwr_n = int(m.get('power') or 0)
                kil_n = int(m.get('kills') or 0)

                if q_txt and (q_txt not in nm.lower() and q_txt not in troops_txt.lower()):
                    continue
                if rk_f.startswith('R') and rk_f[1:].isdigit() and rk_n != int(rk_f[1:]):
                    continue
                if hq_f == 'HQ30+' and hq_n < 30:
                    continue
                elif hq_f == 'HQ28+' and hq_n < 28:
                    continue
                elif hq_f == 'HQ27+' and hq_n < 27:
                    continue
                elif hq_f == 'HQ25+' and hq_n < 25:
                    continue
                elif hq_f == '≤24' and hq_n > 24:
                    continue

                enriched_rows.append({
                    'uid': uid, 'name': nm, 'rank': rk_n, 'hq': hq_n,
                    'power': pwr_n, 'kills': kil_n, 'sq1': top_sq,
                    'troops': troops_txt, 'troops_sort': ss.get('short_label', '').lower(),
                    'shield_val': sh_val, 'shield_txt': sh_txt,
                    'loc_txt': loc_txt, 'loc_key': loc_key,
                })

            s_keys = {
                'pos': lambda r: r['power'],
                'name': lambda r: r['name'].lower(),
                'rank': lambda r: (r['rank'], r['power']),
                'hq': lambda r: (r['hq'], r['power']),
                'power': lambda r: r['power'],
                'kills': lambda r: r['kills'],
                'sq1': lambda r: (r['sq1'], r['power']),
                'troops': lambda r: (r['troops_sort'] or 'zzz', r['sq1']),
                'shield': lambda r: (r['shield_val'], r['power']),
                'loc': lambda r: r['loc_key'],
            }
            enriched_rows.sort(
                key=s_keys.get(sort_st['col'], s_keys['power']),
                reverse=sort_st['rev'],
            )
            for c, base_lbl in hdrs.items():
                arrow = (' ▼' if sort_st['rev'] else ' ▲') if c == sort_st['col'] else ''
                tv.heading(c, text=base_lbl + arrow)

            tv.delete(*tv.get_children())
            for i, r in enumerate(enriched_rows, 1):
                if r['hq'] >= 30 or r['power'] >= 200_000_000:
                    mtag = 'm_whale'
                elif r['hq'] >= 27 or r['power'] >= 120_000_000:
                    mtag = 'm_strong'
                elif r['hq'] >= 24:
                    mtag = 'm_mid'
                else:
                    mtag = 'm_low'
                tv.insert(
                    '', 'end', iid=r['uid'] or ('row_%d' % i),
                    values=(
                        i, r['name'], 'R%d' % r['rank'] if r['rank'] else '—',
                        r['hq'] or '—', ir.fmt_power(r['power']),
                        ir.fmt_power(r['kills']),
                        ir.fmt_power(r['sq1']) if r['sq1'] else '—',
                        r['troops'], r['shield_txt'], r['loc_txt'],
                    ),
                    tags=(mtag,),
                )
            lbl_d_cnt.config(
                text=_('Mostrando %d / %d') % (len(enriched_rows), len(members)))

        v_search.trace_add('write', render_roster)
        cmb_rk.bind('<<ComboboxSelected>>', render_roster)
        cmb_hq.bind('<<ComboboxSelected>>', render_roster)
        render_roster()

        def enrich(n):
            cli = self._ensure_key()
            if not cli:
                return
            lbl_d.config(text=_('Cargando tropas y escuadrones del Top %d...') % n)
            def work():
                try:
                    cli.enrich_alliance_whales(
                        ally['id'], top_n=n, max_age_sec=21600,
                        progress_cb=lambda d, t, msg, q: win.after(
                            0, lambda: (lbl_d.config(text=msg), self._update_quota_badge(q, True))))
                    enriched['map'] = self.cache.get_players_map(uids)
                    win.after(0, lambda: (
                        render_roster(),
                        lbl_d.config(text=_('Top %d enriquecido (doble clic en un jugador para ver 4 escuadrones).') % n),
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

        def open_member_uid(uid):
            if not uid or uid.startswith('row_'):
                return
            p = enriched['map'].get(uid)
            if p:
                self._open_player_card(p)
                return
            cli = self._ensure_key()
            if not cli:
                return
            lbl_d.config(text=_('Cargando ficha, tropas y escuadrones (1 req)...'))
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

        def on_dbl_member(_e):
            sel = tv.selection()
            if sel:
                open_member_uid(sel[0])

        def on_rclick_member(ev):
            iid = tv.identify_row(ev.y)
            if not iid:
                return
            tv.selection_set(iid)
            m = mem_by_uid.get(iid) or {}
            mx, my = m.get('x'), m.get('y')
            srv = ally['server']
            menu = tk.Menu(win, tearoff=0, bg=T['panel'], fg=T['fg'],
                           activebackground=T.get('btn_bg', T['border']),
                           activeforeground='#ffffff')
            menu.add_command(
                label=_('🔍 Ver Ficha + Tropas / 4 Escuadrones'),
                command=lambda: open_member_uid(iid))
            if mx is not None:
                c1 = ir.format_game_coords(mx, my)
                c2 = ir.format_game_coords(mx, my, server=srv)
                menu.add_command(
                    label=_('📍 Copiar coords (%s)') % c1,
                    command=lambda: (win.clipboard_clear(), win.clipboard_append(c1),
                                     lbl_d.config(text=_('Copiado: %s') % c1)))
                menu.add_command(
                    label=_('📍 Copiar con servidor (%s)') % c2,
                    command=lambda: (win.clipboard_clear(), win.clipboard_append(c2),
                                     lbl_d.config(text=_('Copiado: %s') % c2)))
                menu.add_command(
                    label=_('🗺 Abrir ubicación en Mapa ↗'),
                    command=lambda: webbrowser.open(ir.map_web_url(srv, mx, my)))
            if not iid.startswith('row_'):
                menu.add_command(
                    label=_('🌐 Perfil LastZRadar ↗'),
                    command=lambda: webbrowser.open(ir.player_web_url(srv, iid)))
            menu.tk_popup(ev.x_root, ev.y_root)

        tv.bind('<Double-1>', on_dbl_member)
        tv.bind('<Button-3>', on_rclick_member)

        ttk.Button(act, text=_('Enriquecer Top 5 (5 req)'),
                   command=lambda: enrich(5)).pack(side='left', padx=2)
        ttk.Button(act, text=_('Top 10'),
                   command=lambda: enrich(10)).pack(side='left', padx=2)
        ttk.Button(act, text=_('Copiar resumen'),
                   command=lambda: self._copy_alliance_summary(ally, enriched['map'])
                   ).pack(side='left', padx=4)
        ttk.Button(act, text=_('Exportar CSV'), command=do_csv).pack(side='left', padx=2)
        if hx is not None:
            ttk.Button(
                act, text=_('🗺 Hive'),
                command=lambda: webbrowser.open(ir.map_web_url(ally['server'], hx, hy)),
            ).pack(side='right', padx=2)
        ttk.Button(act, text='🌐 LastZRadar',
                   command=lambda: webbrowser.open(
                       ir.alliance_web_url(ally['server'], ally['id']))
                   ).pack(side='right', padx=2)
        ttk.Button(act, text='🌐 SvS',
                   command=lambda: webbrowser.open(ir.svs_web_url(ally['server']))
                   ).pack(side='right', padx=2)
        lbl_d.pack(side='left', padx=8)

        tk.Label(
            win,
            text=_('Clic derecho en cualquier miembro -> copiar coordenadas para el juego o abrir en mapa · Doble clic -> ver tropas y 4 escuadrones.'),
            bg=T['bg'], fg=T['dim'], font=('Segoe UI', 8), anchor='w',
        ).pack(fill='x', padx=10, pady=(0, 6))

    def _open_player_card(self, p):
        T = self.theme
        win = tk.Toplevel(self)
        win.title('%s — Srv #%s' % (p.get('name', '?'), p.get('server', '?')))
        win.geometry('800x600')
        win.configure(bg=T['bg'])

        raw = p.get('raw') if isinstance(p.get('raw'), dict) else {}
        loc = raw.get('location') if isinstance(raw.get('location'), dict) else {}
        px = p.get('pos_x') if p.get('pos_x') is not None else (
            raw.get('x') if raw.get('x') is not None else loc.get('x'))
        py = p.get('pos_y') if p.get('pos_y') is not None else (
            raw.get('y') if raw.get('y') is not None else loc.get('y'))
        srv = int(p.get('server') or 0)
        c_short = ir.format_game_coords(px, py)
        c_full = ir.format_game_coords(px, py, server=srv)

        hdr = tk.Frame(win, bg=T['field'], padx=12, pady=10,
                       highlightthickness=1, highlightbackground=T['border'])
        hdr.pack(fill='x', padx=8, pady=(8, 4))
        tag = ('[%s] ' % p['alliance_tag']) if p.get('alliance_tag') else ''
        vip_s = (' · VIP %s' % p['vip']) if p.get('vip') else ''
        age_s = ir.fmt_age(p.get('radar_updated_at') or p.get('fetched_at'))
        tk.Label(
            hdr,
            text='%s%s   ·   HQ%s%s · Srv #%s · %s · Radar: %s' % (
                tag, p.get('name', '?'), p.get('hq_level', '?'), vip_s,
                srv, c_short, age_s),
            bg=T['field'], fg='#c678dd', font=('Segoe UI', 12, 'bold'),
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
            bg=T['field'], fg=T['fg'], font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(3, 0))

        # Desglose de poder
        br = tk.Frame(win, bg=T['bg'])
        br.pack(fill='x', padx=8, pady=4)
        for lbl, key, col in (
            (_('Ejército'), 'army_power', '#e06c75'),
            (_('Héroes'), 'hero_power', '#e5c07b'),
            (_('Vehículo'), 'vehicle_power', '#61afef'),
            (_('Tech'), 'science_power', '#98c379'),
            (_('Edificios'), 'building_power', '#c678dd'),
        ):
            c = tk.Frame(br, bg=T['panel'], padx=10, pady=6,
                         highlightthickness=1, highlightbackground=T['border'])
            c.pack(side='left', fill='x', expand=True, padx=2)
            tk.Label(c, text=lbl, bg=T['panel'], fg=T['dim'],
                     font=('Segoe UI', 8)).pack()
            tk.Label(c, text=ir.fmt_power(p.get(key, 0)), bg=T['panel'], fg=col,
                     font=('Segoe UI', 11, 'bold')).pack()

        prev = p.get('previous_names') or []
        if prev:
            tk.Label(
                win,
                text=_('Nombres anteriores: ') + ', '.join(str(x) for x in prev[:10]),
                bg=T['bg'], fg=T['dim'], font=('Segoe UI', 9), anchor='w',
            ).pack(fill='x', padx=10, pady=(2, 2))

        # Escuadrones + Tropas + Facciones
        ttk.Label(win, text=_('Escuadrones, Tipo de Tropas y Héroes (hasta 4):'),
                  font=('Segoe UI', 10, 'bold')).pack(anchor='w', padx=10, pady=(6, 2))
        txt = tk.Text(win, wrap='word', font=('Consolas', 9),
                      bg=T['field'], fg=T['fg'], relief='flat', padx=10, pady=8)
        txt.tag_config('h', foreground='#e5c07b', font=('Consolas', 9, 'bold'))
        txt.tag_config('tr', foreground='#98c379', font=('Consolas', 9, 'bold'))
        txt.tag_config('fac', foreground='#61afef')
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
                fac_cnt = collections.Counter(
                    str(h.get('faction')) for h in (sq.get('heroes') or [])
                    if isinstance(h, dict) and h.get('faction')
                )
                fac_s = ' · '.join('%d× %s' % (c, fn) for fn, c in fac_cnt.most_common())
                txt.insert(
                    'end',
                    '━━ Squad #%d  |  Power: %s  |  Troops: %s/%s ━━\n' % (
                        idx, ir.fmt_power(sq.get('power', 0)),
                        sq.get('troops', '?'), sq.get('troops_max', '?')),
                    'h',
                )
                tts = sq.get('troop_types') or []
                if tts:
                    t_str = ', '.join(
                        'T%s %s ×%s%s' % (
                            t.get('tier', '?'), t.get('name', '?'), t.get('count', 0),
                            (' (wounded %s)' % t['wounded']) if t.get('wounded') else '')
                        for t in tts if isinstance(t, dict)
                    )
                    txt.insert('end', '  Tropas:  %s\n' % t_str, 'tr')
                if fac_s:
                    txt.insert('end', '  Facción: %s\n' % fac_s, 'fac')
                heroes = sq.get('heroes') or []
                for h in heroes:
                    if not isinstance(h, dict):
                        continue
                    txt.insert(
                        'end',
                        '    • %-12s Lv%-3s  %-7s  %s  (%s · %s)\n' % (
                            h.get('name', '?'), h.get('level', '?'),
                            ir.fmt_power(h.get('power', 0)),
                            h.get('faction', ''), h.get('rarity', ''), h.get('hero_class', '')),
                    )
                txt.insert('end', '\n')
        txt.config(state='disabled')

        foot = ttk.Frame(win)
        foot.pack(fill='x', padx=8, pady=(0, 8))
        lbl_p = ttk.Label(foot, text='', foreground='#98c379')
        if px is not None:
            ttk.Button(
                foot, text=_('📍 Copiar %s') % c_short,
                command=lambda: (win.clipboard_clear(), win.clipboard_append(c_short),
                                 lbl_p.config(text=_('Copiado: %s') % c_short)),
            ).pack(side='left', padx=2)
            ttk.Button(
                foot, text=_('📍 Copiar %s') % c_full,
                command=lambda: (win.clipboard_clear(), win.clipboard_append(c_full),
                                 lbl_p.config(text=_('Copiado: %s') % c_full)),
            ).pack(side='left', padx=2)
            ttk.Button(
                foot, text=_('🗺 Ver en Mapa ↗'),
                command=lambda: webbrowser.open(ir.map_web_url(srv, px, py)),
            ).pack(side='left', padx=2)
        ttk.Button(
            foot, text='🌐 LastZRadar ↗',
            command=lambda: webbrowser.open(
                ir.player_web_url(srv, p.get('uid', ''))),
        ).pack(side='left', padx=2)
        lbl_p.pack(side='left', padx=8)
        ttk.Button(foot, text=_('Cerrar'), command=win.destroy).pack(side='right')

    # ---------------- Pre-screening de Solicitudes (3 fuentes) ----------------
    def _open_applicants_window(self):
        T = self.theme
        win = tk.Toplevel(self)
        win.title(_('Pre-screening de Solicitudes — Juego + Last Z Radar + Historial local'))
        win.geometry('980x660')
        win.configure(bg=T['bg'])

        # Fila 1: Verificacion manual por nombre o UID (funciona incluso sin solicitudes)
        bar1 = ttk.Frame(win)
        bar1.pack(fill='x', padx=8, pady=(8, 4))
        ttk.Label(bar1, text=_('Investigar solicitante (1 req):')).pack(side='left')
        v_msrv = tk.StringVar(value=self.var_q_srv.get().strip())
        ttk.Entry(bar1, textvariable=v_msrv, width=5).pack(side='left', padx=(4, 2))
        v_mq = tk.StringVar()
        e_mq = ttk.Entry(bar1, textvariable=v_mq, width=22)
        e_mq.pack(side='left', padx=(0, 4))

        # Fila 2: Acciones sobre solicitudes del juego
        bar2 = ttk.Frame(win)
        bar2.pack(fill='x', padx=8, pady=(0, 4))
        lbl_a = ttk.Label(win, text='', foreground='#7f848e')

        # Estado en memoria de esta ventana: uid/key -> {'game': dict, 'screen': dict}
        items = {}
        order = []

        cols = ('verdict', 'name', 'hq', 'power', 'prev_ally', 'renames',
                'ex_mem', 'troops', 'combat')
        hdrs = {
            'verdict': _('Estado'), 'name': _('Solicitante'), 'hq': 'HQ',
            'power': _('Poder'), 'prev_ally': _('Alianza previa'),
            'renames': _('Renames'), 'ex_mem': _('Ex-miembro'),
            'troops': _('Tropas / Esc. #1'), 'combat': _('Combate'),
        }
        wids = {'verdict': 84, 'name': 140, 'hq': 42, 'power': 76,
                'prev_ally': 130, 'renames': 72, 'ex_mem': 110,
                'troops': 170, 'combat': 68}
        wrap = ttk.Frame(win)
        wrap.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        tv = ttk.Treeview(wrap, columns=cols, show='headings', selectmode='browse', height=10)
        for c in cols:
            tv.heading(c, text=hdrs[c])
            tv.column(c, width=wids[c],
                      anchor=('e' if c in ('power', 'combat')
                              else 'w' if c in ('name', 'prev_ally', 'troops') else 'center'),
                      stretch=(c in ('name', 'troops')))
        sb = ttk.Scrollbar(wrap, orient='vertical', command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        tv.pack(side='left', fill='both', expand=True)

        # Panel inferior de expediente detallado
        ttk.Label(
            win, text=_('Expediente de cruce (Last Z Radar + Historial local lastz.db):'),
            font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w', padx=10, pady=(2, 2))
        det_wrap = ttk.Frame(win)
        det_wrap.pack(fill='both', expand=True, padx=8, pady=(0, 4))
        txt = tk.Text(det_wrap, wrap='word', font=('Consolas', 9), height=11,
                      bg=T['field'], fg=T['fg'], relief='flat', padx=10, pady=8)
        txt.tag_config('green', foreground='#98c379', font=('Consolas', 9, 'bold'))
        txt.tag_config('yellow', foreground='#e5c07b', font=('Consolas', 9, 'bold'))
        txt.tag_config('red', foreground='#e06c75', font=('Consolas', 9, 'bold'))
        txt.tag_config('hdr', foreground='#61afef', font=('Consolas', 10, 'bold'))
        sb2 = ttk.Scrollbar(det_wrap, command=txt.yview)
        txt.configure(yscrollcommand=sb2.set)
        sb2.pack(side='right', fill='y')
        txt.pack(side='left', fill='both', expand=True)

        lbl_a.pack(fill='x', padx=10, pady=(0, 6))

        def _verdict_label(sc):
            if not sc:
                return _('⏳ Pendiente')
            return {'green': _('🟢 Sólido'), 'yellow': _('🟡 Revisar'),
                    'red': _('🔴 Alerta')}.get(sc.get('verdict'), '—')

        def render_list():
            sel = tv.selection()
            tv.delete(*tv.get_children())
            for k in order:
                rec = items[k]
                g = rec.get('game') or {}
                sc = rec.get('screen')
                nm = (sc or {}).get('name') or g.get('name') or k
                hq = (sc or {}).get('hq') or g.get('hq') or ''
                pwr = (sc or {}).get('power') or g.get('power') or 0
                if sc:
                    ally_s = ('[%s] %s' % (sc['prev_ally_tag'], sc['prev_ally_name'])).strip() if (
                        sc.get('prev_ally_tag') or sc.get('prev_ally_name')) else '—'
                    ren_s = str(len(sc.get('previous_names') or [])) if sc.get('previous_names') else '0'
                    lh = sc.get('local_hist')
                    ex_s = (_('SÍ (%s)') % lh.get('last_date', '?')) if (lh and lh.get('is_ex_member')) else (
                        _('Actual') if (lh and lh.get('is_current_member')) else _('No'))
                    ss = sc.get('squad_summary') or {}
                    tr_s = ('%s · %s' % (ir.fmt_power(ss['sq1_power']), ss['short_label'])) if ss.get('sq1_power') else '—'
                    cmb_s = ('%.0f%%' % sc['combat_pct']) if sc.get('combat_pct') else '—'
                else:
                    ally_s = ren_s = ex_s = tr_s = cmb_s = '—'
                tv.insert(
                    '', 'end', iid=k,
                    values=(
                        _verdict_label(sc), nm, hq or '—',
                        ir.fmt_power(pwr) if pwr else '—',
                        ally_s, ren_s, ex_s, tr_s, cmb_s,
                    ),
                )
            if sel and sel[0] in items:
                tv.selection_set(sel[0])
                render_detail(sel[0])

        def render_detail(key=None):
            if not key:
                sel = tv.selection()
                key = sel[0] if sel else None
            txt.config(state='normal')
            txt.delete('1.0', 'end')
            if not key or key not in items:
                txt.insert('end', _('Selecciona un solicitante o ingresa un nombre/UID arriba para investigar su perfil previo.\n'))
                txt.config(state='disabled')
                return
            rec = items[key]
            sc = rec.get('screen')
            if not sc:
                g = rec.get('game') or {}
                txt.insert('end', _('Solicitante pendiente: %s (HQ%s · %s · UID %s)\n') % (
                    g.get('name', '?'), g.get('hq', '?'),
                    ir.fmt_power(g.get('power', 0)), g.get('uid', '—')), 'hdr')
                txt.insert('end', _('Pulsa "Verificar seleccionado (1 req)" o haz doble clic para cruzar con Last Z Radar + historial local.\n'))
                txt.config(state='disabled')
                return

            v = sc.get('verdict', 'yellow')
            txt.insert('end', '%s  %s  (HQ%s · Srv #%s · UID %s)\n' % (
                _verdict_label(sc), sc.get('name', '?'), sc.get('hq', '?'),
                sc.get('server', '?'), sc.get('uid', '—')), v)
            coords = ir.format_game_coords(sc.get('pos_x'), sc.get('pos_y'))
            txt.insert(
                'end',
                'Poder: %s (pico %s · caída -%.0f%%)  |  Kills: %s  |  Combate: %.0f%%  |  Coords: %s\n' % (
                    ir.fmt_power(sc.get('power', 0)), ir.fmt_power(sc.get('max_power', 0)),
                    float(sc.get('drop_pct', 0)), ir.fmt_power(sc.get('kills', 0)),
                    float(sc.get('combat_pct', 0)), coords),
            )
            ally_s = ('[%s] %s (R%s)' % (
                sc['prev_ally_tag'], sc['prev_ally_name'], sc.get('prev_ally_rank') or '?')
                if (sc.get('prev_ally_tag') or sc.get('prev_ally_name')) else _('Sin alianza previa'))
            ss = sc.get('squad_summary') or {}
            sq_s = ('%s · %s' % (ir.fmt_power(ss['sq1_power']), ss['short_label'])) if ss.get('sq1_power') else '—'
            txt.insert('end', _('Alianza previa: %s  |  Escuadrón #1: %s\n') % (ally_s, sq_s))
            if sc.get('previous_names'):
                txt.insert('end', _('Nombres anteriores: %s\n') % ', '.join(sc['previous_names']), 'yellow')
            lh = sc.get('local_hist')
            if lh:
                txt.insert(
                    'end',
                    _('Historial local (lastz.db): %s · %s -> %s (%d cortes) · VS prom %s/día (%dd) · contrib máx %d\n') % (
                        _('EX-MIEMBRO') if lh.get('is_ex_member') else _('MIEMBRO ACTUAL'),
                        lh.get('first_date', '?'), lh.get('last_date', '?'),
                        lh.get('days_tracked', 0), ir.fmt_power(lh.get('vs_avg', 0)),
                        lh.get('vs_days', 0), lh.get('max_contrib_sem', 0)),
                    'red' if (lh.get('is_ex_member') and lh.get('vs_total', 0) == 0) else 'yellow',
                )
            txt.insert('end', '\n' + _('Hallazgos / Alertas:\n'), 'hdr')
            for sev, msg in (sc.get('flags') or []):
                txt.insert('end', '  • %s\n' % msg, sev if sev in ('green', 'yellow', 'red') else '')
            if sc.get('from_alliance_cache'):
                txt.insert(
                    'end',
                    _('Fuente: caché local de alianzas (0 cuota API — escuadrones/renames requieren 1 req API cuando haya cuota).\n'),
                    'yellow',
                )
            if sc.get('radar_error'):
                txt.insert('end', '\n  [Radar API] %s\n' % sc['radar_error'], 'red')
            txt.config(state='disabled')

        def reload_pending():
            data = ir.load_pending_applies(self.rank_dir)
            apps = data.get('applicants') or []
            for a in apps:
                k = str(a.get('uid') or a.get('name') or '')
                if not k:
                    continue
                if k not in items:
                    items[k] = {'game': a, 'screen': None}
                    order.append(k)
                else:
                    items[k]['game'] = a
            ts_s = ir.fmt_age(data.get('ts')) if data.get('ts') else _('sin lectura aún')
            lbl_a.config(
                text=_('Solicitudes pendientes en juego: %d (lectura: %s) · Modo 100%% solo-lectura (nunca acepta ni rechaza).') % (
                    len(apps), ts_s))
            render_list()
            self._refresh_apply_badge()

        def run_screen(keys_to_run):
            cli = self._ensure_key()
            if not cli:
                return
            lbl_a.config(text=_('Investigando %d solicitante(s)...') % len(keys_to_run))
            def work():
                for idx, k in enumerate(keys_to_run, 1):
                    rec = items.get(k) or {}
                    g = rec.get('game') or {}
                    sc = ir.screen_applicant(
                        cli, self.rank_dir,
                        uid=g.get('uid', ''), name=g.get('name', ''),
                        server=(g.get('server') or None), game_info=g,
                    )
                    if isinstance(sc, dict) and not sc.get('ambiguous'):
                        items[k]['screen'] = sc
                    win.after(0, lambda i=idx, tot=len(keys_to_run), kk=k: (
                        self._update_quota_badge(cli.last_quota, True),
                        render_list(),
                        tv.selection_set(kk) if kk in items else None,
                        render_detail(kk),
                        lbl_a.config(text=_('Verificado %d/%d') % (i, tot)),
                    ))
            threading.Thread(target=work, daemon=True).start()

        def do_manual(use_api=True):
            q = v_mq.get().strip()
            srv_s = v_msrv.get().strip()
            if not q:
                messagebox.showinfo(_('Investigar solicitante'),
                                    _('Escribe el nombre exacto o UID del solicitante.'),
                                    parent=win)
                return
            cli = self._client()
            if use_api and not cli.has_key():
                use_api = False
            lbl_a.config(
                text=(_('Buscando e investigando "%s" (Radar + historial local)...') % q)
                if use_api else (_('Cruce local 0 req para "%s" (caché + lastz.db)...') % q))
            def work():
                uid = q if (q.isdigit() and len(q) >= 8) else ''
                nm = '' if uid else q
                srv = int(srv_s) if srv_s.isdigit() else None
                sc = ir.screen_applicant(
                    cli, self.rank_dir, uid=uid, name=nm, server=srv, use_api=use_api)
                if isinstance(sc, dict) and sc.get('ambiguous'):
                    matches = sc.get('matches') or []
                    msg = '\n'.join(
                        'Srv #%s · %s (UID %s)' % (m.get('server', '?'), m.get('name', '?'), m.get('uid', ''))
                        for m in matches[:12] if isinstance(m, dict)
                    ) or _('Varios jugadores coinciden — indica el número de servidor.')
                    win.after(0, lambda: messagebox.showinfo(_('Coincidencias'), msg, parent=win))
                    return
                key = str(sc.get('uid') or sc.get('name') or q)
                def finish():
                    if key not in items:
                        items[key] = {'game': {}, 'screen': sc}
                        order.insert(0, key)
                    else:
                        items[key]['screen'] = sc
                    if use_api:
                        self._update_quota_badge(cli.last_quota, cli.has_key())
                    render_list()
                    tv.selection_set(key)
                    render_detail(key)
                    lbl_a.config(text=_('Pre-screening completado para %s.') % sc.get('name', q))
                win.after(0, finish)
            threading.Thread(target=work, daemon=True).start()

        def do_copy_r4():
            sel = tv.selection()
            if not sel or not items.get(sel[0], {}).get('screen'):
                messagebox.showinfo(_('Copiar informe'),
                                    _('Primero verifica un solicitante para generar el informe.'),
                                    parent=win)
                return
            rep = ir.format_screening_report(items[sel[0]]['screen'])
            win.clipboard_clear()
            win.clipboard_append(rep)
            lbl_a.config(text=_('Informe R4/R5 copiado al portapapeles.'))

        def do_open_full(_e=None):
            sel = tv.selection()
            if not sel:
                return
            k = sel[0]
            sc = (items.get(k) or {}).get('screen')
            if not sc:
                run_screen([k])
                return
            if sc.get('player'):
                self._open_player_card(sc['player'])

        e_mq.bind('<Return>', lambda _e: do_manual(True))
        ttk.Button(bar1, text=_('🔍 Investigar (1 req)'), command=lambda: do_manual(True)).pack(side='left', padx=2)
        ttk.Button(bar1, text=_('⚡ Solo caché (0 req)'), command=lambda: do_manual(False)).pack(side='left', padx=2)
        ttk.Button(bar1, text=_('↻ Recargar solicitudes'), command=reload_pending).pack(side='right', padx=2)

        ttk.Button(
            bar2, text=_('Verificar seleccionado (1 req)'),
            command=lambda: run_screen(list(tv.selection())) if tv.selection() else None,
        ).pack(side='left', padx=2)
        ttk.Button(
            bar2, text=_('Verificar pendientes'),
            command=lambda: run_screen([k for k in order if not items[k].get('screen')]) if order else None,
        ).pack(side='left', padx=2)
        ttk.Button(bar2, text=_('📋 Copiar informe R4/R5'), command=do_copy_r4).pack(side='left', padx=6)
        ttk.Button(bar2, text=_('🔍 Ficha + 4 Escuadrones'), command=do_open_full).pack(side='left', padx=2)

        tv.bind('<<TreeviewSelect>>', lambda _e: render_detail())
        tv.bind('<Double-1>', do_open_full)
        reload_pending()
