import sqlite3, unittest, tempfile
from unittest.mock import Mock
import economy, exops as e, ops_watch as w, webops, telemetry

class EconomyTests(unittest.TestCase):
    def test_ledger(self):
        db=sqlite3.connect(':memory:')
        economy.record(db,dict(reference='flight-1',description='charter',revenue='10000',fuel_kg='1800',fuel_price='1.50',other='500'))
        economy.record(db,dict(reference='mx-1',description='service',maintenance='700'))
        self.assertEqual(economy.read(db)['margin'],6100)
        with self.assertRaises(e.Error): economy.record(db,dict(reference='flight-1',description='duplicate',revenue='10000'))
        db.close()
    def test_bad_amount(self):
        db=sqlite3.connect(':memory:')
        for x in ('-1','NaN','Infinity','9999999999999'):
            with self.assertRaises(e.Error): economy.record(db,dict(reference='x',description='test',revenue=x))
        db.close()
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
