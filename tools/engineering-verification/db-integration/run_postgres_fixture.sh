#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 1 ]]; then
  printf 'Usage: %s REPORT_DIRECTORY\n' "$0" >&2
  exit 2
fi
report=$1
mkdir -p "$report"
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
root=$(cd -- "$here/../../.." && pwd -P)
image='docker.io/library/postgres@sha256:c7a16500f728a9c09731e772f228ee7a29615585e8019772f05b620522f62d03'
name="eos-pg-fixture-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
docker=(docker --host unix:///var/run/docker.sock)
trap '"${docker[@]}" container rm -f "$name" >/dev/null 2>&1 || true' EXIT
"${docker[@]}" image inspect --format '{{.Id}} {{.Architecture}} {{json .RepoDigests}}' "$image" > "$report/image.txt"
"${docker[@]}" info --format '{{.CgroupDriver}}/{{.CgroupVersion}}' > "$report/backend.txt"
git -C "$root" rev-parse HEAD > "$report/revision.txt"
timeout --kill-after=3s 60s "${docker[@]}" container create --name "$name" --pull=never --label org.eos.verification.fixture=postgres \
  --network none --user 999:999 --cap-drop ALL --security-opt no-new-privileges --read-only \
  --memory 768m --pids-limit 64 --cpus .75 \
  --tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,nodev,size=256m,uid=999,gid=999,mode=0700 \
  --tmpfs /var/run/postgresql:rw,noexec,nosuid,nodev,size=2m,uid=999,gid=999,mode=0700 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777 \
  --env POSTGRES_PASSWORD=eos-disposable-no-network-fixture \
  "$image" postgres -c listen_addresses= -c unix_socket_directories=/var/run/postgresql >/dev/null
"${docker[@]}" container inspect --format '{{.Config.User}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{json .HostConfig.PortBindings}} {{json .HostConfig.CapDrop}}' "$name" > "$report/host-profile.txt"
"${docker[@]}" container start "$name" >/dev/null
ready=0
for attempt in {1..25}; do
  if timeout 2s "${docker[@]}" exec "$name" sh -ec \
    'test "$(cat /proc/1/comm)" = postgres; pg_isready -q -U postgres -h /var/run/postgresql'; then
    ready=1
    break
  fi
  sleep 1
done
if [[ "$ready" != 1 ]]; then
  "${docker[@]}" container logs --tail 18 "$name" >&2
  exit 3
fi
psql=("${docker[@]}" exec -i "$name" psql -X -A -t -q -v ON_ERROR_STOP=1 -h /var/run/postgresql -U postgres -d postgres -f -)
(ulimit -f 32; timeout --kill-after=2s 15s "${psql[@]}" < "$here/setup.sql") > "$report/setup.txt"
(ulimit -f 32; timeout --kill-after=2s 15s "${psql[@]}" < "$here/controls.sql") > "$report/controls.json"
(ulimit -f 32; timeout --kill-after=2s 15s "${psql[@]}" < "$here/backend_snapshot.sql") > "$report/backend-snapshot.json"
python3 -B "$here/verify_snapshot.py" "$report" > "$report/verdict.json"
python3 -B "$here/lifecycle_controls.py" "$name" > "$report/lifecycle.json"
python3 -B "$here/application_fixture.py" "$name" "$report"
python3 -B "$here/webhook_fixture.py" "$name" > "$report/webhook.json"
"${docker[@]}" container stop --time 10 "$name" >/dev/null
"${docker[@]}" container rm "$name" >/dev/null
remaining=$("${docker[@]}" container ls -aq --filter "name=^/?$name$")
test -z "$remaining"
printf '{"container_removed":true,"release_authorized":false}\n' > "$report/cleanup.json"
cat "$report/verdict.json" "$report/lifecycle.json" "$report/login.json" "$report/application-api.json" "$report/webhook.json"
