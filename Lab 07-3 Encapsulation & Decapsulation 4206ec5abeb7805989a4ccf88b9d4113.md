# Lab 07-3 Encapsulation & Decapsulation

### Aim

This lab demonstrates how a message is split into smaller pieces, wrapped with network headers as it moves down the layers, then checked, unwrapped, and joined back together. The implementation follows the SEED Lab approach and uses Scapy to build example frames for learning.

### What the code does

1. **Configuration:** The script sets example source and destination MAC/IP addresses, port numbers, an initial TCP sequence number, and a 15-byte chunk size. The message is the data that will be sent.
2. **Segmentation:** The message is divided into chunks of at most 15 bytes. Since the message is 26 bytes long, it becomes two chunks: 15 bytes and 11 bytes. The sequence number for each chunk is based on its starting byte position. These are application-data chunks for this demonstration—not IP fragments.
3. **Encapsulation:** Each chunk is wrapped layer by layer:
    - **L7 – Application data:** The text chunk is placed in a raw data field.
    - **L4 – TCP:** The script adds source/destination ports, a sequence number, and TCP flags. `PA` means PSH and ACK. These are constructed example segments; the script does not establish a live TCP connection or perform a handshake.
    - **L3 – IP:** The source and destination IP addresses are added so the packet has network-layer addressing.
    - **L2 – Ethernet:** The source and destination MAC addresses are added to form an Ethernet frame.
    - **FCS:** A CRC-32 value is calculated and appended to demonstrate frame error checking.
4. **Saving and viewing:** Each frame is printed as a hexadecimal dump and saved in a PCAP file. Open that file in Wireshark to inspect the headers and payload bytes.
5. **Decapsulation:** The receiver-side part removes and verifies the FCS, checks the destination MAC address, IP address, and TCP port, then extracts the raw data from each accepted frame.
6. **Reassembly:** The extracted chunks are joined to recover the original message. This simple example joins them in the order processed; it does not implement TCP retransmission or out-of-order packet handling.

### What the screenshots show

The screenshots let you expand the Ethernet, IP, and TCP layers and inspect their fields. Frame 1 carries 15 bytes of data and is 73 bytes total; frame 2 carries 11 bytes and is 69 bytes total, including the manually added FCS. The application text appears in the packet bytes because it is sent as raw data rather than as a recognizable application protocol such as HTTP. At the end, the reassembled text should match the original message: **Cyber Security Engineering**.

### command to create file

Before you can run the lab, create a Python file where you will save the program.

```bash
nano lab7_3_full.py
```

This command opens the Nano text editor and creates `lab7_3_full.py` if it does not already exist. Paste the code below into the editor, then save the file and exit Nano.

### code

The following program builds two sample frames, saves them for Wireshark, and then demonstrates checking and extracting their data. The comments in the code mark each stage.

