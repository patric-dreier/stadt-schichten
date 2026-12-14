#!/bin/bash
# Erzeugt einen kompletten Ausschnitt-Ordner: amtliche Raster (WMS) + georeferenzierte Einzelscans
# + Nachrunden mit zeitlich naeherer Referenz + Uebersicht.
# Aufruf: werkzeuge/ausschnitt_komplett.sh <profil> <python-mit-opencv> <logdir>
PROFIL="$1"; PY="${2:-python3}"; LOG="${3:-/tmp/ausschnitt_logs}/$PROFIL"; mkdir -p "$LOG"
cd "$(dirname "$0")/.."; export AUSSCHNITT="$PROFIL"; X=werkzeuge/ausschnitt_export.py
N="nice -n 10"
$N "$PY" $X wms > "$LOG/wms.log" 2>&1 &
WMS=$!
$N "$PY" $X alle-scans --parallel 2 --logdir "$LOG/pass1" > "$LOG/pass1.log" 2>&1
run() { $N "$PY" $X alle-scans --parallel 1 --retry --ref "$1" --only "$2" --logdir "$LOG/pass2_$1" > "$LOG/pass2_$1.log" 2>&1; }
( run luftbild_1984_10 luftbild_1959_10,luftbild_1964_04,luftbild_1964_10,luftbild_1969_04,luftbild_1969_10,luftbild_1974_04,luftbild_1974_10,luftbild_1979_04,luftbild_1979_10,luftbild_1984_04,luftbild_1985_12 ) &
( run luftbild_1989_10 luftbild_1989_04,luftbild_1990_12,luftbild_1991_32 ) &
( run luftbild_1992_10 luftbild_1992_03_pan,luftbild_1992_03_rgb,luftbild_1993_04,luftbild_1994_12,luftbild_1995_05,luftbild_1997_05,luftbild_1998_05 ) &
wait
$N "$PY" $X index > "$LOG/index.log" 2>&1
echo "FERTIG $PROFIL $(date +%H:%M:%S)"
