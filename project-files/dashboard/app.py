import json
import os
import time
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

LOG_DIR = Path(os.environ.get("LOG_DIR", "/app/logs"))
ALERTS = LOG_DIR / "alerts.jsonl"
PPS = LOG_DIR / "pps.jsonl"
CMD = LOG_DIR / "commands.jsonl"
PCAP = LOG_DIR / "attack.pcap"

# Docker MAC = 02:42 + IP in hex
NODES = {
    "10.9.0.11":  {"name": "dns-router", "mac": "02:42:0a:09:00:0b", "pos": (0, 1)},
    "10.9.0.5":   {"name": "victim",     "mac": "02:42:0a:09:00:05", "pos": (-1, 0)},
    "10.9.0.105": {"name": "attacker",   "mac": "02:42:0a:09:00:69", "pos": (1, 0)},
}

st.set_page_config(page_title="ARP/DNS Spoof SOC Dashboard", layout="wide")
st.title("🛰️ ARP Spoofing & DNS Anomaly Detection — SOC Dashboard")


def read_jsonl(path: Path, tail=None) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    rows = []
    for line in path.read_text().splitlines()[-tail if tail else None:]:
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return pd.DataFrame(rows)


def send_command(action: str):
    with open(CMD, "a") as f:
        f.write(json.dumps({"action": action, "ts": time.time()}) + "\n")


def topology(df: pd.DataFrame):
    det = df[df["type"] != "MITIGATION"] if not df.empty else df
    attacker_macs = set(det["src_mac"].str.lower()) if not det.empty else set()
    mitigated = (not df.empty) and (df["type"] == "MITIGATION").any()
    targeted = set(det["src_ip"]) | set(det.get("target_ip", pd.Series(dtype=str))) if not det.empty else set()

    fig = go.Figure()
    for a, b in [("10.9.0.5", "10.9.0.11"), ("10.9.0.105", "10.9.0.11"), ("10.9.0.105", "10.9.0.5")]:
        (x0, y0), (x1, y1) = NODES[a]["pos"], NODES[b]["pos"]
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines",
                                 line=dict(color="gray", width=1), showlegend=False, hoverinfo="skip"))
    for ip, n in NODES.items():
        if n["mac"] in attacker_macs:
            color, state = ("gray", "QUARANTINED") if mitigated else ("red", "ATTACKER")
        elif ip in targeted and n["name"] != "attacker":
            color, state = ("orange", "UNDER ATTACK") if not mitigated else ("green", "HEALED")
        else:
            color, state = "green", "OK"
        x, y = n["pos"]
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers+text",
                                 marker=dict(size=45, color=color),
                                 text=[f"{n['name']}<br>{ip}<br><b>{state}</b>"],
                                 textposition="bottom center", showlegend=False))
    fig.update_layout(height=330, xaxis_visible=False, yaxis_visible=False,
                      margin=dict(l=10, r=10, t=10, b=10), xaxis_range=[-1.6, 1.6], yaxis_range=[-0.8, 1.4])
    st.plotly_chart(fig, use_container_width=True)


@st.fragment(run_every=2)
def live():
    df = read_jsonl(ALERTS)
    det = df[df["type"] != "MITIGATION"] if not df.empty else df

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total alerts", len(det))
    c2.metric("ARP_SPOOF", int((det["type"] == "ARP_SPOOF").sum()) if not det.empty else 0)
    c3.metric("DNS alerts", int(det["type"].str.startswith("DNS").sum()) if not det.empty else 0)
    c4.metric("Flagged attacker MACs", det["src_mac"].nunique() if not det.empty else 0)

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Network topology")
        topology(df)
    with right:
        st.subheader("🛡️ Active mitigation")
        st.caption("Heals ARP (static entry + corrective Gratuitous ARP) and quarantines attacker MAC with iptables.")
        b1, b2 = st.columns(2)
        if b1.button("🩹 Auto-Heal now", type="primary", use_container_width=True):
            send_command("mitigate")
            st.success("Mitigation command sent to detector")
        if b2.button("♻️ Reset lab", use_container_width=True):
            send_command("reset")
            st.info("Reset command sent (logs cleared, quarantine released)")
        mit = df[df["type"] == "MITIGATION"] if not df.empty else df
        if not mit.empty:
            st.write("Last mitigation actions:")
            st.dataframe(mit[["ts_human", "detail"]].tail(5), use_container_width=True, hide_index=True)

    st.subheader("Packets per second (PPS)")
    pps = read_jsonl(PPS, tail=120)
    if not pps.empty:
        pps["time"] = pd.to_datetime(pps["ts"], unit="s")
        fig = px.line(pps, x="time", y=["total", "arp", "dns"], labels={"value": "packets/s", "variable": ""})
        fig.update_layout(height=280, margin=dict(t=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No traffic stats yet — is the victim container (detector) running?")

    st.subheader("Alert timeline")
    if not det.empty:
        det = det.copy()
        det["time"] = pd.to_datetime(det["ts"], unit="s")
        fig = px.scatter(det, x="time", y="type", color="type", hover_data=["src_ip", "src_mac", "detail"])
        fig.update_layout(height=280, margin=dict(t=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No alerts yet. Run the attack from the attacker container.")

    st.subheader("🔬 Packet forensics inspector")
    if not det.empty and "packet_dump" in det.columns:
        det = det.sort_values("ts", ascending=False).reset_index(drop=True)
        labels = [f"{r.ts_human} | {r.type} | {r.src_mac}" for r in det.itertuples()]
        choice = st.selectbox("Select an alert", labels, key="alert_pick")
        row = det.iloc[labels.index(choice)] if choice in labels else det.iloc[0]
        a, b = st.columns(2)
        with a:
            st.markdown("**✅ Expected (trusted baseline)**")
            st.code(f"IP / server : {row.get('src_ip', '')}\nMAC         : {row.get('expected_mac', 'n/a')}", language="text")
        with b:
            st.markdown("**❌ Observed (suspicious packet)**")
            st.code(f"IP / server : {row.get('src_ip', '')}\nMAC         : {row.get('observed_mac', row.get('src_mac', ''))}", language="text")
        st.write(row.get("detail", ""))
        dump = row.get("packet_dump")
        if isinstance(dump, str):
            st.code(dump, language="text")
        if PCAP.exists():
            st.download_button("⬇️ Download attack.pcap (open in Wireshark)", PCAP.read_bytes(),
                               file_name="attack.pcap", key="dl_pcap")
    else:
        st.caption("Select-able packet details will appear after the first alert.")

    st.subheader("Raw alert log")
    if not df.empty:
        cols = [c for c in ["ts_human", "type", "src_ip", "src_mac", "detail"] if c in df.columns]
        st.dataframe(df.sort_values("ts", ascending=False)[cols], use_container_width=True, hide_index=True)


live()