```c
import zlib
import struct
from scapy.all import Ether, IP, TCP, Raw, hexdump, wrpcap

# CONFIGURATION

SRC_MAC = "00:11:22:33:44:55"
DST_MAC = "AA:BB:CC:DD:EE:FF"

SRC_IP = "192.168.1.10"
DST_IP = "192.168.1.20"

SRC_PORT = 5000
DST_PORT = 80

ISN = 1000
MAX_SEG_SIZE = 15

MESSAGE = b"Cyber Security Engineering"

# STEP 1: APPLICATION LAYER - SEGMENTATION

print("\n========== APPLICATION LAYER ==========")

print("Original Message:", MESSAGE.decode())
print("Total Data Size:", len(MESSAGE), "bytes")

data_units = []

for start in range(0, len(MESSAGE), MAX_SEG_SIZE):
    chunk = MESSAGE[start:start + MAX_SEG_SIZE]
    sequence = ISN + start
    data_units.append({
        "chunk": chunk,
        "seq": sequence
    })

print("\nTotal Segments:", len(data_units))

# STEP 2: ENCAPSULATION

frames = []

for i, unit in enumerate(data_units, start=1):
    payload = unit["chunk"]
    seq_num = unit["seq"]

    print("\n" + "=" * 55)
    print("CONSTRUCTING FRAME", i)
    print("=" * 55)

    # L7: Application Data
    l7 = Raw(load=payload)
    print("\n[L7] APPLICATION DATA")
    print("Data:", payload.decode())
    print("Size:", len(payload), "bytes")

    # L4: TCP SEGMENT
    l4 = TCP(sport=SRC_PORT, dport=DST_PORT, seq=seq_num, flags="PA") / l7
    tcp_bytes = bytes(l4)

    print("\n[L4] TCP SEGMENT")
    print("Source Port:", SRC_PORT)
    print("Destination Port:", DST_PORT)
    print("Sequence Number:", seq_num)
    print("TCP Header: 20 bytes")
    print("Total TCP Segment:", len(tcp_bytes), "bytes")

    # L3: IP PACKET
    l3 = IP(src=SRC_IP, dst=DST_IP) / l4
    ip_bytes = bytes(l3)

    print("\n[L3] IP PACKET")
    print("Source IP:", SRC_IP)
    print("Destination IP:", DST_IP)
    print("IP Header: 20 bytes")
    print("Total IP Packet:", len(ip_bytes), "bytes")

    # L2: ETHERNET FRAME
    l2 = Ether(src=SRC_MAC, dst=DST_MAC) / l3
    ethernet_bytes = bytes(l2)

    print("\n[L2] ETHERNET FRAME")
    print("Source MAC:", SRC_MAC)
    print("Destination MAC:", DST_MAC)
    print("Ethernet Header: 14 bytes")
    print("Frame without FCS:", len(ethernet_bytes), "bytes")

    # FCS: CRC-32
    crc_value = zlib.crc32(ethernet_bytes) & 0xffffffff
    fcs_bytes = struct.pack("!I", crc_value)

    # Complete Ethernet Frame
    wire_frame = ethernet_bytes + fcs_bytes
    frames.append(wire_frame)

    print("FCS:", fcs_bytes.hex())
    print("FCS Size: 4 bytes")
    print("\nTOTAL FRAME SIZE:", len(wire_frame), "bytes")

    print("\nHEX DUMP:")
    hexdump(wire_frame)

# SAVE TO PCAP FOR WIRESHARK

print("\n" + "=" * 55)
print("SAVING PACKETS FOR WIRESHARK")
print("=" * 55)
pcap_filename = "lab7_3_frames.pcap"
wrpcap(pcap_filename, frames)
print(f"[+] Successfully saved to {pcap_filename}")

# STEP 3: DECAPSULATION & REASSEMBLY

print("\n" + "=" * 55)
print("SERVER SIDE: DECAPSULATION")
print("=" * 55)

reassembled_message = b""

for i, raw_wire in enumerate(frames, start=1):
    print("\nProcessing Frame:", i)

    # Remove and verify FCS
    frame_body = raw_wire[:-4]
    received_fcs = raw_wire[-4:]
    calculated_fcs = struct.pack("!I", zlib.crc32(frame_body) & 0xffffffff)

    if received_fcs != calculated_fcs:
        print("FCS Verification Failed!")
        continue
    print("FCS Verification: SUCCESS")

    # L2: Ethernet Decapsulation
    eth_layer = Ether(frame_body)
    print("\n[L2] ETHERNET")
    print("Destination MAC:", eth_layer.dst)
    if eth_layer.dst.lower() != DST_MAC.lower():
        print("Wrong MAC Address!")
        continue

    # L3: IP Decapsulation
    ip_layer = eth_layer[IP]
    print("\n[L3] IP")
    print("Destination IP:", ip_layer.dst)
    if ip_layer.dst != DST_IP:
        print("Wrong IP Address!")
        continue

    # L4: TCP Decapsulation
    tcp_layer = ip_layer[TCP]
    print("\n[L4] TCP")
    print("Destination Port:", tcp_layer.dport)
    print("Sequence Number:", tcp_layer.seq)
    if tcp_layer.dport != DST_PORT:
        print("Wrong Destination Port!")
        continue

    # L7: Extract Application Data
    app_chunk = tcp_layer[Raw].load
    print("\n[L7] EXTRACTED DATA")
    print("Data:", app_chunk.decode())

    # Reassemble the message
    reassembled_message += app_chunk

# FINAL RESULT

print("\n" + "=" * 55)
print("FINAL REASSEMBLY RESULT")
print("=" * 55)
print("Reassembled Message:", reassembled_message.decode())
print("Total Bytes:", len(reassembled_message))
```

