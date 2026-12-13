#!/usr/bin/env sh
# Despliega la API en Vercel (producción) desde la raíz del repo. Ver docs/despliegue.md.
set -eu
: "${VERCEL_TOKEN:?Falta VERCEL_TOKEN (está en CiudadanIA-pruebas/.env)}"
cd "$(dirname "$0")/.."
npx -y vercel@latest deploy --prod --yes --token "$VERCEL_TOKEN"
curl -fsS https://ciudadania-api.vercel.app/health && echo
curl -fsS https://ciudadania-api.vercel.app/v1/servicios >/dev/null && echo "Servicios en la nube: ok"
