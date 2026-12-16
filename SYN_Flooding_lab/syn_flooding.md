# SYN Flooding Attack using Scapy

## Network Setup

| Name | IP | MAC |
|---|---|---|
| CLIENT | 192.168.56.104 | 08:00:27:c4:3d:53 |
| SERVER | 192.168.56.106 | 08:00:27:1c:5d:ee |
| ATTACKER | 192.168.56.105 | 08:00:27:d3:9c:3b |

## Checking Max Capacity

![Checking max capacity](image1.png)

## Writing the Script with Python Scapy

![SYN flooding script](image2.png)

## Launching the Attack

![Launching the attack](image3.png)

## Observing on Victim Device

![Observing on victim device](image4.png)

## View Network Statistics on Victim: Indicating Attack Failed

![Network statistics on victim](image5.png)

## Verify Failed Attack

![Verify failed attack](image6.png)

## Failure Cause Finding

![Failure cause finding](image7.png)

Attack failed confirmed, due to TCP cookies being enabled.

## Disabling TCP Cookies and Trying Again

![Disabling TCP cookies](image8.png)

![Retrying the attack](image9.png)

Attack failed again even after disabling the TCP cookies.

![Attack still failing](image10.png)

## Conclusion

Probable cause of failure is the modern operating system and the lack of flooding speed of Python Scapy.
