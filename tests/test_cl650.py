import unittest
from telemetry import systems

class CL650Tests(unittest.TestCase):
    def test_cruise_probe(self):
        raw={}
        for side,values in enumerate([(89.6,89.3,1004.4064,606571.44,365.85,458.86453),(89.6,89.4,997.8337,613464.25,364.85,455.72507)]):
            raw.update({f'L_ENG_{side}_{k}':v for k,v in zip(('N1','N2','ITT','OILP','OILT','FF'),values)})
        raw.update(L_CABIN_ALT=1868.9978,L_CABIN_DIFF_P=61161.508,L_CABIN_RATE=-0.023242375)
        s=systems(raw.get)
        self.assertEqual(s['n1_percent'],[89.6,89.6]); self.assertEqual(s['n2_percent'],[89.3,89.4])
        for key,expected in [('itt_c',[731.2564,724.6837]),('oil_psi',[87.98,88.98]),('oil_c',[92.7,91.7]),('fuel_flow_kg_h',[458.86453,455.72507])]:
            for value,expect in zip(s[key],expected): self.assertAlmostEqual(value,expect,places=1)
        self.assertAlmostEqual(s['cabin_alt_ft'],6131.88,places=1); self.assertAlmostEqual(s['cabin_diff_psi'],8.87,places=2); self.assertAlmostEqual(s['cabin_rate_fpm'],-4.575,places=2)
    def test_fallback(self):
        s=systems({'L_ENG_0_N1':float('nan'),'R_ENG_0_N1':89.4,'R_CABIN_ALT':1000}.get)
        self.assertEqual(s['n1_percent'],[89.4,None]); self.assertEqual(s['system_sources']['n1_percent'],['R-DCU-2',None]); self.assertEqual(s['system_sources']['cabin_alt_ft'],'R-CPAM-1')
    def test_zero_is_not_missing(self):
        s=systems({'L_ENG_0_OILP':0,'R_ENG_0_OILP':600000,'L_CABIN_RATE':0}.get)
        self.assertEqual(s['oil_psi'],[0,None]); self.assertEqual(s['cabin_rate_fpm'],0)
    def test_missing(self):
        s=systems({}.get); self.assertEqual(s['itt_c'],[None,None]); self.assertIsNone(s['cabin_alt_ft'])
    def test_no_generic_fallback(self):
        s=systems({'itt_c':[1003,998],'oil_psi':[0,0],'cabin_alt_ft':-68}.get)
        self.assertEqual(s['itt_c'],[None,None]); self.assertIsNone(s['cabin_alt_ft'])
