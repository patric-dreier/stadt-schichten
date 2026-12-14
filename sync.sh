#!/bin/bash
# Holt den aktuellen Stand in dieses Repository:
#   - die Werkzeuge aus dem Arbeitsordner daneben
#   - den Seitencode aus dem ausgelieferten Bundle der Live-Seite
# Aufruf: ./sync.sh
set -e
cd "$(dirname "$0")"
cp ../werkzeuge/*.py ../werkzeuge/*.sh ../werkzeuge/ausschnitte.json werkzeuge/
BUNDLE=$(curl -sS "https://stadt-schichten.de/" | grep -oE 'https://divhunt-site\.b-cdn\.net/w/[0-9]+/[0-9]+/core\.js' | head -1)
echo "Bundle: $BUNDLE"
curl -sS "$BUNDLE" -o /tmp/ss_core.js
python3 - <<'PY'
import io, json, re
s = io.open('/tmp/ss_core.js', encoding='utf-8').read()
start = s.find('[', s.find('files.ItemsArrayAdd('))
tiefe = 0
for k in range(start, len(s)):
    if s[k] == '[': tiefe += 1
    elif s[k] == ']':
        tiefe -= 1
        if tiefe == 0:
            ende = k + 1
            break
for typ, ereignis, name, code in json.loads(s[start:ende]):
    io.open('web/%s.%s' % (name, typ), 'w', encoding='utf-8').write(code)
    print('geschrieben: web/%s.%s (%d Zeichen)' % (name, typ, len(code)))
PY
echo "Fertig. Die CSS-Datei muss bei Aenderungen von Hand aus dem core.css geschnitten werden."
