#!/bin/bash
set -e
cd /etc/bind/zones
echo "[*] Signing zone lab.local with pre-generated KSK/ZSK ..."
dnssec-signzone -S -K . -A -3 "$(head -c 8 /dev/urandom | od -An -tx1 | tr -d ' \n')" \
    -N INCREMENT -o lab.local -t db.lab.local
chown -R bind:bind /etc/bind/zones
chmod 644 /etc/bind/zones/*.signed
echo "[+] Zone signed. Starting BIND (authoritative) ..."
exec /usr/sbin/named -g -c /etc/bind/named.conf -u bind
