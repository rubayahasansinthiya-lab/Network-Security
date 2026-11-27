#!/bin/bash
set -e
echo "[*] Starting BIND validating resolver (dns-router) ..."
exec /usr/sbin/named -g -c /etc/bind/named.conf -u bind
