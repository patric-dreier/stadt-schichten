#!/usr/bin/env python3
"""Legt fuer EINEN festen Ausschnitt einen Ordner mit allen verfuegbaren Luftbild-Jahrgaengen an.

  wms     amtliche georeferenzierte Raster (Mosaike 1928/1953, Orthofotos 2002-2026) per WMS holen
  scans   historische Einzelscans (1959-1999) einer Befliegung georeferenzieren und zum Ausschnitt mosaikieren
  alle-scans   alle Befliegungen aus SETS (3 parallel)
  index   README, manifest.json und Uebersichtsseite schreiben

Beispiel:  venv/bin/python werkzeuge/ausschnitt_export.py wms
Braucht numpy + opencv-python-headless + pillow."""
import argparse, glob, importlib.util, json, os, re, subprocess, sys, time, urllib.parse

import cv2, numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES = json.load(open(os.path.join(ROOT, 'werkzeuge', 'ausschnitte.json')))
PROFIL = os.environ.get('AUSSCHNITT', 'potsdamer-platz')      # Ausschnitt waehlen: AUSSCHNITT=test2-spreebogen
P = PROFILES[PROFIL]
NAME = P['name']
OUT = os.path.join(ROOT, 'Ausschnitte', NAME)
INFO = os.path.join(OUT, '_Info')
PARTS = os.path.join(INFO, '_teile')
BBOX = tuple(P['bbox'])                           # ETRS89 / UTM 33N (EPSG:25833): minx, miny, maxx, maxy
PX = (3608, 2208)                                 # 2 x Screenshot (1804 x 1104) -> ca. 0,317 m/px
JPEG_Q = 93


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

G = load(os.path.join(ROOT, 'werkzeuge', 'georef_befliegung.py'), 'georef')
Z = load(os.path.join(ROOT, 'werkzeuge', 'export_zeitreihe.py'), 'wmsserie')
log = G.log

# ---- Dateinamen der amtlichen Raster: id -> Dateiname ohne .jpg
WMS_NAMEN = {
    '1928': '1928_mosaik_sw', '1953': '1953_mosaik_sw', '1989': '1989_mauerstreifen_sw',
    '2002': '2002_orthofoto_sw', '2004': '2004_orthofoto', '2005': '2005_orthofoto_cir', '2006': '2006_orthofoto_sw',
    '2013': '2013_trueortho', '2020': '2020_trueortho_sommer', '2022': '2022_trueortho', '2023': '2023_trueortho',
    '2023s': '2023_trueortho_sommer', '2024': '2024_trueortho', '2025': '2025_orthofoto', '2025s': '2025_trueortho_sommer',
    '2026': '2026_trueortho',
}

# ---- historische Befliegungen: (Dienst, Farbe)
SETS = [
    ('luftbild_1959_10', 'sw'), ('luftbild_1964_04', 'sw'), ('luftbild_1964_10', 'sw'), ('luftbild_1969_04', 'sw'), ('luftbild_1969_10', 'sw'),
    ('luftbild_1974_04', 'sw'), ('luftbild_1974_10', 'sw'), ('luftbild_1979_04', 'sw'), ('luftbild_1979_10', 'sw'),
    ('luftbild_1984_04', 'sw'), ('luftbild_1984_10', 'sw'), ('luftbild_1985_12', 'sw'), ('luftbild_1989_04', 'sw'), ('luftbild_1989_10', 'sw'),
    ('luftbild_1990_12', 'sw'), ('luftbild_1991_32', 'sw'), ('luftbild_1992_03_pan', 'sw'), ('luftbild_1992_03_rgb', 'rgb'), ('luftbild_1992_10', 'sw'),
    ('luftbild_1993_04', 'sw'), ('luftbild_1994_10', 'rgb'), ('luftbild_1994_12', 'sw'), ('luftbild_1995_05', 'cir'), ('luftbild_1995_80', 'sw'),
    ('luftbild_1996_12', 'sw'), ('luftbild_1997_05', 'sw'), ('luftbild_1997_10', 'rgb'), ('luftbild_1998_05', 'sw'), ('luftbild_1999_10', 'sw'),
]


