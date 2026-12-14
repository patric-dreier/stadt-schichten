# Stadt–schichten

Berliner Luftbilder von 1928 bis 2026, deckungsgleich übereinandergelegt und als Zeitreise
zum Durchscrollen. Zehn Orte, 43 Jahrgänge, ausschließlich aus den offenen Daten des Landes
Berlin.

→ **[stadt-schichten.de](https://stadt-schichten.de)**

Dieses Repository enthält die Werkzeuge, mit denen die Zeitreihen entstehen, und den Code der
Website. Die Luftbilder selbst liegen nicht hier: Sie gehören dem Land Berlin, stehen unter
der Datenlizenz Deutschland – Zero 2.0 und lassen sich mit diesen Skripten jederzeit neu
erzeugen.

---

## Das Problem, das die Skripte lösen

Die heutigen Orthofotos Berlins sind entzerrt und lagegenau: Jedes Pixel hat eine Koordinate.
Die historischen Aufnahmen sind das nicht. Sie sind Scans von Papierabzügen — schief
eingelegt, in unterschiedlichen Maßstäben aufgenommen, mit der perspektivischen Verzerrung
einer Flugzeugkamera und ohne verlässliche Georeferenz. Für 1928 vermerkt das Geoportal
ausdrücklich, dass die Georeferenzierung nur über die vier Eckkoordinaten des Fotoblattes
erfolgte. Das genügt für eine Übersicht, nicht für eine Überlagerung.

Damit ein Jahrgang auf den nächsten passt, passt `georef_befliegung.py` jedes historische Bild
automatisch auf das aktuelle True Orthophoto ein:

1. Beide Bilder werden mit einem Bandpass auf Kanten und Strukturen reduziert, damit
   Helligkeit, Kontrast und Jahreszeit keine Rolle mehr spielen.
2. Ein Schablonenabgleich sucht die grobe Lage der besten Übereinstimmung.
3. Ein iteratives Verfahren (ECC) verfeinert Verschiebung, Drehung und Maßstab.
4. Das Ergebnis wird auf einen festen Ausschnitt zugeschnitten, für alle Jahrgänge denselben.

Passpunkte von Hand werden nicht gesetzt.

**Genauigkeit:** Die eingepassten Bilder liegen auf etwa 5 bis 15 Meter genau. Das reicht, um
Veränderung zu sehen. Für Vermessung, Planung oder Rechtsfragen reicht es nicht — dafür gehört
man an die Originaldaten.

## Was drin ist

```
werkzeuge/   Aufbereitung (Python 3)
  ausschnitt_suche.py      Befliegungsmetadaten über WFS suchen
  ausschnitt_export.py     WMS-Raster holen, Scans einpassen, Index schreiben
  georef_befliegung.py     Die eigentliche Einpassung einzelner Scans
  ausschnitt_info.py       Lesbare Info-Datei je Ausschnitt
  zeitreihe_auswerten.py   Jahrgänge, Lücken, Teilabdeckungen zählen
  web_auswahl.py           Ein Bild je Jahr für die Website wählen
  web_bilder.py            Webgrößen erzeugen
  cms_daten.py             CMS-Datensätze als JSON schreiben
  ausschnitte.json         Die Ausschnittprofile (Mitte, Größe, Beschreibung)
  ausschnitt_komplett.sh   Ein Ausschnitt von Anfang bis Ende

web/         Code der Website (Export aus dem Website-Baukasten)
  stadt-schichten.js            Zeitreise, Vollbild, Mosaik
  stadt-schichten-zaehlung.js   Nutzungszählung (Umami, cookiefrei)
  stadt-schichten.css           Zugehörige Stile
```

## Voraussetzungen

Python 3 und drei Pakete:

```
pip install pillow opencv-python numpy
```

Mehr nicht. Die Kartendienste werden mit `urllib` aus der Standardbibliothek abgerufen, kein
GDAL, kein Framework.

## Einen eigenen Ausschnitt erzeugen

Ein Profil in `werkzeuge/ausschnitte.json` anlegen — Mitte und Größe genügen:

```json
"mein-ort": {
  "name": "Ausschnitt_Mein-Ort_1144x700m",
  "bbox": [389020, 5818697, 390164, 5819397],
  "mitte_wgs84": [52.5104203, 13.3727761],
  "beschreibung": "wofür dieser Ausschnitt steht"
}
```

Die `bbox` steht in EPSG:25833 (UTM 33N), die Reihenfolge ist links, unten, rechts, oben.
Dann:

```bash
werkzeuge/ausschnitt_komplett.sh mein-ort python3
```

Das holt die amtlichen Raster über WMS, passt die historischen Scans ein, startet
Nachrunden mit zeitlich näheren Referenzbildern für die schwierigen Jahrgänge und schreibt
am Ende Manifest und Info-Datei. Ein Durchlauf dauert je nach Ausschnitt 30 bis 90 Minuten,
fast alles davon Wartezeit an den Kartendiensten.

Einzelne Schritte lassen sich auch getrennt aufrufen:

```bash
AUSSCHNITT=mein-ort python3 werkzeuge/ausschnitt_export.py wms
AUSSCHNITT=mein-ort python3 werkzeuge/ausschnitt_export.py alle-scans --parallel 2
AUSSCHNITT=mein-ort python3 werkzeuge/ausschnitt_export.py index
python3 werkzeuge/ausschnitt_info.py
```

## Übertragbarkeit

Das Verfahren braucht zwei Dinge: ein aktuelles, lagegenaues Orthofoto als Bezug und
historische Scans desselben Gebiets. Beides stellen die meisten deutschen Länder über ihre
Geodateninfrastruktur bereit. Wer die Dienst-URLs in `ausschnitt_export.py` austauscht, kann
dieselbe Zeitreise für eine andere Stadt bauen.

## Daten

Alle Bilder stammen aus der Geodateninfrastruktur Berlin, abgerufen über die amtlichen
WMS-Schnittstellen: 56 Dienste aus 43 Jahrgängen, von `luftbild_1928_04` über `dop_2002` bis
`truedop_2026`, dazu `berlinermauer` zur Prüfung der Einpassung entlang der Grenze.

Die vollständige Liste aller 56 Dienste mit ihrem Eintrag im Berliner Open-Data-Portal steht
in **[datensaetze.md](datensaetze.md)**. Die Zuordnung ist nicht geraten: Sie läuft über die
WMS-Adresse, die in den Katalogeinträgen als Ressource hinterlegt ist.

Quelle: Geoportal Berlin, Senatsverwaltung für Stadtentwicklung, Bauen und Wohnen.
Lizenz der Bilddaten: **Datenlizenz Deutschland – Zero 2.0** (dl-de/zero-2.0).

## Lizenz

Code in diesem Repository: **MIT** (siehe `LICENSE`).
Die Luftbilder stehen unter dl-de/zero-2.0 und sind nicht Teil dieses Repositories.

## Entstehung

Aufbereitungsskripte, Seitencode und Dokumentation sind weitgehend mit Claude Code
(Anthropic) entstanden, angeleitet und geprüft von Patric Dreier. Die Einpassung wurde an
Kontaktbögen und am amtlichen Mauerverlauf gegengeprüft.
