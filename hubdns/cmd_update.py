#!/usr/bin/env python3
# 
# Copyright (c) 2011 Alon Swartz <alon@turnkeylinux.org>
# 
# This file is part of HubDNS
# 
# HubDNS is free software; you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation; either version 3 of the License, or (at your
# option) any later version.
#
"""
Update FQDN with IP address of client

Options:

    -q --quiet                Be less verbose
       --if-changed           Update only if the public IPv4 and DNS differ

"""

import sys
import getopt
import ipaddress
import re
import subprocess

from hubdns import HubDNS
from registry import registry

def fatal(e):
    print("error: " + str(e), file=sys.stderr)
    sys.exit(1)

def usage(e=None):
    if e:
        print("error: " + str(e), file=sys.stderr)

    print("Syntax: %s" % sys.argv[0], file=sys.stderr)
    print(__doc__.strip(), file=sys.stderr)
    sys.exit(1)

def public_ipv4():
    """Return the public IPv4 address, or None when all checks fail."""
    for url in ("https://ifconfig.me/ip", "https://ipinfo.io/ip", "https://api64.ipify.org"):
        try:
            result = subprocess.run(
                ["curl", "--ipv4", "--fail", "--silent", "--max-time", "5",
                 "--max-filesize", "128", url],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=7,
                check=True)
            return str(ipaddress.IPv4Address(result.stdout.decode("ascii").strip()))
        except (OSError, subprocess.SubprocessError, UnicodeError, ValueError):
            continue
    return None


def dns_matches_public_ip(fqdn):
    """Only skip an update when the public IPv4 and DNS A records agree."""
    address = public_ipv4()
    if not address:
        return False
    try:
        result = subprocess.run(
            ["dig", "+short", "+time=3", "+tries=1", "-t", "A", "-q", fqdn],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5,
            check=True, text=True)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return False
    addresses = set()
    for line in result.stdout.splitlines():
        try:
            addresses.add(str(ipaddress.IPv4Address(line.strip())))
        except ValueError:
            # CNAME targets are expected in dig output; diagnostics are not.
            if not re.fullmatch(r"[A-Za-z0-9_.-]+\.", line.strip()):
                return False
    return addresses == {address}


def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "hq", ["help", "quiet", "if-changed"])
    except getopt.GetoptError as e:
        usage(e)

    verbose = True
    if_changed = False
    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()

        if opt in ('-q', '--quiet'):
            verbose = False
        if opt == '--if-changed':
            if_changed = True

    if args:
        usage()

    credential, fqdn = registry.sub_apikey, registry.fqdn
    if not credential or not fqdn:
        if not sys.stdin.isatty():
            fatal("Run hubdns-init to connect this server to Hub DNS.")
        import cmd_init
        arguments = sys.argv
        try:
            sys.argv = ["hubdns-init"]
            cmd_init.main()
        finally:
            sys.argv = arguments
        credential, fqdn = registry.sub_apikey, registry.fqdn

    if if_changed and dns_matches_public_ip(fqdn):
        return

    try:
        ipaddress, applied_name = HubDNS(subkey=credential).update_assignment(fqdn)
        if applied_name != fqdn:
            registry.update_hostname(credential, fqdn, applied_name)
    except HubDNS.Error as e:
        fatal(e.description)
    except (ValueError, KeyError, OSError) as e:
        fatal(e)

    if verbose:
        print("Updated %s with %s" % (applied_name, ipaddress))

if __name__=="__main__":
    main()
