#!/usr/bin/env python3
"""Pilot: georeferenziert historische Einzelscans einer Befliegung automatisch gegen das aktuelle
True-Orthofoto (SIFT-Merkmale + RANSAC-Aehnlichkeitstransformation) und setzt sie fuer den
Ausschnitt zu einem Mosaik in den drei Zoomstufen zusammen.

Aufruf:
  python3 werkzeuge/georef_befliegung.py --set luftbild_1989_10 --id 1989 --label "Luftbilder 1989, 1:10 000"
Braucht numpy, pillow, opencv-python-headless."""
import argparse, glob, json, math, os, re, sys, time, urllib.parse, urllib.request
import cv2, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, 'luftbilder', '_metadaten', 'wfs')
SCANS = os.path.join(ROOT, 'luftbilder', 'einzelscans')
PROTO = os.path.join(ROOT, 'prototyp')
RAW = json.load(open(os.path.join(PROTO, 'daten', 'zeitreihe_roh.json')))
FRAME, FOCUS = tuple(RAW['frame']), tuple(RAW['focus'])
PX_W, PX_H = RAW['px']
LEVELS = {k: v['factor'] for k, v in RAW['levels'].items()}
REF_WMS, REF_LAYER = 'https://gdi.berlin.de/services/wms/truedop_2026', 'truedop_2026'
REF_MPP = 1.5

def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

def level_bbox(f):
    hw, hh = (FRAME[2]-FRAME[0]) // (2*f), (FRAME[3]-FRAME[1]) // (2*f)
    return (FOCUS[0]-hw, FOCUS[1]-hh, FOCUS[0]+hw, FOCUS[1]+hh)

def http(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'luftbild-zeitreihe/1.0'}), timeout=300) as r:
                return r.headers.get('Content-Type', ''), r.read()
        except Exception as e:
            log('  Fehler', repr(e)); time.sleep(5)
    return '', b''

def side_of(p):
    m = re.search(r'([\d,]+)\s*km', p.get('seitenlaenge') or '')
    return float(m.group(1).replace(',', '.')) * 1000 if m else None

def fmt_cm_of(p):
    return float(re.search(r'([\d,.]+)\s*cm', p.get('format') or '23 cm').group(1).replace(',', '.'))

def side_fallback(set_name, p):
    """Bodenseite des Bildes, wenn der Dienst keine 'seitenlaenge' liefert: Filmformat x Nenn-Massstab aus dem Dienstnamen."""
    m = re.search(r'luftbild_\d{4}_(\d+)', set_name)
    return fmt_cm_of(p) / 100.0 * int(m.group(1)) * 1000 if m else None

