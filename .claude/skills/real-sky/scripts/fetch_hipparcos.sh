#!/usr/bin/env bash
# Downloads the Hipparcos main catalogue (HIP, RA/Dec ICRS deg, Vmag, B-V) to ./hipparcos.tsv (~115k stars, ~5 MB).
set -euo pipefail
curl -s --max-time 600 -o "${1:-hipparcos.tsv}" \
  "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv?-source=I/239/hip_main&-out.max=unlimited&-out=HIP,RAICRS,DEICRS,Vmag,B-V&Vmag=%3C11"
echo "rows: $(grep -cE '^ *[0-9]+\s' "${1:-hipparcos.tsv}")"
