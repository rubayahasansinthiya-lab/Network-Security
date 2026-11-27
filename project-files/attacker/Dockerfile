FROM python:3.11-slim

# Standard, pre-existing, publicly documented pentest tools (same ones Parrot OS
# ships out of the box). We install the tools themselves rather than writing
# custom spoofing exploit scripts.
RUN apt-get update && apt-get install -y --no-install-recommends \
    dsniff ettercap-text-only iproute2 iputils-ping tcpdump net-tools \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY etter.dns /etc/ettercap/etter.dns

CMD ["sleep", "infinity"]
