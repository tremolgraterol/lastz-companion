"""kofi.py — donaciones Ko-fi via webhook.site (Ko-fi no tiene API REST,
solo empuja webhooks POST). Flujo:

  Ko-fi --POST--> https://webhook.site/<TOKEN>  (URL publica, crear con
  cuenta gratis para que no expire) --> este modulo hace polling del
  endpoint /token/<TOKEN>/requests cada N minutos, parsea el campo
  'data' (JSON) y deduplica por message_id en lastz.db.

Config (config.json):
  kofi_token      UUID del webhook.site (vacio = desactivado)
  kofi_verify     verification_token de Ko-fi (opcional, chequeo extra)
  kofi_poll_secs  intervalo de polling (def 900)
  kofi_thanks     true = postea gracias en el chat de alianza
"""
import json
import urllib.request, urllib.parse

# tipos reales del webhook de Ko-fi (docs oficiales)
TYPES_OK = ('Tip', 'Subscription', 'Commission', 'Shop Order',
            'Donation', 'Payment')


def _get(url, timeout=12):
    req = urllib.request.Request(
        url, headers={'Accept': 'application/json',
                      'User-Agent': 'lastz-bot/1.0'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def fetch_events(token, per_page=50):
    """-> [evento,...] mas nuevos primero. Cada evento:
    {message_id,type,amount,currency,from_name,message,url,is_public,
     verification_token,ts}. Lanza excepcion si la API falla."""
    url = ('https://webhook.site/token/%s/requests'
           '?sorting=newest&per_page=%d' % (token, per_page))
    data = _get(url)
    out = []
    for r in data.get('data', []):
        content = r.get('content') or ''
        payload = None
        # Ko-fi envia application/x-www-form-urlencoded con campo 'data'
        qs = urllib.parse.parse_qs(content)
        if 'data' in qs:
            try:
                payload = json.loads(qs['data'][0])
            except Exception:
                payload = None
        if payload is None:
            try:
                payload = json.loads(content)
            except Exception:
                continue
        if not isinstance(payload, dict):
            continue
        out.append({
            'message_id': payload.get('message_id'),
            'type': payload.get('type'),
            'amount': payload.get('amount'),
            'currency': payload.get('currency'),
            'from_name': payload.get('from_name'),
            'message': payload.get('message'),
            'url': payload.get('url'),
            'is_public': payload.get('is_public'),
            'tier_name': payload.get('tier_name'),
            'is_subscription_payment':
                payload.get('is_subscription_payment'),
            'verification_token': payload.get('verification_token'),
            'ts': r.get('created_at'),
        })
    return out


def poll(ranking_dir, token, verify='', per_page=50):
    """Descarga eventos, filtra los nuevos (message_id no visto) y los
    guarda en lastz.db. Devuelve solo los NUEVOS ya persistidos.
    verify: si no vacio, descarta eventos con otro verification_token."""
    import db as _db
    events = fetch_events(token, per_page)
    con = _db.connect(ranking_dir)
    nuevos = []
    for ev in events:
        mid = ev.get('message_id')
        if not mid or ev.get('type') not in TYPES_OK:
            continue
        if verify and ev.get('verification_token') != verify:
            continue
        try:
            con.execute(
                'INSERT OR IGNORE INTO kofi_events'
                '(message_id,ts,type,amount,currency,from_name,message,'
                ' url,tier_name,is_public)'
                ' VALUES(?,?,?,?,?,?,?,?,?,?)',
                (mid, ev.get('ts'), ev.get('type'), ev.get('amount'),
                 ev.get('currency'), ev.get('from_name'),
                 ev.get('message'), ev.get('url'), ev.get('tier_name'),
                 1 if ev.get('is_public') else 0))
            if con.execute('SELECT changes()').fetchone()[0]:
                nuevos.append(ev)
        except Exception:
            pass
    con.commit()
    con.close()
    nuevos.reverse()  # los eventos vienen newest-first -> oldest-first
    return nuevos
