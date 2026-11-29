#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.runtime/tools/bin:$PATH"
data="$PWD/.runtime/postgres"
sock="$PWD/.runtime/socket"
mkdir -p "$sock" .runtime/logs
chmod 700 "$sock"
if [[ ! -e "$data/PG_VERSION" ]]; then
  initdb -D "$data" -U shortlist --auth-local=trust --auth-host=reject --encoding=UTF8 --locale=C > .runtime/logs/initdb.log
fi
if ! pg_ctl -D "$data" status >/dev/null 2>&1; then
  pg_ctl -D "$data" -l "$PWD/.runtime/logs/postgres.log" -o "-p 7432 -k '$sock' -c listen_addresses='' -c unix_socket_permissions=0700" -w start
fi
if ! psql -h "$sock" -p 7432 -U shortlist -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='shortlist'" | grep -qx 1; then
  createdb -h "$sock" -p 7432 -U shortlist shortlist
fi
