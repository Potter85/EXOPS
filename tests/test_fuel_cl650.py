import unittest
from unittest.mock import patch
import exops
import telemetry

class FuelChoiceTest(unittest.TestCase):
    def setUp(self):
        self.values=dict(zip(('FSCU_'+f for f in telemetry.FUEL_FIELDS),
                             (754.84766, 698.69824, 0.929403, 0.11467835)))

    def choose(self, values, available=None):
        return telemetry.fuel_choice(values.get, set(values) if available is None else available, 1572.876)

    def test_user_sample_matches_controller_not_generic_total(self):
        result=self.choose(self.values)
        self.assertAlmostEqual(result['fuel_kg'],1454.58998135)
        self.assertEqual(result['fuel_source'],'CL650_FSCU1')

    def test_generic_for_other_aircraft(self):
        self.assertEqual(self.choose({}), {'fuel_kg':1572.876,'fuel_source':'XPLANE_GENERIC'})

    def test_partial_or_invalid_never_uses_generic(self):
        for bad in (None, float('nan'), -1, 20000):
            v=dict(self.values); v['FSCU_FQTY_MN_L']=bad
            self.assertEqual(self.choose(v)['fuel_source'], 'CL650_FSCU_UNAVAILABLE')
            self.assertIsNone(self.choose(v)['fuel_kg'])
        v=dict(self.values); del v['FSCU_FQTY_TAIL']
        self.assertIsNone(self.choose(v)['fuel_kg'])
        self.assertIsNone(self.choose(dict.fromkeys(self.values,0))['fuel_kg'])

    def test_complete_relay_only_no_mixing(self):
        relay={k.replace('FSCU_', 'LDCU_', 1):v for k,v in self.values.items()}
        relay['FSCU_FQTY_MN_L']=100
        result=self.choose(relay)
        self.assertEqual(result['fuel_source'],'CL650_LDCU_FSCU1')
        self.assertAlmostEqual(result['fuel_kg'],1454.58998135)
        del relay['LDCU_FQTY_MN_L']
        self.assertIsNone(self.choose(relay)['fuel_kg'])

    def test_both_telemetry_paths_use_same_indication(self):
        names=list(exops.REFS.values())+[telemetry.FUEL_REFS[k] for k in self.values]
        entries=[{'name':name,'id':i,'value_type':'float'} for i,name in enumerate(names,1)]
        vals={r['id']:1.0 for r in entries}
        vals[next(r['id'] for r in entries if r['name']==exops.REFS['fuel_kg'])]=1572.876
        for key,value in self.values.items():
            vals[next(r['id'] for r in entries if r['name']==telemetry.FUEL_REFS[key])]=value
        def request(url,**kwargs):
            if url.endswith('capabilities'): return {'api':{'versions':['v3']}}
            if url.endswith('datarefs'): return {'data':entries}
            if url.endswith('/value'): return {'data':vals[int(url.split('/')[-2])]}
            raise AssertionError(url)
        with patch.object(exops,'json_request',side_effect=request):
            for result in (telemetry.Reader().sample(),exops.xp_snapshot()):
                self.assertAlmostEqual(result['fuel_kg'],1454.58998135)
                self.assertEqual(result['fuel_source'],'CL650_FSCU1')

if __name__=='__main__': unittest.main()
