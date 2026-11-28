import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec=importlib.util.spec_from_file_location('exops_launcher',Path(__file__).resolve().parents[1]/'packaging/exops-launch.py')
launcher=importlib.util.module_from_spec(spec); spec.loader.exec_module(launcher)

class LauncherTests(unittest.TestCase):
    def test_accept_only_valid_exops_server(self):
        response=io.BytesIO(json.dumps({'version':'0.4.5','sim':{},'config':{}}).encode())
        response.headers={'Server':'EXOPS '}
        with patch.object(launcher.OPENER,'open',return_value=response): self.assertTrue(launcher.running())
        response=io.BytesIO(b'{}'); response.headers={'Server':'other'}
        with patch.object(launcher.OPENER,'open',return_value=response):
            with self.assertRaises(RuntimeError): launcher.running()
    def test_existing_server_does_not_start_another(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(launcher.os.environ,{'XDG_CACHE_HOME':d}), patch.object(launcher,'running',return_value=True), patch.object(launcher.shutil,'which',return_value='/usr/bin/xdg-open'), patch.object(launcher.subprocess,'Popen') as popen:
            launcher.launch()
            popen.assert_called_once()
            self.assertEqual(popen.call_args.args[0],['/usr/bin/xdg-open',launcher.URL])
    def test_failure_does_not_open_browser(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(launcher.os.environ,{'XDG_CACHE_HOME':d}), patch.object(launcher,'running',return_value=False), patch.object(launcher.subprocess,'Popen',return_value=Mock(poll=lambda:1)) as popen:
            with self.assertRaises(RuntimeError): launcher.launch()
            self.assertEqual(popen.call_count,1)