def valid_mask(g):
    """Fotobereich ohne schwarzen Rahmen/Datenstreifen: Bounding-Box der groessten hellen Komponente, leicht geschrumpft."""
    h, w = g.shape
    k = max(1, w // 400)
    small = cv2.resize(g, (w // k, h // k), interpolation=cv2.INTER_AREA)
    b = cv2.morphologyEx((small > 35).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=4)
    mask = np.zeros((h, w), np.uint8)
    if n > 1:
        i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); x, y, bw, bh = [int(v) for v in st[i, :4]]
        if bw * bh >= 0.4 * small.shape[0] * small.shape[1]:
            pad = int(0.012 * min(bw, bh))
            mask[(y + pad) * k:(y + bh - pad) * k, (x + pad) * k:(x + bw - pad) * k] = 255
            return mask
    mask[int(0.03 * h):int(0.97 * h), int(0.10 * w):int(0.985 * w)] = 255     # Rueckfall: feste Raender
    return mask

CELLS = [(x, y) for x in range(FRAME[0] + 100, FRAME[2], 200) for y in range(FRAME[1] + 100, FRAME[3], 200)]

def pick_frames(feats, max_frames, set_name='', need=None, exclude=()):
    """Greedy-Ueberdeckung der noch fehlenden Zellen des Ausschnitts mit moeglichst wenigen Bildern (Kreise um die Bildmitte)."""
    left = set(range(len(CELLS))) if need is None else set(need)
    cand = []
    for x in feats:
        p = x['properties']; side = side_of(p) or side_fallback(set_name, p); gx, gy = x['geometry']['coordinates'][0]
        if not side or p.get('schluessel') in exclude: continue
        r = side * 0.5 * 0.92
        cov = {i for i, (cx, cy) in enumerate(CELLS) if (cx-gx)**2 + (cy-gy)**2 <= r*r}
        if cov: cand.append((x, cov, side))
    chosen = []
    while left and len(chosen) < max_frames:
        best = max(cand, key=lambda c: len(c[1] & left), default=None)
        if not best or not (best[1] & left): break
        chosen.append(best); left -= best[1]; cand.remove(best)
    return chosen, len(left), len(CELLS)

def dog(img, s1, s2):
    g = img.astype(np.float32)
    return cv2.GaussianBlur(g, (0, 0), s1) - cv2.GaussianBlur(g, (0, 0), s2)

def S(f):      # Scan-Pixel (Pixelmitte = ganzzahlig) -> verkleinertes Bild, Faktor f
    return np.array([[f, 0, 0.5*f - 0.5], [0, f, 0.5*f - 0.5], [0, 0, 1.0]])

def T(m, bbox):  # Referenz-Pixel bei m Meter/Pixel -> UTM
    return np.array([[m, 0, bbox[0] + 0.5*m], [0, -m, bbox[3] - 0.5*m], [0, 0, 1.0]])

REF_LOCAL = None   # (Graubild mit 2 m/px, bbox) - ersetzt das Orthofoto 2026 als Referenz (z. B. bereits eingepasstes 1984er-Mosaik)

def fetch_ref(gx, gy, half, mpp):
    bbox = (gx-half, gy-half, gx+half, gy+half); n = int(round(2*half/mpp))
    if REF_LOCAL is not None:
        arr, bb = REF_LOCAL                                   # Pixel (X,Y) <-> E = bb[0] + (X+0.5)*2, N = bb[3] - (Y+0.5)*2
        A = np.array([[mpp/2, 0, (bbox[0] + 0.5*mpp - bb[0]) / 2 - 0.5], [0, mpp/2, (bb[3] - (bbox[3] - 0.5*mpp)) / 2 - 0.5]], np.float64)
        return cv2.warpAffine(arr, A, (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=int(arr.mean())), bbox
    q = urllib.parse.urlencode({'SERVICE':'WMS','VERSION':'1.3.0','REQUEST':'GetMap','LAYERS':REF_LAYER,'STYLES':'','CRS':'EPSG:25833',
                                'BBOX':','.join(f'{v:.3f}' for v in bbox),'WIDTH':n,'HEIGHT':n,'FORMAT':'image/png'})
    ct, data = http(f'{REF_WMS}?{q}')
    ref = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    return ref, bbox

def match(scan_gray, side, fmt_cm, dpi, gx, gy):
    """Zweistufige automatische Georeferenzierung gegen das aktuelle True-Orthofoto.
    1) grob: Schablonenabgleich bandpass-gefilterter Bilder ueber alle Drehwinkel (8 m/px)
    2) fein: ECC-Optimierung einer affinen Transformation bei 4 und 2 m/px
    Liefert (2x3-Matrix Scan-Pixel -> UTM, Info-Dict) oder (None, Info)."""
    info = {}
    h, w = scan_gray.shape
    nat = (side / (fmt_cm / 100.0)) * 25.4e-3 / dpi            # m je Scan-Pixel aus dem Massstab (nominal)
    half = side * 0.5 + 600
    ref2, bbox = fetch_ref(gx, gy, half, 2.0)
    if ref2 is None: info['fehler'] = 'Referenz fehlt'; return None, info
    ref4 = cv2.resize(ref2, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    ref8 = cv2.resize(ref2, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)

    # ---- 1) grob bei 8 m/px
    f8 = nat / 8.0
    ds8 = cv2.resize(scan_gray, None, fx=f8, fy=f8, interpolation=cv2.INTER_AREA); H, W = ds8.shape
    Er, Es = dog(ref8, 2, 6), dog(ds8, 2, 6)
    cx, cy = W * 0.54, H * 0.5; tw = int(min(W, H) * 0.55)
    cands = []
    for ang in np.arange(-180, 180, 2.0):
        M = cv2.getRotationMatrix2D((cx, cy), float(ang), 1.0)
        R = cv2.warpAffine(Es, M, (W, H))
        tpl = R[int(cy - tw/2):int(cy + tw/2), int(cx - tw/2):int(cx + tw/2)]
        r = cv2.matchTemplate(Er, tpl, cv2.TM_CCOEFF_NORMED); _, mx, _, loc = cv2.minMaxLoc(r)
        cands.append((mx, float(ang), loc, M))
    cands.sort(key=lambda c: -c[0]); mx, ang, loc, M = cands[0]
    second = next((c[0] for c in cands if abs(((c[1] - ang + 180) % 360) - 180) > 10), 0.0)
    info.update(grob_score=round(mx, 3), grob_zweit=round(second, 3), grob_winkel=ang)
    if mx < 0.12 or mx < 1.25 * second:
        info['fehler'] = 'grober Abgleich nicht eindeutig'; return None, info
    dx, dy = loc[0] - (cx - tw/2), loc[1] - (cy - tw/2)
    A8 = np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1.0]]) @ np.vstack([M, [0, 0, 1.0]])
    U = T(8.0, bbox) @ A8 @ S(f8)                                 # Scan voll -> UTM (grob)

    # ---- 2) fein per ECC
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 150, 1e-6)
    for m, ref, (s1, s2) in ((4.0, ref4, (3, 9)), (2.0, ref2, (4, 12))):
        f = nat / m
        ds = cv2.resize(scan_gray, None, fx=f, fy=f, interpolation=cv2.INTER_AREA); hh, ww = ds.shape
        mask = valid_mask(ds)                                                        # Rahmen/Datenstreifen ausblenden
        W0 = (S(f) @ np.linalg.inv(U) @ T(m, bbox))[:2].astype(np.float32)        # Referenz-Pixel -> Scan-Pixel
        try:
            cc, Wm = cv2.findTransformECC(dog(ref, s1, s2), dog(ds, s1, s2), W0, cv2.MOTION_AFFINE, crit, mask, 5)
        except cv2.error as e:
            info['fehler'] = f'ECC {m:g} m/px: {str(e)[:60]}'; return None, info
        info[f'ecc_{m:g}'] = round(float(cc), 3)
        U = T(m, bbox) @ np.linalg.inv(np.vstack([Wm, [0, 0, 1.0]])) @ S(f)
    det = abs(np.linalg.det(U[:2, :2])); info['massstab_m_px'] = round(math.sqrt(det), 4); info['nominal_m_px'] = round(nat, 4)
    info['drehung_grad'] = round(math.degrees(math.atan2(U[1, 0], U[0, 0])), 2)
    return U[:2], info

