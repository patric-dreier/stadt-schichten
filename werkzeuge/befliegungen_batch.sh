#!/bin/bash
# Georeferenziert alle ausgewaehlten historischen Befliegungen fuer den Ausschnitt (je Jahr eine Serie).
# Aufruf: werkzeuge/befliegungen_batch.sh <python-mit-opencv> [parallel] [logdir]
PY=${1:-python3}; PAR=${2:-3}; LOGDIR=${3:-/tmp}
cd "$(dirname "$0")/.."
export PY LOGDIR
run() {
  IFS='|' read -r s i l <<< "$1"
  "$PY" werkzeuge/georef_befliegung.py --set "$s" --id "$i" --label "$l" --max-frames 20 > "$LOGDIR/georef_$s.log" 2>&1
  echo "fertig: $s ($(tail -1 "$LOGDIR/georef_$s.log" | cut -c1-80))"
}
export -f run
cat <<'LIST' | xargs -P "$PAR" -I{} bash -c 'run "{}"'
luftbild_1959_10|1959|Luftbilder 1959, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1964_10|1964|Luftbilder 1964, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1969_10|1969|Luftbilder 1969, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1974_10|1974|Luftbilder 1974, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1979_10|1979|Luftbilder 1979, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1984_10|1984|Luftbilder 1984, 1:9 700 (Einzelscans automatisch georeferenziert)
luftbild_1985_12|1985|Luftbilder 1985, 1:12 000 (Einzelscans automatisch georeferenziert)
luftbild_1989_10|1989m|Luftbilder 1989, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1990_12|1990|Luftbilder 1990, 1:12 000 (Einzelscans automatisch georeferenziert)
luftbild_1991_32|1991|Luftbilder 1991, 1:32 000 (Einzelscans automatisch georeferenziert)
luftbild_1992_10|1992|Luftbilder 1992, 1:10 000 (Einzelscans automatisch georeferenziert)
luftbild_1993_04|1993|Luftbilder 1993, 1:4 000 (Einzelscans automatisch georeferenziert)
luftbild_1994_12|1994|Luftbilder 1994, 1:12 500 (Einzelscans automatisch georeferenziert)
luftbild_1996_12|1996|Luftbilder 1996, 1:12 000 (Einzelscans automatisch georeferenziert)
luftbild_1998_05|1998|Luftbilder 1998, 1:5 000 (Einzelscans automatisch georeferenziert)
luftbild_1999_10|1999|Luftbilder 1999, 1:10 000 (Einzelscans automatisch georeferenziert)
LIST
echo ALLE-FERTIG
