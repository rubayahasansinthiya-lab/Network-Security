# 🛡️ ARP Spoofing and DNS Anomaly Detection Dashboard
A real-time Python Scapy-based Layer-2 ARP Poisoning & Layer-7 DNS Spoofing Detection and Auto-Mitigation System.

**Team Members:**
* Muntaka Maliha Rahman (ID: 2304009)
* Sadiya Akter (ID: 2304022)
* Rubaya Hasan (ID: 2304035)
**GitHub Repository:** https://github.com/rubayahasansinthiya-lab/Network-Security

---

## 1. Introduction & Problem Statement
In Local Area Networks (LANs), the Address Resolution Protocol (ARP) is stateless and lacks cryptographic authentication. This allows any host to broadcast forged Gratuitous ARP replies and poison victim ARP caches for Man-in-the-Middle (MitM) interception. Simultaneously, standard UDP DNS operates in unauthenticated plaintext, allowing local attackers to sniff DNS queries and inject spoofed DNS answers faster than upstream resolvers. 

This project develops a complete defensive counterpart: a real-time detection, packet forensics, and automated mitigation dashboard built entirely around Python and Scapy (with zero external SQL/MySQL database dependencies).

## 2. System Architecture
The entire project is containerized using Docker and Docker Compose, running on an isolated user-defined bridge network (10.9.0.0/24). The testbed consists of 5 main containers:
* **Victim (10.9.0.5):** Runs the Scapy AsyncSniffer detection engine.
* **Attacker (10.9.0.105):** Executes ARP poisoning and DNS spoofing.
* **DNS-Router (10.9.0.11):** A DNSSEC-validating recursive resolver.
* **DNS-Auth (10.9.0.12):** Authoritative DNS server with locally signed zones (RRSIG, DNSKEY).
* **Dashboard:** Streamlit-based SOC web dashboard (Port 8501).

![System Architecture](images/architecture.png)
*(Figure 1: System Architecture Diagram)*

## 3. Technical Implementation & Setup
The project was built and deployed on a native Parrot OS environment. To overcome Docker bridge network DNS resolution issues during the build phase, a `docker-compose.override.yml` file was used to force the host network for building the images.

**Technical Details:**
* **Detection Engine:** Uses Scapy's `AsyncSniffer` to monitor traffic in the background without blocking the main process.
* **ARP Baseline Validation:** Maintains a dictionary of trusted IP-to-MAC bindings. Flags any mismatch.
* **DNS TXID Check:** Tracks Transaction IDs to detect race conditions (when two replies for the same query arrive).
* **Auto-Heal Mitigation:** Uses Scapy `sendp()` to broadcast corrective ARP replies and `iptables` to quarantine the attacker's MAC address.

![Docker Setup](images/docker_setup.png)
*(Image 1: Docker Build & Container Status - all 5 containers Up)*

## 4. Baseline Verification
Before executing the attacks, the system's baseline was verified. The detection engine (`detector.py`) successfully loaded the trusted IP-to-MAC bindings. The DNSSEC validation script confirmed that the resolver is correctly authenticating responses using the AD flag and RRSIG.

![Baseline Detector](images/baseline_bindings.png)
*(Image 2a: Detector Trusted Bindings)*

![DNSSEC Valid](images/baseline_dnssec.png)
*(Image 2b: DNSSEC Validation - AD flag + RRSIG)*

![Dashboard Baseline](images/dashboard_green.png)
*(Image 3: Dashboard Initial State - all nodes green)*

## 5. ARP Spoofing Attack & Detection
The attacker executed a bidirectional ARP poisoning attack using `arpspoof`. The Scapy detection engine immediately flagged the unsolicited ARP replies by comparing the observed MAC address with the trusted baseline. The dashboard dynamically updated, turning the Attacker node Red.

![ARP Attack](images/arp_attack.png)
*(Image 4: ARP Poisoning Execution)*

![ARP Detection](images/arp_detection.png)
*(Image 5a: Detector Logs - ARP_SPOOF Alerts)*

![ARP Dashboard](images/arp_dashboard_red.png)
*(Image 5b: Dashboard Under Attack - Attacker node red)*

## 6. Packet Forensics Inspector
The dashboard provides a detailed packet inspector showing the Expected (trusted) vs Observed (suspicious) MAC address. 

![Forensics Inspector](images/forensics.png)
*(Image 6: Packet Forensics Inspector)*

## 7. DNS Spoofing Demonstration
The attacker used `ettercap` to perform ARP poisoning and DNS spoofing simultaneously. When the victim queried `secure.lab.local`, the attacker intercepted the query and injected a forged DNS response pointing to a fake IP (`10.9.0.105`).

![DNS Spoofing](images/dns_spoof.png)
*(Image 7a: Ettercap DNS Spoofing Execution)*

![DNS Dig](images/dns_dig.png)
*(Image 7b: Victim Query - Forged IP 10.9.0.105)*

## 8. DNSSEC Validation Defeating the Attack
When the victim used the custom validation script to check the response, the forged reply failed validation because it lacked the Authenticated Data (AD) flag and RRSIG records.

![DNSSEC Failed](images/dns_detection.png)
*(Image 8: DNSSEC Failure & Alert Logs - DNS_SPOOF, DNS_NO_DNSSEC)*

## 9. Auto-Mitigation System (Auto-Heal)
The dashboard provides a 1-click "Auto-Heal" button. Once clicked, the system broadcasts corrective Gratuitous ARP packets to restore the victim's ARP cache and uses `iptables` to quarantine the attacker's MAC address.

![Auto Heal Before](images/autoheal_before.png)
*(Image 9a: Dashboard before clicking Auto-Heal - Red Node)*

![Auto Heal After](images/autoheal_after.png)
*(Image 9b: Post-Mitigation Dashboard - Attacker quarantined/gray)*

## 10. Packet-Level Forensic Evidence
The raw attack traffic was dumped into a `.pcap` file and analyzed using Wireshark. Wireshark independently detected the ARP cache poisoning, confirming the effectiveness of the attack.

![Wireshark ARP](images/wireshark_arp.png)
*(Image 10: Wireshark Duplicate IP Detection)*

## 11. Conclusion
The project successfully demonstrated a complete attack-defense lifecycle. It proved that while Layer-2 and Layer-7 attacks are trivial to execute due to protocol design flaws, real-time heuristic detection combined with active mitigation (Auto-Heal) can effectively neutralize them. The integration of DNSSEC further proved that cryptographic validation is the ultimate defense against DNS spoofing.

**Honest Limitation Note:**
The victim validates DNSSEC using the resolver's AD flag and RRSIG (on the trusted path). The attacker's forged reply lacks both, hence it is rejected. This relies on a trusted validating resolver rather than the client performing full end-to-end cryptographic validation itself.
