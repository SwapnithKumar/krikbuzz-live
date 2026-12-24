#!/bin/bash
set -euo pipefail
compose() { sudo -n /usr/local/sbin/krikbuzz-compose "$@"; }
compose config -q
# Sequential builds keep peak RAM low on the e2-medium VM.
compose build frontend
compose build backend
compose up -d --no-deps --wait --wait-timeout 150 backend
# Nginx resolves the backend container address at startup.
compose up -d --no-deps --force-recreate frontend
compose up -d --no-deps caddy
curl -fsS --retry 8 --retry-delay 3 --retry-all-errors --max-time 10 \
  --resolve 34.93.41.120.sslip.io:443:127.0.0.1 \
  https://34.93.41.120.sslip.io/api/health/ready
echo
compose ps