def warp_mosaic(items, bbox, mpp, color=False, size=None, fill=255):
    """Setzt georeferenzierte Scans zu einem Mosaik fuer bbox zusammen (Gewichtung: bildmittennah, Rahmen ausgeblendet).
    items: [(Pfad, 2x3-Matrix Scan-Pixel -> UTM)]. Liefert (Bild, Anteil abgedeckter Pixel)."""
    if size: W, H = size
    else: W = int(round((bbox[2]-bbox[0]) / mpp)); H = int(round((bbox[3]-bbox[1]) / mpp))
    mpp = mpp or (bbox[2]-bbox[0]) / W
    O = np.array([[(bbox[2]-bbox[0]) / W, 0, bbox[0]], [0, -(bbox[3]-bbox[1]) / H, bbox[3]], [0, 0, 1]])   # Ausgabe-px -> UTM
    ch = 3 if color else 1
    acc = np.zeros((H, W, ch), np.float32); wsum = np.zeros((H, W), np.float32)
    for path, M in items:
        g = cv2.imread(path, cv2.IMREAD_COLOR if color else cv2.IMREAD_GRAYSCALE)
        M3 = np.vstack([M, [0, 0, 1]]); scale = math.sqrt(abs(np.linalg.det(M3[:2, :2])))   # m je Scan-px
        k = max(1.0, mpp / scale)
        gs = cv2.resize(g, None, fx=1/k, fy=1/k, interpolation=cv2.INTER_AREA) if k > 1.01 else g
        K = np.array([[1/k, 0, 0], [0, 1/k, 0], [0, 0, 1]]) if k > 1.01 else np.eye(3)
        out2scan = (K @ np.linalg.inv(M3) @ O)[:2]
        valid = valid_mask(cv2.cvtColor(gs, cv2.COLOR_BGR2GRAY) if color else gs)
        dist = cv2.distanceTransform(valid, cv2.DIST_L2, 3)
        wimg = (np.clip(dist / (0.12 * min(gs.shape[:2])), 0, 1) ** 3).astype(np.float32)   # bildmittennahe Bereiche bevorzugen
        wi = cv2.warpAffine(wimg, out2scan, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)
        gi = cv2.warpAffine(gs, out2scan, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0).astype(np.float32)
        if gi.ndim == 2: gi = gi[..., None]
        acc += gi * wi[..., None]; wsum += wi
    out = np.where(wsum[..., None] > 1e-3, acc / np.maximum(wsum, 1e-3)[..., None], fill).astype(np.uint8)
    return (out[..., 0] if not color else out), float((wsum > 1e-3).mean())