def save_report(path, mine):
    """Report je Befliegung zusammenfuehren statt ueberschreiben (mehrere Ausschnitte laufen parallel)."""
    import fcntl
    key = lambda r: r.get('schluessel') or os.path.splitext(r['datei'])[0]
    with open(path + '.lock', 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        disk = json.load(open(path)) if os.path.exists(path) else []
        merged = {key(r): r for r in disk}
        for r in mine:
            old = merged.get(key(r))
            if old and old.get('ok') and not r.get('ok'): continue          # Erfolg nie durch Fehlschlag ersetzen
            merged[key(r)] = r
        tmp = path + f'.tmp{os.getpid()}'
        json.dump(list(merged.values()), open(tmp, 'w'), indent=1); os.replace(tmp, path)
        fcntl.flock(lock, fcntl.LOCK_UN)


def sidecar(name, d):
    os.makedirs(PARTS, exist_ok=True)
    json.dump(d, open(os.path.join(PARTS, name + '.json'), 'w'), indent=1, ensure_ascii=False)


def save_jpg(path, img):
    cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, JPEG_Q])


# ------------------------------------------------------------------ WMS
def cmd_wms(a):
    os.makedirs(OUT, exist_ok=True)
    for sid, year, label, svc, layer, kind in Z.SERIES:
        name = WMS_NAMEN.get(sid) or f'{year}_' + ('orthofoto' if kind == 'dop' else 'trueortho')
        path = os.path.join(OUT, name + '.jpg')
        if os.path.exists(path) and os.path.getsize(path) > 50000: log('vorhanden', name); continue
        q = urllib.parse.urlencode({'SERVICE': 'WMS', 'VERSION': '1.3.0', 'REQUEST': 'GetMap', 'LAYERS': layer, 'STYLES': '', 'CRS': 'EPSG:25833',
                                    'BBOX': ','.join(map(str, BBOX)), 'WIDTH': PX[0], 'HEIGHT': PX[1], 'FORMAT': 'image/png'})
        ct, data = G.http(f'https://gdi.berlin.de/services/wms/{svc}?{q}')
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
        if img is None: log('FEHLT', name, ct, data[:120]); sidecar(name, {'name': name, 'year': year, 'status': 'Dienst lieferte kein Bild'}); continue
        white = float((img.min(axis=2) > 245).mean())
        if white > 0.97: log('keine Abdeckung im Ausschnitt:', name); sidecar(name, {'name': name, 'year': year, 'status': 'keine Abdeckung im Ausschnitt'}); continue
        save_jpg(path, img)
        sidecar(name, {'name': name, 'year': year, 'label': label, 'quelle': 'amtlicher WMS-Dienst', 'dienst': f'https://gdi.berlin.de/services/wms/{svc}',
                       'layer': layer, 'abdeckung': round(1 - white, 3), 'status': 'ok' if white < 0.08 else 'teilweise'})
        log('ok', name, f'{os.path.getsize(path)/1e6:.1f} MB', f'Abdeckung {100*(1-white):.0f} %'); time.sleep(1)


# ------------------------------------------------------------------ Einzelscans
def footprint(path, M):
    w, h = Image.open(path).size
    c = np.array([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]], float).T
    return (np.array(M) @ c).T            # 4 x 2 UTM


def coverage_cells(items, cells):
    """Zellen des Ausschnitts, die von (leicht verkleinerten) Bildflaechen akzeptierter Scans bedeckt sind."""
    got = set()
    for path, M in items:
        poly = footprint(path, M); ctr = poly.mean(axis=0); poly = ctr + (poly - ctr) * 0.9
        for i, (x, y) in enumerate(cells):
            if cv2.pointPolygonTest(poly.astype(np.float32).reshape(-1, 1, 2), (float(x), float(y)), False) >= 0: got.add(i)
    return got


