#!/usr/bin/env bash
# Runs the server and the web page in one container. If either one stops, both stop,
# so that the host starts them again.
set -u

/app/server/.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000 --no-access-log &
HOSTNAME=0.0.0.0 PORT="${PORT:-3000}" NODE_ENV=production node /app/web/server.js &

# A normal stop, such as a new version, is not a failure.
trap 'kill $(jobs -p) 2>/dev/null; wait; exit 0' TERM INT
wait -n
kill $(jobs -p) 2>/dev/null
wait
exit 1
