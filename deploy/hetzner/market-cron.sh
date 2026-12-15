#!/usr/bin/env bash
# Runs one market cron route inside the API container on this host. Installed as /usr/local/bin/di-market-cron by
# the "Hetzner install market timers" workflow and started by the di-market@<name>.timer units.
#
#   di-market-cron snapshot | instruments | intraday | ingest
#
# The route is called over loopback inside the container, authenticated with the container's own CRON_SECRET, so
# no secret is read, passed on a command line or printed here. One job runs at a time (the host has 1 GB of RAM);
# a job that arrives while another runs waits for it. A deploy that restarts the API is retried.
# "ingest" is the deal and event refresh (about 5 to 8 minutes), so it gets a longer request timeout, one attempt
# and a shorter wait for the lock; the market jobs keep their short limits.
set -uo pipefail

name="${1:-}"
case "$name" in
  snapshot)    route="/api/cron/market-snapshot" ;;
  instruments) route="/api/cron/market-instruments" ;;
  intraday)    route="/api/cron/market-intraday" ;;
  ingest)      route="/api/cron/ingest"; : "${DI_REQUEST_TIMEOUT:=900}"; : "${DI_EXEC_TIMEOUT:=940}"
               : "${DI_ATTEMPTS:=1}"; : "${DI_LOCK_WAIT:=300}" ;;
  *) echo "usage: di-market-cron snapshot|instruments|intraday|ingest" >&2; exit 64 ;;
esac

APP_DIR="${DI_APP_DIR:-/opt/deal-intelligence-agent}"
LOCK="${DI_LOCK_FILE:-/run/lock/di-market.lock}"
ATTEMPTS="${DI_ATTEMPTS:-3}"
RETRY_WAIT="${DI_RETRY_WAIT:-60}"
REQUEST_TIMEOUT="${DI_REQUEST_TIMEOUT:-320}"
EXEC_TIMEOUT="${DI_EXEC_TIMEOUT:-340}"
LOCK_WAIT="${DI_LOCK_WAIT:-900}"

REMOTE_PYTHON='
import os, sys, urllib.error, urllib.request
secret = os.environ.get("CRON_SECRET", "").strip()
if not secret:
    sys.stderr.write("CRON_SECRET is not set in the API container\n")
    raise SystemExit(2)
request = urllib.request.Request("http://127.0.0.1:8080" + sys.argv[1],
                                 headers={"Authorization": "Bearer " + secret, "Accept": "application/json"})
try:
    with urllib.request.urlopen(request, timeout=int(sys.argv[2])) as response:
        body = response.read().decode("utf-8", "replace")
        sys.stdout.write("HTTP %d: %s\n" % (response.status, body[:1500]))
except urllib.error.HTTPError as error:
    sys.stderr.write("HTTP %d: %s\n" % (error.code, error.read().decode("utf-8", "replace")[:1200]))
    raise SystemExit(22)
'

run_once() {
  cd "$APP_DIR" || return 70
  timeout "$EXEC_TIMEOUT" docker compose --env-file deploy/hetzner-api.env -f docker-compose.oracle.yml \
    exec -T api python -c "$REMOTE_PYTHON" "$route" "$REQUEST_TIMEOUT"
}

exec 9>"$LOCK"
if ! flock -w "$LOCK_WAIT" 9; then
  echo "market $name: gave up waiting ${LOCK_WAIT}s for another market job" >&2
  exit 75
fi

for attempt in $(seq 1 "$ATTEMPTS"); do
  echo "market $name: $route, attempt $attempt of $ATTEMPTS"
  run_once
  code=$?
  case "$code" in
    0)  echo "market $name: done"; exit 0 ;;
    2|22|64|70) echo "market $name: failed with exit $code (not retried)" >&2; exit "$code" ;;
  esac
  [ "$attempt" -lt "$ATTEMPTS" ] && { echo "market $name: exit $code, retrying in ${RETRY_WAIT}s" >&2; sleep "$RETRY_WAIT"; }
done
echo "market $name: failed after $ATTEMPTS attempts" >&2
exit 1
