#!/usr/bin/env bash
# Uruchamia serwer MCP dla Plane w trybie Streamable HTTP (http://MCP_HOST:MCP_PORT/mcp) dla Copilot Studio:
# z logowaniem Entra ID (MCP_AUTH_MODE=entra w .env) albo z kluczem API (testy przez Dev Tunnels).
# Konfiguracja z .env obok tego pliku (wzor: .env.example).
# Tryb stdio (python plane_mcp_server.py) dziala bez zmian - ten skrypt go nie dotyczy.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
    echo "Brak pliku .env - skopiuj .env.example do .env i uzupelnij." >&2
    exit 1
fi
set -a
# shellcheck disable=SC1091
. ./.env
set +a

# Logowanie: entra (serwer firmowy - kazdy dziala jako on sam) albo klucz API (testy przez tunel).
# Nigdy bez logowania - kazda inna wartosc MCP_AUTH_MODE oznacza klucz API (serwer odmowi startu bez MCP_API_KEY
# >= 24 znakow).
export MCP_TRANSPORT=http
if [ "${MCP_AUTH_MODE:-}" = "entra" ]; then
    export MCP_ENTRA_REQUIRED_SCOPES="${MCP_ENTRA_REQUIRED_SCOPES:-access_as_user}"
else
    export MCP_AUTH_MODE=apikey
fi
export MCP_HOST="${MCP_HOST:-127.0.0.1}"
export MCP_PORT="${MCP_PORT:-3000}"

if [ -x .venv/bin/python ]; then
    PYTHON=.venv/bin/python
else
    PYTHON=python3
fi
exec "$PYTHON" plane_mcp_server.py --http "$@"
