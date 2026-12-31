"""alliance_data.py — Briefings VS, alertas programadas, noticias y presencia.

Dominio de comunidad y comunicacion de alianza (sin dependencia de Frida):
  - VS_TIPS / VS_ALERTS (multilingue)
  - Feed oficial de noticias (store.last-z.com) + extraccion de gift codes
  - Analisis de sesiones y solapamiento horario (presencia_report)
"""
import collections
import csv
import datetime
import json
import os
import re as _re
import urllib.parse
import urllib.request

from config import _RANK_DIR, _bot_lang

VS_TIPS = {
    'es': {
        0: "VS Día 1 (Vehículo): abre cofres de componentes y chips hoy, usa llaves doradas y reclama el radar que guardaste ayer.",
        1: "VS Día 2 (Edificios): completa construcciones y el HQ pendiente, usa speedups de construcción y los refresh de bounty para misiones naranjas.",
        2: "VS Día 3 (Ciencia): HOY se gastan las insignias (badges) y speedups de investigación. 4 trades naranja intercity = 1.2M puntos fáciles.",
        3: "VS Día 4 (Héroes): fragmentos, núcleos y libros de habilidad en tus 5 principales. Ojo: guarda el radar para mañana.",
        4: "VS Día 5 (Crecimiento): entrena tropas, usa speedups de cualquier tipo y reclama el radar guardado de ayer.",
        5: "VS Día 6 (Combate): a matar tropas enemigas, TvT y bounties naranjas. Hoy hay teleport gratis cross-server.",
        6: "Domingo de preparación: guarda el radar para mañana (Día 1 Vehículo), carga fuel y deja cofres de componentes sin abrir.",
    },
    'en': {
        0: "VS Day 1 (Vehicle): open component chests and chips today, use golden keys and claim the radar you saved yesterday.",
        1: "VS Day 2 (Buildings): finish constructions and pending HQ, use building speedups and bounty refreshes for orange missions.",
        2: "VS Day 3 (Science): TODAY spend badges and research speedups. 4 orange intercity trades = 1.2M easy points.",
        3: "VS Day 4 (Heroes): fragments, cores and skill books on your top 5. Heads up: save the radar for tomorrow.",
        4: "VS Day 5 (Growth): train troops, use any speedups and claim yesterday's saved radar.",
        5: "VS Day 6 (Combat): kill enemy troops, TvT and orange bounties. Free cross-server teleport today.",
        6: "Prep Sunday: save radar for tomorrow (Day 1 Vehicle), load fuel and leave component chests unopened.",
    },
    'pt': {
        0: "VS Dia 1 (Veículo): abra baús de componentes e chips hoje, use chaves douradas e resgate o radar que guardou ontem.",
        1: "VS Dia 2 (Construções): conclua construções e o HQ pendente, use aceleradores de construção e refrescos de bounty para missões laranja.",
        2: "VS Dia 3 (Ciência): HOJE se gastam badges e aceleradores de pesquisa. 4 trocas laranja intercity = 1.2M pontos fáceis.",
        3: "VS Dia 4 (Heróis): fragmentos, núcleos e livros de habilidade nos seus 5 principais. Atenção: guarde o radar para amanhã.",
        4: "VS Dia 5 (Crescimento): treine tropas, use aceleradores de qualquer tipo e resgate o radar guardado de ontem.",
        5: "VS Dia 6 (Combate): mate tropas inimigas, TvT e bounties laranja. Hoje há teleport grátis entre servidores.",
        6: "Domingo de preparação: guarde o radar para amanhã (Dia 1 Veículo), carregue fuel e deixe os baús de componentes fechados.",
    },
    'vi': {
        0: "VS Ngày 1 (Xe cộ): mở rương linh kiện và chip hôm nay, dùng chìa vàng và nhận radar đã giữ từ hôm qua.",
        1: "VS Ngày 2 (Công trình): hoàn thành công trình và HQ đang dở, dùng tăng tốc xây dựng và làm mới bounty cho nhiệm vụ cam.",
        2: "VS Ngày 3 (Khoa học): HÔM NAY dùng badge và tăng tốc nghiên cứu. 4 giao dịch cam intercity = 1.2M điểm dễ.",
        3: "VS Ngày 4 (Tướng): mảnh, lõi và sách kỹ năng cho top 5. Lưu ý: giữ radar cho ngày mai.",
        4: "VS Ngày 5 (Phát triển): huấn luyện quân, dùng mọi loại tăng tốc và nhận radar đã giữ hôm qua.",
        5: "VS Ngày 6 (Chiến đấu): giết quân địch, TvT và bounty cam. Hôm nay teleport liên server miễn phí.",
        6: "Chủ nhật chuẩn bị: giữ radar cho ngày mai (Ngày 1 Xe cộ), nạp fuel và để nguyên rương linh kiện.",
    },
    'tr': {
        0: "VS Gün 1 (Araç): bugün bileşen sandıklarını ve çipleri aç, altın anahtarları kullan ve dün sakladığın radarı al.",
        1: "VS Gün 2 (Binalar): inşaatları ve bekleyen HQ'yu bitir, inşaat hızlandırmaları ve turuncu görevler için bounty yenilemeleri kullan.",
        2: "VS Gün 3 (Bilim): rozetler ve araştırma hızlandırmaları BUGÜN harcanır. 4 turuncu şehirlerarası takas = 1.2M kolay puan.",
        3: "VS Gün 4 (Kahramanlar): ilk 5 kahramanına parça, çekirdek ve yetenek kitabı. Not: radarı yarına sakla.",
        4: "VS Gün 5 (Büyüme): asker eğit, her tür hızlandırmayı kullan ve dünkü saklı radarı al.",
        5: "VS Gün 6 (Savaş): düşman askerlerini öldür, TvT ve turuncu bounty'ler. Bugün ücretsiz sunucular arası teleport var.",
        6: "Hazırlık pazar: radarı yarına sakla (Gün 1 Araç), fuel yükle ve bileşen sandıklarını açma.",
    },
    'ru': {
        0: "VS День 1 (Техника): открывайте ящики компонентов и чипы сегодня, используйте золотые ключи и заберите вчерашний радар.",
        1: "VS День 2 (Здания): завершайте постройки и HQ, используйте ускорители строительства и обновления bounty для оранжевых заданий.",
        2: "VS День 3 (Наука): СЕГОДНЯ тратим значки и ускорители исследований. 4 оранжевые межгородские сделки = 1.2M лёгких очков.",
        3: "VS День 4 (Герои): фрагменты, ядра и книги навыков на топ-5. Внимание: радар сохраните на завтра.",
        4: "VS День 5 (Рост): тренируйте войска, используйте любые ускорители и заберите вчерашний радар.",
        5: "VS День 6 (Бой): убивайте вражеские войска, TvT и оранжевые bounty. Сегодня бесплатный телепорт между серверами.",
        6: "Воскресенье — подготовка: сохраните радар на завтра (День 1 Техника), зарядите топливо и не открывайте ящики компонентов.",
    },
    'de': {
        0: "VS Tag 1 (Fahrzeug): heute Komponententruhen und Chips öffnen, Goldschlüssel nutzen und gestrigen Radar abholen.",
        1: "VS Tag 2 (Gebäude): Bauten und offenes HQ abschließen, Bau-Beschleuniger und Bounty-Refreshes für orange Missionen nutzen.",
        2: "VS Tag 3 (Wissenschaft): HEUTE Abzeichen und Forschungs-Beschleuniger ausgeben. 4 orange Intercity-Trades = 1,2M leichte Punkte.",
        3: "VS Tag 4 (Helden): Fragmente, Kerne und Skillbücher auf die Top 5. Achtung: Radar für morgen aufheben.",
        4: "VS Tag 5 (Wachstum): Truppen ausbilden, beliebige Beschleuniger nutzen und gestrigen Radar abholen.",
        5: "VS Tag 6 (Kampf): feindliche Truppen töten, TvT und orange Bounties. Heute gratis Server-Teleport.",
        6: "Vorbereitungs-Sonntag: Radar für morgen aufheben (Tag 1 Fahrzeug), Fuel laden und Komponententruhen geschlossen lassen.",
    },
    'fr': {
        0: "VS Jour 1 (Véhicule) : ouvrez les coffres de composants et puces aujourd'hui, utilisez les clés dorées et réclamez le radar gardé hier.",
        1: "VS Jour 2 (Bâtiments) : terminez les constructions et le QG en attente, accélérateurs de construction et refresh de bounty pour les missions orange.",
        2: "VS Jour 3 (Science) : AUJOURD'HUI on dépense badges et accélérateurs de recherche. 4 échanges orange intercity = 1,2M de points faciles.",
        3: "VS Jour 4 (Héros) : fragments, noyaux et livres de compétence sur vos 5 principaux. Attention : gardez le radar pour demain.",
        4: "VS Jour 5 (Croissance) : entraînez des troupes, utilisez tout type d'accélérateur et réclamez le radar gardé hier.",
        5: "VS Jour 6 (Combat) : tuez les troupes ennemies, TvT et bounty orange. Téléport inter-serveur gratuit aujourd'hui.",
        6: "Dimanche préparation : gardez le radar pour demain (Jour 1 Véhicule), chargez le fuel et laissez les coffres de composants fermés.",
    },
    'id': {
        0: "VS Hari 1 (Kendaraan): buka peti komponen dan chip hari ini, pakai kunci emas dan klaim radar yang disimpan kemarin.",
        1: "VS Hari 2 (Bangunan): selesaikan konstruksi dan HQ tertunda, pakai speedup bangunan dan refresh bounty untuk misi oranye.",
        2: "VS Hari 3 (Sains): HARI INI pakai badge dan speedup riset. 4 trade oranye intercity = 1,2M poin gampang.",
        3: "VS Hari 4 (Hero): fragmen, core dan buku skill untuk top 5. Catatan: simpan radar untuk besok.",
        4: "VS Hari 5 (Pertumbuhan): latih pasukan, pakai speedup apa pun dan klaim radar yang disimpan kemarin.",
        5: "VS Hari 6 (Tempur): bunuh pasukan musuh, TvT dan bounty oranye. Teleport antar-server gratis hari ini.",
        6: "Minggu persiapan: simpan radar untuk besok (Hari 1 Kendaraan), isi fuel dan biarkan peti komponen tertutup.",
    },
}

