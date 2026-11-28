"""Offline bridge contract test. No real OAuth, Hoppie, network or secret service."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

@unittest.skipUnless(shutil.which('node') and shutil.which('python3'),'Node/Python required for mocked bridge test')
class TestNodeBridge(unittest.TestCase):
    def test_mock_sdk_login_status_models_and_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); bindir=base/'bin'; bindir.mkdir()
            secret=bindir/'secret-tool'
            secret.write_text('''#!/usr/bin/env python3
import os,sys
from pathlib import Path
p=Path(os.environ['EXOPS_TEST_KEY'])
if sys.argv[1]=='lookup':
    if not p.exists(): sys.exit(1)
    print(p.read_text())
elif sys.argv[1]=='store': p.write_text(sys.stdin.read())
else: sys.exit(1)
'''); secret.chmod(0o700)
            sdk=base/'data/exops/siwc-devkit/packages/local/dist';sdk.mkdir(parents=True)
            (sdk/'package.json').write_text('{"type":"module"}')
            (sdk/'index.js').write_text('''import {writeFileSync,readFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
export function createChatGPT(c){
  if(c.appId!=='exops-chatgpt'||!c.sendHostId||!c.credentialEncryption.isAvailable())throw Error('config');
  const e=c.credentialEncryption,p=join(c.storageDir,'chatgpt-auth.json');
  const session=()=>existsSync(p)?JSON.parse(e.decrypt(readFileSync(p))):{status:'disconnected',sharing:false};
  return {async signIn(){const s={status:'connected',sharing:true,identity:{email:'fake@example.test'}};writeFileSync(p,e.encrypt(JSON.stringify(s)));return s;},
  async getSession(){return session();},async listModels(){return [{slug:'mock-model',displayName:'Mock model'}]},
  async streamResponse(options){if(!session().sharing||options.model!=='mock-model')throw Error('invalid');return {text:options.input==='Connection test.'?'EXOPS AI ONLINE.':'MOCK OPS REPLY.'}},
  async disconnect(){writeFileSync(p,e.encrypt(JSON.stringify({status:'disconnected',sharing:false})));}};
}''')
            env={**os.environ,'XDG_CONFIG_HOME':str(base/'config'),'XDG_DATA_HOME':str(base/'data'),'EXOPS_TEST_KEY':str(base/'key'),'PATH':str(bindir)+os.pathsep+os.environ['PATH']}
            bridge=Path(__file__).resolve().parents[1]/'ai_bridge.mjs'
            def run(*args,payload=''):
                r=subprocess.run(['node',str(bridge),*args],input=payload,text=True,capture_output=True,env=env,timeout=10)
                self.assertEqual(r.returncode,0,r.stdout);return json.loads(r.stdout)
            self.assertTrue(run('login')['sharing']);self.assertTrue(run('status')['sharing']);self.assertEqual(run('models')['selected'],'mock-model')
            self.assertEqual(run('model','mock-model')['selected'],'mock-model');self.assertEqual(run('check')['text'],'EXOPS AI ONLINE.')
            self.assertEqual(run('ask',payload=json.dumps({'input':'test','instructions':'test'}))['text'],'MOCK OPS REPLY.')
            auth=base/'config/exops/chatgpt/chatgpt-auth.json';self.assertNotIn(b'fake@example.test',auth.read_bytes())
            self.assertEqual(run('logout')['status'],'disconnected');self.assertFalse(run('status')['sharing'])
