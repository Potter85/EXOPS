// EXOPS: local adapter for the official Sign in with ChatGPT DevKit.
// No API key, browser automation, or unofficial endpoint. Requires GNOME Secret Service.
import { spawnSync, spawn } from 'node:child_process';
import { createCipheriv, createDecipheriv, randomBytes, createHash } from 'node:crypto';
import { existsSync, readFileSync, mkdirSync, chmodSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';
const root=resolve(process.env.XDG_CONFIG_HOME || join(homedir(),'.config'),'exops','chatgpt');
const sdk=resolve(process.env.XDG_DATA_HOME || join(homedir(),'.local/share'),'exops','siwc-devkit','packages','local','dist','index.js');
const modelFile=join(root,'model.txt');
const usage='https://chatgpt.com/settings/usage';
const attributes=['application','exops-chatgpt','installation',createHash('sha256').update(root).digest('hex')];
let key;
function secret(args,input) {
  const r=spawnSync('secret-tool',args,{input,encoding:'utf8',timeout:30000,maxBuffer:65536});
  return r.status===0 ? r.stdout.trim() : null;
}
function getKey(create=false) {
  if(key) return key;
  let hex=secret(['lookup',...attributes]);
  if(!hex && create && !existsSync(join(root,'chatgpt-auth.json'))) {
    const fresh=randomBytes(32).toString('hex');
    const saved=secret(['store','--label=EXOPS ChatGPT encryption key',...attributes],fresh);
    if(saved===null) throw Object.assign(new Error('Keyring unavailable'),{code:'keyring_unavailable'});
    hex=secret(['lookup',...attributes]);
  }
  if(!hex || !/^[0-9a-f]{64}$/.test(hex)) throw Object.assign(new Error('Keyring unavailable'),{code:'keyring_unavailable'});
  key=Buffer.from(hex,'hex'); return key;
}
const encryption={id:'exops-secret-service-aes256gcm-v1',isAvailable(){try{getKey(false);return true;}catch{return false;}},
 encrypt(plaintext){const iv=randomBytes(12),c=createCipheriv('aes-256-gcm',getKey(),iv);const ciphertext=Buffer.concat([c.update(plaintext,'utf8'),c.final()]);return Buffer.concat([iv,c.getAuthTag(),ciphertext]);},
 decrypt(bytes){const b=Buffer.from(bytes);if(b.length<28)throw new Error('Bad ciphertext');const c=createDecipheriv('aes-256-gcm',getKey(),b.subarray(0,12));c.setAuthTag(b.subarray(12,28));return Buffer.concat([c.update(b.subarray(28)),c.final()]).toString('utf8');}};
const fail=code=>{throw Object.assign(new Error(code),{code});};
function print(o){process.stdout.write(JSON.stringify(o)+'\n');}
try {
  const cmd=process.argv[2];
  if(!['login','status','models','model','logout','ask','check'].includes(cmd))fail('unknown_command');
  if(!existsSync(sdk))fail('sdk_not_installed');
  mkdirSync(root,{recursive:true,mode:0o700});chmodSync(root,0o700);
  getKey(cmd==='login');
  const {createChatGPT}=await import(pathToFileURL(sdk).href);
  const chatgpt=createChatGPT({appName:'EXOPS Executive Dispatch',appId:'exops-chatgpt',redirectPort:0,storageDir:root,sendHostId:true,credentialEncryption:encryption,
    openBrowser(url){return new Promise((ok,no)=>{const child=spawn('xdg-open',[url],{stdio:'ignore'});child.once('error',no);child.once('exit',code=>code===0?ok():no(new Error('Browser failed')));});}});
  if(cmd==='login'){const s=await chatgpt.signIn(); print({status:s.status,sharing:s.sharing,account:s.identity?.email,usage});}
  else if(cmd==='logout'){await chatgpt.disconnect();print({status:'disconnected',usage});}
  else if(cmd==='status'){const s=await chatgpt.getSession();print({status:s.status,sharing:s.sharing,account:s.identity?.email,error:s.error?.code,usage});}
  else {
    const session=await chatgpt.getSession();if(!session.sharing)fail(session.error?.code||'sharing_not_enabled');
    const models=await chatgpt.listModels({signal:AbortSignal.timeout(25000)});
    if(!models.length)fail('no_models');
    const saved=existsSync(modelFile)?readFileSync(modelFile,'utf8').trim():'';
    const selected=saved || models[0].slug;
    if(cmd==='models'){print({models,selected,usage});}
    else if(cmd==='model'){const slug=process.argv[3];if(!models.some(m=>m.slug===slug))fail('model_not_available');writeFileSync(modelFile,slug+'\n',{mode:0o600});chmodSync(modelFile,0o600);print({selected:slug});}
    else {
      if(!models.some(m=>m.slug===selected))fail('model_not_available');
      const data=cmd==='check'?{instructions:'Return exactly EXOPS AI ONLINE.',input:'Connection test.'}:JSON.parse(readFileSync(0,'utf8'));
      if(typeof data.input!=='string'||typeof data.instructions!=='string'||data.input.length>30000||data.instructions.length>6000)fail('invalid_input');
      const result=await chatgpt.streamResponse({model:selected,input:data.input,instructions:data.instructions,signal:AbortSignal.timeout(45000)});
      if(typeof result.text!=='string'||!result.text.trim())fail('empty_response');
      print({text:result.text,model:selected,usage});
    }
  }
} catch(e) {
  // Never print raw exceptions, URLs, tokens, request bodies, or browser callback details.
  const code=typeof e?.code==='string'&&/^[a-zA-Z0-9_-]{1,100}$/.test(e.code)?e.code:'bridge_failure';
  print({error:code,usage});process.exitCode=1;
}
