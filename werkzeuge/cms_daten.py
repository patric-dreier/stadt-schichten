#!/usr/bin/env python3
"""Baut die CMS-Daten (Divhunt) für die Projekte aus web_auswahl.json + den Upload-Antworten (upload_log2/).

  python3 werkzeuge/cms_daten.py schichten <kurz> [...]   -> JSON-Liste der Zeitschichten-Einträge (zum Anlegen)
  python3 werkzeuge/cms_daten.py projekt <kurz> <ids.json> -> JSON des Projekt-Eintrags (ids.json: Zeitschichten-IDs)
  python3 werkzeuge/cms_daten.py stand                    -> welche Projekte vollständig hochgeladen sind"""
import json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, 'stadt-schichten-web')
PROFILE = json.load(open(os.path.join(ROOT, 'werkzeuge', 'ausschnitte.json')))
AUSWAHL = json.load(open(os.path.join(WEB, 'web_auswahl.json')))
PROFIL = {'spreebogen': 'test2-spreebogen', 'potsdamer-platz': 'potsdamer-platz', 'bernauer-strasse': 'bernauer-strasse',
          'checkpoint-charlie': 'checkpoint-charlie', 'gleisdreieck': 'gleisdreieck', 'hansaviertel': 'hansaviertel',
          'oberbaumbruecke': 'oberbaum', 'maerkisches-viertel': 'maerkisches-viertel', 'mauerverlauf-mitte': 'mauer-mitte',
          'brandenburger-tor': 'brandenburger-tor'}
# Ortsname (Kurzform für Zeitschichten-Namen), Titel, "Zu sehen", Verlauf
TEXTE = {
    'spreebogen': ('Spreebogen', 'Spreebogen, Berlin-Tiergarten',
                   'Zu sehen: die Spreeschleife mit Reichstagsgebäude, Platz der Republik, Kanzleramt, Paul-Löbe- und Marie-Elisabeth-Lüders-Haus sowie dem Haus der Kulturen der Welt.',
                   '1928 noch dichtes Alsenviertel mit Siegessäule vor dem Reichstag, nach dem Krieg Brache, bis 1989 Grenzgebiet an der Mauer, seit den 1990ern Regierungsviertel.'),
    'potsdamer-platz': ('Potsdamer Platz', 'Potsdamer Platz, Berlin-Mitte',
                        'Zu sehen: Potsdamer Platz und Leipziger Platz mit Sony Center und Philharmonie, im Westen der Tiergarten.',
                        'Vor dem Krieg einer der belebtesten Plätze Europas, 1945 zerstört, bis 1989 Brache an der Mauer, seit den 1990ern die große Baustelle und das neue Quartier.'),
    'bernauer-strasse': ('Bernauer Straße', 'Bernauer Straße, Berlin-Mitte',
                         'Zu sehen: die Bernauer Straße mit dem Mauerstreifen der Gedenkstätte Berliner Mauer und der Kapelle der Versöhnung.',
                         'Bis 1961 dichte Bebauung beiderseits der Straße, danach wurden die Wohnhäuser an der Grenze geräumt und abgerissen, bis 1989 Todesstreifen, seit den 1990ern Gedenkstätte.'),
    'checkpoint-charlie': ('Checkpoint Charlie', 'Checkpoint Charlie, Berlin-Mitte',
                           'Zu sehen: die Friedrichstraße mit dem ehemaligen Grenzübergang Checkpoint Charlie zwischen Kreuzberg und Mitte.',
                           '1928 dichte Friedrichstadt, nach dem Krieg Lücken und Brachen, 1961–1990 Mauer und Grenzübergang mitten in der Straße, seit den 1990ern neue Block- und Geschäftshäuser.'),
    'gleisdreieck': ('Gleisdreieck', 'Gleisdreieck, Berlin-Kreuzberg',
                     'Zu sehen: das Gleisdreieck mit den Hochbahntrassen, die früheren Bahnflächen am Anhalter Bahnhof und der Landwehrkanal.',
                     '1928 eines der größten Bahnareale der Stadt, nach 1945 Stilllegung und Brache, vom Anhalter Bahnhof bleibt nur der Portikus, seit 2011 Park am Gleisdreieck.'),
    'hansaviertel': ('Hansaviertel', 'Hansaviertel, Berlin-Mitte',
                     'Zu sehen: das Hansaviertel zwischen Spree, Stadtbahn und Tiergarten mit den Bauten der Interbau 1957.',
                     '1928 dichtes Gründerzeitviertel, im Krieg weitgehend zerstört, ab 1957 Neubau als Interbau-Ausstellung mit Zeilenbauten und Punkthochhäusern im Grünen.'),
    'oberbaumbruecke': ('Oberbaumbrücke', 'Oberbaumbrücke, Berlin-Friedrichshain-Kreuzberg',
                        'Zu sehen: die Oberbaumbrücke über die Spree, am Friedrichshainer Ufer die East Side Gallery.',
                        'Die Spree war hier Grenze: Mauer am Friedrichshainer Ufer (heute East Side Gallery), die Brücke Grenzübergang für Fußgänger, nach 1990 Neubauten an beiden Ufern.'),
    'maerkisches-viertel': ('Märkisches Viertel', 'Märkisches Viertel, Berlin-Reinickendorf',
                            'Zu sehen: die Großsiedlung Märkisches Viertel mit ihren Hochhausringen und die Siedlungen ringsum.',
                            '1928 Felder und Kleingärten am Stadtrand, ab 1963 entsteht in wenigen Jahren die Großsiedlung des West-Berliner Wohnungsbaus.'),
    'mauerverlauf-mitte': ('Mauerverlauf Mitte', 'Mauerverlauf, Berlin-Mitte',
                           'Zu sehen: der Innenstadtabschnitt der Mauer mit Reichstag, Brandenburger Tor, Tiergarten, Potsdamer Platz und Checkpoint Charlie.',
                           '1928 dichte Mitte, nach dem Krieg Trümmerflächen, bis 1989 zieht sich der Grenzstreifen als helles Band durch die Stadt, danach die Neubebauung.'),
    'brandenburger-tor': ('Brandenburger Tor', 'Brandenburger Tor, Berlin-Mitte',
                          'Zu sehen: der Pariser Platz mit Brandenburger Tor, im Westen der Tiergarten und die Straße des 17. Juni.',
                          'Das Tor stand 1961–1989 im Grenzstreifen, der Pariser Platz war Sperrgebiet. Nach 1990 wurde der Platz wieder geschlossen bebaut.'),
}
BILD_BREITE_M = 860 * 0.0254 / 96          # Bildbreite im Entwurf: 860 CSS-Pixel (1728er Frame) = 22,75 cm bei 96 ppi


