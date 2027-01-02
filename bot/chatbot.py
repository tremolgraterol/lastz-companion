"""chatbot.py — Dominio Chatbot, RAG por secciones y LLM local (LM Studio).

Sin dependencia de Frida ni del juego: puede importarse y probarse de forma
totalmente aislada en CI o scripts de evaluacion.
"""
import re as _re
import subprocess

from config import (
    CFG,
    GAME_API_DOC,
    LMS,
    LMS_MODEL,
    _NO_WIN,
    _load_game_knowledge,
)

# ---- base de conocimiento rapida (lastzguides.com) ----
# patrones (lower, substring/regex) -> respuesta. Conservador: solo match claro.
KB = [
    # donacion alianza
    (r'(donat|donaci|alianza.*tec|tech.*allian|como.*don)',
     'donaciones alianza: Alianza > Tecnologia > donar recurso (20/dia). NUNCA el boton de diamantes — usa el de recursos'),
    # ayuda
    (r'(help|ayuda|assist)',
     'ayuda alianza: Alianza > Ayuda > boton dorado ayuda a todos. Prioriza las naranjas, dan mas'),
    # hq
    (r'(hq|headquarter|cuartel|upgrade.*main)',
     'HQ primero siempre: sube HQ antes que otra cosa, los requisitos estan en la guia de HQ de lastzguides'),
    # arena
    (r'(arena)',
     'arena: 5 victorias/dia, usa el refresh gratis para buscar rivales debiles — victoria facil cuenta igual'),
    # radar
    (r'(radar)',
     'radar: cada 8h. Guarda eventos domingo/jueves y reclama lunes/viernes para puntos de Alliance Duel'),
    # furylord
    (r'(furylord|fury)',
     'furylord: 4 ataques/dia, activa buff de ataque antes y usa heroes de la faccion con 50% bonus'),
    # escudo
    (r'(shield|escudo|protecc)',
     'escudos: compra en la tienda de alianza con puntos, guarda diamantes para el de larga duracion los viernes antes de SVS'),
    # gather/recursos
    (r'\b(gather|recolect|recurso|recursos|resource|resources|minas?)\b',
     'recursos: manten 4 minas ocupadas y tropas recolectando siempre. Prioriza minas de mayor nivel'),
    # teleport
    (r'(teleport|teletransporte|mover)',
     'teleport: el sabado hay teleport gratis cross-server (Enemy Buster). Los normales se compran en tienda alianza'),
    # heroes
    (r'(hero|heroe|que hero|best hero|mejor hero)',
     'heroes S4: mira el tier list de lastzguides.com — invierte en tu faccion principal, no disperses'),
    # tropas
    (r'(troop|tropa|train|entren)',
     'tropas: entrena siempre al tier mas alto disponible, nunca pares las colas de entrenamiento'),
    # kvk/svs
    (r'(svs|kvk|server vs|capital)',
     'SVS: guerra de servidores — escudo antes de dormir, tropas fuera en rallies o minas aliadas, nada en ciudad'),
    # duel
    (r'(duel|alliance duel|duelo)',
     'Alliance Duel: sigue el tema del dia (es la guia de lastzguides) — no gastes recursos guardados fuera de tema'),
    # codigos
    (r'(gift.?code|redeem|canje|codigo.*regalo|codigos?\s+(activ|nuevo|de\s+regalo))',
     'codigos: revisa lastz.gg/last-z-gift-codes o lastzguides.com/codes — se canjean en last-z.com/giftCenter con tu UID'),
    # investigacion
    (r'(research|investig|tech|tecnolog|lab)',
     'investigacion: prioridad = Alliance Recognition (miercoles) y Peace Shield; usa lastz.stresswar.com o lastz.gg/calculators'),
]

# ---- retrieval de la KB por secciones ----
_KB_BUDGET = 14000   # chars de secciones por prompt (~3.5K tokens)
_KB_ASCII = str.maketrans('áéíóúüñäöàâçèêëîïôùû', 'aeiouunaoaaceeeiiouu')
_KB_STOP = frozenset((
    'que', 'como', 'cual', 'cuando', 'donde', 'quien', 'para', 'pero', 'esto', 'esta',
    'este', 'estoy', 'tiene', 'tengo', 'tienen', 'hay', 'por', 'los', 'las', 'una',
    'uno', 'del', 'con', 'sin', 'mas', 'muy', 'son', 'ser', 'eso', 'esa', 'ese',
    'the', 'what', 'how', 'when', 'where', 'who', 'why', 'can', 'could', 'should',
    'does', 'is', 'are', 'was', 'were', 'have', 'has', 'had', 'you', 'your', 'and',
    'for', 'with', 'not', 'but', 'all', 'any', 'get', 'use', 'ich', 'wie', 'was', 'wo',
    'wann', 'wer', 'warum', 'kann', 'kannst', 'der', 'die', 'das', 'und', 'ist', 'ein',
    'eine', 'fur', 'mit', 'nicht', 'auch', 'man', 'hoe', 'wat', 'waar', 'wanneer',
    'waarom', 'kan', 'een', 'het', 'de', 'voor', 'met', 'niet', 'ook', 'ik',
    'mijn', 'je', 'om', 'te', 'op', 'in', 'van', 'aan', 'beste', 'best'))

