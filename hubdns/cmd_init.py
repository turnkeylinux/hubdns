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
HubDNS initialization

Arguments:

    With no arguments, use the server's TurnKey Hub connection.

    APIKEY    Optional legacy account API key; supply together with FQDN.
    FQDN      Fully Qualified Domain Name to associate

              Example: www.yourdomain.com (your own custom domain)
              Example: yourapp.tklapp.com (free TurnKey sub-domain)

Options:

    --force   Replace the DNS connection after successful authorization

"""
import os
import sys
import json
import re
import subprocess
import getopt

from hubdns import HubDNS
from registry import registry

def fatal(e):
    print("error: " + str(e), file=sys.stderr)
    sys.exit(1)

def usage(e=None):
    if e:
        print("error: " + str(e), file=sys.stderr)

    print("Syntax: %s [APIKEY FQDN]" % sys.argv[0], file=sys.stderr)
    print(__doc__.strip(), file=sys.stderr)
    sys.exit(1)

def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "h", ["help", "force"])
    except getopt.GetoptError as e:
        usage(e)

    apikey = None
    force = False

    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()

        if opt == '--force':
            force = True

    if len(args) not in (0, 2):
        usage()
    if not force and registry.sub_apikey:
        print("HubDNS is already connected to %s. Use --force to replace the connection." % registry.fqdn)
        return
    try:
        if args:
            apikey, fqdn = args
            fqdn = fqdn.rstrip(".") + "."
            client = HubDNS(apikey=apikey)
            subkey = client.get_subkey()
            client.capture(fqdn)
        else:
            command = ["/usr/bin/turnkey-hub", "credential", "dns"]
            if sys.stdin.isatty():
                command.append("--connect")
            result = subprocess.run(command, stdout=subprocess.PIPE, text=True)
            if result.returncode:
                sys.exit(result.returncode)
            # Interactive linking can initialize DNS through this same command.
            if not force and registry.sub_apikey:
                print("HubDNS is already connected to %s." % registry.fqdn)
                return
            value = json.loads(result.stdout)
            subkey = value["credential"]
            if not re.fullmatch(r"hubdns2\.[0-9a-f]{32}\.[A-Za-z0-9_-]{43}", subkey):
                fatal("The Hub returned an invalid DNS credential.")
            fqdn = value["hostname"].rstrip(".") + "."
            # Verify the replacement before altering an existing connection.
            unused_ip, fqdn = HubDNS(subkey=subkey).update_assignment(fqdn)
    except HubDNS.Error as e:
        fatal(e.description)
    except (OSError, ValueError, KeyError):
        fatal("DNS setup could not finish. Run hubdns-init to try again.")

    # Keep the old connection intact through authorization and validation.
    registry.set_assignment(subkey, fqdn)

    if not args and str(registry.path) == "/var/lib/hubdns":
        cron = "/etc/cron.hourly/hubdns-update"
        if os.path.isfile(cron):
            os.chmod(cron, 0o755)
    print("Linked HubDNS to your Hub account and set %s" % fqdn)

if __name__=="__main__":
    main()
