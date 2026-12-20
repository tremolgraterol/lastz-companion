# translate_doc.py — traduce un .md a todos los idiomas del README
# usando el LLM local (LM Studio, mismo modelo del chatbot).
# Uso: python -u translate_doc.py game_api.md [game_knowledge.md ...]
# Genera <doc>.<lang>.md junto al original. Salta idiomas ya existentes.
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'config.json'), encoding='utf-8'))
LMS = os.path.expanduser(CFG['lms_path'])
MODEL = CFG['llm_model']
NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
          if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})

LANGS = {
    'en': 'English', 'de': 'Deutsch', 'fr': 'Français', 'id': 'Bahasa Indonesia',
    'ja': '日本語', 'ko': '한국어', 'pt': 'Português', 'ru': 'Русский',
    'tr': 'Türkçe', 'vi': 'Tiếng Việt', 'zh-CN': '简体中文',
}

SYS = (
    'Eres un traductor tecnico. Traduce el documento markdown a {lang}.\n'
    'REGLAS ESTRICTAS:\n'
    '- NO traduzcas: codigo (```...```), nombres de clases/metodos/campos\n'
    '  (DataCenter, SFSNetwork.SendMessage, useNum, world.march.formation.new),\n'
    '  rutas, comandos, valores, UUIDs, mensajes de protocolo, nombres de\n'
    '  archivos, ni el contenido de celdas de tabla que sea codigo/enum.\n'
    '- Traduce: titulos, prosa, notas, descripciones de tabla, comentarios\n'
    '  narrativos. Comentarios DENTRO de bloques de codigo tambien se traducen.\n'
    '- Conserva EXACTAMENTE la estructura markdown (encabezados #, tablas,\n'
    '  listas, bloques ```, separadores ---, citas >).\n'
    '- Conserva anchors de enlaces (#...) sin traducir si contienen guiones\n'
    '  que apuntan a encabezados; mejor dejar los enlaces de contenido como\n'
    '  estan.\n'
    '- OBLIGATORIO: TODA la prosa narrativa debe quedar en {lang} — NUNCA\n'
    '  dejes frases o celdas en espanol, aunque esten dentro de tablas o\n'
    '  junto a codigo. Si una celda de tabla describe algo (no es un\n'
    '  identificador literal), traducela.\n'
    '- Responde SOLO con el markdown traducido, sin prefacio ni explicacion.\n'
)


def chunks(text, max_chars=3000):
    """Divide por secciones '## ' y agrupa hasta max_chars."""
    parts = re.split(r'(?m)(?=^## )', text)
    out, buf = [], ''
    for p in parts:
        if buf and len(buf) + len(p) > max_chars:
            out.append(buf)
            buf = ''
        if len(p) > max_chars:          # seccion enorme: cortar por parrafos
            if buf:
                out.append(buf)
                buf = ''
            paras = re.split(r'\n\n+', p)
            for pa in paras:
                if buf and len(buf) + len(pa) + 2 > max_chars:
                    out.append(buf)
                    buf = ''
                buf += ('\n\n' if buf else '') + pa
        else:
            buf += p
    if buf:
        out.append(buf)
    return out


ES_MARKERS = re.compile(
    r'\b(pendiente[s]?|reclam\w+|vuelve|abajo|esquema|aliado|formación|'
    r'recompensas?|envío|encol\w+|verificad\w+|recolección|mismo|'
    r'siguientes?|manera|cuenta|botón|correos)\b', re.I)


def translate(text, lang, timeout=300):
    prompt = 'TRADUCE A %s:\n\n%s' % (lang, text)
    for attempt in (1, 2, 3):
        try:
            p = subprocess.run(
                [LMS, 'chat', MODEL, '-s', SYS.format(lang=lang), '-p', prompt,
                 '--reasoning', 'off', '-y'],
                capture_output=True, text=True, timeout=timeout,
                encoding='utf-8', errors='replace', **NO_WIN)
            out = (p.stdout or '').strip()
        except Exception as e:
            return None, str(e)
        out = re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]', '', out)
        out = re.sub(r'<think>.*?</think>', '', out, flags=re.S).strip()
        if out.startswith('```'):
            out = re.sub(r'^```[a-zA-Z]*\n', '', out)
            out = re.sub(r'\n```\s*$', '', out)
        if not out:
            return None, 'empty'
        leaks = len(ES_MARKERS.findall(out))
        cyr = len(re.findall(r'[абвгдеёжзийклмнопрстуфхцчшщъыьэюя]', out, re.I))
        wrong_lang = (leaks > 2 or
            (lang == 'Русский' and cyr < 100) or
            (lang != 'English' and lang != 'Русский' and
             len(re.findall(r'\b(the|and|with|for|that|this|verified|pending|table|rule|note|field|meaning|action|queue|server)\b', out, re.I)) > 8))
        if wrong_lang and attempt < 3:
            prompt = ('You left the previous text untranslated. Translate it '
                      'FULLY into %s — every word of prose in %s only:\n\n%s'
                      % (lang, lang, text))
            continue
        return out, None
    return None, 'spanish leftovers'


def main():
    for src in sys.argv[1:]:
        path = os.path.join(HERE, src)
        text = open(path, encoding='utf-8').read()
        parts = chunks(text)
        for code, lang in LANGS.items():
            dst = path.replace('.md', '.%s.md' % code)
            if os.path.exists(dst):
                print('[skip] %s ya existe' % dst, flush=True)
                continue
            print('[doc] %s -> %s (%d chunks)' % (src, code, len(parts)),
                  flush=True)
            done = []
            ok = True
            for i, part in enumerate(parts):
                t0 = time.time()
                tr, err = translate(part, lang)
                if not tr:
                    print('  [fail] %s chunk %d: %s' % (code, i, err),
                          flush=True)
                    ok = False
                    break
                done.append(tr)
                print('  %s chunk %d/%d (%.0fs, %dc)'
                      % (code, i + 1, len(parts), time.time() - t0,
                         len(tr)), flush=True)
            if ok:
                open(dst, 'w', encoding='utf-8').write('\n'.join(done))
                print('[ok] %s escrito' % dst, flush=True)
            else:
                # guardar parcial para no perder trabajo
                open(dst + '.partial', 'w', encoding='utf-8').write(
                    '\n'.join(done))
                print('[partial] %s.partial' % dst, flush=True)


if __name__ == '__main__':
    main()
