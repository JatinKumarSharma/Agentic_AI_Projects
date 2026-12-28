#!/bin/sh
# TaxRecon container entrypoint: drop root when a volume needs an ownership fix,
# migrate to head, then start one uvicorn worker on $PORT (default 8000).
set -eu

if [ "$(id -u)" = "0" ]; then
  if [ -d /data ]; then
    chown -R 10001:10001 /data
  fi
  exec setpriv --reuid=10001 --regid=10001 --clear-groups "$0" "$@"
fi

python -c "from taxrecon.db.migrate import upgrade_head; upgrade_head()"

exec uvicorn taxrecon.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --workers 1 \
  --proxy-headers \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"