def vs_due_slot(now, slots_hours=(0, 8, 16), done_keys=()):
    """Devuelve la clave 'YYYY-MM-DD:<hora>' del recordatorio VS activo ahora
    si aun no se envio en esta ventana (3 recordatorios/dia por defecto:
    00:00, 08:00 y 16:00 hora del juego). Solo dispara el slot vigente (nunca
    acumula retrasados al abrir el juego tarde)."""
    hrs = sorted({int(h) for h in (slots_hours or (0, 8, 16))
                  if 0 <= int(h) <= 23})
    if not hrs:
        return None
    active = [h for h in hrs if now.hour >= h]
    if not active:
        return None
    slot_h = active[-1]
    key = '%s:%d' % (now.date().isoformat(), slot_h)
    if key in set(done_keys or ()):
        return None
    return key


# alertas programadas: lang -> {dia_semana -> (hora_desde, hora_hasta, cada_n_horas, mensaje)}
VS_ALERTS = {
    'es': {4: (8, 22, 2, "Ojo equipo: coloca escudo ANTES del reset — mañana es Día 6 "
                        "Combate (Enemy Buster). Invasión: tropas fuera en rallies o "
                        "minas, nada de poder en ciudad.")},
    'en': {4: (8, 22, 2, "Heads up team: place shield BEFORE reset — tomorrow is Day 6 "
                        "Combat (Enemy Buster). Invasion: troops out on rallies or "
                        "mines, nothing in city.")},
    'pt': {4: (8, 22, 2, "Atenção equipe: ative escudo ANTES do reset — amanhã é Dia 6 "
                        "Combate (Enemy Buster). Invasão: tropas fora em rallies ou "
                        "minas, nada na cidade.")},
    'vi': {4: (8, 22, 2, "Lưu ý team: bật khiên TRƯỚC reset — ngày mai là Ngày 6 "
                        "Chiến đấu (Enemy Buster). Xâm lược: quân đi rally hoặc mỏ, "
                        "không để trong thành.")},
    'tr': {4: (8, 22, 2, "Dikkat ekip: reset'ten ÖNCE kalkan aç — yarın Gün 6 "
                        "Savaş (Enemy Buster). İstila: askerler rally ya da madende, "
                        "şehirde güç yok.")},
    'ru': {4: (8, 22, 2, "Внимание, команда: поставьте щит ДО ресета — завтра День 6 "
                        "Бой (Enemy Buster). Вторжение: войска в ралли или на шахтах, "
                        "ничего в городе.")},
    'de': {4: (8, 22, 2, "Achtung Team: Schild VOR dem Reset aktivieren — morgen ist "
                        "Tag 6 Kampf (Enemy Buster). Invasion: Truppen raus in "
                        "Rallies oder Minen, nichts in der Stadt.")},
    'fr': {4: (8, 22, 2, "Attention équipe : posez le bouclier AVANT le reset — demain "
                        "c'est Jour 6 Combat (Enemy Buster). Invasion : troupes en "
                        "rallies ou mines, rien en ville.")},
    'id': {4: (8, 22, 2, "Perhatian tim: pasang shield SEBELUM reset — besok Hari 6 "
                        "Tempur (Enemy Buster). Invasi: pasukan di rally atau tambang, "
                        "jangan di kota.")},
}

