import base64, contextlib, json, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
import exops as e
import telemetry as t
import ofp_cache as cache
import webops as w

class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.dir=Path(self.tmp.name)
        self.key='a123'; self.prefix=self.dir/('cl60_mtbf_af_'+self.key+'_')
        Path(str(self.prefix)+'hours_base.dat').write_text('\n'.join(['4.5','25','1795853699','6.2']+['0']*28))
        Path(str(self.prefix)+'mx.dat').write_text('apu_hours 3.1\nwall 1795853716\ndone A400 0 1795764882 0\nw_env 0 0 0 0 0 0 2\nw_fuelfind -\n')
        Path(str(self.prefix)+'failures.dat').write_text('SECRET FUTURE FAILURE\n')
    def tearDown(self): self.tmp.cleanup()
    def test_parser(self):
        m=t.read_mtbf(self.dir,self.key); self.assertTrue(m['available']); self.assertEqual(m['engine_hours'],4.5); self.assertEqual(m['landings'],2); self.assertEqual(m['apu_hours'],3.1); self.assertEqual(len(m['completed_tasks']),1); self.assertNotIn('SECRET',json.dumps(m))
    def test_missing_no_mtime_fallback(self): self.assertFalse(t.read_mtbf(self.dir,'b123')['available'])
    def test_nonpersistent(self): self.assertFalse(t.read_mtbf(self.dir,None)['available'])
    def test_partial(self):
        Path(str(self.prefix)+'hours_base.dat').write_text('4.5\n25\n1795853699\n6.2'); self.assertFalse(t.read_mtbf(self.dir,self.key)['available'])
    def test_identity_stability(self):
        m=t.Maintenance(self.dir); s={'connected':True,'uuid':self.key,'replay':0}
        self.assertFalse(m.sample(s)['available']); self.assertTrue(m.sample(s)['available']); self.assertFalse(m.sample({**s,'uuid':'b123'})['available']); self.assertFalse(m.sample({**s,'replay':1})['available'])
    def test_decode(self):
        self.assertEqual(t.decode(base64.b64encode(b'OE-DEMO\0').decode(),'data'),'OE-DEMO'); self.assertEqual(t.decode([1,2,float('nan')],'float_array'),[1,2,None]); self.assertIsNone(t.decode('???','data'))
    def test_reader_uses_dynamic_ids(self):
        calls=[]; refs=[{'id':i+1,'name':name,'value_type':'data' if k in ('uuid','registration') else 'float'} for i,(k,name) in enumerate({**e.REFS,**t.EXTRA}.items())]; mapping={r['id']:r for r in refs}
        def get(url,**kwargs):
            calls.append(url)
            if url.endswith('capabilities'): return {'api':{'versions':['v2']}}
            if url.endswith('datarefs'): return {'data':refs}
            ref=mapping[int(url.split('/')[-2])]; return {'data':base64.b64encode(b'a123\0').decode() if ref['value_type']=='data' else 1.0}
        with patch.object(e,'json_request',side_effect=get):
            reader=t.Reader(); self.assertEqual(reader.sample()['uuid'],'a123'); reader.sample(); self.assertEqual(sum(x.endswith('datarefs') for x in calls),1)
    def test_techlog_scoped(self):
        store=e.Store(':memory:'); store.tech_add({'available':True,'airframe':'a123'},'pilot observation'); self.assertIn('pilot observation',store.tech_summary({'airframe':'a123'})); self.assertNotIn('pilot observation',store.tech_summary({'airframe':'b123'})); store.db.close()