def scale_text(feats, set_name):
    p = feats[0]['properties']; side = G.side_of(p) or G.side_fallback(set_name, p); fmt = G.fmt_cm_of(p) / 100.0
    return int(round(side / fmt / 100.0) * 100) if side else None


def build_ref(ref_set):
    """Mosaik einer bereits eingepassten Befliegung als lokale Referenz (2 m/px, +-3,5 km um die Ausschnittsmitte); wird zwischengespeichert."""
    cx, cy = (BBOX[0] + BBOX[2]) // 2, (BBOX[1] + BBOX[3]) // 2
    bb = (cx - 3500, cy - 3500, cx + 3500, cy + 3500); cache = os.path.join(ROOT, 'luftbilder', '_referenz'); os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, (PROFIL + '_' if PROFIL != 'potsdamer-platz' else '') + ref_set + '_2m.png')
    if not os.path.exists(path):
        d = os.path.join(G.SCANS, ref_set); rep = json.load(open(os.path.join(d, 'georef_report.json')))
        items = [(os.path.join(d, r['datei']), np.array(r['matrix'])) for r in rep if r['ok']]
        def beruehrt(it):
            poly = footprint(*it); return poly[:, 0].max() > bb[0] and poly[:, 0].min() < bb[2] and poly[:, 1].max() > bb[1] and poly[:, 1].min() < bb[3]
        items = [it for it in items if beruehrt(it)]
        log(f'Referenz {ref_set}: baue Mosaik aus {len(items)} Bildern'); img, cov = G.warp_mosaic(items, bb, 2.0, size=(3500, 3500), fill=0)
        valid = (img > 0).astype(np.float32); fillv = int(img[img > 0].mean()) if (img > 0).any() else 128
        img = np.where(img > 0, img, fillv).astype(np.uint8); cv2.imwrite(path, img); log(f'  Referenz-Abdeckung {cov*100:.0f} %')
    return cv2.imread(path, cv2.IMREAD_GRAYSCALE), bb


