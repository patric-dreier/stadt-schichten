#!/usr/bin/env python3
"""Sucht Ausschnitte (1144 x 700 m), in denen moeglichst viele Luftbild-Jahrgaenge 1928-2000 vorliegen UND sich viel veraendert hat.

1) Abdeckung: aus den Bildmitten + Bildseiten aller Befliegungen (WFS-Metadaten) wird je Befliegung ein Abdeckungsraster (100 m)
   berechnet; ein Fenster gilt als abgedeckt, wenn >= 90 % seiner Flaeche von Bildern der Befliegung ueberdeckt sind.
2) Veraenderung (Naeherung): 1 - Korrelation bandpass-gefilterter Bilder zwischen amtlichen Epochen (1928, 1953, 2002, 2026)
   je Fenster. Hoher Wert = Bild sieht in dem Fenster zwischen den Epochen sehr verschieden aus (Krieg, Mauer, Neubau, ...).

Aufruf: venv/bin/python werkzeuge/ausschnitt_suche.py [anzahl]"""
import glob, json, os, re, sys, urllib.parse, urllib.request
import cv2, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WFS = os.path.join(ROOT, 'luftbilder', '_metadaten', 'wfs')
CELL, E0, N0, NX, NY = 100, 360000, 5790000, 600, 500
WIN_W, WIN_H = 11, 7                      # Zellen (1100 x 700 m ~ 1144 x 700 m)
SKIP = {'luftbild_1954_sl'}               # Schraegaufnahmen: nicht senkrecht, fuer Zeitreihe ungeeignet


def side_of(p, set_name):
    m = re.search(r'([\d,]+)\s*km', p.get('seitenlaenge') or '')
    if m: return float(m.group(1).replace(',', '.')) * 1000
    fm = re.search(r'([\d,.]+)\s*cm', p.get('format') or '23 cm'); s = re.search(r'luftbild_\d{4}_(\d+)', set_name)
    return float(fm.group(1).replace(',', '.')) / 100 * int(s.group(1)) * 1000 if s else None


