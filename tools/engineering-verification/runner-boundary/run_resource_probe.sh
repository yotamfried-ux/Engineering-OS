#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 1 ]]; then
  printf 'Usage: %s REPORT_DIRECTORY\n' "$0" >&2
  exit 2
fi
report=$1
mkdir -p "$report"
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
stage=$(mktemp -d)
container="eos-resource-${stage##*.}"
docker=(docker --host unix:///var/run/docker.sock)
cleanup() {
  "${docker[@]}" container rm -f "$container" >/dev/null 2>&1 || true
  rm -f -- "$stage/resource_probe.py"
  rmdir -- "$stage"
}
trap cleanup EXIT
chmod 0755 "$stage"
install -m 0644 "$here/resource_probe.py" "$stage/resource_probe.py"
image='mcr.microsoft.com/playwright/python@sha256:3de745b23fc4b33fccbcb3f592ee52dd5c80ce79f19f839c825ce23364e403c1'
"${docker[@]}" info --format '{{json .CgroupDriver}} {{json .CgroupVersion}}' > "$report/resource-host-cgroup.txt"
timeout --kill-after=3s 60s "${docker[@]}" container create --pull=never --name "$container" \
  --init --network none --user pwuser --cap-drop ALL --security-opt no-new-privileges \
  --read-only --cpus .25 --memory 128m --pids-limit 8 --cgroupns private \
  --mount "type=bind,source=$stage,target=/fixture,readonly" \
  "$image" python -IB /fixture/resource_probe.py >/dev/null
"${docker[@]}" container inspect --format '{{json .HostConfig.NanoCpus}} {{json .HostConfig.Memory}} {{json .HostConfig.PidsLimit}}' \
  "$container" > "$report/resource-requested-limits.txt"
set +e
(ulimit -f 32; timeout --kill-after=2s 20s "${docker[@]}" container start -a "$container") > "$report/resource-probe.json"
status=$?
set -e
state_exit=$("${docker[@]}" container inspect --format '{{.State.ExitCode}}' "$container")
"${docker[@]}" container rm -f "$container" >/dev/null
remaining=$("${docker[@]}" container ls -aq --filter "name=^/?$container$")
if [[ -n "$remaining" || "$status" != "$state_exit" ]]; then
  exit 3
fi
printf '{"attached_exit":%s,"container_exit":%s,"container_removed":true,"release_authorized":false}\n' \
  "$status" "$state_exit" > "$report/resource-observer.json"
cat "$report/resource-probe.json"
exit "$status"
