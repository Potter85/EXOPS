import unittest, tempfile
import datetime as dt
from pathlib import Path
from unittest.mock import Mock
import ops_watch as w, webops, telemetry

class OnlineOperationsTests(unittest.TestCase):
    def test_lean_default(self):
        self.assertFalse(telemetry.Reader().full)
        self.assertFalse(hasattr(webops.Operations(),'mx'))
    def test_vatsim_metar_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/'Output'/'real weather';folder.mkdir(parents=True)
            stamp=dt.datetime.now(dt.timezone.utc).strftime('%d%H%MZ')
            report=f'LIRF {stamp} 00000KT CAVOK'
            (folder/'METAR-test.txt').write_text('OTHER DATA\nMETAR '+report+'=\n')
            r=Mock(return_value='unavailable')
            svc=w.Services(Mock(),r,d,xplane_dir=d)
            self.assertEqual(svc.wx_source('LIRF','METAR'),(report,'XPLANE'))
            self.assertEqual(r.call_count,1)
    def test_no_metar_never_calls_awc(self):
        with tempfile.TemporaryDirectory() as d:
            r=Mock(return_value='unavailable')
            svc=w.Services(Mock(),r,d,xplane_dir=d)
            self.assertEqual(svc.wx_source('LIRF','METAR'),(None,'NONE'))
            self.assertEqual(r.call_count,1)
    def test_vatsim_multiple_reports_one_selected(self):
        with tempfile.TemporaryDirectory() as d:
            r=Mock(return_value='LIRF 280900Z 00000KT CAVOK\nLIRF 281000Z 18010KT CAVOK\nLIMC 281000Z 00000KT CAVOK')
            svc=w.Services(Mock(),r,d,xplane_dir=d)
            self.assertEqual(svc.wx_source('LIRF','METAR'),('LIRF 281000Z 18010KT CAVOK','VATSIM'))
    def test_vatsim_metar_priority(self):
        with tempfile.TemporaryDirectory() as d:
            r=Mock(return_value='LIRF 280900Z 00000KT CAVOK')
            svc=w.Services(Mock(),r,d)
            self.assertEqual(svc.wx_source('LIRF','METAR'),('LIRF 280900Z 00000KT CAVOK','VATSIM'))
            self.assertEqual(r.call_count,1)
