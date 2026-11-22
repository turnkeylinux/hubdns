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

"""

import sys
import getopt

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

def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "hq", ["help", "quiet"])
    except getopt.GetoptError as e:
        usage(e)

    verbose = True
    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()

        if opt in ('-q', '--quiet'):
            verbose = False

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
