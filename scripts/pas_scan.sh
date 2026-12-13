#!/usr/bin/env bash
# Scan Provincial Assembly of Sindh act detail pages; list title and PDF link, fetch matches.
set -u
export CA=$PWD/ca.pem
BUNDLE=$CA bash scripts/fix_ca.sh www.pas.gov.pk pas.gov.pk
mkdir -p out/pas; : > out/pas/list.tsv
scan() {
  id=$1
  p=$(curl -sS --cacert "$CA" -m 40 -A "Mozilla/5.0 (X11; Linux x86_64) legal-research-downloader" "https://www.pas.gov.pk/acts/details/33/$id" 2>/dev/null)
  pdf=$(echo "$p" | grep -o 'uploads/acts/[^"]*\.pdf' | head -1)
  title=$(echo "$p" | grep -oE '>[^<>]{0,40}(The|THE) [^<>]{3,160}(Act|Ordinance|ACT|ORDINANCE)[^<>]{0,25}[0-9]{4}[^<>]{0,5}<' | grep -viE 'Registration \(Sindh Amendment\) Act, 2024|Finance Act, 2024' | head -1 | tr -d '<>')
  printf '%s\t%s\t%s\n' "$id" "$title" "$pdf"
}
export -f scan
seq 1 680 | xargs -P 4 -I{} bash -c 'scan {}; sleep 0.5' >> out/pas/list.tsv
grep -iE 'child marriage|rented premises|rent' out/pas/list.tsv | while IFS=$'\t' read id title pdf; do
  [ -n "$pdf" ] && curl -sS --cacert "$CA" -m 120 -o "out/pas/$id.pdf" "https://www.pas.gov.pk/$(echo "$pdf" | sed 's/ /%20/g')"
done
for g in "Sindh Act No.XV of 2014" "Sindh Act No.XIV of 2014" "Sindh Act No.XVI of 2014"; do
  curl -sS --cacert "$CA" -m 60 -o "out/pas/guess-$g.pdf" -w "%{http_code} $g\n" "https://www.pas.gov.pk/uploads/acts/$(echo "$g" | sed 's/ /%20/g').pdf" >> out/pas/guess.txt
done
