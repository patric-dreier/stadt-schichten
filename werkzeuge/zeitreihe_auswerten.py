#!/usr/bin/env python3
"""Wertet die exportierten Bilder aus (Abdeckung, belaubt/unbelaubt) und schreibt
prototyp/daten/zeitreihe.js + zeitreihe.json fuer die Seite.
Braucht numpy + pillow.   Aufruf: python3 werkzeuge/zeitreihe_auswerten.py prototyp"""
import json, os, sys
import numpy as np
from PIL import Image

OUT = sys.argv[1] if len(sys.argv) > 1 else 'prototyp'
meta = json.load(open(os.path.join(OUT, 'daten', 'zeitreihe_roh.json')))
VARIANTEN = {'2023s', '2025s', '1989'}  # Zweitbilder (Sommer; Mauerstreifen 1989 nur Teilgebiet), standardmaessig ausgeblendet
# Jahreszeit je Bild: unbelaubt | uebergang (Laubaustrieb) | belaubt | sw | cir
# Belegt durch Dienst-Metadaten: 2018 (19.3./7.4.), 2019 (1./6.4.) Fruehjahr, 2020 (August) Sommer. Rest nach Augenschein.
SEASON_MANUELL = {
    '1928': 'sw', '1953': 'sw', '1989': 'sw', '2002': 'sw', '2006': 'sw', '2005': 'cir',
    '2004': 'belaubt', '2010': 'belaubt', '2013': 'belaubt', '2015': 'belaubt', '2020': 'belaubt', '2023s': 'belaubt', '2025s': 'belaubt',
    '2007': 'unbelaubt', '2011': 'unbelaubt', '2014': 'unbelaubt', '2016': 'unbelaubt', '2018': 'unbelaubt', '2019': 'unbelaubt',
    '2021': 'unbelaubt', '2022': 'unbelaubt', '2025': 'unbelaubt', '2026': 'unbelaubt',
    '2009': 'uebergang', '2017': 'uebergang', '2023': 'uebergang', '2024': 'uebergang',
}
HINWEIS = {'2023s': 'Farbdarstellung abweichend (vermutlich Infrarot-Kanal eingemischt)'}
# Tiergarten-Mitte (Anteil am 100-%-Bild): dient als Belaubungs-Sonde
PROBE = (0.30, 0.38, 0.52, 0.56)

# Zusatz-Jahrgaenge (z. B. aus georeferenzierten Einzelscans, siehe georef_befliegung.py)
zp = os.path.join(OUT, 'daten', 'zusatz_serien.json')
if os.path.exists(zp):
    ids = {s['id'] for s in meta['series']}
    meta['series'] += [z for z in json.load(open(zp)) if z['id'] not in ids]

rows = []
for s in meta['series']:
    f = s['files'].get('z100')
    given = s.get('season')
    s.update(coverage='keine', season=given or 'unbekannt', primary=s['id'] not in VARIANTEN)
    if not f: rows.append((s['id'], 'kein Bild')); continue
    im = np.asarray(Image.open(os.path.join(OUT, f)).convert('RGB').resize((757, 474)), dtype=np.float32)
    white = (im.min(axis=2) > 245)
    wf = float(white.mean())
    s['coverage'] = 'keine' if wf > 0.97 else ('teil' if wf > 0.08 else 'voll')
    x0, y0, x1, y1 = PROBE
    patch = im[int(y0*474):int(y1*474), int(x0*757):int(x1*757)]
    pw = patch.min(axis=2) <= 245
    r, g, b = [float(patch[..., k][pw].mean()) if pw.any() else 0.0 for k in range(3)]
    gr = g - r
    # Zahlenwerte (Gruen-minus-Rot der Sonde) taugen nur als grober Hinweis; die Zuordnung ist
    # nach Augenschein (Zustand der Tiergarten-Baumkronen) bzw. nach Befliegungsdatum der Dienst-Metadaten erfolgt.
    season = given or SEASON_MANUELL.get(s['id'], 'unbekannt')
    if s['id'] in HINWEIS: s['hinweis'] = HINWEIS[s['id']]
    s['season'] = season
    s['stats'] = {'white': round(wf, 3), 'G-R': round(gr, 1)}
    rows.append((s['id'], s['coverage'], season, f'white={wf:.2f}', f'G-R={gr:+.1f}', f'RGB=({r:.0f},{g:.0f},{b:.0f})'))
for r in rows: print(*r)

meta['frame_width_m'] = meta['frame'][2] - meta['frame'][0]
json.dump(meta, open(os.path.join(OUT, 'daten', 'zeitreihe.json'), 'w'), indent=1, ensure_ascii=False)
open(os.path.join(OUT, 'daten', 'zeitreihe.js'), 'w').write('window.ZEITREIHE = ' + json.dumps(meta, ensure_ascii=False) + ';\n')
print('geschrieben:', len(meta['series']), 'Eintraege')
