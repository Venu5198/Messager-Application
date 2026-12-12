#!/bin/sh
set -eu

CERT_DIR="/etc/nginx/certs"
CERT_FILE="$CERT_DIR/server.crt"
KEY_FILE="$CERT_DIR/server.key"
IP_MARKER="$CERT_DIR/.lan_ip"

mkdir -p "$CERT_DIR"
LAN_IP_VAL="${LAN_IP:-}"

SAN="DNS:localhost,IP:127.0.0.1"
if [ -n "$LAN_IP_VAL" ]; then
  SAN="$SAN,IP:$LAN_IP_VAL"
fi

PREV_IP=""
if [ -f "$IP_MARKER" ]; then
  PREV_IP="$(cat "$IP_MARKER" 2>/dev/null || true)"
fi

if [ ! -f "$CERT_FILE" ] || [ ! -f "$KEY_FILE" ] || [ "$PREV_IP" != "$LAN_IP_VAL" ]; then
  echo "Generating self-signed LAN TLS certificate (SAN: $SAN)..."
  TMP_CNF="/tmp/openssl-san.cnf"
  cat > "$TMP_CNF" <<EOF
[req]
default_bits = 2048
prompt = no
default_md = sha256
x509_extensions = v3_req
distinguished_name = dn

[dn]
CN = LAN Messenger Local

[v3_req]
subjectAltName = $SAN
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
EOF

  openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
    -keyout "$KEY_FILE" -out "$CERT_FILE" -config "$TMP_CNF"
  rm -f "$TMP_CNF"
  printf '%s' "$LAN_IP_VAL" > "$IP_MARKER"
fi

exec nginx -g 'daemon off;'