### Command / Run

After saving the file, run it from the terminal:

```python
sudo python3 lab7_3_full.py

```

The program prints the segmentation, frame details, verification results, and reassembled message. It also creates `lab7_3_frames.pcap`, which you will open in Wireshark. Use `sudo` if your lab environment requires it.

### Output

```c
========== APPLICATION LAYER ==========
Original Message: Cyber Security Engineering
Total Data Size: 26 bytes

Total Segments: 2

=======================================================
CONSTRUCTING FRAME 1
=======================================================

[L7] APPLICATION DATA
Data: Cyber Security 
Size: 15 bytes

[L4] TCP SEGMENT
Source Port: 5000
Destination Port: 80
Sequence Number: 1000
TCP Header: 20 bytes
Total TCP Segment: 35 bytes

[L3] IP PACKET
Source IP: 192.168.1.10
Destination IP: 192.168.1.20
IP Header: 20 bytes
Total IP Packet: 55 bytes

[L2] ETHERNET FRAME
Source MAC: 00:11:22:33:44:55
Destination MAC: AA:BB:CC:DD:EE:FF
Ethernet Header: 14 bytes
Frame without FCS: 69 bytes
FCS: 85d2e309
FCS Size: 4 bytes

TOTAL FRAME SIZE: 73 bytes

HEX DUMP:
0000  AA BB CC DD EE FF 00 11 22 33 44 55 08 00 45 00  ........"3DU..E.
0010  00 37 00 01 00 00 40 06 F7 51 C0 A8 01 0A C0 A8  .7....@..Q......
0020  01 14 13 88 00 50 00 00 03 E8 00 00 00 00 50 18  .....P........P.
0030  20 00 1E D2 00 00 43 79 62 65 72 20 53 65 63 75   .....Cyber Secu
0040  72 69 74 79 20 85 D2 E3 09                       rity ....

=======================================================
CONSTRUCTING FRAME 2
=======================================================

[L7] APPLICATION DATA
Data: Engineering
Size: 11 bytes

[L4] TCP SEGMENT
Source Port: 5000
Destination Port: 80
Sequence Number: 1015
TCP Header: 20 bytes
Total TCP Segment: 31 bytes

[L3] IP PACKET
Source IP: 192.168.1.10
Destination IP: 192.168.1.20
IP Header: 20 bytes
Total IP Packet: 51 bytes

[L2] ETHERNET FRAME
Source MAC: 00:11:22:33:44:55
Destination MAC: AA:BB:CC:DD:EE:FF
Ethernet Header: 14 bytes
Frame without FCS: 65 bytes
FCS: 2ddcab00
FCS Size: 4 bytes

TOTAL FRAME SIZE: 69 bytes

HEX DUMP:
0000  AA BB CC DD EE FF 00 11 22 33 44 55 08 00 45 00  ........"3DU..E.
0010  00 33 00 01 00 00 40 06 F7 55 C0 A8 01 0A C0 A8  .3....@..U......
0020  01 14 13 88 00 50 00 00 03 F7 00 00 00 00 50 18  .....P........P.
0030  20 00 A3 65 00 00 45 6E 67 69 6E 65 65 72 69 6E   ..e..Engineerin
0040  67 2D DC AB 00                                   g-...

=======================================================
SAVING PACKETS FOR WIRESHARK
=======================================================
[+] Successfully saved to lab7_3_frames.pcap

=======================================================
SERVER SIDE: DECAPSULATION
=======================================================

Processing Frame: 1
FCS Verification: SUCCESS

[L2] ETHERNET
Destination MAC: aa:bb:cc:dd:ee:ff

[L3] IP
Destination IP: 192.168.1.20

[L4] TCP
Destination Port: 80
Sequence Number: 1000

[L7] EXTRACTED DATA
Data: Cyber Security 

Processing Frame: 2
FCS Verification: SUCCESS

[L2] ETHERNET
Destination MAC: aa:bb:cc:dd:ee:ff

[L3] IP
Destination IP: 192.168.1.20

[L4] TCP
Destination Port: 80
Sequence Number: 1015

[L7] EXTRACTED DATA
Data: Engineering

=======================================================
FINAL REASSEMBLY RESULT
=======================================================
Reassembled Message: Cyber Security Engineering
Total Bytes: 26

```

