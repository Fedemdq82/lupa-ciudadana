#!/usr/bin/env bash
# ¿Hace falta esta corrida de respaldo? (ver ROBOTS.md, "Horarios y respaldos")
#
# Cada robot tiene un horario principal y dos de respaldo más tarde, porque
# GitHub a veces atrasa o directamente no lanza las corridas programadas. Este
# script mira si hoy (día de Argentina) ya hubo una corrida del mismo workflow
# que terminó bien o que sigue en marcha. Si la hubo, el respaldo no hace nada.
# Si la de hoy falló o nunca arrancó, el respaldo corre.
#
# Uso: ya-corrio.sh <archivo del workflow>. Escribe correr=si|no en $GITHUB_OUTPUT.
# Necesita GH_TOKEN con permiso actions: read.
set -euo pipefail
wf="$1"
hoy=$(TZ=America/Argentina/Buenos_Aires date +%F)
# Medianoche de Argentina en UTC (Argentina es UTC-3 todo el año).
desde="${hoy}T03:00:00Z"
n=$(gh api -X GET "repos/$GITHUB_REPOSITORY/actions/workflows/$wf/runs" \
      -f created=">=$desde" -F per_page=50 \
      --jq "[.workflow_runs[] | select(.id != $GITHUB_RUN_ID)
             | select(.conclusion == null or .conclusion == \"success\")] | length")
if [ "$n" -gt 0 ]; then
  echo "Hoy ($hoy) ya hubo una corrida que anduvo o sigue en marcha: este respaldo no hace falta."
  echo "correr=no" >> "$GITHUB_OUTPUT"
else
  echo "Hoy ($hoy) todavía no hubo una corrida que ande: corre ahora."
  echo "correr=si" >> "$GITHUB_OUTPUT"
fi
