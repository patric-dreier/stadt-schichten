#!/usr/bin/env python3
"""Schreibt je Ausschnitt-Ordner eine kleine Infodatei  00_Ausschnitt-Info.txt  (Ort, Maße, Koordinaten, Jahrgänge).

  python3 werkzeuge/ausschnitt_info.py            # alle Profile
  python3 werkzeuge/ausschnitt_info.py hansaviertel oberbaum

Liest Profil (werkzeuge/ausschnitte.json) und - falls vorhanden - _Info/manifest.json des Ordners.
Ist der Lauf eines Ausschnitts noch nicht fertig (kein manifest.json), steht dort ein Hinweis; einfach später erneut starten.
Nur Standardbibliothek."""
import json, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES = json.load(open(os.path.join(ROOT, 'werkzeuge', 'ausschnitte.json')))
PX = (3608, 2208)
REF_BREITE = 1144                                   # Referenzgröße (Spreebogen, Potsdamer Platz u. a.)

# Ort + Stichworte zur Veränderung, je Profil (Umlaute erlaubt). Nur Dinge, die man im Luftbild nachprüfen kann.
TEXTE = {
    'potsdamer-platz': ('Potsdamer Platz, Leipziger Platz, Sony Center, Philharmonie, Tiergarten (Süd), Mitte',
                        'Vor dem Krieg einer der belebtesten Plätze Europas, 1945 weitgehend zerstört. Danach Grenzstreifen der Mauer '
                        'mitten in der Stadt (Brache), ab den 1990ern die große Baustelle und das neue Quartier (Debis-/Sony-Areal).'),
    'test2-spreebogen': ('Spreebogen: Reichstag, Platz der Republik, Paul-Löbe- und Marie-Elisabeth-Lüders-Haus, Spreebogenpark, Kanzleramt, Moabit/Mitte',
                         'Dichtes Altstadtviertel, Kriegszerstörung und Abriss, Reichstag als Ruine direkt an der Mauer, danach Brache. '
                         'Ab 1995 Reichstagsumbau und Regierungsviertel; der Hauptbahnhof (2006) liegt knapp nördlich außerhalb.'),
    'checkpoint-charlie': ('Checkpoint Charlie und Friedrichstraße, Grenze zwischen Kreuzberg und Mitte',
                           'Berühmtester Grenzübergang der Mauerzeit (1961–1990). Der Mauer- und Grenzstreifen verläuft mitten durch die Friedrichstadt; '
                           'nach 1990 Lückenschluss mit neuen Block- und Geschäftshäusern.'),
    'gleisdreieck': ('Gleisdreieck und Anhalter Bahnhof, Kreuzberg/Tiergarten',
                     'Ehemals eines der größten Bahnareale der Stadt; nach 1945 Stilllegung und Verfall (vom Anhalter Bahnhof bleibt nur der Portikus), '
                     'dann Brache. Ab 2011 Park auf dem Gleisdreieck, daneben Neubauten.'),
    'hansaviertel': ('Hansaviertel und Tiergarten (Nord), Mitte',
                     'Im Krieg zerstörtes Gründerzeitviertel; ab 1957 als Interbau-Ausstellung mit internationalen Architekten neu gebaut '
                     '(Zeilen- und Punkthochhäuser im Grünen). Auf den Bildern gut: Zerstörung, Trümmerfläche, Neubau, Stadtbahn.'),
    'oberbaum': ('Oberbaumbrücke, Spree und East Side Gallery, zwischen Kreuzberg und Friedrichshain',
                 'Die Spree war hier Grenze: Mauerverlauf und Grenzstreifen am Ostufer (East Side Gallery), '
                 'Oberbaumbrücke zunächst gesperrt, ab 1990 wieder offen; danach Neubauten am Spreeufer.'),
    'maerkisches-viertel': ('Märkisches Viertel und Umgebung, Reinickendorf – doppelt so weiter Ausschnitt',
                            'Großsiedlung des West-Berliner Wohnungsbaus, ab 1963 auf vorher unbebautem Gelände (Felder, Kleingärten) errichtet. '
                            'Zeigt, wie ein ganzer Stadtteil aus dem Nichts entsteht; ab den 1970ern Bestand.'),
    'mauer-mitte': ('Mauerverlauf durch die Mitte: Reichstag, Brandenburger Tor, Potsdamer Platz, Checkpoint Charlie – vierfach weiter Ausschnitt',
                    'Der ganze Innenstadtabschnitt der Mauer auf einem Bild: Grenzstreifen als helles Band quer durch die Stadt, '
                    'Brachen am Potsdamer Platz und am Spreebogen, nach 1990 die Neubebauung.'),
    'brandenburger-tor': ('Pariser Platz mit Brandenburger Tor, Mitte – halb so breiter Ausschnitt',
                          'Das Tor stand 1961–1989 im Grenzstreifen, der Pariser Platz war Sperrgebiet. '
                          'Nach 1990 wurde der Platz wieder geschlossen bebaut (Botschaften, Akademie der Künste, Hotel).'),
    'bernauer-strasse': ('Bernauer Straße mit ehemaligem Grenzstreifen (Gedenkstätte Berliner Mauer), Mitte/Wedding – sehr naher Ausschnitt',
                         'Reiner Mauer-Ort: Die Wohnhäuser an der Grenze wurden geräumt und abgerissen, es entstand der breite "Todesstreifen". '
                         'Nach 1990 Gedenkstätte mit Mauerstück und Neubauten.'),
}

