# SPDX-License-Identifier: GPL-3.0-or-later
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'prepare-ai-lock.mjs'
ORIGINAL = {
    'lockfileVersion': 3,
    'packages': {
        'node_modules/undici': {
            'version': '7.29.1',
            'resolved': 'https://registry.npmjs.org/undici/-/undici-7.29.1.tgz',
            'integrity': 'sha512-RYONW2MeafgYlkVOKYKkA/Ag7BmXqgIWCa8t1m0JcxrQg9pI9lEqRhAOruOBCbAohOa/gkCF+iPi9hrgvTzu6Q==',
            'optional': True, 'license': 'MIT', 'engines': {'node': '>=20.18.1'}
        },
        'node_modules/example': {'version': '1.0.0'}
    }
}

@unittest.skipUnless(shutil.which('node'), 'optional Node.js unavailable')
class TestDependencyLock(unittest.TestCase):
    def run_patch(self, lock):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'package-lock.json'
            original = json.dumps(lock)
            p.write_text(original)
            result = subprocess.run(['node', str(SCRIPT), str(p)],
                                    capture_output=True, text=True, timeout=10)
            return result.returncode, json.loads(p.read_text()), p.read_text() == original

    def test_exact_update_only(self):
        code, changed, _ = self.run_patch(ORIGINAL)
        self.assertEqual(code, 0)
        expected = copy.deepcopy(ORIGINAL)
        expected['packages']['node_modules/undici'].update(
            version='7.30.2',
            resolved='https://registry.npmjs.org/undici/-/undici-7.30.2.tgz',
            integrity='sha512-mLyPQnHwUxaM/rideoK/+KL8DaAJLRl4aBCfmX444aCSLnIaomqPLtNRe2jdCYcsk5wZzXrDIQC8ZeYNRAYyIA==')
        self.assertEqual(changed, expected)

    def test_unreviewed_lock_is_not_modified(self):
        for field, value in [('version', '7.30.0'), ('integrity', 'wrong'),
                             ('dependencies', {'other': '1.0.0'})]:
            bad = copy.deepcopy(ORIGINAL)
            bad['packages']['node_modules/undici'][field] = value
            code, _, unchanged = self.run_patch(bad)
            self.assertNotEqual(code, 0)
            self.assertTrue(unchanged)
