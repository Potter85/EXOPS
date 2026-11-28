import unittest, tempfile
from unittest.mock import Mock
import ops_watch as w, webops, telemetry

class OnlineOperationsTests(unittest.TestCase):
    def test_lean_default(self):
        self.assertFalse(telemetry.Reader().full)
        self.assertFalse(hasattr(webops.Operations(),'mx'))
    def test_vatsim_metar_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            r=Mock(side_effect=['unavailable','LIRF 280900Z 00000KT CAVOK'])
            svc=w.Services(Mock(),r,d)
            self.assertEqual(svc.wx_source('LIRF','METAR'),('LIRF 280900Z 00000KT CAVOK','AWC'))
            self.assertEqual(r.call_count,2)
    def test_vatsim_metar_priority(self):
        with tempfile.TemporaryDirectory() as d:
            r=Mock(return_value='LIRF 280900Z 00000KT CAVOK')
            svc=w.Services(Mock(),r,d)
            self.assertEqual(svc.wx_source('LIRF','METAR'),('LIRF 280900Z 00000KT CAVOK','VATSIM'))
            self.assertEqual(r.call_count,1)
