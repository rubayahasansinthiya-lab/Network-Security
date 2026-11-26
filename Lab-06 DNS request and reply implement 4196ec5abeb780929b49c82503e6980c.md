# Lab-06:DNS request and reply implement

## **Lab Manual: Custom DNS Client and Server Communication**

**Course:** Network Security 

**Reference:** DNS and Attacks (Slide Pages 46, 47, and 48)

**Environment:** SEED VM (Ubuntu)

**Tools Required:** Python 3, Scapy, Two Virtual Machines (VMs)

---

## **1. Objective**

The primary objective of this lab is to understand the structure of DNS packets by constructing them manually. Students will implement a custom DNS Server that listens for queries and a DNS Client that sends a query. The server will be configured to reply with a forged DNS response, demonstrating how DNS responses are generated at the packet level.

---

## **2. Prerequisites**

Before starting the lab, ensure the following requirements are met:

- **Two SEED VMs** running and connected to the same network. (One will act as the `Client` and the other as the `Server`).
- **Network Connectivity:** Both VMs must be able to ping each other.
- **Scapy Installed:** If Scapy is not installed, run the following command on both VMs:
    
    bash
    
    ```
    sudo apt update
    sudo apt install python3-scapy -y
    ```
    

---

## **3. Step-by-Step Implementation**

### **Step 1: Identify IP Addresses**

Before writing the code, you must identify the IP addresses of both Virtual Machines.

Open a terminal in **both** the Client VM and the Server VM, and run:

bash

```
ip addr
```

*Note down the IP address associated with your active network interface (e.g., `enp0s8` or `enp0s3`).*

- **Server IP:** (e.g., `192.168.56.102`)
- **Client IP:** (e.g., `192.168.56.101`)

*Verification:* From the Client VM, ping the Server VM to ensure connectivity: `ping -c 3 <Server-IP>`.

<img width="865" height="179" alt="image 3" src="https://github.com/user-attachments/assets/0d0f0233-ae3e-46c4-a736-abcb441115ba" />




---

<img width="874" height="158" alt="image 1" src="https://github.com/user-attachments/assets/6d4e01fb-c512-4c07-8127-2db6539b3863" />



ip’s are same for both server and client 192.168.56.101/24 for enp0s8 . that’s why we changed the server ip to 192.168.56.102/24

<img width="868" height="262" alt="image 2" src="https://github.com/user-attachments/assets/70ee4e60-f2c9-468d-998e-34ecbabb6496" />


for client

<img width="888" height="187" alt="image" src="https://github.com/user-attachments/assets/806af69f-02c5-4294-9d31-ed08af18ca51" />


<img width="857" height="171" alt="image 4" src="https://github.com/user-attachments/assets/d74d7d1f-279a-4ea0-bda4-d1091a6b5c9c" />


### **Step 2: Implement the DNS Server (Server VM)**

In the **Server VM**, we will create a Python script that binds to UDP port `1053`. It will listen for incoming DNS queries and reply with a forged response (Slide 47 & 48).

1. Create the Python file:
    
    bash
    
    ```
    nano dns_server.py
    ```
    
2. Paste the following code into the file:

python

```
#!/usr/bin/env python3
from scapy.all import *
from socket import AF_INET, SOCK_DGRAM, socket

# Bind the server to listen on all interfaces at port 1053
sock = socket(AF_INET, SOCK_DGRAM)
sock.bind(('0.0.0.0', 1053))
print("[*] DNS Server is running on port 1053... Waiting for queries...")

while True:
    # Receive incoming packets
    request, addr = sock.recvfrom(4096)
    DNSreq = DNS(request)

    try:
        query = DNSreq.qd.qname.decode('ascii')
    except:
        continue

    print(f"\n[+] Received Query for:{query} from Client IP:{addr[0]}")

    # Constructing the Fake DNS Response (Slide Page 48)
    Anssec = DNSRR(rrname=DNSreq.qd.qname, type='A', rdata='10.2.3.6', ttl=259200)
    NSsec1 = DNSRR(rrname="example.com", type='NS', rdata='ns1.example.com', ttl=259200)
    NSsec2 = DNSRR(rrname="example.com", type='NS', rdata='ns2.example.com', ttl=259200)
    Addsec1 = DNSRR(rrname='ns1.example.com', type='A', rdata='10.2.3.1', ttl=259200)
    Addsec2 = DNSRR(rrname='ns2.example.com', type='A', rdata='10.2.3.2', ttl=259200)

    DNSpkt = DNS(id=DNSreq.id, aa=1, rd=0, qr=1,
        qdcount=1, ancount=1, nscount=2, arcount=2,
        qd=DNSreq.qd, an=Anssec,
        ns=NSsec1/NSsec2, ar=Addsec1/Addsec2)

    print("[*] Sending Response Packet:")
    print(repr(DNSpkt))

    # Send the response back to the client
    sock.sendto(bytes(DNSpkt), addr)
```