def coverage_rasters():
    out = {}
    yy, xx = np.mgrid[0:NY, 0:NX]; cx_all = E0 + (xx + 0.5) * CELL; cy_all = N0 + (yy + 0.5) * CELL
    for f in sorted(glob.glob(os.path.join(WFS, '*.json'))):
        name = os.path.basename(f)[:-5]
        if name in SKIP: continue
        r = np.zeros((NY, NX), bool)
        for x in json.load(open(f))['features']:
            side = side_of(x['properties'], name)
            if not side: continue
            gx, gy = x['geometry']['coordinates'][0]
            if not (E0 < gx < E0 + NX * CELL and N0 < gy < N0 + NY * CELL): continue
            rad = side * 0.46; i0, i1 = int((gx - rad - E0) // CELL), int((gx + rad - E0) // CELL) + 1
            j0, j1 = int((gy - rad - N0) // CELL), int((gy + rad - N0) // CELL) + 1
            i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, NX), min(j1, NY)
            sub = (cx_all[j0:j1, i0:i1] - gx) ** 2 + (cy_all[j0:j1, i0:i1] - gy) ** 2 <= rad * rad
            r[j0:j1, i0:i1] |= sub
        out[name] = r
    return out


def block_mean(r):
    c = np.pad(r.astype(np.float32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return (c[WIN_H:, WIN_W:] - c[:-WIN_H, WIN_W:] - c[WIN_H:, :-WIN_W] + c[:-WIN_H, :-WIN_W]) / (WIN_W * WIN_H)   # [ny-h+1, nx-w+1]


def get_wms(svc, layer, bbox, mpp):
    n = (int((bbox[2] - bbox[0]) / mpp), int((bbox[3] - bbox[1]) / mpp))
    q = urllib.parse.urlencode({'SERVICE': 'WMS', 'VERSION': '1.3.0', 'REQUEST': 'GetMap', 'LAYERS': layer, 'STYLES': '', 'CRS': 'EPSG:25833',
                                'BBOX': ','.join(map(str, bbox)), 'WIDTH': n[0], 'HEIGHT': n[1], 'FORMAT': 'image/png'})
    data = urllib.request.urlopen(f'https://gdi.berlin.de/services/wms/{svc}?{q}', timeout=300).read()
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)


def utm33_to_wgs84(E, N):
    import math
    a = 6378137.0; f = 1 / 298.257222101; k0 = 0.9996; lon0 = math.radians(15); n = f / (2 - f); A = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    b = [n/2 - 2*n**2/3 + 37*n**3/96, n**2/48 + n**3/15, 17*n**3/480]; d = [2*n - 2*n**2/3 - 2*n**3, 7*n**2/3 - 8*n**3/5, 56*n**3/15]
    xi = N / (k0 * A); eta = (E - 500000) / (k0 * A)
    xp = xi - sum(b[j] * math.sin(2*(j+1)*xi) * math.cosh(2*(j+1)*eta) for j in range(3)); ep = eta - sum(b[j] * math.cos(2*(j+1)*xi) * math.sinh(2*(j+1)*eta) for j in range(3))
    chi = math.asin(math.sin(xp) / math.cosh(ep)); lat = chi + sum(d[j] * math.sin(2*(j+1)*chi) for j in range(3))
    return math.degrees(lat), math.degrees(lon0 + math.atan2(math.sinh(ep), math.cos(xp)))


def main():
    top = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    cov = coverage_rasters(); print('Befliegungen:', len(cov))
    years = sorted({int(re.search(r'(\d{4})', n).group(1)) for n in cov})
    # Jahr -> Fenster-Abdeckung (mind. eine Befliegung des Jahres deckt >= 90 % ab)
    ny, nx = NY - WIN_H + 1, NX - WIN_W + 1
    ycov = {y: np.zeros((ny, nx), bool) for y in years}
    for n, r in cov.items():
        y = int(re.search(r'(\d{4})', n).group(1)); ycov[y] |= block_mean(r) >= 0.9
    nyears = sum(ycov[y].astype(np.int16) for y in years)
    print('Jahre moeglich:', len(years), years)
    # ---- Veraenderung (nur Innenstadtbereich, 8 m/px)
    bb = (372000, 5806000, 404000, 5832000); mpp = 8.0
    cache = os.path.join(ROOT, 'luftbilder', '_referenz'); os.makedirs(cache, exist_ok=True)
    imgs = {}
    for key, svc, layer in (('1928', 'luftbild_1928_04', 'c_luftbilder_1928_04_raster'), ('1953', 'luftbild_1953_22', 'c_luftbilder_1953_22_raster'),
                            ('2002', 'dop_2002', 'dop_2002'), ('2026', 'truedop_2026', 'truedop_2026')):
        p = os.path.join(cache, f'epoche_{key}_8m.png')
        if not os.path.exists(p): cv2.imwrite(p, get_wms(svc, layer, bb, mpp))
        imgs[key] = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
    def bp(a): g = a.astype(np.float32); return cv2.GaussianBlur(g, (0, 0), 3) - cv2.GaussianBlur(g, (0, 0), 9)
    B = {k: bp(v) for k, v in imgs.items()}; valid = {k: (v < 250) for k, v in imgs.items()}   # weiss = ausserhalb des Mosaiks
    wpx, hpx = int(1144 / mpp), int(700 / mpp); step = 25                                     # 200 m
    rows = []
    for j in range(0, imgs['2026'].shape[0] - hpx, step):
        for i in range(0, imgs['2026'].shape[1] - wpx, step):
            e = bb[0] + i * mpp; n = bb[3] - (j + hpx) * mpp
            ci, cj = int((e - E0) // CELL), int((n - N0) // CELL)
            if not (0 <= ci < nx and 0 <= cj < ny): continue
            def ncc(a, b):
                if valid[a][j:j + hpx, i:i + wpx].mean() < 0.9 or valid[b][j:j + hpx, i:i + wpx].mean() < 0.9: return None
                A = B[a][j:j + hpx, i:i + wpx]; Bw = B[b][j:j + hpx, i:i + wpx]
                t = A[6:-6, 6:-6]                                              # Schablone ohne Rand, in Bw um bis zu 6 px verschiebbar
                if t.std() < 1e-3: return None
                r = cv2.matchTemplate(Bw, t, cv2.TM_CCOEFF_NORMED); return float(r.max())
            c1, c2, c3 = ncc('1928', '1953'), ncc('1953', '2002'), ncc('1928', '2002')
            if None in (c1, c2, c3): continue
            change = 1 - np.mean([c1, c2, c3])
            rows.append((int(nyears[cj, ci]), float(change), e, n, c1, c2, c3))
    rows = np.array(rows)
    print('Fenster mit allen drei Epochen:', len(rows))
    # Rangfolge: Jahre-Abdeckung zaehlt zuerst (>= 90 % des Maximums), dann Veraenderung
    mx = rows[:, 0].max(); sel = rows[rows[:, 0] >= mx - 2]
    sel = sel[np.argsort(-sel[:, 1])]
    chosen = []
    for r in sel:
        if all(abs(r[2] - c[2]) > 1500 or abs(r[3] - c[3]) > 1200 for c in chosen): chosen.append(r)
        if len(chosen) >= top: break
    print(f'\nBeste Fenster (>= {int(mx) - 2} von max. {int(mx)} Jahren), sortiert nach Veraenderung:')
    print('  Jahre  Veraend.  minE     minN       (NCC 28-53 / 53-02 / 28-02)')
    for r in chosen:
        la, lo = utm33_to_wgs84(r[2] + 572, r[3] + 350)
        print(f'  {int(r[0]):4d}   {r[1]:.3f}   {int(r[2])}  {int(r[3])}   ({r[4]:.2f} / {r[5]:.2f} / {r[6]:.2f})   Mitte {la:.4f}, {lo:.4f}')
    json.dump([{'jahre': int(r[0]), 'veraenderung': round(float(r[1]), 3), 'minx': int(r[2]), 'miny': int(r[3])} for r in chosen],
              open(os.path.join(cache, 'kandidaten.json'), 'w'), indent=1)
    # Referenz: das aktuelle Fenster (Potsdamer Platz)
    pp = (389020, 5818697)
    near = rows[(np.abs(rows[:, 2] - pp[0]) < 150) & (np.abs(rows[:, 3] - pp[1]) < 150)]
    if len(near): print(f'\nZum Vergleich Potsdamer Platz: {int(near[0, 0])} Jahre, Veraenderung {near[0, 1]:.3f}')
    print('Verteilung Veraenderung (Perzentile 10/50/90/99):', np.percentile(rows[:, 1], [10, 50, 90, 99]).round(3))


if __name__ == '__main__':
    main()
