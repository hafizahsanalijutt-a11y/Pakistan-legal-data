#!/usr/bin/env bash
# Some .gov.pk sites send an incomplete certificate chain (the intermediate is missing).
# Browsers fetch the missing intermediate automatically; Python does not. This script
# downloads the intermediate named in each site's own certificate (AIA "CA Issuers")
# and adds it to a CA bundle, so normal certificate checks still pass.
set -u
BUNDLE=${BUNDLE:-$PWD/ca-bundle.pem}
cat /etc/ssl/certs/ca-certificates.crt > "$BUNDLE"
for host in "$@"; do
  leaf=$(echo | timeout 30 openssl s_client -connect "$host:443" -servername "$host" 2>/dev/null | openssl x509 2>/dev/null) || continue
  [ -z "$leaf" ] && { echo "no cert from $host"; continue; }
  for uri in $(echo "$leaf" | openssl x509 -noout -text | grep -o 'CA Issuers - URI:[^ ]*' | sed 's/CA Issuers - URI://'); do
    echo "$host -> intermediate $uri"
    curl -fsSL -m 30 "$uri" -o /tmp/int.crt || continue
    if openssl x509 -inform DER -in /tmp/int.crt -out /tmp/int.pem 2>/dev/null || openssl x509 -in /tmp/int.crt -out /tmp/int.pem 2>/dev/null; then
      cat /tmp/int.pem >> "$BUNDLE"
      # one more level, in case the intermediate's issuer is also not in the store
      for u2 in $(openssl x509 -in /tmp/int.pem -noout -text | grep -o 'CA Issuers - URI:[^ ]*' | sed 's/CA Issuers - URI://'); do
        curl -fsSL -m 30 "$u2" -o /tmp/int2.crt && (openssl x509 -inform DER -in /tmp/int2.crt 2>/dev/null || openssl x509 -in /tmp/int2.crt) >> "$BUNDLE"
      done
    fi
  done
done
echo "SSL_CERT_FILE=$BUNDLE" >> "${GITHUB_ENV:-/dev/null}"