def utm33_to_wgs84(E, N):
    a = 6378137.0; f = 1 / 298.257222101; k0 = 0.9996; lon0 = math.radians(15); n = f / (2 - f)
    A = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    b = [n/2 - 2*n**2/3 + 37*n**3/96, n**2/48 + n**3/15, 17*n**3/480]; d = [2*n - 2*n**2/3 - 2*n**3, 7*n**2/3 - 8*n**3/5, 56*n**3/15]
    xi = N / (k0 * A); eta = (E - 500000) / (k0 * A)
    xp = xi - sum(b[j] * math.sin(2*(j+1)*xi) * math.cosh(2*(j+1)*eta) for j in range(3))
    ep = eta - sum(b[j] * math.cos(2*(j+1)*xi) * math.sinh(2*(j+1)*eta) for j in range(3))
    chi = math.asin(math.sin(xp) / math.cosh(ep)); lat = chi + sum(d[j] * math.sin(2*(j+1)*chi) for j in range(3))
    return math.degrees(lat), math.degrees(lon0 + math.atan2(math.sinh(ep), math.cos(xp)))


def massstab(breite_m):
    m = breite_m / BILD_BREITE_M; e = 10 ** (len(str(int(m))) - 2); r = int(round(m / e) * e)
    return 'Maßstab ca. 1:' + f'{r:,}'.replace(',', ' ')


def upload_id(kurz, jahr):
    f = os.path.join(WEB, 'upload_log2', f'{kurz}_{jahr}.webp.json')
    return json.load(open(f))['upload']['id'] if os.path.exists(f) else None


def de(x): return f'{x:.4f}'.replace('.', ',')


def schichten(kurz):
    ort = TEXTE[kurz][0]
    return [{'name': f'{ort} {x["jahr"]}', 'published': True, 'jahr': x['jahr'], 'bild': upload_id(kurz, x['jahr']), 'art': x['art']}
            for x in AUSWAHL[kurz]]


def projekt(kurz, ids):
    p = PROFILE[PROFIL[kurz]]; x0, y0, x1, y1 = p['bbox']; lat, lon = p['mitte_wgs84']
    sw = utm33_to_wgs84(x0, y0); no = utm33_to_wgs84(x1, y1)
    jahre = [x['jahr'] for x in AUSWAHL[kurz]]
    titel_jahr = 1959 if 1959 in jahre else 1953
    return {'name': TEXTE[kurz][1], 'slug': kurz, 'published': True,
            'ausschnitt': f'Ausschnitt {x1 - x0} × {y1 - y0} m', 'massstab': massstab(x1 - x0),
            'mitte': f'Mitte {de(lat)}° N, {de(lon)}° O',
            'ecken': f'(SW {de(sw[0])}° N / {de(sw[1])}° O – NO {de(no[0])}° N / {de(no[1])}° O)',
            'zeitraum': f'Luftbilder {jahre[0]}–{jahre[-1]}', 'titelbild': upload_id(kurz, titel_jahr),
            'zu-sehen': TEXTE[kurz][2], 'verlauf': TEXTE[kurz][3],
            'quelle': f'Luftbilder {jahre[0]}–{jahre[-1]}: Geoportal Berlin (dl-de/zero-2.0).', 'schichten': ids}


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'stand':
        for k, liste in AUSWAHL.items():
            fehlt = [x['jahr'] for x in liste if not upload_id(k, x['jahr'])]
            print(f'{k:20s} {len(liste) - len(fehlt):2d}/{len(liste)}', '' if not fehlt else f'fehlt: {fehlt}')
    elif cmd == 'schichten':
        out = [s for k in sys.argv[2:] for s in schichten(k)]
        assert all(s['bild'] for s in out), 'Upload fehlt'
        print(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    elif cmd == 'projekt':
        print(json.dumps(projekt(sys.argv[2], json.load(open(sys.argv[3]))), ensure_ascii=False, separators=(',', ':')))
    elif cmd == 'massstab':
        for k in PROFIL: x0, _, x1, _ = PROFILE[PROFIL[k]]['bbox']; print(k, x1 - x0, massstab(x1 - x0))
