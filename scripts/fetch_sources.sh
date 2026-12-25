#!/usr/bin/env bash
# Download every list in scripts/sources.json (each entry's `url` -> raw/<file>): bank
# dormant accounts, company unclaimed dividends (incl. CardinalStone .htm lists), PenOp/PFA
# uncredited-pension PDFs and PenCom's employer xlsx (one file shared by 17 sheet entries),
# convert PDFs to text with pdftotext -layout, then rebuild public/data.
# Needs: curl, pdftotext (poppler-utils), python3 + openpyxl.
# A download that fails keeps the previous copy in raw/ so one flaky bank site
# doesn't empty the index.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p raw
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
python3 -c 'import json
seen=set()
for k,v in json.load(open("scripts/sources.json")).items():
    if v["file"] not in seen: seen.add(v["file"]); print(v["file"], v["url"])' |
while read -r file url; do
  tmp="raw/.$file.part"
  code=$(curl -sL -A "$UA" --max-time 600 -o "$tmp" -w '%{http_code}' "$url")
  kind=$(file -b "$tmp" 2>/dev/null)
  # an HTML reply is an error page, except for registrars that publish the list as .htm
  if [ "$code" = 200 ] && { [[ "$file" == *.htm ]] || ! echo "$kind" | grep -qi '^HTML'; }; then
    mv "$tmp" "raw/$file"; echo "ok    $file"
  else
    rm -f "$tmp"; echo "FAIL  $file (HTTP $code, $kind) - keeping previous copy" >&2
  fi
done
for f in raw/*.pdf; do
  [ -e "$f" ] || continue
  [ "${f%.pdf}.txt" -nt "$f" ] || pdftotext -layout "$f" "${f%.pdf}.txt"
done
BUILT="$(date -u +'%d %b %Y')" python3 scripts/build_index.py raw public/data