1. Save the file (`Ctrl + O`, `Enter`) and exit (`Ctrl + X`).
2. Run the server (Requires `sudo` to create raw packets):
    
    bash
    
    ```
    sudo python3 dns_server.py
    ```
    

*(Leave this terminal running. The server is now waiting for queries).*

---

### **Step 3: Implement the DNS Client (Client VM)**

In the **Client VM**, we will create a Python script using Scapy to craft a DNS query and send it to the Server VM (Slide 46).

1. Create the Python file:
    
    bash
    
    ```
    nano dns_client.py
    ```
    
2. Paste the following code into the file.
    
    **⚠️ IMPORTANT:** You must change the `SERVER_IP` variable to match the actual IP address of your Server VM.
    

python

```python
#!/usr/bin/env python3
from scapy.all import *

# STEP 1: ENTER YOUR SERVER VM's IP ADDRESS HERE

SERVER_IP = '192.168.56.102'  # <--- Change this to your Server VM's IP

# STEP 2: Construct the DNS Query

IPpkt = IP(dst=SERVER_IP)
UDPpkt = UDP(dport=1053) # Targeting port 1053 of the server

Qdsec = DNSQR(qname='www.example.com')
DNSpkt = DNS(id=100, qr=0, qdcount=1, qd=Qdsec)
Querypkt = IPpkt/UDPpkt/DNSpkt

print(f"[*] Sending DNS Query for www.example.com to{SERVER_IP}:1053...")

# Send packet and wait for a response (timeout set to 3 seconds)
ans, unans = sr(Querypkt, timeout=3, verbose=0)

if ans:
    print("\n[+] Received Reply from Server:")
    print(repr(ans[0][1][DNS]))
else:
    print("\n[-] No reply received. Check network connection or firewall.")
```

1. Save the file (`Ctrl + O`, `Enter`) and exit (`Ctrl + X`).
2. Run the client script:
    
    bash
    
    ```
    sudo python3 dns_client.py
    ```
    

## **4. Observation and Output**

Upon successful execution, the following outputs will be observed:

**On the Server VM Terminal:**

text

```
[*] DNS Server is running on port 1053... Waiting for queries...

[+] Received Query for: www.example.com from Client IP: 192.168.56.101
[*] Sending Response Packet:
<DNS  id=100 qr=1 aa=1 rd=0 qdcount=1 ancount=1 nscount=2 arcount=2 qd=<DNSQR qname='www.example.com' qtype=A qclass=IN |> an=<DNSRR rrname='www.example.com' type=A rclass=IN ttl=259200 rdata='10.2.3.6' |> ...>
```

### My Terminal command and output (server side)

```bash
[11/14/26]seed@Server:~$ ip addr
1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN group default qlen 1000
    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00
    inet 127.0.0.1/8 scope host lo
       valid_lft forever preferred_lft forever
    inet6 ::1/128 scope host 
       valid_lft forever preferred_lft forever
2: enp0s3: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 08:00:27:4c:ba:26 brd ff:ff:ff:ff:ff:ff
    inet 192.168.1.7/24 brd 192.168.1.255 scope global dynamic noprefixroute enp0s3
       valid_lft 551sec preferred_lft 551sec
    inet6 fe80::579f:6a0a:c1f5:2838/64 scope link noprefixroute 
       valid_lft forever preferred_lft forever
3: enp0s8: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 08:00:27:86:f1:8c brd ff:ff:ff:ff:ff:ff
    inet 192.168.56.101/24 brd 192.168.56.255 scope global dynamic noprefixroute enp0s8
       valid_lft 552sec preferred_lft 552sec
    inet6 fe80::bbd:f0dc:d574:8c03/64 scope link noprefixroute 
       valid_lft forever preferred_lft forever
4: docker0: <NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 qdisc noqueue state DOWN group default 
    link/ether 02:42:16:dc:a1:8a brd ff:ff:ff:ff:ff:ff
    inet 172.17.0.1/16 brd 172.17.255.255 scope global docker0
       valid_lft forever preferred_lft forever
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ sudo ip addr flush dev enp0s8
[11/14/26]seed@Server:~$ sudo ip addr add 192.168.56.102/24 dev enp0s8
[11/14/26]seed@Server:~$ sudo ip link set enp0s8 up
[11/14/26]seed@Server:~$ ip addr show enp0s8
3: enp0s8: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 08:00:27:86:f1:8c brd ff:ff:ff:ff:ff:ff
    inet 192.168.56.102/24 scope global enp0s8
       valid_lft forever preferred_lft forever
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ nano dns_server.py
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ 
[11/14/26]seed@Server:~$ sudo python3 dns_server.py
DNS Server is running on port 1053... Waiting for queries.

[+] Received Query for: www.example.com. from ('192.168.56.101', 53)
[*] Sending Response Packet:
<DNS  id=100 qr=1 aa=1 rd=0 qdcount=1 ancount=1 nscount=2 arcount=2 qd=<DNSQR  qname='www.example.com.' qtype=A qclass=IN |> an=<DNSRR  rrname='www.example.com.' type=A ttl=259200 rdata=10.2.3.6 |> ns=<DNSRR  rrname='example.com' type=NS ttl=259200 rdata='ns1.example.com' |<DNSRR  rrname='example.com' type=NS ttl=259200 rdata='ns2.example.com' |>> ar=<DNSRR  rrname='ns1.example.com' type=A ttl=259200 rdata=10.2.3.1 |<DNSRR  rrname='ns2.example.com' type=A ttl=259200 rdata=10.2.3.2 |>> |>

```

