FROM ubuntu:22.04
RUN apt-get update && apt-get install -y --no-install-recommends \
    bind9 bind9utils bind9-dnsutils dnsutils iproute2 \
    && rm -rf /var/lib/apt/lists/*
COPY named.conf.options /etc/bind/named.conf.options
COPY named.conf.local /etc/bind/named.conf.local
COPY zones /etc/bind/zones
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 53/udp 53/tcp
ENTRYPOINT ["/entrypoint.sh"]
