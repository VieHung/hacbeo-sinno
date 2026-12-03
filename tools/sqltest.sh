#!/usr/bin/env bash
# Runs supabase/schema.sql (twice, to prove it is re-runnable) and supabase/test.sql in a throwaway Postgres 16
# container with Supabase's anon/authenticated roles faked. Needs Docker. Usage: tools/sqltest.sh
set -u
cd "$(dirname "$0")/.."
docker run -d --rm --name hacbeo-pg -e POSTGRES_PASSWORD=localtest -p 127.0.0.1:55432:5432 postgres:16-alpine >/dev/null
trap 'docker stop hacbeo-pg >/dev/null' EXIT
export PGPASSWORD=localtest PGHOST=127.0.0.1 PGPORT=55432 PGUSER=postgres
for _ in $(seq 30); do pg_isready -q && break; sleep 1; done
sleep 1
psql -q -c "create role anon nologin; create role authenticated nologin; grant usage on schema public to anon, authenticated;"
for run in 1 2; do
  psql -q -v ON_ERROR_STOP=1 -f supabase/schema.sql 2>&1 | grep -v NOTICE; echo "schema run $run exit ${PIPESTATUS[0]}"
done
psql -f supabase/test.sql 2>&1 | grep -v '^CONTEXT\|^LINE\|^ *\^'
