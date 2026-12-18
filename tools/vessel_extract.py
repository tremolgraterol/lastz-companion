# -*- coding: utf-8 -*-
"""Extrae datos de un buque de MarineTraffic + VesselFinder via r.jina.ai (renderiza JS, sin API key).
Uso: python -u vessel_extract.py <mmsi_o_shipid>
Salida: JSON con todos los campos extraidos de ambas fuentes.
"""
import json
import re
import sys
import urllib.request

JINA = 'https://r.jina.ai/'


def fetch(url, timeout=45):
    req = urllib.request.Request(JINA + url, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', 'replace')


def after(label, text):
    """Devuelve el texto tras un label ('Name' -> valor en linea siguiente o misma)."""
    m = re.search(re.escape(label) + r'\s*\n+\s*([^\n]{1,120})', text)
    if m and m.group(1).strip():
        return _clean(m.group(1))
    m = re.search(re.escape(label) + r'\s+([^\n]{1,120})', text)
    return _clean(m.group(1)) if m else None


def _clean(s):
    return re.sub(r'[^\x20-\x7e°]+', '', s).strip()


def parse_mt(md):
    d = {}
    for lbl, key in [('MMSI', 'mmsi'), ('Call sign', 'callsign'), ('IMO', 'imo'), ('Flag', 'flag'),
                     ('AIS transponder class', 'ais_class'), ('Vessel category', 'category'),
                     ('Vessel type', 'type'), ('Vessel subtype', 'subtype'),
                     ('Port of registry', 'port_registry'), ('Year built', 'year_built'),
                     ('Service Status', 'service_status')]:
        v = after(lbl, md)
        if v and 'Upgrade' not in v and 'unlock' not in v:
            d[key] = v
    for lbl, key in [('Navigational status', 'nav_status'), ('Speed', 'speed'),
                     ('Course', 'course'), ('True heading', 'heading'),
                     ('Rate of turn', 'rot'), ('Draught', 'draught'),
                     ('Reported destination', 'dest_reported'), ('Matched destination', 'dest_matched'),
                     ('Reported ETA', 'eta_reported'), ('AIS source', 'ais_source'),
                     ('Position received', 'pos_age'), ("Vessel's local time", 'local_time')]:
        v = after(lbl, md)
        if v and 'Upgrade' not in v and 'unlock' not in v:
            d[key] = v
    m = re.search(r'LOA\)? is (\d+) meters and her width is (\d+)', md)
    if m:
        d['loa_m'], d['beam_m'] = m.group(1), m.group(2)
    m = re.search(r'Departure from ([^\n]+)', md)
    if m:
        d['voyage_departure'] = m.group(1).strip()
    m = re.search(r'Arrival at ([^\n]+)', md)
    if m:
        d['voyage_arrival'] = m.group(1).strip()
    m = re.search(r'Actual time of departure:\s*\n*\s*([^\n]+)', md)
    if m:
        d['atd'] = m.group(1).strip()
    m = re.search(r'Title: (.+)', md)
    if m:
        d['title'] = m.group(1).strip()
    return d


def parse_vf(md):
    d = {}
    for lbl, key in [('Callsign', 'callsign'), ('AIS Type', 'vf_type'), ('AIS Flag', 'flag'),
                     ('Current draught', 'draught'), ('Navigation Status', 'nav_status'),
                     ('Position Received', 'pos_age'), ('Destination', 'dest')]:
        v = after(lbl, md)
        if v and 'not available' not in v.lower():
            d[key] = v
    m = re.search(r'Course / Speed\s*([\d.]+)[^\d/]*/\s*([\d.]+)', md)
    if m:
        d['course'], d['speed_kn'] = m.group(1), m.group(2)
    m = re.search(r'Length / Beam\s*([\d.]+)\s*/\s*([\d.]+)', md)
    if m:
        d['loa_m'], d['beam_m'] = m.group(1), m.group(2)
    m = re.search(r'Last Port\s*\n+\s*\[([^\]]+)\]', md)
    if m:
        d['last_port'] = m.group(1).strip()
    m = re.search(r'ATD:\s*([^\n(]+)', md)
    if m:
        d['atd'] = m.group(1).strip()
    m = re.search(r'ship-photo/([^)]+)', md)
    if m:
        d['photo'] = 'https://static.vesselfinder.net/ship-photo/' + m.group(1).split('/')[0]
    return d


def main():
    q = sys.argv[1] if len(sys.argv) > 1 else '538007213'
    mmsi = q if q.isdigit() and len(q) >= 9 else '538007213'
    out = {'query': q, 'sources': {}}

    try:
        md = fetch('https://www.marinetraffic.com/en/ais/details/ships/shipid:%s' %
                   (q if not q.isdigit() else '8989553'))
        out['sources']['marinetraffic'] = parse_mt(md)
    except Exception as e:
        out['sources']['marinetraffic'] = {'error': str(e)}

    try:
        md = fetch('https://www.vesselfinder.com/vessels/details/%s' % mmsi)
        out['sources']['vesselfinder'] = parse_vf(md)
    except Exception as e:
        out['sources']['vesselfinder'] = {'error': str(e)}

    merged = {}
    for src in ('marinetraffic', 'vesselfinder'):
        for k, v in out['sources'][src].items():
            if k != 'error' and v and k not in merged:
                merged[k] = v
    out['merged'] = merged
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
