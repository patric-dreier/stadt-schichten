#!/usr/bin/env python3
"""Exportiert fuer einen festen Ausschnitt alle georeferenzierten Berliner Luftbild-Jahrgaenge
per WMS (gdi.berlin.de) in drei Vergroesserungsstufen (100 %, 200 %, 400 %).

Aufruf:  python3 -I werkzeuge/export_zeitreihe.py prototyp
Anpassen: FRAME (Ausschnitt), FOCUS (Mittelpunkt der Zoomstufen), SERIES (Jahrgaenge).
Nur Standardbibliothek. Vorhandene Dateien werden uebersprungen."""
import json, os, sys, time, urllib.parse, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else 'prototyp'

# Ausschnitt = Screenshot des Nutzers (1514 x 948 px bei 4,000 m/px), ETRS89 / UTM 33N
FRAME = (386526, 5817480, 392582, 5821272)           # minx, miny, maxx, maxy
FOCUS = ((FRAME[0] + FRAME[2]) // 2, (FRAME[1] + FRAME[3]) // 2)   # Mitte der Zoomstufen
LEVELS = {'z100': 1, 'z200': 2, 'z400': 4}           # Vergroesserungsfaktor
PX_W, PX_H = 3028, 1896                              # Bildgroesse je Stufe (2x Screenshot, scharf auf Retina)

# (id, Jahr, Beschriftung, WMS-Dienst, Layer, Art)
SERIES = [
 ('1928', 1928, 'Luftbildmosaik 1928, 1:4 000',          'luftbild_1928_04',     'c_luftbilder_1928_04_raster', 'mosaik'),
 ('1953', 1953, 'Luftbildmosaik 1953, 1:22 000',         'luftbild_1953_22',     'c_luftbilder_1953_22_raster', 'mosaik'),
 ('1989', 1989, 'Luftbilder 1989 (nur Mauerstreifen)',   'berlinermauer',        'e_luftbilder1989',            'teilgebiet'),
 ('2002', 2002, 'Orthofoto 2002, s/w, 40 cm',            'dop_2002',             'dop_2002',                    'dop'),
 ('2004', 2004, 'Orthofoto 2004, 25 cm',                 'dop_2004',             'dop_2004',                    'dop'),
 ('2005', 2005, 'Orthofoto 2005, Color-Infrarot',        'dop_2005_cir',         'dop_2005_cir',                'dop'),
 ('2006', 2006, 'Orthofoto 2006, s/w, 15 cm',            'dop_2006',             'dop_2006',                    'dop'),
 ('2007', 2007, 'Orthofoto 2007, 20 cm',                 'dop_2007',             'dop_2007',                    'dop'),
 ('2009', 2009, 'Orthofoto 2009, 20 cm',                 'dop_2009',             'dop_2009',                    'dop'),
 ('2010', 2010, 'Orthofoto 2010, 20 cm',                 'dop_2010',             'dop_2010_rgb',                'dop'),
 ('2011', 2011, 'Orthofoto 2011, 20 cm',                 'dop_2011',             'dop_2011',                    'dop'),
 ('2012', 2012, 'Orthofoto 2012 (nur Berliner Sueden)',  'dop_2012',             'dop_2012',                    'dop'),
 ('2013', 2013, 'True-Orthofoto 2013, 20 cm',            'truedop_2013',         'truedop_2013',                'truedop'),
 ('2014', 2014, 'Orthofoto 2014, 20 cm',                 'dop_2014',             'dop_2014',                    'dop'),
 ('2015', 2015, 'Orthofoto 2015, 20 cm',                 'dop_2015',             'dop_2015_rgb',                'dop'),
 ('2016', 2016, 'Orthofoto 2016, 20 cm',                 'dop_2016',             'dop_2016',                    'dop'),
 ('2017', 2017, 'Orthofoto 2017, 20 cm',                 'dop_2017',             'dop_2017',                    'dop'),
 ('2018', 2018, 'Orthofoto 2018, 20 cm (Bildflug 19.3./7.4.)', 'dop_2018',        'dop_2018',                    'dop'),
 ('2019', 2019, 'Orthofoto 2019, 20 cm (Bildflug 1./6.4.)',    'dop_2019',        'dop_2019',                    'dop'),
 ('2020', 2020, 'True-Orthofoto 2020 (Bildflug August)', 'truedop_2020_sommer',  'truedop_2020_sommer_rgb',     'truedop'),
 ('2021', 2021, 'Orthofoto 2021, 20 cm',                 'dop_2021',             'dop_2021_rgb',                'dop'),
 ('2022', 2022, 'True-Orthofoto 2022, 20 cm',            'truedop_2022',         'truedop_2022',                'truedop'),
 ('2023', 2023, 'True-Orthofoto 2023, 20 cm',            'truedop_2023',         'truedop_2023',                'truedop'),
 ('2023s',2023, 'True-Orthofoto 2023 Sommer',            'truedop_2023_sommer',  'truedop_2023_senweb',         'truedop'),
 ('2024', 2024, 'True-Orthofoto 2024, 20 cm',            'truedop_2024',         'truedop_2024',                'truedop'),
 ('2025', 2025, 'Orthofoto 2025 Fruehjahr, 20 cm',       'dop_2025_fruehjahr',   'dop_2025',                    'dop'),
 ('2025s',2025, 'True-Orthofoto 2025 Sommer',            'truedop_2025_sommer',  'truedop_2025_sommer_rgb',     'truedop'),
 ('2026', 2026, 'True-Orthofoto 2026, 20 cm',            'truedop_2026',         'truedop_2026',                'truedop'),
]

def level_bbox(f):
    hw, hh = (FRAME[2]-FRAME[0]) // (2*f), (FRAME[3]-FRAME[1]) // (2*f)
    return (FOCUS[0]-hw, FOCUS[1]-hh, FOCUS[0]+hw, FOCUS[1]+hh)

def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

def fetch(svc, layer, bbox):
    q = urllib.parse.urlencode({'SERVICE':'WMS','VERSION':'1.3.0','REQUEST':'GetMap','LAYERS':layer,'STYLES':'',
        'CRS':'EPSG:25833','BBOX':','.join(map(str,bbox)),'WIDTH':PX_W,'HEIGHT':PX_H,'FORMAT':'image/jpeg'})
    url = f'https://gdi.berlin.de/services/wms/{svc}?{q}'
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'luftbild-zeitreihe/1.0'}), timeout=300) as r:
                ctype, data = r.headers.get('Content-Type',''), r.read()
            if 'image/jpeg' in ctype: return data
            log('  Dienstfehler:', ctype, data[:160])
        except Exception as e:
            log('  Fehler:', repr(e))
        time.sleep(8)
    return None