def cmd_scans(a):
    set_name, farbe = a.set, a.farbe
    os.makedirs(OUT, exist_ok=True)
    if a.ref: G.REF_LOCAL = build_ref(a.ref); log(f'Referenz: {a.ref} (statt Orthofoto 2026)')
    year = int(re.search(r'luftbild_(\d{4})', set_name).group(1))
    feats = json.load(open(os.path.join(G.META, set_name + '.json')))['features']
    by_key = {x['properties'].get('schluessel'): x for x in feats}
    scale = scale_text(feats, set_name)
    p0 = feats[0]['properties']; seite = G.side_of(p0) or G.side_fallback(set_name, p0)
    if P.get('min_seite') and seite and seite < P['min_seite']:
        log(f'{set_name}: uebersprungen (Bildseite {seite:.0f} m < {P["min_seite"]} m, zu kleinmassstaebig fuer diesen weiten Ausschnitt)'); return
    name = f'{year}_scans_1zu{scale}_{farbe}'
    d = os.path.join(G.SCANS, set_name); os.makedirs(d, exist_ok=True); rp = os.path.join(d, 'georef_report.json')
    report = json.load(open(rp)) if os.path.exists(rp) else []
    if a.retry: report = [r for r in report if r['ok']]            # Fehlschlaege erneut versuchen
    items, tried = [], set()
    for r in report:
        key = r.get('schluessel') or os.path.splitext(r['datei'])[0]; tried.add(key)
        if r['ok']: items.append((os.path.join(d, r['datei']), np.array(r['matrix'])))
    cells = [(x, y) for x in range(BBOX[0] + 50, BBOX[2], 100) for y in range(BBOX[1] + 50, BBOX[3], 100)]
    G.CELLS = cells                                    # pick_frames soll den NEUEN Ausschnitt abdecken
    log(f'{set_name}: {len(items)} bereits georeferenzierte Bilder, {len(tried)} schon versucht')
    covered = coverage_cells(items, cells); new_tries = 0
    for rnd in range(1, 4):
        need = set(range(len(cells))) - covered
        budget = a.max_neu - new_tries
        if len(need) <= 0.02 * len(cells) or budget <= 0: break
        # Bilder, deren Bildmitte dem Ausschnitt am naechsten liegt, zuerst
        picks, left, _ = G.pick_frames(feats, budget, set_name, need, tried)
        if not picks: break
        log(f'{set_name}: Runde {rnd}: {len(picks)} Bilder, fehlende Zellen {len(need)}/{len(cells)}')
        for x, cov, side in picks:
            entry, M = G.process(x, side, d, a.min_cc)
            tried.add(x['properties'].get('schluessel')); new_tries += 1
            if entry is None: continue
            report.append(entry)
            if M is not None:
                items.append((os.path.join(d, entry['datei']), M)); covered = coverage_cells(items, cells)
    save_report(rp, report)
    # nur Scans, die den Ausschnitt tatsaechlich beruehren
    use = []
    for path, M in items:
        poly = footprint(path, M)
        if poly[:, 0].max() > BBOX[0] and poly[:, 0].min() < BBOX[2] and poly[:, 1].max() > BBOX[1] and poly[:, 1].min() < BBOX[3]: use.append((path, M))
    meta = {'name': name, 'year': year, 'quelle': 'Einzelscans, automatisch georeferenziert (SIFT/ECC gegen True-Orthofoto 2026)', 'dienst': set_name,
            'massstab': f'1:{scale}', 'farbe': farbe, 'frames_versucht': len(report), 'frames_ok': len(items), 'frames_im_ausschnitt': len(use)}
    if not use:
        meta['status'] = 'nicht georeferenzierbar (kein Scan im Ausschnitt konnte automatisch eingepasst werden)'; sidecar(name, meta); log('KEIN BILD', name); return
    img, cov = G.warp_mosaic(use, BBOX, None, color=(farbe != 'sw'), size=PX)
    meta.update(abdeckung=round(cov, 3), status='ok' if cov >= 0.97 else 'teilweise')
    save_jpg(os.path.join(OUT, name + '.jpg'), img); sidecar(name, meta)
    log(f'ok {name}: {len(use)} Bilder im Ausschnitt, Abdeckung {cov*100:.0f} %')


def cmd_alle(a):
    os.makedirs(OUT, exist_ok=True); procs = []; todo = [x for x in SETS if not a.only or x[0] in a.only.split(',')]
    logdir = a.logdir; os.makedirs(logdir, exist_ok=True)
    while todo or procs:
        while todo and len(procs) < a.parallel:
            s, f = todo.pop(0)
            lf = open(os.path.join(logdir, f'{s}.log'), 'w')
            procs.append((s, subprocess.Popen([sys.executable, os.path.abspath(__file__), 'scans', '--set', s, '--farbe', f] + (['--ref', a.ref] if a.ref else []) + (['--retry'] if a.retry else []), stdout=lf, stderr=subprocess.STDOUT), lf))
        for item in list(procs):
            if item[1].poll() is not None:
                item[2].close(); procs.remove(item)
                tail = open(os.path.join(logdir, f'{item[0]}.log')).read().strip().splitlines()[-1:]
                log('fertig', item[0], '|', (tail[0] if tail else '')[:110])
        time.sleep(2)