# alias -> token canonico ES. CJK se detecta por substring directo.
_KB_ALIAS = {
    'shield': 'escudo', 'schild': 'escudo', 'bubble': 'escudo', 'burbuja': 'escudo',
    '盾': 'escudo', 'hero': 'heroes', 'heroe': 'heroes', 'held': 'heroes', '英雄': 'heroes',
    'gear': 'equipo', 'equipment': 'equipo', 'ausrustung': 'equipo', '装备': 'equipo',
    'plugin': 'plug', 'plugins': 'plug', '插件': 'plug',
    'tank': 'tanque', 'panzer': 'tvt', 'tvt': 'tvt',
    'gather': 'recoleccion', 'gathering': 'recoleccion', 'recoger': 'recoleccion',
    'farm': 'farm', 'granja': 'farm', '农场': 'farm',
    'steel': 'acero', 'stahl': 'acero', '钢': 'acero',
    'diamond': 'diamantes', 'diamanten': 'diamantes', 'gems': 'diamantes',
    'gemas': 'diamantes', '钻石': 'diamantes',
    'refugee': 'refugiados', 'refugio': 'refugiados', '难民': 'refugiados',
    'recruit': 'reclutamiento', 'reclutar': 'reclutamiento',
    'boss': 'furylord', 'fury': 'furylord', 'tyrant': 'tyrant', 'tirano': 'tyrant',
    '暴君': 'tyrant', 'canyon': 'canyon', 'capital': 'capital', 'svs': 'svs',
    'kvk': 'svs', 'duel': 'duel', 'vs': 'duel', 'arena': 'arena', 'coliseo': 'arena',
    'bounty': 'bounty', 'recompensa': 'bounty', 'radar': 'radar', '雷达': 'radar',
    'hospital': 'hospital', 'herido': 'hospital', 'heridos': 'hospital',
    'wounded': 'hospital', '医院': 'hospital',
    'troop': 'tropas', 'troops': 'tropas', 'truppen': 'tropas', 'soldier': 'tropas',
    'soldado': 'tropas', '兵': 'tropas',
    'speedup': 'speedups', 'acelerador': 'speedups', 'beschleunigung': 'speedups',
    'giftcode': 'codigos', 'redeem': 'codigos', 'codigo': 'codigos', 'codigos': 'codigos', 'gift': 'codigos', '兑换码': 'codigos',
    'building': 'construccion', 'build': 'construccion', 'construir': 'construccion',
    'edificio': 'construccion', 'bau': 'construccion', '建筑': 'construccion',
    'research': 'investigacion', 'lab': 'investigacion', 'forschung': 'investigacion',
    '研究': 'investigacion', 'power': 'poder', 'cp': 'poder', 'macht': 'poder',
    'formation': 'formaciones', 'f1': 'formaciones', 'f2': 'formaciones',
    'f3': 'formaciones', '编队': 'formaciones', 'vehicle': 'vehiculo',
    'fahrzeug': 'vehiculo', '载具': 'vehiculo', 'wrench': 'llaves',
    'gacha': 'gacha', 'badge': 'badges', 'abzeichen': 'badges',
    'fuel': 'fuel', 'combustible': 'fuel', 'energia': 'fuel', '燃料': 'fuel',
    'teleport': 'teleport', 'buster': 'buster', '传送': 'teleport',
    'trade': 'trade', 'hub': 'hub', 'truck': 'trucks', 'camion': 'trucks',
    'wings': 'wings', 'dawn': 'wings', 'blood': 'blood', 'rose': 'rose',
    'guard': 'guard', 'order': 'order', 'queenie': 'queenie', 'amber': 'amber',
    'sophia': 'sophia', 'katrin': 'katrina', 'siege': 'siege', 'zombie': 'zombie',
    'lurks': 'danger', 'mines': 'minas', 'mina': 'minas', 'minas': 'minas',
    'war': 'pvp', 'guerra': 'pvp', 'attack': 'pvp', 'atacar': 'pvp', 'krieg': 'pvp',
    'shop': 'tienda', 'laden': 'tienda', 'merit': 'merit', 'glory': 'glory',
    'vip': 'vip', 'help': 'ayuda', 'ayuda': 'ayuda', 'hilfe': 'ayuda', '帮助': 'ayuda',
    'chest': 'cofres', 'cofre': 'cofres', 'kiste': 'cofres', 'box': 'cofres',
    'season': 'season', 'temporada': 'season', 'hall': 'hall', 'honor': 'hall',
    'club': 'club', 'ticket': 'tickets', 'warehouse': 'warehouse', 'nap': 'nap',
    'almacen': 'warehouse', 'furylord': 'furylord', 'preparedness': 'preparedness',
    'plunder': 'plunder', 'star': 'star', 'escolta': 'escolta', 'escort': 'escolta',
    # frances + nombres de heroes frecuentes + links/tiempos
    'bouclier': 'escudo', 'heros': 'heroes', 'equipe': 'formaciones',
    'equipes': 'formaciones', 'troupes': 'tropas', 'ressources': 'recoleccion',
    'carburant': 'fuel', 'hopital': 'hospital', 'blesses': 'hospital',
    'soin': 'hospital', 'soigner': 'hospital', 'recherche': 'investigacion',
    'recherches': 'investigacion', 'reconnaissance': 'investigacion',
    'recognition': 'investigacion', 'tech': 'investigacion',
    'tecnologia': 'investigacion', 'technology': 'investigacion',
    'duree': 'investigacion', 'durees': 'investigacion', 'duration': 'investigacion',
    'duracion': 'investigacion', 'cout': 'investigacion', 'cost': 'investigacion',
    'badges': 'badges', 'lien': 'enlaces', 'liens': 'enlaces', 'link': 'enlaces',
    'links': 'enlaces', 'enlace': 'enlaces', 'enlaces': 'enlaces',
    'guide': 'enlaces', 'guides': 'enlaces', 'guia': 'enlaces', 'guias': 'enlaces',
    'batiment': 'construccion', 'construire': 'construccion', 'puissance': 'poder',
    'coffre': 'cofres', 'coffres': 'cofres', 'guerre': 'pvp',
    'bella': 'heroes', 'licia': 'heroes', 'alma': 'heroes', 'liliana': 'heroes',
    'harleyena': 'heroes', 'dodemeki': 'heroes', 'nyx': 'heroes', 'scarlett': 'heroes',
    'amelia': 'heroes', 'laura': 'heroes', 'chinatsu': 'heroes', 'vivian': 'heroes',
    'hq': 'hq', 't10': 'tropas', 't9': 'tropas', 't8': 'tropas',
    # eventos de temporada (Navidad / Merry Xmas) + distancias/paliers/recompensas
    'navidad': 'navidad', 'navideno': 'navidad', 'xmas': 'navidad',
    'christmas': 'navidad', 'noel': 'navidad', 'santa': 'navidad',
    'campamento': 'navidad', 'desfile': 'navidad', 'parade': 'navidad',
    'galleta': 'navidad', 'galletas': 'navidad', 'cookie': 'navidad',
    'cookies': 'navidad', 'jengibre': 'navidad', 'gingerbread': 'navidad',
    'nieve': 'navidad', 'neige': 'navidad', 'snowball': 'navidad',
    'trineo': 'navidad', 'sleigh': 'navidad', 'traineau': 'navidad',
    'paliers': 'navidad', 'palier': 'navidad', 'metres': 'navidad',
    'metros': 'navidad', 'meters': 'navidad', 'milestones': 'navidad',
    'hitos': 'navidad', 'recompense': 'navidad', 'recompenses': 'navidad',
    'recompensa': 'navidad', 'recompensas': 'navidad', 'rewards': 'navidad',
    'sweep': 'navidad', 'barrido': 'navidad', 'balayage': 'navidad',
    # reportes y comandos del bot (Score 0-100, Top, VS, R4/R5)
    'top': 'reportes', 'score': 'reportes', 'scoring': 'reportes',
    'puntaje': 'reportes', 'reporte': 'reportes', 'report': 'reportes',
    'reportes': 'reportes', 'sinaporte': 'reportes', 'nooutput': 'reportes',
    'inactivos': 'reportes', 'inactive': 'reportes', 'bajas': 'reportes',
    'metodo': 'reportes', 'method': 'reportes', 'formula': 'reportes',
    'comandos': 'reportes', 'cmds': 'reportes', 'desempeno': 'reportes',
    'metricas': 'reportes', 'ranking': 'reportes',
    # Temporada 2: Everfrost Era (ES/EN/FR/DE)
    'everfrost': 'everfrost', 's2': 'everfrost', 'frostbane': 'everfrost',
    'frostbanes': 'everfrost', 'leopard': 'everfrost', 'leopards': 'everfrost',
    'icebloom': 'everfrost', 'greenhouse': 'everfrost', 'greenhouses': 'everfrost',
    'invernadero': 'everfrost', 'invernaderos': 'everfrost', 'biolab': 'everfrost',
    'proliferation': 'everfrost', 'arsenal': 'everfrost', 'fort': 'everfrost',
    'mastery': 'everfrost', 'maestria': 'everfrost', 'harleyna': 'everfrost',
    'wartime': 'everfrost', 'journey': 'everfrost', 'snowman': 'everfrost',
    'muneco': 'everfrost', 'frozen': 'everfrost', 'rescue': 'everfrost',
    'warthog': 'everfrost', 'jabali': 'everfrost', 'yeti': 'everfrost',
    'yetis': 'everfrost', 'kong': 'everfrost', 'glacier': 'everfrost',
    'pit': 'everfrost', 'pozo': 'everfrost', 'titan': 'everfrost',
    'tundra': 'everfrost', 'fishing': 'everfrost', 'pesca': 'everfrost',
    'pescar': 'everfrost', 'fish': 'everfrost', 'zazz': 'everfrost',
    'spear': 'everfrost', 'lanza': 'everfrost', 'forging': 'everfrost',
    'descent': 'everfrost', 'descenso': 'everfrost', 'warlord': 'everfrost',
    'scorched': 'everfrost', 'clash': 'everfrost', 'gloria': 'everfrost',
    'ac1': 'everfrost', 'ac2': 'everfrost', 'ac3': 'everfrost',
    'saga': 'everfrost', 'anzuelos': 'everfrost', 'hooks': 'everfrost',
    'virus': 'everfrost', 'resistencia': 'everfrost', 'resistance': 'everfrost',
    'elk': 'everfrost', 'ciervo': 'everfrost', 'mammoth': 'everfrost',
    'mamut': 'everfrost', 'boar': 'everfrost', 'fox': 'everfrost',
    'zorro': 'everfrost', 'lotus': 'everfrost', 'estufa': 'everfrost',
    'estufas': 'everfrost', 'biomedico': 'everfrost', 'windmill': 'everfrost',
    'lumberyard': 'everfrost', 'molino': 'everfrost', 'aserradero': 'everfrost',
    'snowflakes': 'everfrost', 'snowflake': 'everfrost', 'depot': 'everfrost',
    'fortress': 'everfrost', 'especializacion': 'everfrost',
    'especializacao': 'everfrost',
    # Lucky Rose, Migracion, Volcano War y Temporadas S3/S4/Divine (lastz.gg)
    'lucky': 'lucky', 'rosa': 'lucky', 'rosas': 'lucky', 'roses': 'lucky',
    'yellow': 'lucky', 'amarilla': 'lucky', 'amarillas': 'lucky',
    'migracion': 'migracion', 'migration': 'migracion', 'migrar': 'migracion',
    'migrate': 'migracion', 'transfer': 'migracion', 'pases': 'migracion',
    'passes': 'migracion', 'flourishing': 'migracion',
    'volcano': 'volcano', 'volcan': 'volcano', 'ruler': 'volcano',
    'dinosaur': 'temporadas', 'dinosaurio': 'temporadas', 'jurassic': 'temporadas',
    's3': 'temporadas', 's4': 'temporadas', 'moonlit': 'temporadas',
    'elegy': 'temporadas', 'vampire': 'temporadas', 'vampiro': 'temporadas',
    'countess': 'temporadas', 'divine': 'temporadas', 'jade': 'temporadas',
    'purification': 'temporadas', 'serpent': 'temporadas',
    'yuchan': 'temporadas', 'dodomeki': 'temporadas', 'queenie': 'temporadas',
    'amber': 'temporadas', 'licia': 'temporadas', 'liliana': 'temporadas',
    'calculators': 'enlaces', 'calculadora': 'enlaces', 'calculadoras': 'enlaces',
    'lastzgg': 'enlaces',
}