_NEWS_LABEL = {
    'es': 'Noticia oficial', 'en': 'Official news', 'pt': 'Notícia oficial',
    'vi': 'Tin chính thức', 'tr': 'Resmi haber', 'ru': 'Официальная новость',
    'de': 'Offizielle News', 'fr': 'Annonce officielle', 'id': 'Berita resmi',
}

# ---- Noticias oficiales (last-z.com news center) + LastZ.GG (gift codes / Lucky Rose) ----
NEWS_URL = 'https://store.last-z.com/getsite_new.php'
LASTZGG_CODES_URL = 'https://lastz.gg/last-z-gift-codes'
LASTZGG_ROSE_URL = 'https://lastz.gg/guides/lucky-rose'


def _parse_lastzgg_gift_codes(html, today=None):
    """Parsea los gift codes activos desde el JSON-LD (@type ItemList) de lastz.gg.
    Devuelve lista de dicts {code, kind, first_seen, expires, is_lifetime}."""
    if not html:
        return []
    today_s = (today or datetime.date.today()).isoformat()
    out = []
    seen = set()
    for blk in _re.findall(
            r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
            html, _re.S | _re.I):
        try:
            doc = json.loads(blk)
        except Exception:
            continue
        nodes = doc.get('@graph') if isinstance(doc, dict) and '@graph' in doc else (
            doc if isinstance(doc, list) else [doc])
        for n in nodes:
            if not isinstance(n, dict) or n.get('@type') != 'ItemList':
                continue
            for el in (n.get('itemListElement') or []):
                if not isinstance(el, dict):
                    continue
                code = str(el.get('name') or '').strip().upper()
                desc = str(el.get('description') or '')
                if not code or code in seen or not _re.fullmatch(r'[A-Z0-9_-]{4,32}', code):
                    continue
                dl = desc.lower()
                if 'expired' in dl or 'working' not in dl:
                    continue
                m_exp = _re.search(r'Expires\s+(\d{4}-\d{2}-\d{2})', desc, _re.I)
                exp = m_exp.group(1) if m_exp else ''
                if exp and exp < today_s:
                    continue
                m_fs = _re.search(r'First seen\s+(\d{4}-\d{2}-\d{2})', desc, _re.I)
                m_kind = _re.search(r'gift code\s*\(([^)]+)\)', desc, _re.I)
                kind = (m_kind.group(1).strip().lower() if m_kind else 'weekly')
                seen.add(code)
                out.append({
                    'code': code,
                    'kind': kind,
                    'first_seen': m_fs.group(1) if m_fs else '',
                    'expires': exp,
                    'is_lifetime': ('lifetime' in kind or 'permanent' in dl),
                })
    return out