# ------------------------------------------------------------------ Index / README
def cmd_index(a):
    parts = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(PARTS, '*.json')))]
    parts.sort(key=lambda p: (p['year'], p['name']))
    for p in parts:                                   # praktisch leere Bilder (< 5 % Abdeckung) wegwerfen
        if p.get('status') in ('ok', 'teilweise') and p.get('abdeckung', 1) < 0.05:
            for d in (OUT, os.path.join(OUT, '_Teilabdeckung')):
                f = os.path.join(d, p['name'] + '.jpg')
                if os.path.exists(f): os.remove(f)
            p['status'] = f'Scans konnten nicht passend eingepasst werden (Abdeckung {100*p["abdeckung"]:.0f} %)'
            sidecar(p['name'], p)
    ok = [p for p in parts if p.get('status') in ('ok', 'teilweise')]
    # Bilder mit < 90 % Abdeckung kommen in den Unterordner _Teilabdeckung (Rest im Hauptordner)
    TEIL = os.path.join(OUT, '_Teilabdeckung'); os.makedirs(TEIL, exist_ok=True)
    for p in ok:
        haupt, teil = os.path.join(OUT, p['name'] + '.jpg'), os.path.join(TEIL, p['name'] + '.jpg')
        want_teil = p.get('abdeckung', 1) < 0.9
        if want_teil and os.path.exists(haupt): os.replace(haupt, teil)
        if not want_teil and os.path.exists(teil): os.replace(teil, haupt)
        p['pfad'] = ('_Teilabdeckung/' if want_teil else '') + p['name'] + '.jpg'
    os.makedirs(os.path.join(INFO, 'vorschau'), exist_ok=True)
    for p in ok:
        src = os.path.join(OUT, p['pfad']); dst = os.path.join(INFO, 'vorschau', p['name'] + '.jpg')
        if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            im = cv2.imread(src); cv2.imwrite(dst, cv2.resize(im, (720, int(720 * PX[1] / PX[0])), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
    manifest = {'ausschnitt': {'name': NAME, 'crs': 'EPSG:25833 (ETRS89 / UTM 33N)', 'bbox_minx_miny_maxx_maxy': BBOX, 'breite_m': BBOX[2] - BBOX[0], 'hoehe_m': BBOX[3] - BBOX[1],
                               'bildgroesse_px': PX, 'meter_pro_pixel': round((BBOX[2] - BBOX[0]) / PX[0], 4),
                               'mitte_wgs84': P['mitte_wgs84'], 'herkunft': P['herkunft']},
                'bilder': parts}
    json.dump(manifest, open(os.path.join(INFO, 'manifest.json'), 'w'), indent=1, ensure_ascii=False)
    rows = []
    for p in sorted(ok, key=lambda p: (p['year'], p['name'])):
        extra = '' if p.get('status') == 'ok' else f" · nur {100*p.get('abdeckung',0):.0f} % abgedeckt"
        rows.append(f'<figure><a href="../{p["pfad"]}"><img loading="lazy" src="vorschau/{p["name"]}.jpg"></a><figcaption><b>{p["year"]}</b> · {p["name"]}.jpg'
                    f'<br><span>{p.get("quelle","")}{extra}</span></figcaption></figure>')
    open(os.path.join(INFO, 'uebersicht.html'), 'w').write(f'''<!doctype html><meta charset="utf-8"><title>{NAME}</title>
<style>body{{font:14px system-ui;margin:20px;background:#111;color:#ddd}}h1{{font-size:18px}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:14px}}
figure{{margin:0;background:#1b1b1b;padding:8px;border-radius:8px}}img{{width:100%;display:block;background:#fff}}figcaption{{padding-top:6px}}figcaption span{{color:#8d94a0;font-size:12px}}a{{color:inherit}}</style>
<h1>{NAME} – {len(ok)} Bilder ({len([p for p in ok if p.get('abdeckung',1) >= 0.9])} vollständig)</h1><p>{BBOX[2]-BBOX[0]} × {BBOX[3]-BBOX[1]} m · {PX[0]} × {PX[1]} px · EPSG:25833 · BBox {BBOX}</p><div class="g">{''.join(rows)}</div>''')
    fehl = [p for p in parts if p.get('status') not in ('ok', 'teilweise')]
    lines = [f'{NAME}', '=' * len(NAME), '',
             f'Ausschnitt: {BBOX[2]-BBOX[0]} x {BBOX[3]-BBOX[1]} m, {P["beschreibung"]}.',
             f'Koordinaten (ETRS89 / UTM 33N, EPSG:25833): minx {BBOX[0]}, miny {BBOX[1]}, maxx {BBOX[2]}, maxy {BBOX[3]}; Mitte WGS84 {P["mitte_wgs84"][0]} N, {P["mitte_wgs84"][1]} O ({P["herkunft"]}).',
             f'Alle Bilder: {PX[0]} x {PX[1]} px (= doppelte Screenshot-Groesse, ca. {(BBOX[2]-BBOX[0])/PX[0]:.2f} m/px), JPEG, gleicher Bildausschnitt in jeder Datei -> deckungsgleich uebereinanderlegbar.',
             'Amtliche Orthofotos haben nativ 0,15-0,40 m/px; die Bilder aus historischen Scans sind kuenstlerisch/technisch weicher (je nach Massstab 0,1-1 m/px nativ).', '',
             'Dateinamen: <Jahr>_<Art>[_<Massstab>][_<Farbe>].jpg',
             '  mosaik / orthofoto / trueortho = amtliche georeferenzierte Raster (Geoportal Berlin, WMS)',
             '  scans_1zuXXXX = aus historischen Einzelscans (Massstab 1:XXXX) automatisch georeferenziert und zusammengesetzt',
             '  sw = Schwarz-Weiss, rgb = Farbe, cir = Color-Infrarot (Vegetation erscheint rot), sommer = belaubtes Sommerbild', '',
             'Quelle: Geoportal Berlin / FIS-Broker (gdi.berlin.de), Lizenz: Datenlizenz Deutschland - Zero 2.0 (keine Namensnennung noetig).',
             'Historische Scans: Lage per Software bestimmt (ca. +-5-15 m, bei Gebaeudehoehen schief), nicht amtlich orthorektifiziert.', '',
             'Vorschau aller Bilder: _Info/uebersicht.html   |   Maschinenlesbar: _Info/manifest.json', '']
    teil = [p for p in ok if p.get('abdeckung', 1) < 0.9]
    if teil: lines += ['Unvollstaendig (Unterordner _Teilabdeckung, weisse Flaechen = nicht abgedeckt):'] + [f'  {p["name"]}.jpg: {100*p.get("abdeckung",0):.0f} % des Ausschnitts' for p in teil] + ['']
    if fehl: lines += ['Nicht verfuegbar / nicht erzeugbar:'] + [f'  {p["name"]}: {p.get("status")}' for p in fehl]
    open(os.path.join(INFO, 'README.txt'), 'w').write('\n'.join(lines) + '\n')
    log(f'index: {len(ok)} Bilder, {len(fehl)} nicht erzeugbar')


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest='cmd', required=True)
    sp.add_parser('wms')
    s = sp.add_parser('scans'); s.add_argument('--set', required=True); s.add_argument('--farbe', default='sw', choices=['sw', 'rgb', 'cir'])
    s.add_argument('--max-neu', type=int, default=10, help='max. neu versuchte Scans je Befliegung'); s.add_argument('--min-cc', type=float, default=0.2)
    s.add_argument('--ref', default='', help='Befliegung, deren Mosaik als Referenz dient (statt Orthofoto 2026)'); s.add_argument('--retry', action='store_true')
    al = sp.add_parser('alle-scans'); al.add_argument('--parallel', type=int, default=3); al.add_argument('--logdir', default='/tmp/ausschnitt_logs')
    al.add_argument('--max-neu', type=int, default=10); al.add_argument('--min-cc', type=float, default=0.2)
    al.add_argument('--only', default='', help='Komma-Liste von Befliegungen'); al.add_argument('--ref', default=''); al.add_argument('--retry', action='store_true')
    sp.add_parser('index')
    a = ap.parse_args()
    {'wms': cmd_wms, 'scans': cmd_scans, 'alle-scans': cmd_alle, 'index': cmd_index}[a.cmd](a)

if __name__ == '__main__':
    main()
