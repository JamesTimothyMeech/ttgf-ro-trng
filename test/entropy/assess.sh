#!/bin/sh
# assess.sh -- NIST SP 800-90B non-IID entropy assessment of captured raw bits.
#   sh test/entropy/assess.sh results/entropy/*.raw
# Each <name>.raw (packed bits from capture.py) gets <name>.txt next to it, holding the
# ea_non_iid report for 1-bit samples. Runs in Docker (see Dockerfile), JOBS at a time.
set -e
cd "$(dirname "$0")/../.."
docker image inspect sp800-90b > /dev/null 2>&1 || docker build -q -t sp800-90b test/entropy
WORK=$(mktemp -d "${TMPDIR:-/tmp}/ea.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
for f in "$@"; do
  # 800-90B reads one sample per byte: unpack each bit, MSB (oldest) first.
  python3 -c 'import sys; d = open(sys.argv[1], "rb").read()
open(sys.argv[2], "wb").write(bytes((b >> (7 - i)) & 1 for b in d for i in range(8)))' \
    "$f" "$WORK/$(basename "$f" .raw).bin"
done
ls "$WORK"/*.bin | xargs -P "${JOBS:-4}" -I{} sh -c '
  n=$(basename {} .bin)
  docker run --rm -v "$1":/data sp800-90b ea_non_iid -v "$n.bin" 1 > "$2/$n.txt" 2>&1
  echo "$n: $(grep "^H_original" "$2/$n.txt")"' sh "$WORK" "$(dirname "$1")"
