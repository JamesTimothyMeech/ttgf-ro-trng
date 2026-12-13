#!/bin/sh
# assess.sh -- NIST SP 800-90B non-IID entropy assessment of captured raw bits.
#   sh test/entropy/assess.sh results/entropy/*.raw
# Each <dir>/<name>.raw (packed bits from capture.py) gets <dir>/<name>.txt next to it,
# holding the ea_non_iid report for 1-bit samples. Runs in Docker (see Dockerfile), JOBS at
# a time. Exits non-zero if any assessment fails.
set -e
cd "$(dirname "$0")/../.."
[ $# -gt 0 ] || { echo "usage: $0 file.raw ..." >&2; exit 1; }
docker image inspect sp800-90b > /dev/null 2>&1 || docker build -q -t sp800-90b test/entropy

# One worker per input, each with its own staging directory, writing its report next to
# its own input, so inputs with the same name in different directories stay apart.
printf '%s\n' "$@" | xargs -P "${JOBS:-4}" -I{} sh -ec '
  f=$1; n=$(basename "$f" .raw); out=$(dirname "$f")/$n.txt
  w=$(mktemp -d "${TMPDIR:-/tmp}/ea.XXXXXX"); trap "rm -rf \"$w\"" EXIT
  # 800-90B reads one sample per byte: unpack each bit, MSB (oldest) first.
  python3 -c "import sys; d = open(sys.argv[1], \"rb\").read()
open(sys.argv[2], \"wb\").write(bytes((b >> (7 - i)) & 1 for b in d for i in range(8)))" "$f" "$w/$n.bin"
  docker run --rm -v "$w":/data sp800-90b ea_non_iid -v "$n.bin" 1 > "$out" 2>&1 ||
    { echo "$f: ea_non_iid failed (see $out)" >&2; exit 1; }
  h=$(grep "^H_original" "$out") || { echo "$f: no H_original in $out" >&2; exit 1; }
  echo "$f: $h"' sh {}
