import importlib, io, json, os, sys, tempfile, types, unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hubdns'))
try:
    import py3curl_wrapper
except ImportError:
    class API:
        class APIError(Exception):
            @property
            def description(self): return str(self)
    sys.modules['py3curl_wrapper'] = types.SimpleNamespace(API=API)
_initial = tempfile.TemporaryDirectory()
os.environ['HUBDNS_REGISTRY'] = _initial.name
import registry, cmd_init, cmd_update

class ConnectionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.reg = registry._Registry(self.temp.name)
        for module in (cmd_init, cmd_update):
            p = patch.object(module, 'registry', self.reg);p.start();self.addCleanup(p.stop)
        self.credential = 'hubdns2.' + 'a'*32 + '.' + 's'*43
    def legacy(self):
        self.reg.sub_apikey = 'legacy'
        self.reg.fqdn = 'old.tklapp.com.'
    def test_existing_legacy_connection_never_invokes_linking(self):
        self.legacy()
        with patch.object(sys,'argv',['hubdns-init']), patch.object(cmd_init.subprocess,'run') as run:
            cmd_init.main()
        run.assert_not_called()
        self.assertEqual('legacy', self.reg.sub_apikey)
    def test_failed_force_preserves_legacy_connection(self):
        self.legacy()
        with patch.object(sys,'argv',['hubdns-init','--force']), patch.object(cmd_init.subprocess,'run',return_value=types.SimpleNamespace(returncode=1)):
            with self.assertRaises(SystemExit): cmd_init.main()
        self.assertEqual('legacy', self.reg.sub_apikey)
        self.assertEqual('old.tklapp.com.', self.reg.fqdn)
    def test_validated_device_credential_replaces_only_on_force(self):
        self.legacy()
        payload=json.dumps({'credential':self.credential,'hostname':'new.tklapp.com'})
        with patch.object(sys,'argv',['hubdns-init','--force']), patch.object(cmd_init.subprocess,'run',return_value=types.SimpleNamespace(returncode=0,stdout=payload)), patch.object(cmd_init.HubDNS,'update',return_value='203.0.113.1'):
            cmd_init.main()
        self.assertEqual(self.credential,self.reg.sub_apikey)
        self.assertEqual('new.tklapp.com.',self.reg.fqdn)
        self.assertEqual(0o600, (Path(self.temp.name)/'sub_apikey').stat().st_mode & 0o777)
    def test_first_link_handoff_does_not_update_dns_twice(self):
        def linking(*args, **kwargs):
            self.reg.sub_apikey = self.credential
            self.reg.fqdn = 'linked.tklapp.com.'
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({'credential':self.credential,'hostname':'linked.tklapp.com'}))
        with patch.object(sys,'argv',['hubdns-init']), patch.object(cmd_init.subprocess,'run',side_effect=linking), patch.object(cmd_init.HubDNS,'update') as update:
            cmd_init.main()
        update.assert_not_called()
        self.assertEqual(self.credential,self.reg.sub_apikey)
    def test_uninitialized_background_update_stops_without_network(self):
        with patch.object(sys,'argv',['hubdns-update','--quiet']), patch.object(sys.stdin,'isatty',return_value=False), patch.object(cmd_update.HubDNS,'update') as update:
            with self.assertRaises(SystemExit): cmd_update.main()
        update.assert_not_called()

if __name__ == '__main__': unittest.main()
