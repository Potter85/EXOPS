import datetime as dt
import tempfile
import unittest
from unittest.mock import Mock
import ops_watch as w
import exops as e

PLAN={'origin':{'icao_code':'LEBB','pos_lat':'43.3','pos_long':'-2.9'},'destination':{'icao_code':'LIRF','pos_lat':'41.8','pos_long':'12.25'},'navlog':{'fix':[{'pos_lat':'43.5','pos_long':'3.0'},{'pos_lat':'42.8','pos_long':'7.0'}]}}
SNAP={'latitude':43.3,'longitude':-2.9,'on_ground':1,'groundspeed_mps':0}
FEED={'controllers':[],'atis':[]}
def station(cs,text='',freq='125.275'):
    return {'callsign':cs,'frequency':freq,'text_atis':[text],'logon_time':'test'}
def atis(cs,text,letter='A'):
    return {'callsign':cs,'text_atis':[text],'atis_code':letter,'frequency':'123.800'}
def poly(name,west,east,south,north):
    return {'type':'Feature','properties':{'id':name},'geometry':{'type':'Polygon','coordinates':[[[west,south],[east,south],[east,north],[west,north],[west,south]]]}}
class WatchTests(unittest.TestCase):
    def test_cpdlc(self):
        for text in ['CPDLC LOGON LIMM','CPDLC: LIMM','CPDLC available via Hoppie. LOGON: LIMM','CPDLC LOGON CODE IS LIMM']:
            self.assertEqual(w.cpdlc(station('LIMM_CTR',text)),'LIMM',text)
        for text in ['PDC LOGON LIMM','CPDLC AVAILABLE','NO CPDLC LOGON LIMM','CPDLC UNAVAILABLE','CPDLC VIA HOPPIE','CPDLC LOGON LIMM OR LIRR. LOGON LIRR']:
            self.assertIsNone(w.cpdlc(station('LIMM_CTR',text)),text)
    def test_atc_ranking(self):
        f={'atis':[atis('LEBB_A_ATIS','ARRIVAL'),atis('LEBB_ATIS','BOTH'),atis('LEBB_D_ATIS','DEPARTURE','B')]}
        self.assertEqual(w.atis_from_vatsim(f,'LEBB','DEP')['text'],'DEPARTURE')
        self.assertEqual(w.atis_from_vatsim(f,'LEBB','ARR')['text'],'ARRIVAL')
        self.assertIsNone(w.atis_from_vatsim({'atis':[atis('LEBB_A_ATIS','ARRIVAL')]},'LEBB','DEP'))
    def test_combined_atis(self):
        self.assertEqual(w.atis_from_vatsim({'atis':[atis('LEBB_ATIS','BOTH')]},'LEBB','DEP')['text'],'BOTH')
    def test_real_atis(self):
        now=dt.datetime.now(dt.timezone.utc).strftime('%H%MZ')
        rows=[{'airport':'KJFK','type':'arr','code':'C','datis':'JFK ATIS C '+now+' TEST'}]
        self.assertIsNotNone(w.real_atis(rows,'KJFK','ARR')); self.assertIsNone(w.real_atis(rows,'KJFK','DEP'))
    def test_stale_atis(self):
        row=atis('LEBB_ATIS','OLD'); row['last_updated']='2000-01-01T00:00:00Z'
        self.assertIsNone(w.atis_from_vatsim({'atis':[row]},'LEBB','ARR'))
    def test_navlog_route(self):
        self.assertEqual(len(w.route_points(PLAN)),4)
        points=w.remaining_samples(PLAN,(42.8,7.0)); self.assertGreater(len(points),1); self.assertGreater(points[0][1][1],0)
        self.assertEqual(w.remaining_samples(PLAN,(0,0)),[])
    def test_fir_geometry(self):
        geo=w.polygons({'features':[poly('TEST',-3,0,42,44),poly('FAR',0,3,0,4)]})
        self.assertTrue(w.contains(geo['TEST'][0],(43,-2))); self.assertFalse(w.contains(geo['TEST'][0],(41,-2)))
        rows=w.controller_rows({'controllers':[station('TEST_CTR','CPDLC LOGON TEST'),station('FAR_CTR'),station('LEBB_TWR'),station('LIRF_APP')]},PLAN,SNAP,{},geo,{})
        self.assertEqual({r['callsign'] for r in rows},{'TEST_CTR','LEBB_TWR','LIRF_APP'})
    def test_adria_current_position_when_aircraft_is_off_plan_route(self):
        # VATSpy maps ADR_E to ADR-E; a controller is online even when the
        # last imported OFP cannot be aligned with the aircraft's position.
        mapping,_=w.fir_mapping('[FIRs]\nADR-E|Adria Radar (East)|ADR_E|ADR-E\n')
        geo=w.polygons({'features':[poly('ADR-E',19,22,41,45)]})
        snapshot={'latitude':43,'longitude':20,'groundspeed_mps':200}
        result=w.controller_rows({'controllers':[station('ADR_E_CTR','Adria Radar / CPDLC - ADRE','130.550')]},PLAN,snapshot,mapping,geo,{})
        self.assertEqual(len(result),1)
        self.assertEqual((result[0]['callsign'],result[0]['cpdlc'],result[0]['distance_nm']),('ADR_E_CTR','ADRE',0))
        self.assertIn('POSITION ONLY',result[0]['coverage'])
        # Do not assert that a non-intersecting controller is on the route.
        outside={'latitude':47,'longitude':23,'groundspeed_mps':200}
        self.assertEqual(w.controller_rows({'controllers':[station('ADR_E_CTR')]},PLAN,outside,mapping,geo,{}),[])
    def test_multiple_airport_positions_and_sector_fallback(self):
        geo=w.polygons({'features':[poly('AREA',-3,0,42,44),poly('SECTOR',-3,-1,42,44)]})
        mapping={'TEST':{'AREA'},'TEST_N':{'SECTOR'}}
        feed={'controllers':[station(x) for x in ['LEBB_GND','LEBB_TWR','LEBB_APP','LIRF_GND','LIRF_TWR','LIRF_APP','TEST_N_CTR','TEST_S_CTR','TEST_FSS']]}
        rows=w.controller_rows(feed,PLAN,SNAP,mapping,geo,{})
        by_call={r['callsign']:r for r in rows}
        self.assertEqual(len(by_call),9)
        self.assertEqual(by_call['LEBB_GND']['facility'],'GND')
        self.assertEqual(by_call['LIRF_TWR']['area'],'DESTINATION')
        self.assertEqual(by_call['TEST_N_CTR']['coverage'],'VATSPY PREFIX MATCH')
        self.assertEqual(by_call['TEST_S_CTR']['coverage'],'PARENT AREA ESTIMATE')
        self.assertEqual(by_call['TEST_FSS']['facility'],'FSS')
    def test_route_positions_visible_beyond_alert_range_and_clear_offline(self):
        svc=Mock(); svc.airports={}
        near={'callsign':'LEBB_TWR','frequency':'118.100','cpdlc':None,'distance_nm':0,'eta_min':0,'area':'DEPARTURE','logon':'a'}
        far={'callsign':'LIRF_APP','frequency':'120.100','cpdlc':None,'distance_nm':500,'eta_min':90,'area':'DESTINATION','logon':'b'}
        svc.feed.return_value={'controllers':[station('LEBB_TWR'),station('LIRF_APP')],'atis':[]}
        svc.atc.return_value=[near,far]
        watch=w.Watch(svc,atc=True); watch.tick(PLAN,SNAP,'m',now=0)
        self.assertEqual(len(watch.current_atc),2)
        self.assertEqual(set(watch.seen_atc),{'LEBB_TWR'})
        svc.feed.return_value=None; watch.tick(PLAN,SNAP,'m',now=60)
        self.assertEqual(watch.current_atc,[])
    def test_dateline(self):
        geo=w.polygons({'features':[poly('TEST',170,-170,-10,10)]})
        self.assertTrue(w.contains(geo['TEST'][0],(0,179)));self.assertTrue(w.contains(geo['TEST'][0],(0,-179)));self.assertFalse(w.contains(geo['TEST'][0],(0,0)))
        self.assertLess(w.distance((0,179),(0,-179)),130)
    def test_fir_mapping(self):
        m,a=w.fir_mapping('[Airports]\nLEBB|Bilbao|43.3|-2.9|BIO|LECM|0\n[FIRs]\nLECM|Madrid|LECM_N|LECM-N')
        self.assertEqual(m['LECM_N'],{'LECM-N'});self.assertEqual(a['LEBB'],(43.3,-2.9))
    def test_fallback_and_cache(self):
        fetch=Mock(return_value=FEED); raw=Mock(side_effect=lambda url,*a,**k:'LEBB 280700Z 00000KT CAVOK' if url.endswith('metar') or url.endswith('/LEBB') else 'TAF LEBB TEST')
        with tempfile.TemporaryDirectory() as tmp:
            svc=w.Services(fetch,raw,tmp,lambda:10)
            self.assertEqual(svc.report('LEBB','DEP'),'METAR VATSIM. LEBB 280700Z 00000KT CAVOK'); self.assertEqual(svc.report('LEBB','DEP'),'METAR VATSIM. LEBB 280700Z 00000KT CAVOK'); self.assertEqual(raw.call_count,1);self.assertEqual(fetch.call_count,1)
    def test_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw=Mock(); svc=w.Services(Mock(),raw,tmp)
            self.assertIn('SOURCE VATSIM',svc.report('LEBB','DEP',{'atis':[atis('LEBB_ATIS','ATIS CONTENT')]}));raw.assert_not_called()
    def test_auto_atis_dedupe_and_off(self):
        svc=Mock();svc.clock.return_value=0;svc.feed.return_value=FEED;svc.airports={};svc.report.return_value='ATIS A'
        watch=w.Watch(svc,atis=True);watch.tick(PLAN,SNAP,'mission',now=0)
        self.assertEqual(watch.pop(),(('atis','DEP'),'ATIS A'));watch.tick(PLAN,SNAP,'mission',now=60);self.assertIsNone(watch.pop())
        svc.report.return_value='ATIS B';watch.tick(PLAN,SNAP,'mission',now=120);self.assertEqual(watch.pop()[1],'ATIS B')
        watch.enable('atis',False);watch.tick(PLAN,SNAP,'mission',now=180);self.assertIsNone(watch.pop())
    def test_metar_reissues_do_not_spam(self):
        svc=Mock();svc.feed.return_value=FEED;svc.airports={}
        svc.report.return_value='METAR VATSIM. LEBB 280700Z 00000KT CAVOK'
        watch=w.Watch(svc,atis=True);watch.tick(PLAN,SNAP,'m',now=0)
        self.assertIsNotNone(watch.pop())
        svc.report.return_value='METAR XPLANE. LEBB 280730Z 00000KT CAVOK RMK TEST'
        watch.tick(PLAN,SNAP,'m',now=60);self.assertIsNone(watch.pop())
        svc.report.return_value='METAR VATSIM. LEBB 280800Z 18010KT CAVOK'
        watch.tick(PLAN,SNAP,'m',now=120);self.assertIn('18010KT',watch.pop()[1])
    def test_long_metar_one_packet(self):
        text='METAR VATSIM. LEBB 280700Z 00000KT CAVOK RMK '+'TEST '*100
        parts=w.split_body('DEMOOPS',text)
        self.assertEqual(len(parts),1)
        self.assertIn('RMK OMITTED.',parts[0])
        self.assertLessEqual(len(e.company_text('DEMOOPS',parts[0])),220)
    def test_arrival_automatic(self):
        svc=Mock();svc.feed.return_value=FEED;svc.airports={};svc.report.return_value='ARR ATIS'
        watch=w.Watch(svc,atis=True);watch.tick(PLAN,{'latitude':42,'longitude':11,'on_ground':0,'groundspeed_mps':170},'m',now=0)
        self.assertEqual(watch.pop(),(('atis','ARR'),'ARR ATIS'))
    def test_auto_atc_changes_and_offline(self):
        svc=Mock();svc.airports={};r={'callsign':'LECM_CTR','frequency':'125.275','cpdlc':'LECM','distance_nm':30,'eta_min':5,'area':'FIR AREA EST','logon':'a'}
        svc.atc.return_value=[r];svc.feed.return_value={'controllers':[station('LECM_CTR')],'atis':[]};watch=w.Watch(svc,atc=True)
        watch.tick(PLAN,SNAP,'m',now=0);self.assertIn('CPDLC LOGON LECM',watch.pop()[1]);watch.tick(PLAN,SNAP,'m',now=60);self.assertIsNone(watch.pop())
        svc.atc.return_value=[{**r,'frequency':'126.000'}];watch.tick(PLAN,SNAP,'m',now=120);self.assertIn('UPDATED',watch.pop()[1])
        svc.feed.return_value=None;watch.tick(PLAN,SNAP,'m',now=180);self.assertIsNone(watch.pop())
        svc.feed.return_value=FEED;svc.atc.return_value=[];watch.tick(PLAN,SNAP,'m',now=240);self.assertIsNone(watch.pop());watch.tick(PLAN,SNAP,'m',now=300);self.assertIsNone(watch.pop())
        svc.feed.return_value={'controllers':[station('LECM_CTR')],'atis':[]};svc.atc.return_value=[r];watch.tick(PLAN,SNAP,'m',now=360);self.assertIn('ONLINE',watch.pop()[1])
    def test_disconnect_cancels_unsent_notification(self):
        svc=Mock();svc.airports={};r={'callsign':'LECM_CTR','frequency':'125.275','cpdlc':'LECM','distance_nm':30,'eta_min':5,'area':'FIR AREA EST','logon':'a'}
        svc.atc.return_value=[r];svc.feed.return_value={'controllers':[station('LECM_CTR')],'atis':[]};watch=w.Watch(svc,atc=True)
        watch.tick(PLAN,SNAP,'m',now=0);self.assertTrue(watch.pending)
        svc.feed.return_value=FEED;svc.atc.return_value=[];watch.tick(PLAN,SNAP,'m',now=60)
        self.assertIsNone(watch.pop());self.assertNotIn('LECM_CTR',watch.seen_atc)
    def test_new_mission(self):
        svc=Mock();svc.feed.return_value=FEED;svc.airports={};svc.report.return_value='ATIS A';watch=w.Watch(svc,atis=True)
        watch.tick(PLAN,SNAP,'m',now=0);watch.pop();watch.tick(PLAN,SNAP,'n',now=1);self.assertIsNotNone(watch.pop())
    def test_chunks(self):
        body=' '.join(['WIND 18008KT CAVOK Q1018']*20);parts=w.split_body('DEMOOPS',body)
        self.assertGreater(len(parts),1);self.assertEqual(' '.join(p.split('. ',1)[1] for p in parts),body)
        self.assertTrue(all(len(e.company_text('DEMOOPS',p))<=220 for p in parts))
    def test_commands_no_ai(self):
        store=e.Store(':memory:');self.addCleanup(store.db.close);store.save_plan(PLAN)
        ai=Mock();d=e.Dispatcher({'station':'DEMOOPS','aircraft':'OEDEMO','simbrief':'1'},store,ai=ai,snapshot=lambda:SNAP)
        d.services=Mock();d.services.report.return_value='VATSIM ATIS';d.services.wx_source.return_value=('METAR','VATSIM');d.watch=w.Watch(d.services)
        self.assertEqual(d.reply('REQ DEP ATIS'),'VATSIM ATIS');d.services.report.assert_called_with('LEBB','DEP')
        self.assertIn('METAR',d.reply('REQ METAR LIRF'));self.assertIn('ATC WATCH ON',d.reply('ATC WATCH ON'));self.assertTrue(d.watch.atc_enabled);ai.assert_not_called()
if __name__=='__main__': unittest.main()
