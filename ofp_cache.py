"""Private, per-boot SimBrief PDF cache. EXOPS never serves an old plan."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import urllib.request
from urllib.parse import urlsplit

MAX_BYTES=12_000_000

def revision(body, imported):
    return hashlib.sha256((str(imported)+'\n'+body).encode('utf-8')).hexdigest()[:24]

def pdf_url(plan):
    try:
        files=plan['files']; directory=files['directory']; name=files['pdf']['link']
        if not isinstance(directory,str) or not isinstance(name,str): return None
        parts=urlsplit(directory)
        if parts.scheme not in ('http','https') or parts.netloc.lower() not in ('www.simbrief.com','simbrief.com') or parts.path!='/ofp/flightplans/' or parts.query or parts.fragment: return None
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,180}\.pdf',name,re.I): return None
        return 'https://www.simbrief.com/ofp/flightplans/'+name
    except (KeyError,TypeError,ValueError): return None

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None

def download_pdf(url):
    req=urllib.request.Request(url,headers={'User-Agent':'EXOPS/0.4.7 (flight simulation)','Accept':'application/pdf'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as response:
        data=response.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES or not data.startswith(b'%PDF-'): raise ValueError('Invalid or oversized PDF')
    return data

def boot_id():
    try: boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError: return None
    return boot if re.fullmatch(r'[a-f0-9-]{36}',boot) else None

def directory():
    runtime=os.environ.get('XDG_RUNTIME_DIR','')
    if runtime:
        try:
            st=os.stat(runtime)
            if not os.path.isabs(runtime) or st.st_uid!=os.getuid() or st.st_mode & 0o077: runtime=''
        except OSError: runtime=''
    base=Path(runtime or tempfile.gettempdir())
    boot=boot_id()
    if not boot:
        # No stable per-boot identity: refuse persistence across process restarts.
        raise OSError('No boot identifier for temporary OFP')
    path=base/('exops-ofp-'+str(os.getuid())+'-'+boot)
    try: path.mkdir(mode=0o700)
    except FileExistsError: pass
    st=path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077: raise OSError('Unsafe temporary OFP directory')
    return path

def remove_current(path):
    for name in ('current.pdf','current.json'):
        try: (path/name).unlink()
        except FileNotFoundError: pass

def clear():
    path=directory(); lockfd=os.open(path/'lock',os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(lockfd,'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX); remove_current(path)

def replace(plan, rev):
    """On import, invalidate old PDF before attempting to download the new one."""
    path=directory(); lockfd=os.open(path/'lock',os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(lockfd,'r+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        remove_current(path)
        url=pdf_url(plan)
        if not url: return False
        try: data=download_pdf(url)
        except (OSError,ValueError): return False
        # temp files and metadata are only readable by the current user.
        for name, payload in [('current.pdf',data),('current.json',json.dumps({'revision':rev}).encode())]:
            fd,tmp=tempfile.mkstemp(prefix='.ofp-',dir=path)
            try:
                with os.fdopen(fd,'wb') as f: f.write(payload)
                os.replace(tmp,path/name)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
        return True

def available(rev):
    try:
        path=directory(); meta=json.loads((path/'current.json').read_text())
        return bool(re.fullmatch(r'[a-f0-9]{24}',rev or '')) and meta.get('revision')==rev and (path/'current.pdf').is_file()
    except (OSError,ValueError,TypeError): return False

def read(rev):
    try:
        path=directory(); lockfd=os.open(path/'lock',os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
        with os.fdopen(lockfd,'r+') as lock:
            fcntl.flock(lock,fcntl.LOCK_SH)
            if not available(rev): return None
            with (path/'current.pdf').open('rb') as f: data=f.read(MAX_BYTES+1)
            return data if data.startswith(b'%PDF-') and len(data)<=MAX_BYTES else None
    except OSError: return None