def utm33_to_wgs84(E, N):                              # Kopie aus ausschnitt_suche.py (dort braucht der Import numpy/cv2)
        a = 6378137.0; f = 1 / 298.257222101; k0 = 0.9996; lon0 = math.radians(15); n = f / (2 - f)
        A = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
        b = [n/2 - 2*n**2/3 + 37*n**3/96, n**2/48 + n**3/15, 17*n**3/480]; d = [2*n - 2*n**2/3 - 2*n**3, 7*n**2/3 - 8*n**3/5, 56*n**3/15]
        xi = N / (k0 * A); eta = (E - 500000) / (k0 * A)
        xp = xi - sum(b[j] * math.sin(2*(j+1)*xi) * math.cosh(2*(j+1)*eta) for j in range(3))
        ep = eta - sum(b[j] * math.cos(2*(j+1)*xi) * math.sinh(2*(j+1)*eta) for j in range(3))
        chi = math.asin(math.sin(xp) / math.cosh(ep)); lat = chi + sum(d[j] * math.sin(2*(j+1)*chi) for j in range(3))
        return math.degrees(lat), math.degrees(lon0 + math.atan2(math.sinh(ep), math.cos(xp)))


def de(x, nd=1):                                           # Dezimalkomma
    return f'{x:.{nd}f}'.replace('.', ',')


def massstab_text(breite):                                 # Kartenmaßstab der Darstellung im Entwurf: Bild 860 CSS-px breit = 22,75 cm (96 ppi)
    m = breite / (860 * 0.0254 / 96); e = 10 ** (len(str(int(m))) - 2); r = int(round(m / e) * e)
    return 'ca. 1:' + f'{r:,}'.replace(',', ' ') + ' (Bild 860 px breit bei 1728 px Bildschirmbreite, 96 ppi)'


def zoom_text(breite):
    f = breite / REF_BREITE
    if abs(f - 1) < 0.02: return 'Referenzgröße (1×) – wie Spreebogen und Potsdamer Platz'
    if f > 1: return f'{de(f, 0 if f == int(f) else 1)}× weiter weg gezoomt (Ausschnitt {de(f, 0 if f == int(f) else 1)}× so breit wie die Referenz)'
    return f'{de(1 / f, 0 if (1 / f) == int(1 / f) else 1)}× näher herangezoomt (Ausschnitt nur {de(f, 2)} so breit wie die Referenz)'


def jahrliste(items):
    z = {}
    for b in items: z[b['year']] = z.get(b['year'], 0) + 1
    return ', '.join(f'{y}' + (f' (×{n})' if n > 1 else '') for y, n in sorted(z.items()))