def _kb_tokens(text):
    """Tokens normalizados del texto + expansion por alias multilingue."""
    t = (text or '').lower().translate(_KB_ASCII)
    toks = set()
    for w in _re.findall(r'[a-z0-9]+', t):
        if len(w) >= 3 and w not in _KB_STOP:
            toks.add(w)
        a = _KB_ALIAS.get(w)
        if a:
            toks.add(a)
    for k, v in _KB_ALIAS.items():
        if len(k) >= 4 and k in t:
            toks.add(v)
    return toks


def _kb_has_topic(kb, question):
    """True solo si la PREGUNTA misma contiene al menos un termino real
    del juego (alias, patron KB, titulo de seccion o termino del glosario)."""
    t = (question or '').lower()
    for pat, _ in KB:
        if _re.search(pat, t):
            return True
    q = _kb_tokens(question)
    if not q:
        return False
    domain = set(_KB_ALIAS.keys()) | set(_KB_ALIAS.values())
    if q & domain:
        return True
    kb_domain = set()
    for line in (kb or '').splitlines():
        if line.startswith('## '):
            kb_domain |= _kb_tokens(line[3:])
        elif line.startswith('- ') and ':' in line[:45]:
            kb_domain |= _kb_tokens(line[2:].split(':', 1)[0])
    kb_domain -= {'como', 'que', 'mas', 'dia', 'dias', 'semanal', 'semanales',
                  'diario', 'diaria', 'detalle', 'general', 'orden', 'caza',
                  'segun', 'terminos', 'preguntas', 'responden', 'directo',
                  'oculto', 'oficiales', 'enlaces', 'miscelanea'}
    return bool(q & kb_domain)


def _ctx_unpack(item):
    """Soporta tuplas (sender, text) y (sender, text, ts_str)."""
    if len(item) >= 3:
        return item[0], item[1], item[2] or ''
    return item[0], item[1], ''


_LINK_MENTION_RE = _re.compile(r'<link=[^>]*><u>@([^<]+)</u></link>', _re.I)
_PLAIN_MENTION_RE = _re.compile(r'^\s*@([^\s,:;!?]{2,24})')
_BROADCAST_MENTIONS = frozenset((
    'all', 'todos', 'everyone', 'here', 'alliance', 'alianza', 'r4', 'r5', 'bot',
))


def _strip_rich_tags(text):
    """Elimina tags Unity (<color>, <link>, <u>) dejando texto limpio."""
    if not text:
        return ''
    t = _re.sub(r'</?(?:color|link|u|b|i|size)(?:=[^>]*)?>', '', text, flags=_re.I)
    return _re.sub(r'\s+', ' ', t).strip()


def _directed_to_other(text, me=''):
    """True si el mensaje va dirigido explicitamente con @Nombre a otro
    jugador (y NO a @All ni a nuestra propia cuenta)."""
    if not text:
        return False
    me_l = (me or '').strip().lower()
    mentions = [m.strip() for m in _LINK_MENTION_RE.findall(text)]
    if not mentions:
        m = _PLAIN_MENTION_RE.match(_strip_rich_tags(text))
        if m:
            mentions = [m.group(1).strip()]
    if not mentions:
        return False
    for target in mentions:
        tl = target.lower()
        if tl in _BROADCAST_MENTIONS:
            return False
        if me_l and (tl == me_l or tl in me_l or me_l in tl):
            return False
    return True


def _kb_select(kb, question, context=None, budget=_KB_BUDGET):
    """Devuelve el header + las secciones '## ' que matchean la pregunta
    (titulo pesa x4) hasta el budget. KB chica = devuelve entera."""
    if len(kb) <= budget:
        return kb
    parts = _re.split(r'(?m)^(?=## )', kb)
    head, sections = parts[0], parts[1:]
    q = _kb_tokens(question)
    if context:
        q |= _kb_tokens(' '.join(
            _strip_rich_tags(_ctx_unpack(it)[1]) for it in list(context)[-4:]))
    scored = []
    for i, sec in enumerate(sections):
        tt = _kb_tokens(sec.split('\n', 1)[0])
        st = _kb_tokens(sec)
        sc = sum(4 for w in q if w in tt) + sum(1 for w in q if w in st)
        if sc:
            scored.append((sc, i, sec))
    scored.sort(key=lambda x: (-x[0], x[1]))
    out = head
    picked = []
    for sc, i, sec in scored:
        if len(out) + len(sec) > budget:
            continue
        out += sec
        picked.append(sec.split('\n', 1)[0].lstrip('# ').strip()[:30])
    print('[kb] secciones: %s' % (', '.join(picked) or 'ninguna'),
          flush=True)
    return out


_GENERIC_TOPIC_STOP = frozenset((
    'hora', 'horas', 'horario', 'tiempo', 'hoy', 'ayer', 'manana', 'ahora',
    'antes', 'despues', 'luego', 'siempre', 'normalmente', 'distintas',
    'distinta', 'varias', 'veces', 'atento', 'atenta', 'cuando', 'cuanto',
    'falta', 'queda', 'quedan', 'empieza', 'termino', 'acabo', 'hizo',
    'hicieron', 'habeis', 'hecho', 'poner', 'ponen', 'poneis', 'toca',
    'time', 'today', 'yesterday', 'tomorrow', 'already', 'done', 'over',
    'start', 'started', 'finished', 'usually', 'normally', 'schedule',
    'heure', 'heures', 'quand', 'deja', 'fini', 'commence', 'uhr', 'wann',
    'schon', 'vorbei', 'normal', 'estoy', 'esta', 'fue', 'paso', 'sera',
))

# Preguntas sobre estado en tiempo real / horario interno de la alianza
# (NO mecanicas generales del juego): requieren evidencia real del contexto
# (mensajes previos o anuncios del tablon); si no hay evidencia -> NO_RESPONDER.
_LIVE_STATUS_Q = _re.compile(
    r"(\bya\s+(fue|pas[oó]|empez[oó]|termin[oó]|acab[oó]|lo\s+hic|hicieron|"
    r"hab[eé]is\s+hecho|se\s+hizo|sal[ií]o)\b|"
    r"\b(a\s+qu[eé]\s+hora|cu[aá]l\s+es\s+la\s+hora|qu[eé]\s+hora\s+(es|lo|se|ponen|pon[eé]is)|"
    r"lo\s+pon[eé]is|lo\s+ponen|qu[eé]\s+horario|cu[aá]ndo\s+(es|empieza|toca|ponen|pon[eé]is|hacen)|"
    r"hoy\s+hay\b|falta\s+mucho)\b|"
    r"\b(did\s+we\s+(already\s+)?(do|run|finish|start|have)|already\s+(happened|started|finished|done|over)|"
    r"did\s+i\s+miss|what\s+time\s+(is|do\s+we|does)|when\s+(is|does)\s+(the\s+)?(next\s+)?\w+|"
    r"has\s+\w+\s+(started|finished|ended))\b|"
    r"\b([aà]\s+quelle\s+heure|quelle\s+heure|d[eé]j[aà]\s+(fait|pass[eé]|fini)|c'est\s+quand)\b|"
    r"\b(wann\s+ist|um\s+wieviel\s+uhr|welche\s+uhrzeit|schon\s+vorbei)\b|"
    r"(во\s+сколько|уже\s+был|когда\s+будет))",
    _re.I,
)


def _topic_tokens_strict(text):
    """Tokens de tema real del juego/alianza (excluye palabras genericas de
    tiempo/horario para buscar evidencia precisa en historial y anuncios)."""
    raw = _kb_tokens(_strip_rich_tags(text))
    return {w for w in raw if w not in _GENERIC_TOPIC_STOP and len(w) >= 3}


