import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'hubdns'))
try:
    import py3curl_wrapper
except ImportError:
    class API:
        class APIError(Exception):
            @property
            def description(self):
                return str(self)
    sys.modules['py3curl_wrapper'] = types.SimpleNamespace(API=API)

import cmd_update
import registry


def response(stdout):
    return types.SimpleNamespace(stdout=stdout)


class ScheduledUpdateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.registry = registry._Registry(self.temp.name)
        self.registry.sub_apikey = 'legacy'
        self.registry.fqdn = 'old.tklapp.com.'
        registry_patch = patch.object(cmd_update, 'registry', self.registry)
        registry_patch.start()
        self.addCleanup(registry_patch.stop)

    def test_primary_and_fallback_ip_services(self):
        with patch.object(cmd_update.subprocess, 'run', side_effect=[OSError('offline'), response(b'192.0.2.10\n')]) as fetch:
            self.assertEqual('192.0.2.10', cmd_update.public_ipv4())
        self.assertEqual(['https://ifconfig.me/ip', 'https://ipinfo.io/ip'],
                         [call.args[0][-1] for call in fetch.call_args_list])
        self.assertTrue(all('--ipv4' in call.args[0] and call.kwargs['timeout'] == 7
                            for call in fetch.call_args_list))

    def test_invalid_ip_falls_back_then_reports_failure(self):
        with patch.object(cmd_update.subprocess, 'run', side_effect=[response(b'<html>error</html>'), response(b'2001:db8::1'), OSError('offline')]):
            self.assertIsNone(cmd_update.public_ipv4())

    def test_ipify_is_used_when_first_two_services_fail(self):
        with patch.object(cmd_update.subprocess, 'run', side_effect=[OSError('offline'), OSError('offline'), response(b'192.0.2.10\n')]) as fetch:
            self.assertEqual('192.0.2.10', cmd_update.public_ipv4())
        self.assertEqual('https://api64.ipify.org', fetch.call_args_list[-1].args[0][-1])

    def run_scheduled(self, address, records):
        with patch.object(sys, 'argv', ['hubdns-update', '--quiet', '--if-changed']), \
             patch.object(cmd_update, 'public_ipv4', return_value=address), \
             patch.object(cmd_update.subprocess, 'run', side_effect=records if isinstance(records, Exception) else None,
                          return_value=response(records)) as dns, \
             patch.object(cmd_update.HubDNS, 'update_assignment', return_value=('192.0.2.10', 'old.tklapp.com.')) as update:
            cmd_update.main()
        if address:
            self.assertEqual('dig', dns.call_args.args[0][0])
        return update.call_count

    @staticmethod
    def records(*addresses):
        return ''.join(ip + '\n' for ip in addresses)

    def test_matching_dns_skips_update(self):
        self.assertEqual(0, self.run_scheduled('192.0.2.10', self.records('192.0.2.10')))

    def test_mismatch_missing_multiple_and_resolver_failure_update(self):
        for records in (self.records('192.0.2.11'), '', self.records('192.0.2.10', '192.0.2.11'), OSError('offline')):
            with self.subTest(records=records):
                self.assertEqual(1, self.run_scheduled('192.0.2.10', records))

    def test_cname_and_diagnostic_dns_output(self):
        self.assertEqual(0, self.run_scheduled('192.0.2.10', 'target.example.\n192.0.2.10\n'))
        self.assertEqual(1, self.run_scheduled('192.0.2.10', ';; communications error\n192.0.2.10\n'))

    def test_all_ip_services_fail_updates_hub(self):
        self.assertEqual(1, self.run_scheduled(None, self.records('192.0.2.10')))

    def test_manual_update_does_not_check_dns_or_ip(self):
        with patch.object(sys, 'argv', ['hubdns-update', '--quiet']), \
             patch.object(cmd_update, 'dns_matches_public_ip') as check, \
             patch.object(cmd_update.HubDNS, 'update_assignment', return_value=('192.0.2.10', 'old.tklapp.com.')) as update:
            cmd_update.main()
        check.assert_not_called()
        update.assert_called_once()


if __name__ == '__main__':
    unittest.main()
