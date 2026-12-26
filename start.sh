#!/usr/bin/env bash
# Démarre l'API en local : ./start.sh
# Prépare ce qui manque (environnement Python, .env) et n'écrase jamais un .env existant.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
PYTHON=.venv/bin/python

if (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; then
  echo "Le port $PORT est déjà utilisé : l'API tourne peut-être déjà."
  echo "  Vérifier : http://localhost:$PORT/api/health"
  echo "  Arrêter  : fuser -k $PORT/tcp"
  exit 1
fi

if ! "$PYTHON" -c "import fastapi, uvicorn, supabase, stripe, slowapi, jwt" 2>/dev/null; then
  echo "Installation des dépendances (une à deux minutes la première fois)…"
  python3 -m venv --clear .venv
  "$PYTHON" -m pip install --quiet --disable-pip-version-check -r requirements.txt
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Fichier .env créé."
fi

missing=()
for key in SUPABASE_URL SUPABASE_ANON_KEY SUPABASE_SERVICE_ROLE_KEY; do
  grep -qE "^$key=[^[:space:]]" .env || missing+=("$key")
done
if [ ${#missing[@]} -gt 0 ]; then
  echo
  echo "⚠  À remplir dans portfolio_back/.env : ${missing[*]}"
  echo "   Sans ces clés, l'API démarre, mais blog, formations et connexion répondent en erreur 500."
  echo "   Où les trouver : README.md, étape 1. Enregistrez le fichier : l'API redémarre seule."
  echo
fi

echo "API : http://localhost:$PORT/api/health   Documentation : http://localhost:$PORT/api/docs   Arrêt : Ctrl+C"
exec "$PYTHON" -m uvicorn app.main:app --port "$PORT" --reload --reload-dir . --reload-include .env
