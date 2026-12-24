#!/usr/bin/env bash
# Download every bank list in sources.json, convert PDFs to text, rebuild the index.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p raw
python3 - <<'P'
import json,subprocess
names={"access_q1_2026":"access_q1_2026.pdf","access_jan_jun_2026":"access_jan_jun_2026.pdf","access_cdms":"access_cdms.pdf","gtbank_q2_2026":"gtbank_q2_2026.xlsx","sterling_jan_2027":"sterling_jan2027.xlsx","stanchart_sep_2026":"stanchart.pdf","9psb_sep_2026":"9psb_sep2026.xlsx"}
for k,v in json.load(open("scripts/sources.json")).items():
    subprocess.run(["curl","-sL","-A","Mozilla/5.0","--max-time","300","-o","raw/"+names[k],v["url"]],check=False)
P
for f in raw/*.pdf; do pdftotext -layout "$f" "${f%.pdf}.txt"; done
rm -rf public/data
BUILT="$(date -u +'%d %b %Y')" python3 scripts/build_index.py raw public/data
