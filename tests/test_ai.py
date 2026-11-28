import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
import subprocess
import exops as e

class TestV02(unittest.TestCase):
    def setUp(self):
        self.s=e.Store(':memory:'); self.addCleanup(self.s.db.close)
        self.c={'simbrief':'123456','aircraft':'OEDEMO','station':'DEMOOPS','flight':'TST85'}
        self.plan={**e.DEMO_PLAN,'atc':{'callsign':'TST86'},'alternate':[{'icao_code':'LFMN'},{'icao_code':'LIMF'}], 'general':{'icao_airline':'TST','flight_number':'86','route':'DCT TEST'},'private':'DO NOT SEND'}
        self.s.save_plan(self.plan)
        self.seen=[]
    def d(self,**kwargs):
        def mock(ctx): self.seen.append(ctx);return 'PLANNED DESTINATION EGLF.'
        return e.Dispatcher(self.c,self.s,lambda _:self.plan,kwargs.get('snapshot',lambda:e.DEMO_SNAPSHOT),kwargs.get('ai',mock))
    def test_callsign_from_atc(self):
        self.assertEqual(e.planned_callsign(self.plan),'TST86'); self.assertIn('FLT TST86',e.plan_summary(self.plan))
    def test_callsign_deduplicated(self):
        self.assertEqual(e.planned_callsign({'general':{'icao_airline':'TST','flight_number':'TST85'}}),'TST85')
    def test_alternate_formats(self):
        self.assertEqual(e.alternates(self.plan),['LFMN','LIMF']); self.assertIn('ALT LFMN/LIMF',e.plan_summary(self.plan))
        self.assertEqual(e.alternates({'alternates':{'alternate':[{'icao_code':'EGLL'}]}}),['EGLL'])
    def test_context_whitelist(self):
        self.assertIn('PLANNED DESTINATION',self.d().reply('WHERE ARE WE GOING'))
        ctx=self.seen[0]; data=json.dumps(ctx)
        self.assertEqual(ctx['ofp']['flight_callsign'],'TST86'); self.assertEqual(ctx['aircraft_acars'],'OEDEMO')
        self.assertEqual(ctx['live_simulator']['fuel_kg'],5500)
        self.assertNotIn('123456',data); self.assertNotIn('DO NOT SEND',data); self.assertIn('FMS route not verified',data)
    def test_no_ai_for_deterministic_commands(self):
        d=self.d(); [d.reply(cmd) for cmd in ['OPS CHECK','HELP','REQ OFP','OFP','REQ STATUS','REQ FUEL','REQ PAX']]
        self.assertEqual(self.seen,[])
    def test_memory_per_mission(self):
        d=self.d(); d.reply('HELLO DISPATCH'); d.reply('WHAT DID I ASK')
        self.assertEqual(self.seen[-1]['previous_turns'][0]['pilot'],'HELLO DISPATCH')
        self.s.save_plan({**self.plan,'destination':{'icao_code':'LIRF'}})
        d.reply('NEW MISSION'); self.assertEqual(self.seen[-1]['previous_turns'],[])
    def test_memory_persistent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'db.sqlite'; st=e.Store(path); st.save_plan(self.plan)
            e.Dispatcher(self.c,st,snapshot=lambda:e.DEMO_SNAPSHOT,ai=lambda ctx:'ANSWER').reply('QUESTION ONE'); st.db.close()
            st=e.Store(path); self.assertEqual(st.ai_history(e.mission_key(self.plan,self.c)),[('QUESTION ONE','ANSWER')]); st.db.close()
    def test_memory_no_ofp(self):
        st=e.Store(':memory:'); self.addCleanup(st.db.close)
        d=e.Dispatcher(self.c,st,snapshot=lambda:e.DEMO_SNAPSHOT,ai=lambda ctx:'OK');d.reply('FREE TEXT')
        self.assertEqual(st.db.execute('SELECT count(*) FROM ai_turns').fetchone()[0],0)
    def test_missing_telemetry(self):
        def fail(): raise e.Error('offline')
        self.d(snapshot=fail).reply('WHERE ARE WE');self.assertIsNone(self.seen[-1]['live_simulator'])
    def test_ai_failure_standard_commands_continue(self):
        def fail(ctx): raise e.Error('offline')
        d=self.d(ai=fail); self.assertIn('AI UNAVAILABLE',d.reply('FREE TEXT'));self.assertIn('OFP',d.reply('OFP'))
    def test_limit_pauses_ai(self):
        def fail(ctx): self.seen.append(ctx);raise e.Error('subscription_sharing_usage_limit_exceeded')
        d=self.d(ai=fail);d.reply('FREE TEXT');self.assertIn('AI PAUSED',d.reply('OTHER MESSAGE'));self.assertEqual(len(self.seen),1)
    def test_ai_output_size(self):
        d=self.d(ai=lambda _:('LONG MESSAGE '*100)+'{BAD}'); ans=e.company_text('DEMOOPS',d.reply('FREE TEXT'))
        self.assertLessEqual(len(ans),220);self.assertNotIn('{',ans);self.assertTrue(ans.startswith('FROM DEMOOPS.'))
    def test_bridge_input_and_error(self):
        completed=subprocess.CompletedProcess([],0,json.dumps({'text':'OPS ONLINE'}),'')
        with patch.object(e.subprocess,'run',return_value=completed) as run:
            self.assertEqual(e.ai_request({'test':'sample'}),'OPS ONLINE'); args=run.call_args.args[0]; data=json.loads(run.call_args.kwargs['input'])
            self.assertEqual(args[-1],'ask');self.assertIn('sample',data['input']); self.assertNotIn('sample',' '.join(args))
        with patch.object(e.subprocess,'run',return_value=subprocess.CompletedProcess([],1,'{"error":"sharing_not_enabled"}','SECRET')):
            with self.assertRaisesRegex(e.Error,'sharing_not_enabled') as cm: e.bridge('status')
            self.assertNotIn('SECRET',str(cm.exception))
    def test_bridge_invalid_response(self):
        with patch.object(e.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'not-json','')):
            with self.assertRaises(e.Error):e.bridge('check')
    def test_wrong_sender_not_ai(self):
        self.assertFalse(e.eligible(e.Message('TST86','telex','FREE TEXT'),self.c['aircraft']))
        self.assertTrue(e.eligible(e.Message('OEDEMO','telex','FREE TEXT'),self.c['aircraft']))
