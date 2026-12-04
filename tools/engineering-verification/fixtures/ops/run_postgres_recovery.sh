#!/usr/bin/env bash
set -euo pipefail
# Fixed native baseline: generated rows only; no target, network or host mounts.
image='docker.io/library/postgres@sha256:c7a16500f728a9c09731e772f228ee7a29615585e8019772f05b620522f62d03'
name="eos-pitr-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
report=${1:?pass a CI fixture report path}
trap 'docker container rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker image inspect "$image" >/dev/null
docker container create --name "$name" --pull=never --network none --user 999:999 \
  --cap-drop ALL --security-opt no-new-privileges --read-only \
  --memory 768m --pids-limit 64 --cpus 1 \
  --tmpfs /fixture:rw,noexec,nosuid,nodev,size=384m,uid=999,gid=999,mode=0700 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777 \
  --entrypoint /bin/sh "$image" -c 'sleep 180' >/dev/null
test "$(docker container inspect --format '{{.HostConfig.NetworkMode}}/{{.HostConfig.ReadonlyRootfs}}/{{.Config.User}}' "$name")" = 'none/true/999:999'
docker container start "$name" >/dev/null
timeout --kill-after=3s 120s docker exec -i "$name" /bin/sh -eu > "$report" <<'FIXTURE'
export LC_ALL=C
cd /fixture
mkdir archive source-sock restore-sock
trap 'pg_ctl -D /fixture/restore -m immediate -w stop >/dev/null 2>&1 || :; pg_ctl -D /fixture/source -m immediate -w stop >/dev/null 2>&1 || :' EXIT
initdb -D source -U postgres --auth-local=trust --auth-host=reject --no-locale >/dev/null
cat >> source/postgresql.conf <<'CONF'
listen_addresses=''
unix_socket_directories='/fixture/source-sock'
wal_level='replica'
archive_mode='on'
archive_command='test ! -f /fixture/archive/%f && cp %p /fixture/archive/%f'
fsync=on
CONF
pg_ctl -D source -l source.log -w -t 15 start >/dev/null
src() { psql -XAtq -v ON_ERROR_STOP=1 -U postgres -d postgres -h /fixture/source-sock "$@"; }
src -c "CREATE TABLE marker (id text PRIMARY KEY); INSERT INTO marker VALUES ('before-baseline');"
pg_basebackup -h /fixture/source-sock -U postgres -D restore -X stream -c fast --no-password
src -c "INSERT INTO marker VALUES ('after-base-before-point');"
wal=$(src -c "SELECT pg_walfile_name(pg_create_restore_point('eos_fixed_named_point'));")
case "$wal" in *[!A-F0-9]*|'') exit 11;; esac
test "${#wal}" -eq 24
src -c "INSERT INTO marker VALUES ('after-named-point');"
src -c 'SELECT pg_switch_wal();' >/dev/null
test "$(src -c "SELECT string_agg(id, ',' ORDER BY id) FROM marker;")" = 'after-base-before-point,after-named-point,before-baseline'
i=0
while test ! -s "/fixture/archive/$wal"; do
 i=$((i+1))
 test "$i" -lt 25
 sleep 1
done
pg_ctl -D source -m fast -w -t 15 stop >/dev/null
cat >> restore/postgresql.conf <<'CONF'
listen_addresses=''
unix_socket_directories='/fixture/restore-sock'
archive_mode='off'
restore_command='cp /fixture/archive/%f %p'
recovery_target_name='eos_fixed_named_point'
recovery_target_action='promote'
CONF
touch restore/recovery.signal
pg_ctl -D restore -l restore.log -w -t 25 start >/dev/null || { tail -n 20 restore.log >&2; exit 12; }
dst() { psql -XAtq -v ON_ERROR_STOP=1 -U postgres -d postgres -h /fixture/restore-sock "$@"; }
i=0
until test "$(dst -c 'SELECT pg_is_in_recovery();')" = f; do
 i=$((i+1))
 test "$i" -lt 20
 sleep 1
done
grep -F 'recovery stopping at restore point "eos_fixed_named_point"' restore.log >/dev/null
test "$(dst -c "SELECT string_agg(id, ',' ORDER BY id) FROM marker;")" = 'after-base-before-point,before-baseline'
version=$(dst -c "SHOW server_version_num;")
case "$version" in *[!0-9]*|'') exit 13;; esac
pg_ctl -D restore -m fast -w -t 15 stop >/dev/null
printf '{"schema_version":1,"scope":"SYNTHETIC_POSTGRESQL_NAMED_POINT_ONLY","postgres_version_num":%s,"named_point_reached":true,"post_base_pre_point_row_present":true,"post_point_row_absent":true,"original_source_had_all_markers":true,"target_status":"NOT_TESTED","target_executed":false,"release_authorized":false}\n' "$version"
FIXTURE
docker container rm -f "$name" >/dev/null
test -z "$(docker container ls -aq --filter "name=^/?$name$")"
trap - EXIT
cat "$report"
