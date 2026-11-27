FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    iproute2 iputils-ping dnsutils tcpdump iptables net-tools \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir scapy dnspython

WORKDIR /app
RUN mkdir -p /app/defense /app/logs

CMD ["sleep", "infinity"]