### Open wireshark

After the script finishes, open the saved PCAP file so you can inspect the frames visually:

```c
wireshark lab7_3_frames.pcap

```

In Wireshark, select a frame in the packet list and expand its protocol layers. The screenshots below record what to look for in each frame and layer.

The first screenshot is Frame 1, the frame carrying the first 15-byte piece of the message. Its total size is 73 bytes, including the Ethernet/IP/TCP headers and the FCS.

## Frame 1 (73 bytes)

<img width="1660" height="719" alt="image" src="https://github.com/user-attachments/assets/9ff7b0aa-4f99-4d82-9ac4-da3e0c04ac5f" />


After viewing the complete frame, expand the protocol details one at a time. This lets you see how the same data is wrapped by Ethernet, IP, and TCP headers.

Expand all one by one

Layer 2

<img width="804" height="287" alt="image" src="https://github.com/user-attachments/assets/3b50a8f9-a06e-4ea7-a8e6-6e9041b6d6c4" />

<img width="1000" height="216" alt="image" src="https://github.com/user-attachments/assets/7e406337-f25d-4247-a954-5a22a5c721ee" />


Layer 3

<img width="772" height="346" alt="image" src="https://github.com/user-attachments/assets/940fd244-fc46-4d13-9510-c7f06f5a4b4e" />


Layer 4

<img width="1142" height="619" alt="image" src="https://github.com/user-attachments/assets/afcdd7dc-29f1-40ef-9262-c0bbe632a570" />


The next screenshot is Frame 2. It carries the remaining 11 bytes, so its total size is 69 bytes—four bytes smaller than Frame 1 because its payload is shorter.

## Frame 2 (69 bytes)

<img width="1500" height="510" alt="image" src="https://github.com/user-attachments/assets/0c1c425d-16f1-474b-818f-6c39ebaa71d1" />


The Frame 2 screenshot gives an overview of the second frame. The following screenshots zoom in on its individual layers so you can compare their fields with Frame 1.

#### Expand all layer one by one

The layer screenshots below show the packet details from the outside inward. Begin with Ethernet, which handles delivery on the local link.

**L2: Ethernet Layer (Data Link Layer)**

<img width="840" height="290" alt="image" src="https://github.com/user-attachments/assets/ddb45f56-0ea7-470e-98e2-1230eb2187c9" />


<img width="998" height="218" alt="image" src="https://github.com/user-attachments/assets/c4076f8b-0eb8-4774-aa78-52f75ff80aba" />


**L3: Internet Protocol Version 4 (Network Layer)**

<img width="883" height="340" alt="image" src="https://github.com/user-attachments/assets/f11d1d8d-02dd-496b-a651-89d4e1ef0742" />


**L4: Transmission Control Protocol (Transport Layer)**

<img width="840" height="481" alt="image" src="https://github.com/user-attachments/assets/20b08607-b7b0-4a38-9090-87d9c6fdb1a7" />

<img width="699" height="158" alt="image" src="https://github.com/user-attachments/assets/bc676400-3763-4595-b884-fd43ff3590bc" />



After inspecting Ethernet, IP, and TCP, compare the payload bytes with the original message. The data is present even though Wireshark does not label it as a separate application protocol.

#### Where is the L7 layer?

Wireshark did not detect a separate protocol for L7 (such as HTTP) in the middle pane because we sent the data as Raw text, without any HTTP headers. However, our L7 data (“Cyber Security ”) was successfully encapsulated in the frame, as can be clearly seen in the ASCII column on the right side of the **Hex Dump** below.

**For frame 1**

<img width="796" height="192" alt="image" src="https://github.com/user-attachments/assets/baa4fcbf-f978-4a9b-8bb9-bfeb98d5dd42" />


**For frame 2**

<img width="805" height="219" alt="image" src="https://github.com/user-attachments/assets/5acedc90-9d57-4421-926e-f1d9c4bf09e8" />