def schreibe(key):
    p = PROFILES[key]; name = p['name']; ordner = os.path.join(ROOT, 'Ausschnitte', name)
    if not os.path.isdir(ordner): print('übersprungen (Ordner fehlt):', key); return
    x0, y0, x1, y1 = p['bbox']; breite, hoehe = x1 - x0, y1 - y0
    lat, lon = p['mitte_wgs84']
    nw = utm33_to_wgs84(x0, y1); so = utm33_to_wgs84(x1, y0)
    ort, was = TEXTE[key]
    L = []
    titel = f'Ausschnitt – {re.split(r"[,:]", ort)[0]}'
    L += [titel, '=' * len(titel), f'Ordner: {name}', '']
    L += ['ORT', f'  {ort}.',
          f'  Mitte: {lat:.5f} N, {lon:.5f} O',
          f'  Karte: https://www.google.com/maps?q={lat:.5f},{lon:.5f}',
          f'         https://www.openstreetmap.org/?mlat={lat:.5f}&mlon={lon:.5f}#map=16/{lat:.5f}/{lon:.5f}', '']
    L += ['AUSSCHNITT',
          f'  Größe:       {breite} × {hoehe} m ({de(breite * hoehe / 1e6, 2)} km²)',
          f'  Maßstab:     {massstab_text(breite)}',
          f'  Zoomstufe:   {zoom_text(breite)}',
          f'  Bildgröße:   {PX[0]} × {PX[1]} px, {de(breite / PX[0], 3)} m/px, JPEG; alle Bilder sind deckungsgleich',
          f'  Koordinaten: EPSG:25833 (ETRS89 / UTM 33N), minX {x0}, minY {y0}, maxX {x1}, maxY {y1}',
          f'  Ecken WGS84: nordwestlich {nw[0]:.5f} N, {nw[1]:.5f} O – südöstlich {so[0]:.5f} N, {so[1]:.5f} O', '']
    L += ['WAS HIER PASSIERT', *['  ' + z for z in _umbruch(was, 96)], '']

    mf = os.path.join(ordner, '_Info', 'manifest.json')
    if os.path.exists(mf):
        bilder = json.load(open(mf, encoding='utf-8'))['bilder']
        haupt = [b for b in bilder if b.get('pfad') and not b['pfad'].startswith('_Teilabdeckung')]
        teil = [b for b in bilder if b.get('pfad') and b['pfad'].startswith('_Teilabdeckung')]
        fehlt = [b for b in bilder if not b.get('pfad')]
        jahre = sorted({b['year'] for b in haupt})
        alle = sorted({b['year'] for b in haupt + teil})
        L += ['ZEITREIHE',
              f'  {len(haupt)} Bilder aus {len(jahre)} Jahrgängen im Hauptordner ({jahre[0]}–{jahre[-1]}); weitere {len(teil)} nur teilweise abgedeckt in _Teilabdeckung/.',
              *_umbruch_ein('  Jahrgänge:   ', jahrliste(haupt), 100)]
        if teil:
            L.append('  Teilweise:   ' + ', '.join(f"{b['year']} ({b['abdeckung'] * 100:.0f} %)" for b in sorted(teil, key=lambda b: b['name'])))
        luecken = sorted({b['year'] for b in fehlt if b['year'] not in alle})
        if luecken:
            L.append('  Ohne Bild:   ' + ', '.join(str(y) for y in luecken) + '  (nicht einpassbar, nicht im Ausschnitt oder zu klein im Bildfeld)')
        seit = [y for y in jahre if y < 2002]
        L.append(f'  Davon vor 2002 (historische Scans/Mosaike): {len(seit)} Jahrgänge'
                 + (f', erste Aufnahme {seit[0]}' if seit else ''))
        L.append('  Es gibt nur Befliegungsjahre: 2003 und 2008 existieren im Geoportal nicht, 2012 nur für den Berliner Süden.')
    else:
        L += ['ZEITREIHE', '  Wird noch erzeugt – diese Datei wird nach Abschluss des Laufs mit Jahrgängen und Lücken ergänzt.']
    L += ['']

    hinw = ['Bilder vor 2002 sind aus Einzelscans automatisch eingepasst (Lage ca. ±5–15 m, bei hohen Gebäuden schief), nicht amtlich entzerrt.']
    if breite < REF_BREITE:
        hinw.append(f'Nahausschnitt: Die Bilder sind hochskaliert (amtliche Orthofotos haben nativ nur ca. 0,15–0,40 m/px, die Scans sind je nach Befliegung weicher); '
                    'die Schärfe entspricht nicht der Pixelzahl.')
    if breite > REF_BREITE:
        hinw.append('Weitausschnitt: Einzelne Befliegungen decken die Fläche nur teilweise ab; Befliegungen mit zu kleinem Bildfeld wurden übersprungen.')
    hinw.append('Quelle: Geoportal Berlin / FIS-Broker (gdi.berlin.de), Lizenz Datenlizenz Deutschland – Zero 2.0 (keine Namensnennung nötig).')
    hinw.append('Details: _Info/README.txt, _Info/manifest.json (maschinenlesbar), _Info/uebersicht.html (Vorschau aller Bilder).')
    L += ['HINWEISE', *['  – ' + h for h in _hinweis(hinw)], '']
    with open(os.path.join(ordner, '00_Ausschnitt-Info.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L))
    print('geschrieben:', os.path.join(name, '00_Ausschnitt-Info.txt'))


def _umbruch_ein(kopf, text, breite):                       # Liste mit hängendem Einzug
    z = _umbruch(text, breite - len(kopf)); return [kopf + z[0]] + [' ' * len(kopf) + x for x in z[1:]]


def _umbruch(text, breite):
    zeilen, z = [], ''
    for w in text.split():
        if len(z) + len(w) + 1 > breite: zeilen.append(z); z = w
        else: z = (z + ' ' + w).strip()
    return zeilen + ([z] if z else [])


def _hinweis(hinw):                                         # Fortsetzungszeilen einrücken
    out = []
    for h in hinw:
        z = _umbruch(h, 92)
        out.append(('\n    '.join(z)))
    return out


if __name__ == '__main__':
    for k in (sys.argv[1:] or list(PROFILES)):
        schreibe(k)