class WebTests(unittest.TestCase):
    def setUp(self):
        self.ops=w.Operations(); self.server=w.Server(('127.0.0.1',0),self.ops); self.port=self.server.server_port; self.host=f'127.0.0.1:{self.port}'
        self.patch=patch.object(w,'HOSTS',{self.host}); self.patch.start(); self.origin=patch.object(w,'ORIGINS',{'http://'+self.host}); self.origin.start()
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.patch.stop(); self.origin.stop()
    def req(self,path,body=None,headers=None):
        r=urllib.request.Request('http://'+self.host+path,data=json.dumps(body).encode() if body is not None else None,headers=headers or {})
        try:
            with urllib.request.urlopen(r,timeout=3) as res: return res.status,res.read()
        except urllib.error.HTTPError as err: return err.code,err.read()
    def test_index(self):
        status,data=self.req('/'); self.assertEqual(status,200); self.assertIn(b'Start operations',data)
    def test_external_top_level_navigation(self):
        h={'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'}
        status,data=self.req('/?utm_source=chatgpt.com',headers=h)
        self.assertEqual(status,200); self.assertIn(b'Start operations',data); self.assertNotIn(self.ops.token.encode(),data)
        self.assertEqual(self.req('/api/session',headers=h)[0],403)
        self.assertEqual(self.req('/api/state',headers=h)[0],403)
        self.assertEqual(self.req('/?utm_source=chatgpt.com',headers={**h,'Host':'evil.test'})[0],403)
        self.assertEqual(self.req('/',headers={**h,'Sec-Fetch-Dest':'iframe'})[0],403)
        self.assertEqual(self.req('/api/start',{}, {**h,'Content-Type':'application/json','X-EXOPS-Token':self.ops.token})[0],403)
    def test_query_without_external_navigation(self):
        self.assertEqual(self.req('/?utm_source=chatgpt.com')[0],200)
    def test_bad_host(self): self.assertEqual(self.req('/api/session',headers={'Host':'evil.test'})[0],403)
    def test_cross_origin(self): self.assertEqual(self.req('/api/session',headers={'Origin':'http://evil.test'})[0],403)
    def test_no_token(self): self.assertEqual(self.req('/api/start',{}, {'Content-Type':'application/json'})[0],403)
    def test_explicit_consent(self):
        h={'Content-Type':'application/json','X-EXOPS-Token':self.ops.token}; self.assertEqual(self.req('/api/start',{'ai':True},h)[0],400); self.assertEqual(self.req('/api/start',{'ai':True,'consent':True},h)[0],400)
    def test_start_no_shell(self):
        with patch.object(e,'load_config',return_value={}),patch.object(e,'read_hoppie_token',return_value='secret'),patch.object(w.subprocess,'Popen') as popen,patch.object(w.threading,'Thread'):
            self.ops.start({'consent':True,'aiConsent':True,'ai':True,'atc':True,'atis':True,'import':True}); args=popen.call_args.args[0]; self.assertIn('--atc-watch',args); self.assertIn('--atis-watch',args); self.assertIn('--ai',args); self.assertNotIn('secret',args); self.assertNotIn('shell',popen.call_args.kwargs)
    def test_no_unknown_paths(self): self.assertEqual(self.req('/README.md')[0],404)
    def test_pdf_viewer_reads_only_current_ofp_and_blocks_cross_site(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(e,'DATA',Path(folder)/'data'), patch.object(cache,'directory',return_value=Path(folder)), patch.object(cache,'download_pdf',return_value=b'%PDF-test') as download:
                plan={'origin':{'icao_code':'LIRN'},'destination':{'icao_code':'LFMN'},'files':{'directory':'https://www.simbrief.com/ofp/flightplans/','pdf':{'link':'test.pdf'}}}
                store=e.Store()
                with contextlib.closing(store.db):
                    store.save_plan(plan); row=store.db.execute('SELECT body,imported FROM plan WHERE id=1').fetchone()
                revision=cache.revision(row[0],row[1]); path='/api/ofp.pdf?revision='+revision
                status,body=self.req(path); self.assertEqual((status,body),(200,b'%PDF-test'));download.assert_called_once()
                with patch.object(w,'pdf_page_count',return_value=2),patch.object(w,'pdf_page_image',return_value=b'PNGDATA') as render:
                    status,body=self.req('/api/ofp-info?revision='+revision); self.assertEqual(status,200);self.assertEqual(json.loads(body)['pages'],2)
                    status,body=self.req('/api/ofp-page.png?revision='+revision+'&page=2');self.assertEqual((status,body),(200,b'PNGDATA'));render.assert_called_once_with(b'%PDF-test',2)
                    self.assertEqual(self.req('/api/ofp-page.png?revision='+revision+'&page=-1')[0],400)
                self.assertEqual(self.req('/api/ofp.pdf?revision=wrong')[0],404)
                self.assertEqual(self.req(path,headers={'Sec-Fetch-Site':'cross-site'})[0],403)

    def test_removed_ledger_endpoint(self):
        h={'Content-Type':'application/json','X-EXOPS-Token':self.ops.token}
        self.assertEqual(self.req('/api/economy',{},h)[0],404)
        status,body=self.req('/')
        self.assertEqual(status,200); self.assertNotIn(b'data-tab="economy"',body)
    def test_removed_ledger_state_preserves_legacy_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            with patch.object(e,'DATA',root/'data'),patch.object(e,'ROOT',root/'config'):
                with contextlib.closing(e.Store().db) as db:
                    db.execute('CREATE TABLE economic_entries (reference TEXT)')
                    db.execute("INSERT INTO economic_entries VALUES ('legacy')")
                    db.commit()
                state=self.ops.state()
                self.assertNotIn('economy',state)
                with contextlib.closing(e.Store().db) as db:
                    self.assertEqual(db.execute('SELECT reference FROM economic_entries').fetchall(),[('legacy',)])


class FuelUpliftTests(unittest.TestCase):
    def test_mass_and_units(self):
        s={'connected':True,'on_ground':1,'fuel_kg':2000}
        kg=w.fuel_uplift({'params':{'units':'KGS'},'fuel':{'plan_ramp':'5000'}},s)
        self.assertEqual(kg['uplift_kg'],3000)
        lb=w.fuel_uplift({'params':{'units':'LBS'},'fuel':{'plan_ramp':'10000'}},s)
        self.assertAlmostEqual(lb['target_kg'],4535.9237)
        self.assertAlmostEqual(lb['uplift_kg'],2535.9237)
    def test_never_suggest_negative_uplift(self):
        p={'params':{'units':'KGS'},'fuel':{'plan_ramp':'1000'}}
        result=w.fuel_uplift(p,{'connected':True,'on_ground':1,'fuel_kg':1200})
        self.assertEqual((result['uplift_kg'],result['excess_kg']),(0,200))
    def test_missing_or_inapplicable_values(self):
        s={'connected':True,'on_ground':1,'fuel_kg':500}
        for raw,unit in [('nan','KGS'),('0','KGS'),('2000','UNKNOWN'),(None,'KGS'),('-5','KGS')]:
            self.assertEqual(w.fuel_uplift({'params':{'units':unit},'fuel':{'plan_ramp':raw}},s)['status'],'NO_OFP')
        p={'params':{'units':'KGS'},'fuel':{'plan_ramp':'1000'}}
        for sim in ({},{'connected':False,'fuel_kg':500},{'connected':True,'fuel_kg':float('nan')}, {'connected':True,'fuel_kg':-1}):
            self.assertEqual(w.fuel_uplift(p,sim)['status'],'NO_FOB')
        for ground in (None,0):
            self.assertEqual(w.fuel_uplift(p,{'connected':True,'fuel_kg':500,'on_ground':ground})['status'],'NOT_GROUND')

class PlannedDocumentTests(unittest.TestCase):
    def test_simbrief_pdf_url_is_strict(self):
        plan={'files':{'directory':'http://www.simbrief.com/ofp/flightplans/','pdf':{'link':'LIRNLFMN_PDF_123.pdf'}}}
        self.assertEqual(cache.pdf_url(plan),'https://www.simbrief.com/ofp/flightplans/LIRNLFMN_PDF_123.pdf')
        for directory,name in [('https://evil.example/ofp/flightplans/','test.pdf'),('https://www.simbrief.com.evil.test/ofp/flightplans/','test.pdf'),('https://www.simbrief.com/ofp/flightplans/','../secret.pdf'),('https://www.simbrief.com/ofp/flightplans/','test.pdf?foo')]:
            self.assertIsNone(cache.pdf_url({'files':{'directory':directory,'pdf':{'link':name}}}))
    def test_planned_fields_and_missing_approach(self):
        p={'origin':{'icao_code':'LIRN','plan_rwy':'24'},'destination':{'icao_code':'LFMN','plan_rwy':'04L'},'general':{'sid_ident':'TEST1A','star_ident':'TEST2B','star_trans':'ABC'}}
        result=w.procedures(p)
        self.assertEqual((result['departure_runway'],result['sid'],result['star'],result['star_transition']),('24','TEST1A','TEST2B','ABC'))
        self.assertIsNone(result['approach'])
    def test_binary_pdf_validation(self):
        from io import BytesIO
        stream=BytesIO(b'%PDF-1.7\nmock'); opener=unittest.mock.Mock(); opener.open.return_value=stream
        with patch.object(cache.urllib.request,'build_opener',return_value=opener):
            self.assertTrue(cache.download_pdf('https://www.simbrief.com/ofp/flightplans/x.pdf').startswith(b'%PDF-'))
        opener.open.return_value=BytesIO(b'<html>bad</html>')
        with patch.object(cache.urllib.request,'build_opener',return_value=opener),self.assertRaises(ValueError): cache.download_pdf('https://www.simbrief.com/ofp/flightplans/x.pdf')

if __name__=='__main__': unittest.main()
