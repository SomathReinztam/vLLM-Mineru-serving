#!/usr/bin/env bash
# Sondea hasta que el server esté listo (Ctrl-C para cortar)
URL="${1:-http://localhost:8003}"
until curl -sf "$URL/health"; do echo "vLLM (MinerU) aún cargando..."; sleep 5; done
echo "✅ Listo"
