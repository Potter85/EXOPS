import unittest
import tempfile
from pathlib import Path
import stat
from unittest.mock import patch
import exops as e

class TestEXOPS(unittest.TestCase):
    def setUp(self):
        self.store=e.Store(':memory:')
        self.c={'simbrief':'123456','aircraft':'EXC601','station':'EX12345','flight':'EXC601'}
        self.d=e.Dispatcher(self.c,self.store,lambda _:e.DEMO_PLAN,lambda:e.DEMO_SNAPSHOT)
    def tearDown(self): self.store.db.close()
    def test_poll_empty(self): self.assertEqual(e.parse_poll('ok\n'),[])
    def test_poll_multiple(self):
        p=e.parse_poll('ok {EXC601 telex {IMPORT OFP}} {EGLL_TWR cpdlc {CLIMB}}')
        self.assertEqual(len(p),2); self.assertTrue(e.eligible(p[0],'EXC601')); self.assertFalse(e.eligible(p[1],'EXC601'))
    def test_nested(self):
        p=e.parse_poll('ok {OTHER telex {hi {EXC601 telex {PING}}}}')
        self.assertEqual(len(p),1); self.assertFalse(e.eligible(p[0],'EXC601'))
    def test_bad_poll(self):
        for raw in ('error callsign already in use','ok {EXC601 telex {PING}', 'garbage'):
            with self.assertRaises(e.Error): e.parse_poll(raw)
    def test_import(self):
        self.assertIn('NO OFP',self.d.reply('OFP')); self.assertIn('LIML-EGLF',self.d.reply('import ofp')); self.assertEqual(self.store.plan(),e.DEMO_PLAN)
        self.assertIn('5',self.d.reply('PAX STATUS'))
    def test_no_implicit_fetch(self):
        def fail(_): raise AssertionError('Unexpected network call')
        d=e.Dispatcher(self.c,self.store,fail,lambda:e.DEMO_SNAPSHOT)
        for cmd in ('HELLO','HELP','OFP','PAX STATUS','STATUS','FUEL STATUS','UNKNOWN'): d.reply(cmd)
    def test_import_failure_preserves_previous(self):
        self.store.save_plan(e.DEMO_PLAN)
        def fail(_): raise e.Error('offline')
        d=e.Dispatcher(self.c,self.store,fail,lambda:e.DEMO_SNAPSHOT)
        self.assertIn('FAILED',d.reply('IMPORT OFP')); self.assertEqual(self.store.plan(),e.DEMO_PLAN)
    def test_fuel_units(self):
        p={'params':{'units':'lbs'},'fuel':{'reserve':'1000'}}
        self.assertIn('454 KG',e.fuel_status(e.DEMO_SNAPSHOT,p))
        self.assertNotIn('FINAL RESERVE',e.fuel_status(e.DEMO_SNAPSHOT,{'fuel':{'reserve':'1000'}}))
    def test_status_missing(self): self.assertIn('N/A',e.status({}))
    def test_xp_unavailable(self):
        def fail(): raise e.Error('offline')
        d=e.Dispatcher(self.c,self.store,lambda _:e.DEMO_PLAN,fail)
        self.assertIn('UNAVAILABLE',d.reply('STATUS'))
    def test_simbrief_request(self):
        with patch.object(e,'json_request',return_value=e.DEMO_PLAN) as req:
            e.fetch_plan('123456'); self.assertEqual(req.call_args.args[1]['userid'],'123456'); self.assertEqual(req.call_args.args[1]['json'],'v2')
            e.fetch_plan('Pilot Alias'); self.assertEqual(req.call_args.args[1]['username'],'Pilot Alias')
    def test_xplane_request(self):
        def response(url,**kw):
            if url.endswith('capabilities'): return {'api':{'versions':['v1','v2','v3']}}
            if url.endswith('datarefs'): return {'data':[{'name':v,'id':i} for i,v in enumerate(e.REFS.values(),1)]}
            if url.endswith('/value'): return {'data':123.0}
            raise AssertionError(url)
        with patch.object(e,'json_request',side_effect=response):
            s=e.xp_snapshot(); self.assertEqual(s['fuel_kg'],123.0)
    def test_hoppie_fixed_recipient(self):
        with patch.object(e,'request',return_value='ok') as req:
            h=e.Hoppie(self.c,'dummy'); h.send('hello'); self.assertEqual(req.call_args.args[1]['to'],'EXC601'); self.assertTrue(req.call_args.kwargs['post']); self.assertTrue(req.call_args.args[0].startswith('https://'))
            h.poll(); self.assertEqual(req.call_args.args[1]['to'],'SERVER')
            with self.assertRaises(e.Error): h.call('cpdlc')
    def test_message_sanitization(self):
        result=e.acars_text('hi\n{strange} '+ 'x'*400); self.assertLessEqual(len(result),220); self.assertNotIn('{',result); self.assertNotIn('\n',result)
    def test_history(self):
        self.store.log('IN','EXC601','HELLO','received'); self.assertEqual(self.store.history()[0][3],'HELLO')

    def test_new_aliases(self):
        for new,old in e.COMMAND_ALIASES.items():
            with self.subTest(new=new):
                self.assertEqual(self.d.reply(new),self.d.reply(old))
    def test_company_prefix_and_limit(self):
        packet=e.company_text('EX12345','hello '+ 'x'*400)
        self.assertTrue(packet.startswith('FROM EX12345. HELLO'))
        self.assertEqual(len(packet),220)
    def test_wire_payload(self):
        with patch.object(e,'request',return_value='ok') as req:
            h=e.Hoppie(self.c,'dummy')
            packet=h.send('OPS CHECK OK.')
            self.assertEqual(req.call_args.args[1]['packet'],'FROM EX12345. OPS CHECK OK.')
            self.assertEqual(packet,req.call_args.args[1]['packet'])
            self.assertEqual(req.call_args.args[1]['type'],'telex')
    def test_no_fake_services(self):
        for cmd in e.NOT_IMPLEMENTED:
            self.assertIn('SERVICE NOT AVAILABLE',self.d.reply(cmd))
    def test_conflict(self):
        with self.assertRaises(e.CallsignConflict): e.parse_poll('error callsign already in use')
    def test_poll_newline(self):
        self.assertEqual(e.parse_poll('ok\n{EXC601 telex {OPS CHECK}}')[0].body,'OPS CHECK')
    def test_import_mismatch(self):
        plan={**e.DEMO_PLAN,'general':{'icao_airline':'ABC','flight_number':'123'}}
        d=e.Dispatcher(self.c,self.store,lambda _:plan,lambda:e.DEMO_SNAPSHOT)
        self.assertIn('FLT ABC123',d.reply('REQ OFP'))

    def test_hoppie_auth_failure(self):
        with self.assertRaises(e.AuthenticationError): e.parse_poll('error {illegal logon code}')
    def test_hoppie_unknown_reason(self):
        with self.assertRaisesRegex(e.Error,'invalid from callsign'):
            e.parse_poll('error {invalid from callsign}')
    def test_hoppie_secret_redaction(self):
        with self.assertRaises(e.Error) as cm:
            e.parse_poll('error {bad request ABCSECRET}', 'ABCSECRET')
        self.assertNotIn('ABCSECRET',str(cm.exception)); self.assertIn('REDACTED',str(cm.exception))
    def test_hoppie_html(self):
        with self.assertRaisesRegex(e.Error,'HTML/XML'):
            e.parse_poll('<html>ABCSECRET</html>','ABCSECRET')
    def test_hoppie_uppercase_ok(self):
        self.assertEqual(e.parse_poll('\ufeffOK\n'),[])
    def test_hoppie_ping(self):
        with patch.object(e,'request',return_value='ok') as req:
            e.Hoppie(self.c,'dummy').ping()
            self.assertEqual(req.call_args.args[1]['type'],'ping')
            self.assertEqual(req.call_args.args[1]['to'],'SERVER')
            self.assertEqual(req.call_args.args[1]['packet'],'')
    def test_check_hoppie_only_ping(self):
        with patch.object(e,'get_hoppie_token',return_value='dummy'), patch.object(e,'request',return_value='ok') as req:
            e.check_hoppie(self.c)
            self.assertEqual(req.call_count,1)
            self.assertEqual(req.call_args.args[1]['type'],'ping')

    def test_poll_optional_numeric_id(self):
        self.assertEqual(e.parse_poll('ok {123 EXC601 telex {OPS CHECK}} {OTHER telex {HELLO}}')[0],e.Message('EXC601','telex','OPS CHECK'))
    def test_poll_report_empty(self):
        self.assertIn('0 pacchetti',e.poll_report([]))
    def test_rejected_sender_report_no_body(self):
        m=e.Message('OTHER','telex','PRIVATE BODY')
        report=e.rejected_report(m,'EXC601')
        self.assertIn('FROM=OTHER',report); self.assertNotIn('PRIVATE BODY',report)
    def test_rejected_type_report(self):
        self.assertIn('tipo non TELEX',e.rejected_report(e.Message('EXC601','cpdlc','TEST'),'EXC601'))
    def test_eligible_report(self):
        self.assertIsNone(e.rejected_report(e.Message('EXC601','telex','OPS CHECK'),'EXC601'))

