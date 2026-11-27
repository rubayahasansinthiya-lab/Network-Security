#!/usr/bin/env python3
"""
detector.py — real-time ARP-spoof + DNS-spoof detector (runs on 'victim').

Detections
  ARP_SPOOF        IP->MAC binding differs from trusted baseline (also marks gratuitous)
  DNS_SPOOF        DNS answer came from wrong source IP or wrong source MAC
  DNS_SPOOF_RACE   two different answers for the same (TXID, name)  -> race condition
  DNS_NO_DNSSEC    client asked with DNSSEC (DO bit) but reply has no AD flag / no RRSIG
Outputs (in /app/logs):  alerts.jsonl  alerts.csv  attack.pcap  pps.jsonl
Control:  dashboard writes commands.jsonl  ("mitigate" / "reset").
          AUTO_HEAL=1 also mitigates automatically.
"""
import argparse
import csv
import json
import os
import threading
import time
from collections import defaultdict
from pathlib import Path

from scapy.all import sniff, wrpcap, ARP, DNS, IP, Ether

import mitigation

LOG_DIR = Path(os.environ.get("LOG_DIR", "/app/logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)
ALERTS_JSONL = LOG_DIR / "alerts.jsonl"
ALERTS_CSV = LOG_DIR / "alerts.csv"
PCAP_FILE = LOG_DIR / "attack.pcap"
PPS_FILE = LOG_DIR / "pps.jsonl"
CMD_FILE = LOG_DIR / "commands.jsonl"

# Docker user-defined bridge MACs are 02:42 + the IP in hex.
TRUSTED_BINDINGS = {
    "10.9.0.11": "02:42:0a:09:00:0b",   # dns-router (the resolver the victim uses)
    "10.9.0.12": "02:42:0a:09:00:0c",   # dns-auth
    "10.9.0.5":  "02:42:0a:09:00:05",   # victim itself
}
TRUSTED_DNS_SERVER = "10.9.0.11"
LEARNED = {}                       # auto-learned bindings for unknown IPs
AUTO_HEAL = os.environ.get("AUTO_HEAL") == "1"

DNS_RACE_WINDOW = 3.0
ALERT_COOLDOWN = 5.0
_recent_dns = defaultdict(list)    # (txid,qname) -> [ {ts,src_ip,src_mac,answers} ]
_do_queries = {}                   # txid -> timestamp (queries sent with DO bit)
_last_alert = {}                   # dedupe key -> ts
THREATS = []                       # things that can be mitigated
_lock = threading.Lock()
_counts = {"total": 0, "arp": 0, "dns": 0}


def _write_alert(alert: dict, pkt=None, dedupe=None):
    now = time.time()
    if dedupe:
        if now - _last_alert.get(dedupe, 0) < ALERT_COOLDOWN:
            return False
        _last_alert[dedupe] = now
    alert["ts"] = now
    alert["ts_human"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
    if pkt is not None:
        alert["summary"] = pkt.summary()
        alert["packet_dump"] = pkt.show(dump=True)
        try:
            wrpcap(str(PCAP_FILE), pkt, append=True)
        except Exception as e:
            print(f"[!] pcap write failed: {e}")
    with _lock:
        with open(ALERTS_JSONL, "a") as f:
            f.write(json.dumps(alert) + "\n")
        new = not ALERTS_CSV.exists()
        with open(ALERTS_CSV, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["ts_human", "type", "src_ip", "src_mac", "detail"],
                               extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow(alert)
    print(f"[ALERT] {alert['type']} — {alert.get('detail')}", flush=True)
    return True


def _add_threat(t):
    # SAFETY: never quarantine a trusted lab host (e.g. the real DNS server)
    if t["attacker_mac"].lower() in {m.lower() for m in TRUSTED_BINDINGS.values()}:
        return
    with _lock:
        if t not in THREATS:
            THREATS.append(t)
    if AUTO_HEAL:
        mitigate()


def mitigate():
    """Heal ARP + quarantine attacker MACs for every known threat."""
    with _lock:
        threats = list(THREATS)
    if not threats:
        _write_alert({"type": "MITIGATION", "src_ip": "", "src_mac": "",
                      "detail": "No active threats to mitigate"})
        return
    for t in threats:
        results = []
        if t["kind"] == "arp":
            results.append(mitigation.heal_arp(t["ip"], t["correct_mac"]))
        results.append(mitigation.quarantine_mac(t["attacker_mac"]))
        _write_alert({"type": "MITIGATION", "src_ip": t.get("ip", ""),
                      "src_mac": t["attacker_mac"],
                      "detail": " | ".join(results)})


def reset_lab():
    mitigation.release_all()
    with _lock:
        THREATS.clear()
        _recent_dns.clear()
        _last_alert.clear()
        for p in (ALERTS_JSONL, ALERTS_CSV, PCAP_FILE):
            if p.exists():
                p.unlink()
    print("[*] lab reset: logs cleared, quarantine released", flush=True)


# ------------------------------- ARP -----------------------------------
def _check_arp(pkt):
    arp = pkt[ARP]
    if arp.op != 2:                       # only replies / gratuitous replies
        return
    ip, mac = arp.psrc, arp.hwsrc.lower()
    expected = TRUSTED_BINDINGS.get(ip) or LEARNED.get(ip)
    if expected is None:
        LEARNED[ip] = mac                 # first sighting -> trust
        return
    if mac != expected.lower():
        gratuitous = arp.psrc == arp.pdst
        kind = "gratuitous " if gratuitous else "unsolicited "
        ok = _write_alert({
            "type": "ARP_SPOOF", "src_ip": ip, "src_mac": mac,
            "target_ip": arp.pdst, "expected_mac": expected, "observed_mac": mac,
            "detail": f"{kind}ARP reply: {ip} should be at {expected} but claims {mac}",
        }, pkt, dedupe=("arp", ip, mac))
        if ok:
            _add_threat({"kind": "arp", "ip": ip, "correct_mac": expected, "attacker_mac": mac})


# ------------------------------- DNS -----------------------------------
def _has_do_bit(dns) -> bool:
    try:
        for i in range(dns.arcount):
            rr = dns.ar[i]
            if getattr(rr, "type", None) == 41 and (getattr(rr, "z", 0) & 0x8000):
                return True
    except Exception:
        pass
    return False


def _answers(dns):
    out, types = [], []
    for i in range(dns.ancount):
        rr = dns.an[i]
        types.append(rr.type)
        if rr.type == 1:
            out.append(str(rr.rdata))
    return out, types


def _check_dns(pkt):
    dns = pkt[DNS]
    if dns.qr == 0:                       # query: remember if DNSSEC was requested
        if _has_do_bit(dns):
            _do_queries[dns.id] = time.time()
        return
    if dns.ancount == 0 or not dns.qd:
        return

    qname = dns.qd.qname.decode() if isinstance(dns.qd.qname, bytes) else str(dns.qd.qname)
    txid = dns.id
    src_ip = pkt[IP].src if pkt.haslayer(IP) else "?"
    src_mac = pkt[Ether].src.lower() if pkt.haslayer(Ether) else "?"
    answers, rtypes = _answers(dns)
    trusted_mac = TRUSTED_BINDINGS.get(TRUSTED_DNS_SERVER, "").lower()

    key = (txid, qname)
    now = time.time()
    entries = [e for e in _recent_dns[key] if now - e["ts"] < DNS_RACE_WINDOW]
    entries.append({"ts": now, "src_ip": src_ip, "src_mac": src_mac, "answers": answers})
    _recent_dns[key] = entries

    base = {"src_ip": src_ip, "src_mac": src_mac, "target_ip": "10.9.0.5"}

    # 1) wrong source IP or forged source (right IP, wrong MAC)
    if src_ip != TRUSTED_DNS_SERVER or (trusted_mac and src_mac != trusted_mac):
        ok = _write_alert({**base, "type": "DNS_SPOOF",
            "expected_mac": trusted_mac, "observed_mac": src_mac,
            "detail": f"Answer for {qname} (txid={txid}) = {answers} from {src_ip}/{src_mac}; "
                      f"trusted server is {TRUSTED_DNS_SERVER}/{trusted_mac}"},
            pkt, dedupe=("dns", src_mac, qname))
        if ok:
            _add_threat({"kind": "dns", "attacker_mac": src_mac})

    # 2) two different answers for the same TXID (race)
    if len(entries) >= 2 and len({tuple(e["answers"]) for e in entries}) > 1:
        ok = _write_alert({**base, "type": "DNS_SPOOF_RACE",
            "detail": f"Conflicting answers for {qname} (txid={txid}): "
                      f"{[e['answers'] for e in entries]}"},
            pkt, dedupe=("race", qname, txid))
        if ok:
            _add_threat({"kind": "dns", "attacker_mac": src_mac})

    # 3) DNSSEC was requested but reply is not authenticated / not signed
    if txid in _do_queries and not (dns.ad and 46 in rtypes):
        _write_alert({**base, "type": "DNS_NO_DNSSEC",
            "detail": f"Reply for {qname} (txid={txid}) has AD={int(dns.ad)} and "
                      f"RRSIG={'yes' if 46 in rtypes else 'no'} -> unsigned/invalid"},
            pkt, dedupe=("nodnssec", src_mac, qname))


# ------------------------- packets / threads ---------------------------
def _on_packet(pkt):
    with _lock:
        _counts["total"] += 1
        if pkt.haslayer(ARP):
            _counts["arp"] += 1
        if pkt.haslayer(DNS):
            _counts["dns"] += 1
    try:
        if pkt.haslayer(ARP):
            _check_arp(pkt)
        if pkt.haslayer(DNS):
            _check_dns(pkt)
    except Exception as e:
        print(f"[!] detector error: {e!r}", flush=True)


def _pps_writer():
    while True:
        time.sleep(1)
        with _lock:
            snap = dict(_counts)
            for k in _counts:
                _counts[k] = 0
        snap["ts"] = time.time()
        with open(PPS_FILE, "a") as f:
            f.write(json.dumps(snap) + "\n")
        try:                                    # keep the file small
            if PPS_FILE.stat().st_size > 200_000:
                lines = PPS_FILE.read_text().splitlines()[-300:]
                PPS_FILE.write_text("\n".join(lines) + "\n")
        except Exception:
            pass


def _command_watcher():
    seen = len(CMD_FILE.read_text().splitlines()) if CMD_FILE.exists() else 0
    while True:
        time.sleep(1)
        if not CMD_FILE.exists():
            seen = 0
            continue
        lines = CMD_FILE.read_text().splitlines()
        for line in lines[seen:]:
            try:
                action = json.loads(line).get("action")
            except json.JSONDecodeError:
                continue
            print(f"[CMD] {action}", flush=True)
            if action == "mitigate":
                mitigate()
            elif action == "reset":
                reset_lab()
        seen = len(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iface", default="eth0")
    args = ap.parse_args()
    mitigation.IFACE = args.iface
    print(f"[*] detector.py on {args.iface}  AUTO_HEAL={'on' if AUTO_HEAL else 'off'}", flush=True)
    print(f"[*] trusted bindings: {TRUSTED_BINDINGS}", flush=True)
    threading.Thread(target=_pps_writer, daemon=True).start()
    threading.Thread(target=_command_watcher, daemon=True).start()
    sniff(iface=args.iface, filter="arp or udp port 53", prn=_on_packet, store=False)


if __name__ == "__main__":
    main()
