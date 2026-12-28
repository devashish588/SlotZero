#!/usr/bin/env bash
# Run the whole backend suite in three parts at once, each on its own disposable database.
# Needs scripts/local_pg.sh start. CI runs the same tests in one process.
set -u
cd "$(dirname "$0")/.."
base="postgresql+psycopg://postgres@localhost:${PGPORT:-54329}/slotzero_test"
for n in 2 3; do createdb -h /tmp -p "${PGPORT:-54329}" -U postgres "slotzero_test$n" 2>/dev/null; done
logs=$(mktemp -d)
mapfile -t files < <(ls tests/integration/test_*.py)
odd=() even=()
for i in "${!files[@]}"; do if ((i % 2)); then odd+=("${files[$i]}"); else even+=("${files[$i]}"); fi; done
TEST_DATABASE_URL="$base" uv run pytest -q tests/unit tests/concurrency >"$logs/1" 2>&1 & a=$!
TEST_DATABASE_URL="${base}2" uv run pytest -q "${even[@]}" >"$logs/2" 2>&1 & b=$!
TEST_DATABASE_URL="${base}3" uv run pytest -q "${odd[@]}" >"$logs/3" 2>&1 & c=$!
status=0
wait $a || status=1; wait $b || status=1; wait $c || status=1
grep -hE "^(FAILED|ERROR|E  )|passed|failed" "$logs"/* | cut -c1-200
rm -rf "$logs"
exit $status