class TestCredentials(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'exops'
        patcher=patch.object(e,'ROOT',self.root); patcher.start(); self.addCleanup(patcher.stop)
    def test_first_use_saves_and_next_use_no_prompt(self):
        with patch.object(e,'prompt_hoppie_token',return_value='test-secret'), patch('builtins.input',return_value=''):
            self.assertEqual(e.get_hoppie_token(),'test-secret')
        with patch.object(e,'prompt_hoppie_token',side_effect=AssertionError('prompt')):
            self.assertEqual(e.get_hoppie_token(),'test-secret')
        self.assertEqual(stat.S_IMODE((self.root/'hoppie.token').stat().st_mode),0o600)
        self.assertEqual(stat.S_IMODE(self.root.stat().st_mode),0o700)
    def test_no_save(self):
        with patch.object(e,'prompt_hoppie_token',return_value='test-secret'), patch('builtins.input',return_value='n'):
            self.assertEqual(e.get_hoppie_token(),'test-secret')
        self.assertIsNone(e.read_hoppie_token())
    def test_replace_and_forget(self):
        e.save_hoppie_token('old'); e.save_hoppie_token('new')
        self.assertEqual(e.read_hoppie_token(),'new')
        e.forget_hoppie_token(); self.assertIsNone(e.read_hoppie_token())
        e.forget_hoppie_token()
    def test_insecure_mode_rejected(self):
        e.save_hoppie_token('secret'); (self.root/'hoppie.token').chmod(0o644)
        with self.assertRaises(e.Error): e.read_hoppie_token()
    def test_symlink_rejected_and_replaced_safely(self):
        e.private_dir(self.root); target=self.root/'other'; target.write_text('untouched')
        (self.root/'hoppie.token').symlink_to(target)
        with self.assertRaises(e.Error): e.read_hoppie_token()
        e.save_hoppie_token('new'); self.assertEqual(target.read_text(),'untouched')
        self.assertEqual(e.read_hoppie_token(),'new')
    def test_separate_flight_and_acars_address(self):
        c={'simbrief':'123','aircraft':'OEDEMO','station':'DEMOOPS','flight':'TST85'}
        plan={**e.DEMO_PLAN,'general':{'icao_airline':'TST','flight_number':'85'}}
        store=e.Store(':memory:'); self.addCleanup(store.db.close)
        d=e.Dispatcher(c,store,lambda _:plan)
        self.assertNotIn('MISMATCH',d.reply('REQ OFP'))
        self.assertTrue(e.eligible(e.Message('OEDEMO','telex','OPS CHECK'),c['aircraft']))
        self.assertFalse(e.eligible(e.Message('TST85','telex','OPS CHECK'),c['aircraft']))

if __name__=='__main__': unittest.main()