def _parse_lastzgg_lucky_rose(html):
    """Extrae la entrada mas reciente del historial semanal de Lucky Rose en lastz.gg.
    Devuelve dict {week, number, reward} o None."""
    if not html:
        return None
    txt = _re.sub(r'<script[^>]*>.*?</script>|<style[^>]*>.*?</style>', ' ', html, flags=_re.S | _re.I)
    txt = _re.sub(r'<[^>]+>', ' ', txt)
    txt = _re.sub(r'\s+', ' ', txt)
    m = _re.search(
        r'Week Of\s+Lucky\s*#\s+Reward\s+Duration\s+Updated\s+'
        r'(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})\s+(\d{1,2})\s+(.+?)\s+(?:\d+\s*[hmd]|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})',
        txt)
    if not m:
        return None
    num = int(m.group(2))
    if not (1 <= num <= 10):
        return None
    reward = m.group(3).strip().strip('"\' ')
    return {'week': m.group(1).strip(), 'number': num, 'reward': reward[:80]}


def _lastzgg_fetch_codes(timeout=12):
    """Obtiene gift codes activos de lastz.gg (fallback silencioso si no hay red)."""
    try:
        req = urllib.request.Request(
            LASTZGG_CODES_URL,
            headers={'User-Agent': 'Mozilla/5.0 (compatible; lastz-companion)'})
        html = urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', errors='replace')
        return _parse_lastzgg_gift_codes(html)
    except Exception:
        return []