def main():
    meta = {'crs':'EPSG:25833','frame':FRAME,'focus':FOCUS,'px':[PX_W,PX_H],
            'levels':{k:{'factor':f,'bbox':level_bbox(f)} for k,f in LEVELS.items()},'series':[]}
    for sid, year, label, svc, layer, kind in SERIES:
        entry = {'id':sid,'year':year,'label':label,'kind':kind,'wms':f'https://gdi.berlin.de/services/wms/{svc}','layer':layer,'files':{}}
        for lv, f in LEVELS.items():
            d = os.path.join(OUT, 'bilder', lv); os.makedirs(d, exist_ok=True)
            path = os.path.join(d, f'{sid}.jpg')
            if not (os.path.exists(path) and os.path.getsize(path) > 20000):
                data = fetch(svc, layer, level_bbox(f))
                if data is None: log('FEHLT', sid, lv); continue
                open(path, 'wb').write(data); log('ok', sid, lv, f'{len(data)/1e6:.1f} MB'); time.sleep(1)
            entry['files'][lv] = f'bilder/{lv}/{sid}.jpg'
        meta['series'].append(entry)
    os.makedirs(os.path.join(OUT,'daten'), exist_ok=True)
    json.dump(meta, open(os.path.join(OUT,'daten','zeitreihe_roh.json'),'w'), indent=1, ensure_ascii=False)
    log('FERTIG', len(meta['series']), 'Jahrgaenge')

if __name__ == '__main__':
    main()