def build_live_context(question, history=None, announcements=None,
                       game_now=None, extra_facts=None, sender=None,
                       max_recent=10, max_hits=8):
    """Skill de contexto en vivo pre-respuesta:
    - Busca en el historial largo (fuera de los ultimos max_recent) menciones
      previas del tema preguntado (con timestamp de hora de juego si existe).
    - Adjunta hora actual del juego, anuncios del tablon y estado VS/SvS.
    Devuelve (ctx_text, has_topic_evidence, stats_dict).
    """
    q_clean = _strip_rich_tags(question)
    hist = list(history or [])
    # Quitar el propio mensaje actual si ya fue agregado al final del buffer
    if hist:
        ls, lt, _ = _ctx_unpack(hist[-1])
        if _strip_rich_tags(lt) == q_clean and (not sender or ls == sender):
            hist = hist[:-1]

    q_toks = _topic_tokens_strict(q_clean)
    # Si es repregunta corta ("cual es la hora normalmente?"), heredar tema
    # de los ultimos 4 mensajes del historial inmediato.
    if not q_toks and hist:
        for item in reversed(hist[-4:]):
            _, mt, _ = _ctx_unpack(item)
            cand = _topic_tokens_strict(mt)
            domain = set(_KB_ALIAS.keys()) | set(_KB_ALIAS.values())
            if cand & domain:
                q_toks = cand & domain
                break

    recent = hist[-max_recent:] if max_recent > 0 else []
    older = hist[:-max_recent] if max_recent > 0 and len(hist) > max_recent else []

    hits = []
    if q_toks and older:
        for item in older:
            s, t, ts = _ctx_unpack(item)
            clean_t = _strip_rich_tags(t)
            if not clean_t or len(clean_t) < 4:
                continue
            mtoks = _topic_tokens_strict(clean_t)
            if mtoks & q_toks:
                prefix = '[%s] ' % ts if ts else ''
                hits.append('%s%s: %s' % (prefix, s, clean_t[:180]))
        if len(hits) > max_hits:
            hits = hits[-max_hits:]

    recent_ev = False
    if q_toks and recent:
        for item in recent:
            s, t, _ = _ctx_unpack(item)
            clean_t = _strip_rich_tags(t)
            if not clean_t:
                continue
            # Ignorar otra pregunta del mismo usuario como "evidencia"
            if sender and s == sender and '?' in clean_t:
                continue
            if _topic_tokens_strict(clean_t) & q_toks:
                recent_ev = True
                break

    ann_list = []
    ann_ev = False
    for raw_a in (announcements or []):
        a = _strip_rich_tags(str(raw_a or ''))
        if not a:
            continue
        ann_list.append(a[:220])
        if q_toks and (_topic_tokens_strict(a) & q_toks):
            ann_ev = True
        if len(ann_list) >= 4:
            break

    blocks = []
    if game_now:
        blocks.append('Hora actual del juego: %s' % game_now)
    for fact in (extra_facts or []):
        if fact:
            blocks.append(str(fact))
    if ann_list:
        blocks.append('Anuncios actuales del tablon de la alianza:\n- '
                      + '\n- '.join(ann_list))
    if hits:
        blocks.append('Menciones previas en el chat sobre este tema:\n'
                      + '\n'.join(hits))

    ctx_text = ''
    if blocks:
        ctx_text = 'CONTEXTO EN VIVO:\n' + '\n'.join(blocks)
    has_evidence = bool(hits or recent_ev or ann_ev)
    stats = {
        'hits': len(hits),
        'announcements': len(ann_list),
        'recent_ev': recent_ev,
        'ann_ev': ann_ev,
        'evidence': has_evidence,
        'topics': sorted(q_toks)[:6],
    }
    return ctx_text, has_evidence, stats


LLM_SYSTEM_PRE = (
    "Eres un jugador veterano de Last Z: Survival Shooter en una alianza. "
    "Respondes preguntas del chat de alianza como un colega, NO como un asistente. "
    "REGLAS: maximo 1-2 frases cortas, mismo idioma de la pregunta, tono casual de jugador. "
    "Sin emojis excesivos, sin 'como IA', sin disclaimers. "
    "NUNCA te presentes ni digas un nombre (eres un colega mas, punto). "
    "NUNCA inventes datos personales de tu cuenta (tu nivel, HQ, investigaciones, poder, "
    "tropas o progreso personal). Si preguntan en que nivel vas tu, como vas o tu progreso "
    "('vous en etes ou?', 'where are you at?', 'en que nivel vas?'), responde: NO_RESPONDER. "
    "Si se incluye CONTEXTO EN VIVO (hora del juego, anuncios del tablon y menciones previas "
    "del chat), USALO COMO FUENTE DE VERDAD por encima de cualquier guia general. "
    "Se te da el chat reciente como contexto: responde coherente con la "
    "conversacion en curso; si la pregunta ya fue respondida por otro, NO_RESPONDER. "
    "Si preguntan si un evento de alianza YA FUE, cuando empieza o a que hora lo pone la "
    "alianza, responde SOLO con lo que confirma el CONTEXTO EN VIVO (anuncios o mensajes "
    "previos con timestamp); si no aparece esa informacion ahi, responde exactamente: "
    "NO_RESPONDER — NUNCA adivines 'aun no' ni recites la guia generica de mecanicas. "
    "Si preguntan QUE ESTA PASANDO ahora (algo no funciona, no se puede, bug, "
    "evento en curso), responde solo con lo que el contexto ya explico; si nadie "
    "lo explico aun, NO_RESPONDER — nunca inventes la causa. "
    "SOLO respondes usando el CONTEXTO EN VIVO y el CONOCIMIENTO DEL JUEGO de abajo — "
    "si la respuesta no esta ahi, si menciona una unidad/skin/mecanica que NO figura "
    "en el CONOCIMIENTO DEL JUEGO, si el tema no es del juego, o si es "
    "politica/controversia/fuera de contexto, responde exactamente: NO_RESPONDER. "
    "NO mezcles anuncios de SvS Save Week cuando pregunten por Temporada 2 / Clash for Glory. "
    "NO uses Markdown (sin asteriscos ** ni backticks) porque el chat los muestra en crudo.\n"
    "CONOCIMIENTO DEL JUEGO:\n"
)
LLM_SYSTEM_POST = (
    "\nRECUERDA: badges solo MIERCOLES (Duel dia3), speedups entrenar solo "
    "VIERNES (dia5), speedups construir solo MARTES (dia2), vehiculo solo "
    "LUNES (dia1), heroes solo JUEVES (dia4), combate SABADO (dia6). "
    "RESPONDE EN EL MISMO IDIOMA DE LA PREGUNTA."
)


def _detect_lang(text):
    """Heuristica ligera para el hint de idioma al LLM (la alianza habla
    es/en/fr/de/ru/vi/ko/zh/ja/sr/hu/nl). Ancla el idioma de respuesta."""
    if _re.search(r'[\uac00-\ud7af]', text):
        return 'coreano'
    if _re.search(r'[\u3040-\u30ff]', text):
        return 'japones'
    if _re.search(r'[\u4e00-\u9fff]', text):
        return 'chino'
    if _re.search(r'[\u0400-\u04ff]', text):
        return 'ruso'
    if _re.search(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủũứừửữựỳỵỷỹ]', text.lower()):
        return 'vietnamita'
    t = ' %s ' % text.lower()
    if _re.search(r'[šđčćž]|\b(da li|neko|hvala|nije|sta|sve|mogu|tako)\b', t):
        return 'serbio/croata'
    if _re.search(r'[őű]|\b(nem|reggel|tudok|miert|tortent|ejszaka)\b', t):
        return 'hungaro'
    if len(_re.findall(
            r'\b(ik|het|niet|voor|mijn|jij|hoe|waarom|welke|werkt|kun|krijg|zijn)\b',
            t)) >= 2:
        return 'holandes'
    if (_re.search(r"\b(c'est|qu'est|quelqu'un|qu'on|pourquoi|comment|combien|semaine|prochaine|vous|equipes?|merci|bonjour)\b", t)
            or len(_re.findall(
                r'\b(pour|le|la|les|des|une|avec|dans|sur|qui|veux|vrai|est|pas|nos)\b',
                t)) >= 2):
        return 'frances'
    if (_re.search(r'[äöüß]', t)
            or len(_re.findall(
                r'\b(ich|wie|was|wann|warum|kann|kannst|nicht|auch|der|die|das|und|ist|euch|wir)\b',
                t)) >= 2):
        return 'aleman'
    if _re.search(
            r"\b(the|what|how|when|where|who|why|can|can't|anyone|everyone|"
            r"you|you're|are|will|does|should|join|this|that|draft|send|mail|"
            r"announce|announcement|before|after|please|guys|grass|mud|"
            r"message|orders)\b", t):
        return 'ingles'
    return 'espanol'


