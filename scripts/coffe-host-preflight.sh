#!/usr/bin/env bash
# Verify the host contract before collecting any COFFE instruction measurements.
set -euo pipefail

fail() {
  printf 'COFFE host preflight failed: %s\n' "$*" >&2
  exit 1
}

[[ "$(uname -s)" == "Linux" ]] || fail "COFFE instruction measurements require a Linux host."
command -v python3 >/dev/null || fail "python3 is not installed."
command -v docker >/dev/null || fail "Docker is not installed."
command -v perf >/dev/null || fail "perf is not installed; install the Linux perf tools for this kernel."
[[ -f Coffe/perf.json ]] || fail "run this from the workspace containing the pinned Coffe checkout."
command -v git >/dev/null || fail "git is not installed."

python3 - <<'PY'
import sys

if sys.version_info < (3, 10):
    raise SystemExit("COFFE requires Python 3.10 or newer")
PY

docker_os="$(docker info --format '{{.OSType}}' 2>/dev/null)" \
  || fail "the Docker daemon is unavailable to this user."
[[ "$docker_os" == "linux" ]] || fail "Docker is not connected to a Linux daemon."
docker image inspect coffe >/dev/null 2>&1 \
  || fail "the COFFE Docker image is not built; run: docker build -t coffe Coffe"

coffe_revision="$(git -C Coffe rev-parse HEAD)"
[[ "$coffe_revision" == "7979acb4f2b11cba6c81f3149f64f14a7931955f" ]] \
  || fail "Coffe is not pinned to revision 7979acb4f2b11cba6c81f3149f64f14a7931955f."

perf stat -e instructions -- true >/dev/null 2>&1 \
  || fail "Linux perf cannot count instructions; check kernel.perf_event_paranoid and VM counter support."

docker run --rm --network host --security-opt "seccomp=$(<Coffe/perf.json)" coffe \
  python3 -c $'from cirron import Collector\nimport time\n\nwith Collector() as collector:\n    time.sleep(0.1)\n\nif collector.counters.instruction_count <= 0:\n    raise SystemExit("COFFE collected no instructions")' \
  >/dev/null 2>&1 \
  || fail "the COFFE container cannot collect instructions with its supplied seccomp profile."

printf 'COFFE host preflight passed\n'
printf 'coffe_revision=%s\n' "$coffe_revision"
printf 'kernel=%s\n' "$(uname -r)"
printf 'architecture=%s\n' "$(uname -m)"
printf 'python=%s\n' "$(python3 --version)"
printf 'docker=%s\n' "$(docker version --format '{{.Server.Version}}')"
printf 'perf_event_paranoid=%s\n' "$(cat /proc/sys/kernel/perf_event_paranoid)"
