# Man-in-the-Middle (MITM) Attack Implementation

## 1. Objective

The goal of this lab was to implement a practical Man-in-the-Middle (MITM) attack inside a small virtual network made up of three machines: two victim machines (Victim 1 and Victim 2) and one attacker machine. The attacker was placed between the two victims using ARP spoofing, so that all traffic between Victim 1 and Victim 2 passed through the attacker first. The attacker then intercepted this traffic and modified its content on the fly before forwarding it to the real destination, proving that an unsecured LAN communication can be silently read and altered by a third party.

## 2. Network Setup

### 2.1 Victim 1

On Victim 1, the IP address and MAC address of the network interface (enp0s8) were first checked, since both values are needed later to build the spoofed ARP and Ethernet packets. The command used was:

*sudo ip addr add* (used only if the interface IP needed to be set manually, to match the attacker's subnet)

Running "ip addr show enp0s8" confirmed Victim 1's IP address and MAC address, as shown below.

![Victim 1 IP and MAC check](images/image1.png)

### 2.2 Victim 2

The same check was repeated on Victim 2: the IP address and MAC address of its enp0s8 interface were verified, again adjusting the IP if required so that all three machines were reachable on the same subnet.

![Victim 2 IP and MAC check](images/image2.png)

### 2.3 Attacker Machine

On the attacker machine, the interface IP was first set so that it belonged to the same subnet as the two victims:

![Setting attacker IP](images/image3.png)

The IP configuration was then verified with "ip addr show enp0s8":

![Verifying attacker IP](images/image4.png)

IP forwarding was deliberately switched off on the attacker machine (net.ipv4.ip_forward = 0). This is an important part of the attack: with forwarding disabled at the kernel level, packets are not passed through transparently. Instead, every packet is forced up into the attacker's own Python script, which decides, modifies and re-sends it manually. This is what allows the content of the traffic to be changed before it reaches its real destination.

![IP forwarding disabled](images/image5.png)

## 3. Implementation

Two Python scripts were written on the attacker machine using Scapy, a packet-crafting library, to carry out the attack: arpPoisonReply.py, which performs the ARP spoofing, and mitm.py, which performs the actual packet interception and modification.

### 3.1 ARP Spoofing — arpPoisonReply.py

This script is responsible for poisoning Victim 1's ARP cache. It builds a single, manually crafted ARP reply packet (operation code 2, i.e. an ARP "reply") in which the source MAC address is set to the attacker's own MAC address, but the source IP address is set to Victim 2's IP address. In other words, the packet falsely claims "Victim 2's IP address belongs to the attacker's MAC address." This forged ARP reply is wrapped inside an Ethernet frame addressed directly to Victim 1 and sent out on interface enp0s8 using sendp(). Once Victim 1 receives it, Victim 1 updates its ARP table to associate Victim 2's IP address with the attacker's MAC address. As a result, any packet that Victim 1 tries to send to Victim 2 is instead delivered to the attacker's network interface first.

### 3.2 Packet Interception and Modification — mitm.py

This script implements the actual "man in the middle" behaviour and relies on Scapy's sniff() function with a custom callback (spoof_pkt) to catch every IP packet travelling between Victim 1 and Victim 2 on the attacker's interface. The script's logic works as follows:

- A packet is ignored and not reprocessed if it originates from the attacker's own MAC address, which prevents the script from re-sniffing and looping on packets it has just re-sent.
- For traffic going from Victim 1 to Victim 2, the script copies the intercepted packet, rewrites its Ethernet source/destination addresses so that it now appears to come from the attacker and is addressed to Victim 2, and recalculates the checksums for the IP header and for the TCP or UDP layer (since Scapy does not do this automatically once a packet is modified).
- If the packet carries a raw payload, the script searches that payload for the word "welcome" and replaces it with "HACKEDD" before the packet is forwarded. This is the step that actually changes the content of the communication, not just its routing.
- The equivalent logic is applied in the reverse direction, for traffic going from Victim 2 back to Victim 1.
- Every modified packet is finally re-sent out on the attacker's interface with sendp(), completing the relay so that communication between the two victims continues to work, except that the attacker has read and altered its content in the middle.

sniff() is run continuously with a BPF filter that only captures packets to or from Victim 1's and Victim 2's IP addresses, so the attacker's script only processes traffic relevant to the two victims.

## 4. Running the Attack and Testing the Result

With both scripts ready, the attack was carried out in the following order:

### 4.1 Start a Listener on Victim 2

On Victim 2, a UDP listener was started with netcat so that any message sent by Victim 1 could be observed as it arrives:

![Netcat listener on Victim 2](images/image6.png)

### 4.2 Start the MITM Forwarder on the Attacker Machine

The mitm.py script was launched on the attacker machine, which began sniffing on enp0s8 and printed a confirmation that it was running and ready to intercept traffic:

![Starting mitm.py](images/image7.png)

### 4.3 Perform the ARP Poisoning

In a second terminal on the attacker machine, the arpPoisonReply.py script was executed. It sent the spoofed ARP reply to Victim 1, as confirmed by the "Sending Spoofed ARP Reply to Victim 1..." and "Sent 1 packets." messages:

![Running arpPoisonReply.py](images/image8.png)

### 4.4 Send a Test Message from Victim 1

From Victim 1, a UDP packet containing the plain text "welcome" was sent to Victim 2 on port 9090:

![Sending test message from Victim 1](images/image9.png)

### 4.5 Result on Victim 2

Because Victim 1's ARP cache had been poisoned, the packet was transparently routed through the attacker. mitm.py intercepted it, replaced the word "welcome" with "HACKEDD" in the payload, recalculated the checksums, and forwarded the modified packet on to Victim 2. Instead of the original message, Victim 2's netcat listener displayed the altered word "HACKEDD":

![HACKEDD result on Victim 2](images/image10.png)

## 5. Conclusion

This experiment successfully demonstrated a complete Man-in-the-Middle attack on a LAN. ARP spoofing was used to redirect Victim 1's outgoing traffic through the attacker, and a custom packet-forwarding script then intercepted, modified and relayed that traffic without either victim noticing any disruption in connectivity. The fact that the word "welcome" could be silently changed to "HACKEDD" in transit shows how an attacker with access to an unsecured local network can not only eavesdrop on communication but also actively tamper with its content, which highlights the importance of protections such as static ARP entries, port security, ARP-spoofing detection tools, and encrypted application-layer protocols.