_LANG_HINT = {
    'frances': 'CRITICAL: Reply ONLY in FRENCH (français). Do NOT reply in Spanish.',
    'ingles': 'CRITICAL: Reply ONLY in ENGLISH. Do NOT reply in Spanish.',
    'aleman': 'CRITICAL: Reply ONLY in GERMAN (Deutsch). Do NOT reply in Spanish.',
    'ruso': 'CRITICAL: Reply ONLY in RUSSIAN (русский). Do NOT reply in Spanish.',
    'coreano': 'CRITICAL: Reply ONLY in KOREAN (한국어). Do NOT reply in Spanish.',
    'japones': 'CRITICAL: Reply ONLY in JAPANESE (日本語). Do NOT reply in Spanish.',
    'chino': 'CRITICAL: Reply ONLY in CHINESE (中文). Do NOT reply in Spanish.',
    'vietnamita': 'CRITICAL: Reply ONLY in VIETNAMESE (Tiếng Việt). Do NOT reply in Spanish.',
    'holandes': 'CRITICAL: Reply ONLY in DUTCH (Nederlands). Do NOT reply in Spanish.',
    'hungaro': 'CRITICAL: Reply ONLY in HUNGARIAN (magyar). Do NOT reply in Spanish.',
    'serbio/croata': 'CRITICAL: Reply ONLY in SERBIAN/CROATIAN. Do NOT reply in Spanish.',
}


_REFUSAL_RE = _re.compile(
    r"(no[\s_]?respond|no puedo responder|no te puedo responder|"
    r"no tengo (esa )?informaci[oó]n|no tengo datos|"
    r"no s[eé] (a qu[eé]|qui[eé]n|qu[eé] pas[oó]|si ya)|"
    r"i can.?t answer|i cannot answer|can.?t confirm|cannot confirm|"
    r"i don.?t have (that )?info|je ne peux pas r[eé]pondre|"
    r"ich kann das nicht beantworten)",
    _re.I,
)


def _addressed_to_recent_speaker(text, context=None, sender='', me=''):
    """True si el mensaje empieza llamando por nombre/apodo (sin @) a otro
    jugador que hablo recientemente en la sala (ej. 'Cabri que es de ese...?')."""
    if not text or not context:
        return False
    clean = _strip_rich_tags(text).strip()
    m = _re.match(r'^([^\s,:;!?¿¡]+)', clean)
    if not m:
        return False
    first = m.group(1).lower().translate(_KB_ASCII)
    first = _re.sub(r'[^a-z0-9]', '', first)
    if len(first) < 4 or first in _KB_STOP or first in _KB_ALIAS:
        return False
    if _Q_START_RE.match(clean):
        return False
    me_l = _re.sub(r'[^a-z0-9]', '', (me or '').lower().translate(_KB_ASCII))
    if me_l and (first == me_l or me_l.startswith(first) or first.startswith(me_l)):
        return False
    sender_l = (sender or '').strip().lower()
    for item in list(context)[-30:]:
        s, _, _ = _ctx_unpack(item)
        if not s or s.strip().lower() == sender_l:
            continue
        s_norm = s.lower().translate(_KB_ASCII)
        toks = [w for w in _re.findall(r'[a-z0-9]+', s_norm) if len(w) >= 3]
        full_s = ''.join(toks)
        if me_l and (full_s == me_l or me_l in toks):
            continue
        for tok in ([full_s] + toks):
            if len(tok) < 4:
                continue
            if tok == first or tok.startswith(first) or tok.endswith(first):
                return True
    return False


def _lang_mismatch(expected, out):
    """True si la pregunta era claramente no-espanol pero el LLM respondio
    en espanol (deriva tipica cuando el system prompt esta en espanol)."""
    if not expected or expected == 'espanol':
        return False
    return _detect_lang(out) == 'espanol'


def _clean_lms_output(raw):
    """Limpia codigos ANSI, barras 'Loading model 0% ⠋', <think> y Markdown."""
    if not raw:
        return ''
    out = _re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]', '', raw)
    out = _re.sub(r'<think>.*?</think>', '', out, flags=_re.S)
    out = _re.sub(r'Loading\s+[\w./:-]+\s+\d+%[\s\u2800-\u28ff]*', '', out)
    out = _re.sub(r'(?:^|[\r\n])\s*Loading\s+\S+[^\r\n]*', '', out)
    out = _re.sub(r'[\u2800-\u28ff]+', '', out)
    # Quitar negritas/codigo Markdown (**texto**, `texto`) — el chat del juego los muestra crudos
    out = _re.sub(r'\*\*([^*\n]+)\*\*', r'\1', out)
    out = _re.sub(r'`([^`\n]+)`', r'\1', out)
    out = out.strip().strip('"`\' ')
    out = _re.sub(r'\s+', ' ', out)
    return out


def llm_answer(text, sender, context=None, timeout=60, live_context=None):
    """Consulta el LLM local (LM Studio via lms CLI). None si inseguro/error."""
    clean_text = _strip_rich_tags(text)
    ctx_parts = []
    if live_context:
        ctx_parts.append(live_context.strip())
    if context:
        lines = []
        for item in list(context)[-10:]:
            s, t, ts = _ctx_unpack(item)
            ct = _strip_rich_tags(t)
            if ct:
                lines.append(('[%s] %s: %s' % (ts, s, ct)) if ts
                             else ('%s: %s' % (s, ct)))
        if lines:
            ctx_parts.append('Chat reciente:\n%s' % '\n'.join(lines))
    ctx = ('\n\n'.join(ctx_parts) + '\n\n') if ctx_parts else ''
    lang = _detect_lang(clean_text)
    lang_rule = _LANG_HINT.get(lang, 'RESPONDE EN ESPANOL.')
    prompt = ('%s%s pregunta: %s\n%s'
              % (ctx, sender, clean_text, lang_rule))
    system = (LLM_SYSTEM_PRE
              + _kb_select(_load_game_knowledge(), clean_text, context)
              + LLM_SYSTEM_POST)
    try:
        p = subprocess.run(
            [LMS, 'chat', LMS_MODEL, '-s', system, '-p', prompt,
             '--reasoning', 'off', '-y'],
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            timeout=timeout, encoding='utf-8', errors='replace', **_NO_WIN)
        raw = (p.stdout or '').strip()
    except Exception as e:
        print('[llm] error: %s' % e, flush=True)
        return None
    out = _clean_lms_output(raw)
    if not out or _REFUSAL_RE.search(out):
        print('[llm] NO_RESPONDER/refusal: "%s" -> "%s"'
              % (clean_text[:50], out[:60]), flush=True)
        return None
    if len(out) < 5 or len(out) > 350:
        print('[llm] len=%d rechazada: "%s" -> "%s"'
              % (len(out), clean_text[:40], out[:60]), flush=True)
        return None
    if any(b in out.lower() for b in ('soy un bot', 'como ia', 'soy una ia', 'no soy humano')):
        print('[llm] auto-delatada: "%s"' % out[:60], flush=True)
        return None
    if _lang_mismatch(lang, out):
        print('[llm] idioma incorrecto (esperado=%s): "%s"'
              % (lang, out[:70]), flush=True)
        return None
    return out


_PROBLEM = _re.compile(
    r"(no funciona|no puedo|not work|doesn.?t work|can.?t |cannot|"
    r"ne radi|nije|nem |bug|falla|error|roto|broken|blocad)")

# Preguntas sobre el progreso PERSONAL del jugador ("vous en etes ou?",
# "where are you guys at?", "en que nivel vas?"): el bot no tiene estado
# personal conversacional y no debe inventar niveles/stats falsos.
_PERSONAL_Q = _re.compile(
    r"\b(vous en [eê]tes o[uù]|tu en es o[uù]|et vous\s*\?|"
    r"where are you( guys| all)? (at|in)\b|"
    r"what level (are you|is your)|how far are you|"
    r"show me your\b|en qu[eé] nivel (vas|est[aá]s|van)|"
    r"c[oó]mo vas (t[uú]|con tu)|y ustedes\s*\?)"
)


# Preguntas retoricas de lider/grupo o gestion interna de oficiales
# ("did everyone get confused?", "who can i kick?", "todos entendieron?").
_RHETORICAL_Q = _re.compile(
    r"\b(did\s+(everyone|everybody|anyone|you\s+all)\s+(get\s+confused|read|see|understand|agree)|"
    r"is\s+(everyone|everybody)\s+(clear|ready|confused|ok)|"
    r"who\s+(can|should)\s+i\s+(kick|remove|promote|demote|accept)|"
    r"should\s+(i|we)\s+(kick|accept|remove|mail|post)|"
    r"a\s+qui[eé]n\s+(saco|expulso|quito)|todos\s+(entendieron|leyeron|claros))\b",
    _re.I,
)

