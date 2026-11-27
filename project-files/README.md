# ARP Spoofing & DNS Anomaly Detection Dashboard (Docker lab, 10.9.0.0/24)

| Container  | IP          | Role |
|------------|-------------|------|
| dns-auth   | 10.9.0.12   | BIND9 authoritative, DNSSEC-signed zone `lab.local` |
| dns-router | 10.9.0.11   | BIND9 DNSSEC-validating resolver (sets AD flag) |
| victim     | 10.9.0.5    | Scapy detector + auto-mitigation (starts automatically) |
| attacker   | 10.9.0.105  | arpspoof / ettercap (lab-only) |
| dashboard  | localhost:8501 | Streamlit + Plotly SOC dashboard |

Run: `docker compose up -d --build`  -> open http://localhost:8501
Full step-by-step: see GUIDE.md.  Attack tooling must only be used inside this isolated Docker network.
