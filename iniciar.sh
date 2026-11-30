#!/bin/sh
set -eu
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  secreto="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
  sed "s/REEMPLAZAR_POR_SECRETO/$secreto/g" .env.example > .env
  chmod 600 .env
  printf 'Configuración local creada en .env (no se sube a Git).\n'
fi

docker compose up --build --wait
printf 'CampusBite iniciado. Abre http://localhost:8080/docs (o el puerto PROXY_PORT de .env).\n'