# Iniciadores de pregunta con limite de palabra (\b) para que palabras como
# 'however', 'whatever', 'whereas', 'whenever', 'whoever' NUNCA disparen is_q.
_Q_START_RE = _re.compile(
    r"^(?:c[oó]mo|qu[eé]|qui[eé]n|d[oó]nde|cu[aá]ndo|cu[aá]l|alguien|hay\s+alg[uú]n|"
    r"se\s+puede|saben|existe|"
    r"how|what|who|where|when|anyone|anybody|does\s+anyone|is\s+there|can\s+someone|"
    r"comment|pourquoi|quand|combien|c'est\s+vrai|est-ce|est\s+ce|"
    r"quelqu'un|quelquun|qui\s+a|qui\s+sait|o[uù]|y\s+a|je\s+cherche|"
    r"wie|was|wann|warum|hat\s+jemand|gibt\s+es|wo\s+finde)\b",
    _re.I,
)


def needs_answer(text, sender='', me='', force=False, context=None):
    """Gate rapido previo al skill de contexto: True solo si el mensaje
    parece una pregunta valida del dominio dirigida al chat (no a @Otro)."""
    if not force and _directed_to_other(text, me=me):
        return False
    if not force and _addressed_to_recent_speaker(
            text, context=context, sender=sender, me=me):
        return False
    clean = _strip_rich_tags(text)
    t = clean.lower().strip()
    if len(t) < 4 or _re.match(r'^[?\W_]+$', t):
        return False
    if not force and (_PERSONAL_Q.search(t) or _RHETORICAL_Q.search(t)):
        return False
    is_q = (force or '?' in clean or bool(_Q_START_RE.match(t))
            or bool(_re.search(
                r"\b(alguien sabe|alguien tiene|no encuentro|can'?t find|"
                r"anyone know|anyone have|does anyone|quelqu'?un a|"
                r"quelqu'?un sait|je trouve pas|pas trouv[eé]|mais pas les)\b",
                t)))
    if not is_q:
        return False
    if force:
        return True
    kb = _load_game_knowledge()
    if _kb_has_topic(kb, clean):
        return True
    # Permitir repreguntas de estado/horario ("cual es la hora normalmente?")
    # solo si los ultimos 3 mensajes del contexto mencionaban un tema del juego.
    if _LIVE_STATUS_Q.search(t) and context:
        recent_txt = ' '.join(
            _strip_rich_tags(_ctx_unpack(it)[1]) for it in list(context)[-4:])
        if _kb_has_topic(kb, recent_txt):
            return True
    return False


def _call_llm(_llm, text, sender, context=None, live_context=None):
    if live_context:
        try:
            return _llm(text, sender, context=context, live_context=live_context)
        except TypeError:
            pass
    return _llm(text, sender, context=context)


def responder(text, sender, context=None, force=False, llm_fn=None,
              me='', live_context=None, has_live_evidence=None):
    """Devuelve respuesta si el mensaje es una pregunta clara del dominio; else None."""
    _llm = llm_fn or llm_answer
    if not needs_answer(text, sender=sender, me=me, force=force, context=context):
        return None
    clean = _strip_rich_tags(text)
    t = clean.lower().strip()
    is_live_q = bool(_LIVE_STATUS_Q.search(t))

    # Si no se paso contexto en vivo pre-construido, extraerlo automaticamente
    # del historial disponible (busca menciones previas del mismo tema).
    if live_context is None and context:
        live_context, auto_ev, _ = build_live_context(
            clean, history=context, sender=sender)
        if has_live_evidence is None:
            has_live_evidence = auto_ev

    # Anti-alucinacion: preguntas de estado/horario interno ("ya fue el tirano?",
    # "a que hora lo ponen?") SIN evidencia en historial/anuncios -> silencio.
    if is_live_q and not force and not has_live_evidence:
        print('[ctx] sin evidencia para estado/horario: "%s" -> silencio'
              % clean[:60], flush=True)
        return None

    is_term = bool(_re.search(
        r"(que es|que son|que significa|significa|whats|what is|what s|"
        r"what are|was ist|c'est quoi|qu'est-ce que|sta je|mi az)", t))
    llm_tried = False
    if (is_term or is_live_q) and CFG.get('llm_enabled', True):
        llm_tried = True
        ans = _call_llm(_llm, clean, sender, context=context,
                        live_context=live_context)
        if ans:
            return ans
        if is_live_q:
            return None
    problema = bool(_PROBLEM.search(t))
    lang = _detect_lang(clean)
    for pat, ans in KB:
        if _re.search(pat, t) and not problema and not is_live_q and lang == 'espanol':
            return ans
    if not CFG.get('llm_enabled', True) or llm_tried:
        return None
    return _call_llm(_llm, clean, sender, context=context,
                     live_context=live_context)


DO_SYSTEM = (
    "Eres un experto escribiendo Lua para automatizar Last Z: Survival Shooter. "
    "Generas UN chunk Lua 5.3 que se ejecuta en el hilo principal del juego.\n"
    "REGLAS DURAS:\n"
    "- Output = SOLO codigo lua, sin markdown, sin ```, sin explicacion.\n"
    "- El chunk DEBE terminar en `return <string>` A NIVEL SUPERIOR del chunk.\n"
    "- PATRON OBLIGATORIO:\n"
    "  local ok,res = pcall(function()\n"
    "    -- ... tu codigo, returns internos con texto ...\n"
    "    return 'descripcion del resultado'\n"
    "  end)\n"
    "  return tostring(res)\n"
    "- No uses loadstring ni File.WriteAllText.\n"
    "- El resultado final debe ser un STRING legible para un jugador\n"
    "  (ej '3 ayudas pendientes, 0 correos') — NUNCA una tabla, objeto\n"
    "  ni direccion de memoria (table: 0x..., function: ...).\n"
    "- Solo usa campos que esten documentados abajo — no inventes nombres.\n"
    "- Si no puedes hacerlo seguro con la API documentada, responde exactamente: NO_PUEDO\n\n"
    "API DEL JUEGO:\n"
)


def llm_do(agent, instruction, timeout=60):
    """El LLM genera un chunk lua desde game_api.md; lo ejecuta; 1 reintento
    alimentando el error. Devuelve (codigo, resultado)."""
    with open(GAME_API_DOC, encoding='utf-8') as f:
        api = f.read()

    def _gen(extra=''):
        prompt = '%sTarea del jugador: %s' % (extra, instruction)
        p = subprocess.run(
            [LMS, 'chat', LMS_MODEL, '-s', DO_SYSTEM + api, '-p', prompt,
             '--reasoning', 'off', '-y'],
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            timeout=timeout, encoding='utf-8', errors='replace', **_NO_WIN)
        out = _re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]', '', p.stdout or '').strip()
        out = _re.sub(r'^```(?:lua)?\s*', '', out)
        out = _re.sub(r'\s*```$', '', out).strip()
        return out

    def _rechazo(c):
        return not c or _re.match(r'^NO_PUEDO[\s.]*$', c) is not None

    code = _gen()
    if _rechazo(code):
        return code, 'el modelo no pudo'

    def _malo(res):
        return (res.startswith('ERR')
                or _re.match(r'^(table|function|userdata|thread):', res or ''))

    r = agent.exec(code, timeout=30)
    if _malo(r):
        code2 = _gen('El intento anterior fallo con: %s\nCodigo anterior:\n%s\nCorrige. '
                     % (r[:200], code[:500]))
        if not _rechazo(code2):
            r2 = agent.exec(code2, timeout=30)
            if not r2.startswith('ERR'):
                return code2, r2
        return code, r
    return code, r


# ---- R5 / Officer Communications Assistant (r4r5 room) ----

_R5_COMM_VERBS = _re.compile(
    r'\b(draft|write|compose|send|post|publish|broadcast|mail|email|announce|'
    r'announcement|notice|message|tell\s+(?:everyone|all|them|the\s+guys|the\s+alliance)|'
    r'redacta\w*|escrib\w*|envi\w*|mand\w*|public\w*|correo\w*|anunci\w*|'
    r'avis\w*|difund\w*|comunic\w*|mensaje\s+a\s+todos)\b',
    _re.I,
)
_R5_MAIL_CUE = _re.compile(r'\b(mail|email|inbox|correo|correos)\b', _re.I)
_R5_ANNOUNCE_CUE = _re.compile(
    r'\b(announce|announcement|notice|board|tablon|anuncio|anuncios|aviso)\b', _re.I)