def process(x, side, d, min_cc):
    """Scan laden, georeferenzieren. Liefert (Eintrag fuer den Report, Matrix oder None)."""
    p = x['properties']; gx, gy = x['geometry']['coordinates'][0]
    url = p['download'].strip(); path = os.path.join(d, os.path.basename(url))
    if not os.path.exists(path):
        ct, data = http(url)
        if not data: log('  Download fehlgeschlagen', url); return None, None
        tmp = path + f'.part{os.getpid()}'; open(tmp, 'wb').write(data); os.replace(tmp, path); time.sleep(0.5)
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if g is None: log('  Bild nicht lesbar', path); return None, None
    dpi = float(re.search(r'(\d+)', p.get('aufloesung') or '800').group(1))
    M, info = match(g, side, fmt_cm_of(p), dpi, gx, gy)
    ok = M is not None and info.get('ecc_2', 0.0) >= min_cc
    log(f'  {os.path.basename(path):24s} {"OK" if ok else "VERWORFEN"} {info}')
    return {'datei': os.path.basename(path), 'schluessel': p.get('schluessel'), 'ok': bool(ok), 'info': info, 'matrix': None if M is None else M.tolist(),
            'side': side, 'mitte': [gx, gy]}, (M if ok else None)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--set', required=True); ap.add_argument('--id', required=True); ap.add_argument('--label', default='')
    ap.add_argument('--max-frames', type=int, default=24, help='Obergrenze fuer insgesamt versuchte Scans'); ap.add_argument('--min-cc', type=float, default=0.2)
    ap.add_argument('--reuse', action='store_true', help='vorhandene Georeferenzierung (georef_report.json) wiederverwenden, nur Mosaik neu bauen')
    a = ap.parse_args()
    feats = json.load(open(os.path.join(META, a.set + '.json')))['features']
    d = os.path.join(SCANS, a.set); os.makedirs(d, exist_ok=True)
    rp = os.path.join(d, 'georef_report.json')
    report, items = [], []
    if a.reuse and os.path.exists(rp):
        report = json.load(open(rp))
        items = [(os.path.join(d, r['datei']), np.array(r['matrix'])) for r in report if r['ok']]
        log(f'{a.set}: Wiederverwendung, {len(items)} georeferenzierte Bilder')
    else:
        tried, covered = set(), set()
        for rnd in range(1, 4):                       # Runde 1: Grundueberdeckung, danach Nachrunden fuer Luecken
            need = set(range(len(CELLS))) - covered
            budget = a.max_frames - len(tried)
            if not need or budget <= 0: break
            picks, uncovered, ncell = pick_frames(feats, budget, a.set, need, tried)
            if not picks: break
            log(f'{a.set}: Runde {rnd}: {len(picks)} Bilder, fehlende Zellen {len(need)}/{ncell}')
            for x, cov, side in picks:
                entry, M = process(x, side, d, a.min_cc)
                tried.add(x['properties'].get('schluessel'))
                if entry is None: continue
                report.append(entry)
                if M is not None: items.append((os.path.join(d, entry['datei']), M)); covered |= cov
        json.dump(report, open(rp, 'w'), indent=1)
    log(f'{a.set}: {len(items)}/{len(report)} Bilder georeferenziert')
    if not items: return
    files = {}
    for lv, f in LEVELS.items():
        bbox = level_bbox(f); mpp = (bbox[2]-bbox[0]) / PX_W
        img, cov = warp_mosaic(items, bbox, mpp)
        od = os.path.join(PROTO, 'bilder', lv); os.makedirs(od, exist_ok=True)
        cv2.imwrite(os.path.join(od, f'{a.id}.jpg'), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
        files[lv] = f'bilder/{lv}/{a.id}.jpg'
        log(f'  {lv}: {img.shape[1]}x{img.shape[0]} px, Abdeckung {cov*100:.0f} %')
        if lv == 'z100': cov100 = cov
    # in die Zeitreihe eintragen (wird von zeitreihe_auswerten.py zugemischt)
    zp = os.path.join(PROTO, 'daten', 'zusatz_serien.json')
    zs = json.load(open(zp)) if os.path.exists(zp) else []
    zs = [z for z in zs if z['id'] != a.id]
    year = int(re.search(r'luftbild_(\d{4})', a.set).group(1))
    zs.append({'id': a.id, 'year': year, 'label': a.label or f'Luftbilder {year} (automatisch georeferenzierte Einzelscans)',
               'kind': 'scan-mosaik', 'season': 'sw', 'source_set': a.set, 'frames_used': len(items), 'frames_tried': len(report),
               'coverage_z100': round(float(cov100), 3), 'files': files})
    json.dump(zs, open(zp, 'w'), indent=1, ensure_ascii=False)

if __name__ == '__main__':
    main()
