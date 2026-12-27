#!/usr/bin/env bash
# Comprueba que la página publicada muestra el mismo datos.json y el mismo acumulado que el repositorio.
# Si no coincide (o con "republicar"), pide a GitHub Pages que publique otra vez y espera hasta 5 minutos.
# Uso (en GitHub Actions, con GH_TOKEN):  scripts/verificar_pagina.sh [republicar]
set -euo pipefail
PAGINA="https://csantiagomedina.github.io/jugadamillonaria"

igual() { curl -fsS --max-time 20 "$PAGINA/$1?v=$(date +%s%N)" 2>/dev/null | cmp -s - "$1"; }
al_dia() { igual datos.json && igual data/acumulado/loto.json; }

if [ "${1:-}" != "republicar" ] && al_dia; then echo "OK: la página está al día"; exit 0; fi
gh api -X POST "repos/$GITHUB_REPOSITORY/pages/builds" --jq '"Publicación pedida: " + .status'
for _ in $(seq 20); do
  sleep 15
  if al_dia; then echo "OK: la página está al día"; exit 0; fi
done
echo "ERROR: la página no muestra los datos del repositorio después de 5 minutos" >&2
exit 1