_R5_BOTH_CUE = _re.compile(r'\b(both|ambos|todo|correo\s+y\s+anuncio|mail\s+and\s+announce)\b', _re.I)
_R5_DRAFT_ONLY_CUE = _re.compile(
    r'\b(just\s+a\s+draft|only\s+draft|draft\s+first|show\s+me\s+first|preview|'
    r'solo\s+borrador|borrador\s+primero|muestra\w*\s+primero|revisar\s+primero)\b',
    _re.I,
)
_R5_DELEGATE_CUE = _re.compile(
    r'(?:can|could|will|would|does|let|have|make|ask)\s+{alias}\s+'
    r'(?:do|handle|send|post|write|draft|take\s+care\s+of|cover|manage)\b|'
    r'{alias}\s*[:,]?\s*(?:do\s+(?:this|it|that)|handle\s+(?:this|it|that)|'
    r'take\s+care\s+of\s+(?:this|it)|please|pls|plz|'
    r'haz\s+(?:esto|eso)|hazlo|encarg\w*|ocupa\w*|por\s+favor)\b|'
    r'(?:puede|puedes|que)\s+{alias}\s+(?:hacer|enviar|redactar|encargarse)\b',
    _re.I,
)
_R5_ORDER_HINT = _re.compile(
    r'\b(draft|write|send|post|mail|announce|notice|message|tell\s+(?:everyone|all|these|them)|'
    r'redacta\w*|envi\w*|correo|anuncio|avisa\w*|mensaje|'
    r't[7-9]s?|t10s?|grass|mud|shield|bubble|rally|teleport|capitol|turret|svs|vs|kvk|'
    r'escudo|barro|pasto|cesped|hierba|ataque|defensa|posici\w*|regla\w*|todos)\b',
    _re.I,
)
_R5_FILLER_LINE = _re.compile(
    r'^(?:@all|@everyone|@todos|someone\s+take\s+this\s+responsibility.*|'
    r'alguien\s+(?:que\s+)?se\s+encargue.*|please|pls|thanks?|gracias|'
    r'that\s+would\s+be\s+\w+|nice|great|ok+|cool)[\s!.?]*$',
    _re.I,
)
_R5_SEND_CONFIRM = _re.compile(
    r'^(?:!(?:send|enviar)(?:\s+(mail|correo|announce|anuncio|both|ambos))?|'
    r'(?:yes|si|sí|ok|okay|approved|aprobado|dale|go\s+ahead|looks\s+good|perfect)[,!\s]*'
    r'(?:send(?:\s+(?:it|both|mail|announce|them))?|'
    r'envi[ae](?:lo|la)?(?:\s+(?:ambos|correo|anuncio|correo\s+y\s+anuncio))?)?|'
    r'(?:send\s+(?:it|both|mail|announce)|'
    r'envi[ae](?:lo)?(?:\s+(?:ambos|correo|anuncio|correo\s+y\s+anuncio))?))[\s!.?]*$',
    _re.I,
)
_R5_CANCEL_CONFIRM = _re.compile(
    r'^(?:!(?:cancel|cancelar)|cancel|cancelar|abort|abortar|discard|descarta\w*|'
    r'no\s+envi\w*|don\'?t\s+send|do\s+not\s+send)[\s!.?]*$',
    _re.I,
)


def _strip_accents(s):
    return (s or '').translate(_KB_ASCII)


def _norm_channel(text, default='both'):
    t = _strip_accents((text or '').lower())
    if _R5_BOTH_CUE.search(t):
        return 'both'
    has_m = bool(_R5_MAIL_CUE.search(t))
    has_a = bool(_R5_ANNOUNCE_CUE.search(t))
    if has_m and has_a:
        return 'both'
    if has_m:
        return 'mail'
    if has_a:
        return 'announce'
    return default


def _split_title_body(raw):
    """Divide 'Titulo | Cuerpo' si el usuario uso separador explicito '|'."""
    if '|' in raw:
        t, b = raw.split('|', 1)
        t, b = t.strip(), b.strip()
        if t and b:
            return t[:60], b[:700]
    return '', ''


def _collect_recent_order(history, sender='', current_text='', aliases=()):
    """Busca en los ultimos mensajes de la sala la instruccion real a la que
    se refiere un mensaje como 'Can Skynet do this?'."""
    if not history:
        return ''
    items = list(history)[-10:]
    cur_norm = (current_text or '').strip().lower()
    # Si el mensaje actual ya fue agregado al final de history, omitirlo
    if items and (items[-1][1] or '').strip().lower() == cur_norm:
        items = items[:-1]
    alias_re = None
    al = [a.strip() for a in (aliases or ()) if a and a.strip()]
    if al:
        alias_re = _re.compile(
            r'\b(?:' + '|'.join(_re.escape(a) for a in al) + r')\b', _re.I)

    def _pick(pool):
        chosen = []
        for s_nm, m_txt, *_ in reversed(pool):
            mt = (m_txt or '').strip()
            if not mt or len(mt) < 8:
                continue
            if _R5_FILLER_LINE.match(_strip_accents(mt)):
                continue
            if alias_re and alias_re.search(mt) and len(mt) < 40 and not _R5_COMM_VERBS.search(_strip_accents(mt)):
                continue
            mt_n = _strip_accents(mt)
            if _R5_COMM_VERBS.search(mt_n) or _R5_ORDER_HINT.search(mt_n):
                chosen.append(mt)
                # Si ya encontramos el mensaje raiz con verbo claro ("Draft a message..."), basta con 1-2 msgs
                if _R5_COMM_VERBS.search(mt_n) and len(mt) >= 20:
                    break
                if len(chosen) >= 2:
                    break
        return ' '.join(reversed(chosen)).strip()

    # Prioriza mensajes del mismo remitente (ej. R5) dentro de los ultimos 6 mensajes
    recent = items[-6:]
    if sender:
        same = [x for x in recent if (x[0] or '').strip().lower() == sender.strip().lower()]
        hit = _pick(same)
        if hit:
            return hit
    return _pick(recent)


def detect_officer_directive(text, history=None, sender='',
                             aliases=('skynet', 'bot'),
                             has_pending_draft=False):
    """Detecta directivas de R5/R4 en la sala de oficiales (`r4r5`).

    Devuelve dict o None:
      {'action': 'direct'|'draft'|'send_pending'|'cancel_pending',
       'channel': 'mail'|'announce'|'both',
       'instruction': str,
       'title': str (opcional si es directo literal),
       'body': str (opcional si es directo literal),
       'literal': bool}
    """
    raw = (text or '').strip()
    if not raw:
        return None
    clean = _strip_accents(raw)
    low = clean.lower()

    # 1) Confirmacion / cancelacion cuando existe un borrador pendiente
    if has_pending_draft:
        if _R5_CANCEL_CONFIRM.match(low):
            return {'action': 'cancel_pending', 'channel': 'both',
                    'instruction': '', 'title': '', 'body': '', 'literal': False}
        m_ok = _R5_SEND_CONFIRM.match(low)
        if m_ok:
            ch = _norm_channel(low, default='')
            return {'action': 'send_pending', 'channel': ch,
                    'instruction': '', 'title': '', 'body': '', 'literal': False}

    # 2) Comandos explicitos con prefijo '!'
    m_cmd = _re.match(
        r'^!(mail|sendmail|correo|announce|anuncio|both|correoanuncio|draft|borrador)\b(.*)$',
        raw, _re.I | _re.S)
    if m_cmd:
        cmd = m_cmd.group(1).lower()
        rest = (m_cmd.group(2) or '').strip()
        if not rest:
            return None
        if cmd in ('draft', 'borrador'):
            return {
                'action': 'draft',
                'channel': _norm_channel(rest, default='both'),
                'instruction': rest,
                'title': '',
                'body': '',
                'literal': False,
            }
        if cmd in ('announce', 'anuncio'):
            return {
                'action': 'direct',
                'channel': 'announce',
                'instruction': rest,
                'title': '',
                'body': rest[:320],
                'literal': True,
            }
        ch = 'mail' if cmd in ('mail', 'sendmail', 'correo') else 'both'
        title, body = _split_title_body(rest)
        if title and body:
            return {
                'action': 'direct',
                'channel': ch,
                'instruction': rest,
                'title': title,
                'body': body,
                'literal': True,
            }
        return {
            'action': 'direct',
            'channel': ch,
            'instruction': rest,
            'title': '',
            'body': '',
            'literal': False,
        }

    # 3) Lenguaje natural dirigido al bot por alguno de sus aliases configurables
    al = [a.strip() for a in (aliases or ()) if a and a.strip()]
    if not al:
        return None
    alias_pat = '(?:' + '|'.join(_re.escape(_strip_accents(a.lower())) for a in al) + ')'
    if not _re.search(r'\b' + alias_pat + r'\b', low):
        return None

    has_comm_now = bool(_R5_COMM_VERBS.search(low))
    delegate_re = _re.compile(
        _R5_DELEGATE_CUE.pattern.replace('{alias}', alias_pat), _re.I)
    is_delegate = bool(delegate_re.search(low))

    if not has_comm_now and not is_delegate:
        return None

    # Extraer instruccion: si es delegacion corta ("Can Skynet do this?"), tirar de history
    prior = _collect_recent_order(
        history, sender=sender, current_text=raw, aliases=al)
    # Quitar el propio alias y relleno del mensaje actual para ver si trae contenido real
    stripped_now = _re.sub(r'\b' + alias_pat + r'\b', '', raw, flags=_re.I)
    stripped_now = _re.sub(
        r'\b(can|could|will|would|please|pls|plz|do\s+this|do\s+it|do\s+that|'
        r'handle\s+this|handle\s+it|haz\s+esto|hazlo|por\s+favor|puede|puedes)\b',
        '', stripped_now, flags=_re.I)
    stripped_now = _re.sub(r'[^\w\s]', ' ', stripped_now).strip()

    if len(stripped_now) >= 18 and has_comm_now:
        instruction = raw
    elif prior:
        instruction = prior
    else:
        return None

    if len(instruction.strip()) < 12:
        return None

    combined_for_ch = (instruction + ' ' + raw)
    ch = _norm_channel(combined_for_ch, default='both')
    action = 'draft' if _R5_DRAFT_ONLY_CUE.search(low) else 'direct'
    return {
        'action': action,
        'channel': ch,
        'instruction': instruction.strip(),
        'title': '',
        'body': '',
        'literal': False,
    }


