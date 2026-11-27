#!/usr/bin/env python3
"""
mitigation.py — defensive auto-heal actions (used by detector.py).

  heal_arp(ip, mac)   -> 1) pin a static ARP entry on this host
                         2) broadcast corrective Gratuitous ARP via Scapy sendp()
  quarantine_mac(mac) -> iptables DROP for all traffic from the attacker MAC
  release_all()       -> remove the quarantine rules (used by "Reset lab")
"""
import subprocess
from scapy.all import ARP, Ether, sendp

IFACE = "eth0"
_quarantined = set()


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError as e:
        return subprocess.CompletedProcess(cmd, 127, "", str(e))


def heal_arp(ip: str, correct_mac: str) -> str:
    msgs = []
    r = _run(["ip", "neigh", "replace", ip, "lladdr", correct_mac,
              "dev", IFACE, "nud", "permanent"])
    msgs.append(f"static ARP {ip}->{correct_mac} "
                f"{'OK' if r.returncode == 0 else 'FAILED: ' + r.stderr.strip()}")
    try:
        pkt = Ether(src=correct_mac, dst="ff:ff:ff:ff:ff:ff") / ARP(
            op=2, psrc=ip, hwsrc=correct_mac, pdst=ip, hwdst="ff:ff:ff:ff:ff:ff")
        sendp(pkt, iface=IFACE, verbose=False, count=3, inter=0.2)
        msgs.append("corrective gratuitous ARP x3 sent")
    except Exception as e:
        msgs.append(f"gratuitous ARP failed: {e}")
    out = "; ".join(msgs)
    print(f"[HEAL] {out}")
    return out


def quarantine_mac(mac: str) -> str:
    if mac in _quarantined:
        return f"{mac} already quarantined"
    r = _run(["iptables", "-I", "INPUT", "-m", "mac", "--mac-source", mac, "-j", "DROP"])
    if r.returncode != 0:
        msg = f"iptables failed for {mac}: {r.stderr.strip()}"
    else:
        _quarantined.add(mac)
        msg = f"quarantined {mac} (iptables DROP)"
    print(f"[HEAL] {msg}")
    return msg


def release_all():
    for mac in list(_quarantined):
        _run(["iptables", "-D", "INPUT", "-m", "mac", "--mac-source", mac, "-j", "DROP"])
        _quarantined.discard(mac)
    print("[HEAL] all quarantine rules removed")
