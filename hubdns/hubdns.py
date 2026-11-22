# 
# Copyright (c) 2011 Alon Swartz <alon@turnkeylinux.org>
# 
# This file is part of HubDNS.
# 
# HubDNS is free software; you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation; either version 3 of the License, or (at your
# option) any later version.
# 
import ipaddress
import re

from py3curl_wrapper import API


DEVICE_SUBKEY = re.compile(r"hubdns2\.[0-9a-f]{32}\.[A-Za-z0-9_-]{43}")
DEVICE_HOSTNAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+tklapp\.com\.?")

class HubDNS:
    """API interface to access the TurnKey Hub API for HubDNS"""
    Error = API.APIError

    API_URL = 'https://hub.turnkeylinux.org/api/hubdns/'

    def __init__(self, apikey=None, subkey=None):
        self.apikey = apikey
        self.subkey = subkey
        self.api = API()

    def _api(self, method, uri, attrs={}):
        headers = {}
        if self.apikey:
            headers['apikey'] = self.apikey
        if self.subkey:
            headers['subkey'] = self.subkey
        return self.api.request(method, self.API_URL + uri, attrs, headers)

    def get_subkey(self):
        """Get hubdns API subkey"""
        response = self._api('GET', 'subkey/')
        self.subkey = response['subkey']

        return self.subkey

    def get_ipaddress(self, fqdn):
        """Get IP address associated with FQDN"""
        response = self._api('GET', 'ipaddress/', {'fqdn': fqdn})
        return response['ipaddress']

    def capture(self, fqdn):
        """Capture FQDN but don't set IP address of client (only TKLAPP.com)"""
        self._api('POST', 'capture/', {'fqdn': fqdn})
        
    def release(self, fqdn):
        """Release DNS records associated with FQDN (only TKLAPP.com)"""
        self._api('DELETE', 'release/', {'fqdn': fqdn})

    def update(self, fqdn):
        """Update FQDN with IP address of client"""
        return self._api('PUT', 'update/', {'fqdn': fqdn})['ipaddress']

    def update_assignment(self, fqdn):
        """Update the device's assigned name and return the applied (IP, FQDN)."""
        if not self.subkey or not DEVICE_SUBKEY.fullmatch(self.subkey):
            return self.update(fqdn), fqdn

        response = self._api('PUT', 'update/', {'fqdn': fqdn, 'follow_device': '1'})
        if not isinstance(response, dict):
            raise ValueError("The Hub returned an invalid Dynamic DNS update.")
        if 'hostname' not in response:
            # Older Hubs update only the requested name.
            return response['ipaddress'], fqdn
        hostname = response['hostname']
        if (not isinstance(hostname, str) or len(hostname.rstrip(".")) > 253
                or not DEVICE_HOSTNAME.fullmatch(hostname)):
            raise ValueError("The Hub returned an invalid Dynamic DNS hostname.")
        address = response['ipaddress']
        try:
            ipaddress.ip_address(address if isinstance(address, str) else '')
        except ValueError:
            raise ValueError("The Hub returned an invalid Dynamic DNS address.")
        return address, hostname.rstrip('.') + '.'