OFFICER_DRAFT_SYSTEM = (
    "You write Alliance Mass Mails and Alliance Board Announcements for ALL "
    "members of an alliance in Last Z: Survival Shooter.\n"
    "Turn the R5 leader's raw directive into a clear, direct message addressed "
    "to ALL ALLIANCE MEMBERS (e.g. 'Everyone', 'Team', 'All members' — NEVER "
    "address 'Officers' or call players 'T8 officers'/'T9 officers').\n"
    "HARD RULES:\n"
    "- Follow the directive STRICTLY. NEVER invent coordinates, times, rewards, "
    "or extra rules not stated by the leader.\n"
    "- Reply in the EXACT SAME LANGUAGE as the directive (English -> English, "
    "Spanish -> Spanish, etc.).\n"
    "- PLAIN TEXT ONLY: NEVER use Markdown (no **bold**, no *bullets*, no "
    "backticks, no # headings) because the game displays raw asterisks. Use "
    "simple '-' hyphens for bullet lines.\n"
    "- Output ONLY these 3 fields and nothing else:\n"
    "TITLE: <short subject line, max 55 chars>\n"
    "ANNOUNCE: <single concise paragraph for Alliance Announcement board, max 280 chars>\n"
    "BODY: <clear Alliance Mass Mail body for all members with short lines or '-' bullets, max 600 chars>\n"
)


def _strip_draft_preamble(text):
    """Limpia prefijos conversacionales ('Draft a message for all these guys, ...')
    para construir un fallback limpio si el LLM local no esta disponible."""
    t = (text or '').strip()
    t = _re.sub(
        r'^(?:please\s+)?(?:draft|write|compose|send|post|redacta|escribe|envia|manda)\s+'
        r'(?:a\s+|an\s+|un\s+|una\s+)?(?:message|mail|email|announcement|notice|correo|anuncio|mensaje)\s*'
        r'(?:(?:for|to|para|a)\s+(?:all\s+(?:these\s+)?guys|everyone|all|the\s+alliance|todos(?:\s+en\s+la\s+alianza)?))?\s*[:,.-]*\s*',
        '', t, flags=_re.I).strip()
    return t or (text or '').strip()


def _strip_md(text):
    """Elimina Markdown crudo (**negrita**, `codigo`, viñetas '* ') que el juego
    muestra literalmente con asteriscos."""
    t = _re.sub(r'\*\*([^*\n]+)\*\*', r'\1', text or '')
    t = _re.sub(r'__([^_\n]+)__', r'\1', t)
    t = _re.sub(r'`([^`\n]+)`', r'\1', t)
    t = _re.sub(r'(?m)^\s*\*\s+', '- ', t)
    return t


def _parse_draft_output(raw):
    """Extrae TITLE / ANNOUNCE / BODY de la salida del LLM."""
    txt = _re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]', '', raw or '').strip()
    txt = _re.sub(r'<think>.*?</think>', '', txt, flags=_re.S).strip()
    txt = _re.sub(r'^```[a-zA-Z]*\s*', '', txt)
    txt = _re.sub(r'\s*```$', '', txt).strip()
    if not txt or _re.match(r'^(?:NO_RESPONDER|NO_PUEDO)\b', txt, _re.I):
        return None
    m_t = _re.search(r'(?im)^TITLE\s*:\s*(.+)$', txt)
    m_a = _re.search(r'(?im)^ANNOUNCE\s*:\s*(.+?)(?=\n(?:BODY|TITLE)\s*:|\Z)', txt, _re.S)
    m_b = _re.search(r'(?im)^BODY\s*:\s*(.+?)(?=\n(?:TITLE|ANNOUNCE)\s*:|\Z)', txt, _re.S)
    if not (m_t and (m_a or m_b)):
        return None
    title = _strip_md(m_t.group(1)).strip().strip('"\' ')[:60]
    ann = _re.sub(r'\s+', ' ', _strip_md(m_a.group(1)).strip())[:320] if m_a else ''
    body = _strip_md(m_b.group(1)).strip()[:700] if m_b else ann
    if not ann:
        ann = _re.sub(r'\s+', ' ', body)[:320]
    if len(title) < 3 or len(body) < 10:
        return None
    return {'title': title, 'announce': ann, 'body': body}


def _fallback_draft(instruction, lang='english'):
    """Fallback deterministico cuando LM Studio no esta disponible."""
    core = _strip_draft_preamble(instruction)
    core = _re.sub(r'\s+', ' ', core).strip()
    if not core:
        return None
    if core[0].islower():
        core = core[0].upper() + core[1:]
    is_es = (lang == 'espanol')
    title = ('Orden de Alianza' if is_es else 'Alliance Orders')
    low = core.lower()
    if any(w in low for w in ('t8', 't9', 'grass', 'mud', 'svs', 'barro', 'pasto')):
        title = ('Posicionamiento SvS' if is_es else 'SvS Positioning Orders')
    elif any(w in low for w in ('shield', 'bubble', 'escudo')):
        title = ('Alerta de Escudos' if is_es else 'Shield Reminder')
    elif any(w in low for w in ('vs', 'duel', 'duelo')):
        title = ('Ordenes Duelo VS' if is_es else 'Alliance Duel Orders')
    ann = ('[%s] %s' % (title, core))[:320]
    body = ('%s:\n\n%s' % (title, core))[:700]
    return {'title': title[:60], 'announce': ann, 'body': body}


def draft_officer_message(instruction, context=None, roster_summary='',
                          lang_hint='', llm_fn=None, timeout=60):
    """Redacta (title, announce, body) para correo/anuncio de alianza desde
    una directiva R5/R4. Usa LM Studio local con fallback deterministico."""
    inst = (instruction or '').strip()
    if not inst:
        return None

    lang = lang_hint or _detect_lang(inst)
    parts = []
    if roster_summary:
        parts.append('Alliance context (for reference only): ' + roster_summary)
    if context:
        tail = list(context)[-6:]
        lines = []
        for row in tail:
            s_nm = row[0] if len(row) > 0 else ''
            m_tx = row[1] if len(row) > 1 else ''
            if m_tx:
                lines.append('%s: %s' % (s_nm, m_tx))
        if lines:
            parts.append('Recent R4/R5 room messages:\n' + '\n'.join(lines))
    parts.append('Officer directive to turn into Alliance Mail & Announcement:\n' + inst)
    parts.append('Target language: ' + lang)
    prompt = '\n\n'.join(parts)

    raw_out = ''
    if llm_fn is not None:
        try:
            raw_out = llm_fn(OFFICER_DRAFT_SYSTEM, prompt) or ''
        except Exception:
            raw_out = ''
    elif CFG.get('llm_enabled', True):
        try:
            p = subprocess.run(
                [LMS, 'chat', LMS_MODEL, '-s', OFFICER_DRAFT_SYSTEM, '-p', prompt,
                 '--reasoning', 'off', '-y'],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                timeout=timeout, encoding='utf-8', errors='replace', **_NO_WIN)
            raw_out = p.stdout or ''
        except Exception:
            raw_out = ''

    parsed = _parse_draft_output(raw_out)
    if parsed:
        return parsed
    return _fallback_draft(inst, lang=lang)
