#!/usr/bin/env sh
# Mantiene caliente la API en Vercel: llama /health cada 4 min (Vercel apaga la instancia a los ~5 min sin tráfico).
# Uso (durante la demo, en cualquier equipo encendido):  scripts/mantener_caliente.sh
# Detener: Ctrl+C.  Cambiar el intervalo: INTERVALO=180 scripts/mantener_caliente.sh
URL="${API_URL:-https://ciudadania-api.vercel.app}/health"
INTERVALO="${INTERVALO:-240}"
while true; do
  t=$(curl -s -o /dev/null -m 60 -w "%{http_code} %{time_total}s" "$URL")
  echo "$(date '+%H:%M:%S') $t"
  sleep "$INTERVALO"
done
