#!/usr/bin/env python3
"""
dnssec_validate.py <domain> <dns_server>

Asks the validating resolver for <domain> with DNSSEC and checks:
  * AD flag (Authenticated Data)  -> resolver cryptographically validated it
  * RRSIG record present          -> answer is signed
A spoofed/forged answer has neither -> verdict INSECURE.
Exit code: 0 = authenticated, 2 = NOT authenticated.
"""
import re
import subprocess
import sys


def main():
    if len(sys.argv) != 3:
        print("usage: dnssec_validate.py <domain> <dns_server>")
        sys.exit(1)
    domain, server = sys.argv[1], sys.argv[2]
    out = subprocess.run(["dig", f"@{server}", domain, "+dnssec", "+time=3", "+tries=1"],
                         capture_output=True, text=True).stdout
    m = re.search(r"flags:\s*([a-z ]+);", out)
    flags = m.group(1).split() if m else []
    has_ad = "ad" in flags
    has_rrsig = "RRSIG" in out
    answers = re.findall(r"^\S+\s+\d+\s+IN\s+A\s+(\S+)", out, re.M)
    print(f"flags={flags}  RRSIG={'yes' if has_rrsig else 'NO'}  A={answers}")
    if has_ad and has_rrsig:
        print("[+] DNSSEC VALID: answer is authenticated (AD flag + RRSIG)")
        sys.exit(0)
    print("[-] DNSSEC FAILED: answer is NOT authenticated -> possible DNS spoofing!")
    sys.exit(2)


if __name__ == "__main__":
    main()
