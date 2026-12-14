#!/usr/bin/env python3
"""Bereitet je Ausschnitt die Webbilder auf: ein Bild je Jahr (1720 x 1053 px, WebP) + schichten.json.

  venv/bin/python werkzeuge/web_bilder.py <profil> [<profil> ...]

Ablage: stadt-schichten-web/projekte/<kurzname>/<jahr>.webp  und  .../schichten.json
Auswahl je Jahr (nur Bilder im Hauptordner des Ausschnitts, also >= 90 % abgedeckt):
  1. höchste Abdeckung (Unterschied bis 0,03 zählt als gleich)
  2. vor 2002: Schwarz-Weiß bevorzugt (einheitlicher Look), Maßstab nahe 1:10000
  3. ab 2002: normales Orthofoto/True-Ortho vor Sommer- und Color-Infrarot-Variante"""
import json, os, re, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = json.load(open(os.path.join(ROOT, 'werkzeuge', 'ausschnitte.json')))
KURZ = {'potsdamer-platz': 'potsdamer-platz', 'test2-spreebogen': 'spreebogen', 'checkpoint-charlie': 'checkpoint-charlie',
        'gleisdreieck': 'gleisdreieck', 'hansaviertel': 'hansaviertel', 'oberbaum': 'oberbaumbruecke',
        'maerkisches-viertel': 'maerkisches-viertel', 'mauer-mitte': 'mauerverlauf-mitte',
        'brandenburger-tor': 'brandenburger-tor', 'bernauer-strasse': 'bernauer-strasse'}
W, H = 1720, 1053


def beschreibung(n):
    farbe = 'Farbe' if n.endswith('_rgb') else 'Color-Infrarot' if n.endswith('_cir') else 's/w' if n.endswith('_sw') else 'Farbe'
    if '_mosaik' in n: art = 'Luftbildmosaik'
    elif '_mauerstreifen' in n: art = 'Mauerstreifen-Befliegung'
    elif '_scans_' in n:
        m = re.search(r'1zu(\d+)', n); art = f'Einzelscans 1:{int(m.group(1)):,}'.replace(',', ' ')
    elif 'trueortho' in n: art = 'True-Orthofoto' + (' (Sommer)' if 'sommer' in n else '')
    else: art = 'Orthofoto'
    return f'{art}, {farbe}'


def wertung(b):
    n = b['name']; jahr = b['year']
    punkte = []
    if jahr < 2002:
        punkte.append(0 if n.endswith('_sw') else 1)
        m = re.search(r'1zu(\d+)', n); punkte.append(abs(int(m.group(1)) - 10000) if m else 0)
    else:
        punkte.append(1 if 'sommer' in n or n.endswith('_cir') else 0)
    return tuple(punkte)


def main(key):
    p = PROFILE[key]; ordner = os.path.join(ROOT, 'Ausschnitte', p['name']); kurz = KURZ[key]
    m = json.load(open(os.path.join(ordner, '_Info', 'manifest.json'), encoding='utf-8'))['bilder']
    haupt = [b for b in m if b.get('pfad') and not b['pfad'].startswith('_Teil')]
    nach_jahr = {}
    for b in haupt: nach_jahr.setdefault(b['year'], []).append(b)
    out = os.path.join(ROOT, 'stadt-schichten-web', 'projekte', kurz); os.makedirs(out, exist_ok=True)
    liste = []
    for jahr in sorted(nach_jahr):
        kand = nach_jahr[jahr]; best = max(b['abdeckung'] for b in kand)
        kand = [b for b in kand if b['abdeckung'] >= best - 0.03]
        b = min(kand, key=wertung)
        ziel = os.path.join(out, f'{jahr}.webp')
        im = Image.open(os.path.join(ordner, b['pfad'])).convert('RGB').resize((W, H), Image.LANCZOS)
        im.save(ziel, 'WEBP', quality=80, method=6)
        liste.append({'jahr': jahr, 'datei': f'{jahr}.webp', 'quelle': b['name'], 'art': beschreibung(b['name']), 'kb': round(os.path.getsize(ziel) / 1024)})
    json.dump(liste, open(os.path.join(out, 'schichten.json'), 'w'), ensure_ascii=False, indent=1)
    print(kurz, len(liste), 'Bilder', sum(x['kb'] for x in liste) // 1024, 'MB')
    print('  ' + ', '.join(f"{x['jahr']}:{x['quelle'].split('_',1)[1]}" for x in liste))


if __name__ == '__main__':
    for k in sys.argv[1:]: main(k)