def _lastzgg_fetch_lucky_rose(timeout=12):
    """Obtiene el numero Lucky Rose de esta semana en lastz.gg."""
    try:
        req = urllib.request.Request(
            LASTZGG_ROSE_URL,
            headers={'User-Agent': 'Mozilla/5.0 (compatible; lastz-companion)'})
        html = urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', errors='replace')
        return _parse_lastzgg_lucky_rose(html)
    except Exception:
        return None


def _lastzgg_code_message(entry):
    """Mensaje compacto para anunciar un gift code nuevo detectado en lastz.gg."""
    code = entry.get('code', '')
    exp = entry.get('expires', '')
    msg = 'Gift code: %s — last-z.com/giftCenter' % code
    if exp:
        msg += ' (exp %s)' % exp
    return msg[:300]


def _lastzgg_rose_message(rose):
    """Mensaje compacto para anunciar el numero Lucky Rose de la semana."""
    lang = _bot_lang()
    num = rose.get('number')
    rew = rose.get('reward') or ''
    wk = rose.get('week') or ''
    if lang == 'es':
        return ('Lucky Rose (%s): envía exactamente %d Yellow Rose(s) en 1 regalo '
                '-> %s para toda la alianza') % (wk, num, rew)
    return ('Lucky Rose (%s): send exactly %d Yellow Rose(s) in 1 gift '
            '-> %s for the whole alliance') % (wk, num, rew)


def _news_fetch(article_id=None, timeout=15):
    """GET del feed oficial. Sin id = lista; con id = detalle del articulo."""
    try:
        q = {'lang': _bot_lang()}
        if article_id:
            q['id'] = article_id
        url = NEWS_URL + '?' + urllib.parse.urlencode(q)
        req = urllib.request.Request(
            url, headers={'User-Agent': 'Mozilla/5.0'})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception:
        return None


def _news_message(item, detail):
    """Texto a postear para una noticia nueva. Los posts de codigo
    destacan el gift code + caducidad; el resto va con titulo."""
    title = (item.get('title') or '').strip()
    content = ((detail or {}).get('content') or '')
    m = _re.search(
        r'(?:c[oó]digo(?:\s+de\s+(?:canje|regalo))?|'
        r'(?:gift|redemption|redeem)\s*code|'
        r'code\s+(?:cadeau|d[\'\u2019][eé]change)|'
        r'einl[oö]secode|code)\s*[:：]\s*([A-Za-z0-9_-]{4,32})',
        content, _re.I)
    if m:
        msg = 'Gift code: %s — last-z.com/giftCenter' % m.group(1)
        exp = _re.search(
            r'[-–—]\s*(\d{1,2}\s+de\s+\w+|[A-Za-z]{3,9}\s+\d{1,2}|\d{4}-\d{2}-\d{2})',
            content)
        if exp:
            msg += ' (exp %s)' % exp.group(1)
        return msg[:300]
    first = content.split('\n')[0].strip() if content else ''
    msg = '%s: %s' % (_NEWS_LABEL.get(_bot_lang(), 'Official news'), title)
    if first and first.lower() != title.lower():
        msg += ' — %s' % first
    return msg[:300]


# ---- Presencia: sesiones y solapamiento ----

