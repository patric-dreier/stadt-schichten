#!/usr/bin/env python3
"""Wählt je Ausschnitt ein Webbild pro Jahr aus dem Unterordner _web/ (vom Nutzer vorbereitet, 2500 x 1530 px).

  python3 werkzeuge/web_auswahl.py      -> stadt-schichten-web/web_auswahl.json

Regeln: keine Color-Infrarot-Bilder (_cir); je Jahr das Bild mit der höchsten Abdeckung (Unterschied bis 0,03 gilt
als gleich), vor 2002 Schwarz-Weiß und Maßstab nahe 1:10 000 bevorzugt, ab 2002 normales Orthofoto vor Sommer-Variante.
Nur Bilder aus dem Hauptordner des Ausschnitts (>= 90 % abgedeckt). Nur Standardbibliothek."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = json.load(open(os.path.join(ROOT, 'werkzeuge', 'ausschnitte.json')))
KURZ = {'test2-spreebogen': 'spreebogen', 'potsdamer-platz': 'potsdamer-platz', 'bernauer-strasse': 'bernauer-strasse',
        'checkpoint-charlie': 'checkpoint-charlie', 'gleisdreieck': 'gleisdreieck', 'hansaviertel': 'hansaviertel',
        'oberbaum': 'oberbaumbruecke', 'maerkisches-viertel': 'maerkisches-viertel', 'mauer-mitte': 'mauerverlauf-mitte',
        'brandenburger-tor': 'brandenburger-tor'}


def beschreibung(n):
    farbe = 'Farbe' if n.endswith('_rgb') else 's/w' if n.endswith('_sw') else 'Farbe'
    if '_mosaik' in n: art = 'Luftbildmosaik'
    elif '_mauerstreifen' in n: art = 'Mauerstreifen-Befliegung'
    elif '_scans_' in n:
        m = re.search(r'1zu(\d+)', n); art = f'Einzelscans 1:{int(m.group(1)):,}'.replace(',', ' ')
    elif 'trueortho' in n: art = 'True-Orthofoto' + (' (Sommer)' if 'sommer' in n else '')
    else: art = 'Orthofoto'
    return f'{art}, {farbe}'


def wertung(b):
    n = b['name']
    if b['year'] < 2002:
        m = re.search(r'1zu(\d+)', n)
        return (0 if n.endswith('_sw') else 1, abs(int(m.group(1)) - 10000) if m else 0)
    return (1 if 'sommer' in n else 0, 0)


def main():
    alle = {}
    for key, kurz in KURZ.items():
        ordner = os.path.join(ROOT, 'Ausschnitte', PROFILE[key]['name'])
        web = os.path.join(ordner, '_web')
        bilder = json.load(open(os.path.join(ordner, '_Info', 'manifest.json'), encoding='utf-8'))['bilder']
        haupt = [b for b in bilder if b.get('pfad') and not b['pfad'].startswith('_Teil') and not b['name'].endswith('_cir')
                 and os.path.exists(os.path.join(web, b['name'] + '.jpg'))]
        nach_jahr = {}
        for b in haupt: nach_jahr.setdefault(b['year'], []).append(b)
        liste = []
        for jahr in sorted(nach_jahr):
            kand = nach_jahr[jahr]; best = max(b['abdeckung'] for b in kand)
            b = min([k for k in kand if k['abdeckung'] >= best - 0.03], key=wertung)
            f = os.path.join(web, b['name'] + '.jpg')
            liste.append({'jahr': jahr, 'quelle': b['name'], 'art': beschreibung(b['name']), 'datei': f, 'bytes': os.path.getsize(f)})
        alle[kurz] = liste
        print(f'{kurz:20s} {len(liste):2d} Jahre  {sum(x["bytes"] for x in liste) / 1e6:5.1f} MB')
    json.dump(alle, open(os.path.join(ROOT, 'stadt-schichten-web', 'web_auswahl.json'), 'w'), ensure_ascii=False, indent=1)
    print('gesamt', sum(len(v) for v in alle.values()), 'Bilder')


if __name__ == '__main__':
    main()
