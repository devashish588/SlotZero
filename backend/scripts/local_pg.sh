#!/usr/bin/env bash
# Start or stop a throwaway local PostgreSQL 16 cluster for tests (no Docker needed).
# Usage: scripts/local_pg.sh start|stop
set -euo pipefail
PGBIN="${PGBIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)}"
PGDATA="${PGDATA:-/tmp/slotzero-pg}"
PORT="${PGPORT:-54329}"
# initdb refuses to run as root; use the postgres system user when we are root.
AS=()
if [ "$(id -u)" = "0" ] && id postgres >/dev/null 2>&1; then
  AS=(runuser -u postgres --)
  mkdir -p "$PGDATA" && chown postgres "$PGDATA"
fi
case "${1:-start}" in
  start)
    if [ ! -f "$PGDATA/PG_VERSION" ]; then
      "${AS[@]}" "$PGBIN/initdb" -D "$PGDATA" -U postgres --auth=trust -E UTF8 --locale=C.UTF-8 >/dev/null
    fi
    if ! "${AS[@]}" "$PGBIN/pg_ctl" -D "$PGDATA" status >/dev/null 2>&1; then
      "${AS[@]}" "$PGBIN/pg_ctl" -D "$PGDATA" -o "-p $PORT -k /tmp" -l "$PGDATA/server.log" -w start >/dev/null
    fi
    for db in slotzero slotzero_test; do
      "$PGBIN/psql" -h /tmp -p "$PORT" -U postgres -tc "SELECT 1 FROM pg_database WHERE datname='$db'" \
        | grep -q 1 || "$PGBIN/createdb" -h /tmp -p "$PORT" -U postgres "$db"
    done
    echo "DATABASE_URL=postgresql+psycopg://postgres@localhost:$PORT/slotzero"
    echo "TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:$PORT/slotzero_test"
    ;;
  stop)
    "${AS[@]}" "$PGBIN/pg_ctl" -D "$PGDATA" -w stop >/dev/null && echo "stopped"
    ;;
  *) echo "usage: $0 start|stop" >&2; exit 2 ;;
esac