**On the Client VM Terminal:**

text

```
[*] Sending DNS Query for www.example.com to 192.168.56.102:1053...

[+] Received Reply from Server:
<DNS  id=100 qr=1 aa=1 rd=0 qdcount=1 ancount=1 nscount=2 arcount=2 qd=<DNSQR qname='www.example.com' qtype=A qclass=IN |> an=<DNSRR rrname='www.example.com' type=A rclass=IN ttl=259200 rdata='10.2.3.6' |> ...>
```

### My own terminal command and Output ( Client side ) :

```bash
[11/14/26]seed@Client:~$ ip addr
1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN group default qlen 1000
    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00
    inet 127.0.0.1/8 scope host lo
       valid_lft forever preferred_lft forever
    inet6 ::1/128 scope host 
       valid_lft forever preferred_lft forever
2: enp0s3: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 08:00:27:d8:d4:7a brd ff:ff:ff:ff:ff:ff
    inet 192.168.1.5/24 brd 192.168.1.255 scope global dynamic noprefixroute enp0s3
       valid_lft 385sec preferred_lft 385sec
    inet6 fe80::7f3c:b7b0:ffe9:f65/64 scope link noprefixroute 
       valid_lft forever preferred_lft forever
3: enp0s8: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP group default qlen 1000
    link/ether 08:00:27:05:c3:a3 brd ff:ff:ff:ff:ff:ff
    inet 192.168.56.101/24 scope global enp0s8
       valid_lft forever preferred_lft forever
4: docker0: <NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 qdisc noqueue state DOWN group default 
    link/ether 02:42:40:87:bc:9c brd ff:ff:ff:ff:ff:ff
    inet 172.17.0.1/16 brd 172.17.255.255 scope global docker0
       valid_lft forever preferred_lft forever
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ ping -c 3 192.168.56.102
PING 192.168.56.102 (192.168.56.102) 56(84) bytes of data.
64 bytes from 192.168.56.102: icmp_seq=1 ttl=64 time=1.98 ms
64 bytes from 192.168.56.102: icmp_seq=2 ttl=64 time=0.727 ms
64 bytes from 192.168.56.102: icmp_seq=3 ttl=64 time=1.40 ms

--- 192.168.56.102 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2008ms
rtt min/avg/max/mdev = 0.727/1.367/1.979/0.511 ms
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ nano dns_client.py
[11/14/26]seed@Client:~$ 
[11/14/26]seed@Client:~$ sudo python3 dns_client.py
[*] Sending DNS Query for www.example.com to 192.168.56.102:1053...

[+] Received Reply from Server:
<DNS  id=100 qr=1 opcode=QUERY aa=1 tc=0 rd=0 ra=0 z=0 ad=0 cd=0 rcode=ok qdcount=1 ancount=1 nscount=2 arcount=2 qd=<DNSQR  qname='www.example.com.' qtype=A qclass=IN |> an=<DNSRR  rrname='www.example.com.' type=A rclass=IN ttl=259200 rdlen=None rdata=10.2.3.6 |> ns=<DNSRR  rrname='example.com.' type=NS rclass=IN ttl=259200 rdlen=None rdata='ns1.example.com.' |<DNSRR  rrname='example.com.' type=NS rclass=IN ttl=259200 rdlen=None rdata='ns2.example.com.' |>> ar=<DNSRR  rrname='ns1.example.com.' type=A rclass=IN ttl=259200 rdlen=None rdata=10.2.3.1 |<DNSRR  rrname='ns2.example.com.' type=A rclass=IN ttl=259200 rdlen=None rdata=10.2.3.2 |>> |>
[11/14/26]seed@Client:~$ 

```

---

## **5. Troubleshooting**

If the implementation does not work as expected, verify the following:

1. **Incorrect IP Address:** Ensure the `SERVER_IP` in `dns_client.py` exactly matches the Server VM's IP address. Use `ping <Server-IP>` from the client to verify connectivity.
2. **Firewall Blocking Ports:** The Ubuntu firewall (UFW) might be blocking UDP port 1053. Disable it on both VMs using:
    
    bash
    
    ```
    sudo ufw disable
    ```
    
3. **Permission Denied:** Scapy requires root privileges to send and sniff raw packets. Always run the scripts using `sudo python3 <script_name>.py`.
4. **Port Conflict:** Ensure no other service is using port 1053. Check with: `sudo lsof -i :1053`.