def _sessions(events, t_end):
    """Reconstruye sesiones (ini,fin) por nombre a partir de eventos.
    'base'/'conecto' abren, 'desconecto' cierra; abierta = hasta t_end."""
    ev_by = collections.defaultdict(list)
    for e in events:
        ts = datetime.datetime.fromisoformat(e['ts'])
        ev_by[e['nombre']].append((ts, e['evento']))
    ses = {}
    for name, evs in ev_by.items():
        evs.sort()
        open_t = None
        for ts, ev in evs:
            if ev in ('conecto', 'base'):
                open_t = open_t or ts
            elif ev == 'desconecto' and open_t:
                ses.setdefault(name, []).append((open_t, ts))
                open_t = None
        if open_t:
            ses.setdefault(name, []).append((open_t, t_end))
    return ses


def _overlap_min(a, b):
    """Minutos de solapamiento entre dos listas de sesiones."""
    total = 0.0
    for s1 in a:
        for s2 in b:
            lo, hi = max(s1[0], s2[0]), min(s1[1], s2[1])
            if hi > lo:
                total += (hi - lo).total_seconds() / 60
    return total


def presencia_report():
    """Analiza presencia_log.csv: horas, dia x franja, solapamiento con el jugador."""
    log = os.path.join(_RANK_DIR, 'presencia_log.csv')
    if not os.path.exists(log):
        print('sin datos aun — deja el watch corriendo un rato')
        return
    with open(log, encoding='utf-8-sig') as f:
        events = list(csv.DictReader(f))
    if not events:
        print('sin datos aun — deja el watch corriendo un rato')
        return
    t_end = max(datetime.datetime.fromisoformat(e['ts']) for e in events)
    now = datetime.datetime.now()
    if now > t_end:
        t_end = now

    con_h = collections.Counter()
    wd = collections.Counter()
    for e in events:
        if e['evento'] != 'conecto':
            continue
        ts = datetime.datetime.fromisoformat(e['ts'])
        con_h[ts.hour] += 1
        wd[(ts.weekday(), ts.hour // 6)] += 1

    print('=== conexiones por hora (%d eventos) ===' % len(events))
    mx = max(con_h.values()) if con_h else 1
    for h in range(24):
        n = con_h.get(h, 0)
        print('  %02d:00  %s %d' % (h, '#' * (n * 40 // mx), n))

    dias = ['Lun', 'Mar', 'Mie', 'Jue', 'Vie', 'Sab', 'Dom']
    franjas = ['00-06', '06-12', '12-18', '18-24']
    print('\n=== conexiones por dia x franja ===')
    print('        ' + '  '.join('%5s' % f for f in franjas))
    for d in range(7):
        print('  %s   ' % dias[d] + '  '.join('%5d' % wd.get((d, f), 0)
                                             for f in range(4)))

    ses = _sessions(events, t_end)
    me = ''
    try:
        with open(os.path.join(_RANK_DIR, '.watch_state.json'),
                  encoding='utf-8') as f:
            st = json.load(f)
        nm = str(st.get('me') or '').split('|')[0].strip()
        if nm and nm != '?':
            me = nm
    except Exception:
        pass
    my_ses = ses.get(me, [])
    my_min = sum((b - a).total_seconds() / 60 for a, b in my_ses)
    print('\n=== solapamiento con %s (%.0f min online registrados) ==='
          % (me, my_min))
    ov = []
    for name, s in ses.items():
        if name == me:
            continue
        mins = _overlap_min(my_ses, s)
        if mins > 0:
            ov.append((name, mins, mins * 100 / my_min if my_min else 0))
    for name, mins, pct in sorted(ov, key=lambda x: -x[1])[:20]:
        print('  %-20s %6.0f min  %4.0f%% de tu tiempo online'
              % (name, mins, pct))

    print('\n=== por usuario (sesiones / min online / horas tipicas) ===')
    uinfo = collections.defaultdict(lambda: {'con': [], 'min': 0})
    for e in events:
        if e['evento'] == 'conecto':
            uinfo[e['nombre']]['con'].append(
                datetime.datetime.fromisoformat(e['ts']))
    for name, s in ses.items():
        uinfo[name]['min'] = sum((b - a).total_seconds() / 60 for a, b in s)
    for name, u in sorted(uinfo.items(), key=lambda kv: -kv[1]['min']):
        horas = collections.Counter(t.hour for t in u['con']).most_common(3)
        hs = ','.join('%dh(x%d)' % (h, c) for h, c in horas) or '-'
        print('  %-20s %3d sesiones %6.0f min  %s'
              % (name, len(u['con']), u['min'], hs))
