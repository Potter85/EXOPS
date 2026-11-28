import contextlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import exops as e
import ofp_cache as cache

PLAN={'origin':{'icao_code':'LIRN'},'destination':{'icao_code':'LFMN'},'files':{'directory':'https://www.simbrief.com/ofp/flightplans/','pdf':{'link':'route.pdf'}}}

class TempPdfTests(unittest.TestCase):
    def test_download_is_per_import_and_invalidated_for_next_flight(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)
            with patch.object(cache,'directory',return_value=path),patch.object(cache,'download_pdf',return_value=b'%PDF-first') as fetch:
                st=e.Store(':memory:')
                with contextlib.closing(st.db):
                    st.save_plan(PLAN)
                    row=st.db.execute('SELECT body,imported FROM plan').fetchone(); old=cache.revision(*row)
                    self.assertEqual(cache.read(old),b'%PDF-first'); fetch.assert_called_once()
                    self.assertEqual((path/'current.pdf').stat().st_mode & 0o777,0o600)
                    with patch.object(cache,'download_pdf',side_effect=OSError('offline')): st.save_plan({**PLAN,'destination':{'icao_code':'LIRF'}})
                    row2=st.db.execute('SELECT body,imported FROM plan').fetchone(); new=cache.revision(*row2)
                    self.assertNotEqual(old,new);self.assertIsNone(cache.read(old));self.assertIsNone(cache.read(new))
                    self.assertFalse((path/'current.pdf').exists())
    def test_identical_reimport_is_new_generation_and_other_boot_is_empty(self):
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            st=e.Store(':memory:')
            with contextlib.closing(st.db),patch.object(cache,'directory',return_value=Path(a)),patch.object(cache,'download_pdf',return_value=b'%PDF-test'):
                st.save_plan(PLAN); row=st.db.execute('SELECT body,imported FROM plan').fetchone(); rev=cache.revision(*row)
                st.save_plan(PLAN); row2=st.db.execute('SELECT body,imported FROM plan').fetchone(); rev2=cache.revision(*row2)
                self.assertNotEqual(rev,rev2);self.assertIsNone(cache.read(rev));self.assertEqual(cache.read(rev2),b'%PDF-test')
                with patch.object(cache,'directory',return_value=Path(b)): self.assertIsNone(cache.read(rev2))
    def test_lost_pdf_does_not_trigger_new_download(self):
        with tempfile.TemporaryDirectory() as d,patch.object(cache,'directory',return_value=Path(d)),patch.object(cache,'download_pdf') as fetch:
            self.assertFalse(cache.available('a'*24));self.assertIsNone(cache.read('a'*24));fetch.assert_not_called()
    def test_failed_next_import_keeps_plan_but_removes_old_pdf(self):
        with tempfile.TemporaryDirectory() as d,patch.object(cache,'directory',return_value=Path(d)),patch.object(cache,'download_pdf',return_value=b'%PDF-test'):
            st=e.Store(':memory:')
            with contextlib.closing(st.db):
                st.save_plan(PLAN); row=st.db.execute('SELECT body,imported FROM plan').fetchone(); rev=cache.revision(*row)
                def fail(_): raise e.Error('offline')
                with self.assertRaises(e.Error): e.Dispatcher({'simbrief':'1'},st,fetch=fail).import_plan()
                self.assertEqual(st.plan(),PLAN);self.assertIsNone(cache.read(rev))
    def test_automatic_import_after_reboot_does_not_restore_old_pdf(self):
        with tempfile.TemporaryDirectory() as boot1,tempfile.TemporaryDirectory() as boot2:
            st=e.Store(':memory:')
            with contextlib.closing(st.db),patch.object(cache,'download_pdf',return_value=b'%PDF-test') as download:
                with patch.object(cache,'directory',return_value=Path(boot1)),patch.object(cache,'boot_id',return_value='first-boot'): st.save_plan(PLAN)
                with patch.object(cache,'directory',return_value=Path(boot2)),patch.object(cache,'boot_id',return_value='second-boot'):
                    download.reset_mock(); d=e.Dispatcher({'simbrief':'1'},st,fetch=lambda _:PLAN)
                    d.import_plan(auto=True);download.assert_not_called()
                    row=st.db.execute('SELECT body,imported FROM plan').fetchone();self.assertIsNone(cache.read(cache.revision(*row)))
                    d.import_plan();download.assert_called_once()
    def test_first_automatic_import_of_existing_plan_can_download_pdf(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(cache,'directory',return_value=Path(folder)),patch.object(cache,'download_pdf',return_value=b'%PDF-test') as download:
            st=e.Store(':memory:')
            with contextlib.closing(st.db):
                st.db.execute('INSERT INTO plan VALUES (1,?,?)',('old',json.dumps(PLAN)));st.db.commit()
                e.Dispatcher({'simbrief':'1'},st,fetch=lambda _:PLAN).import_plan(auto=True)
                download.assert_called_once()
