#!/usr/bin/env python3
"""Launch the local EXOPS dashboard or forward commands to the CLI."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

APP_DIR = Path(os.environ.get('EXOPS_APP_DIR', '/usr/share/exops'))
URL = 'http://127.0.0.1:8765/'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def running():
    try:
        with OPENER.open(URL + 'api/state', timeout=1) as r:
            if not r.headers.get('Server', '').startswith('EXOPS'):
                raise RuntimeError('Port 8765 is already used by another application.')
            data = json.load(r)
            if not isinstance(data, dict) or not {'version', 'sim', 'config'}.issubset(data):
                raise RuntimeError('Port 8765 did not return a valid EXOPS response.')
            return True
    except urllib.error.HTTPError as exc:
        raise RuntimeError('Port 8765 is already used by another application.') from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return False
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError('Port 8765 did not return a valid EXOPS response.') from exc

def launch():
    cache = Path(os.environ.get('XDG_CACHE_HOME', Path.home()/'.cache'))/'exops'
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    lockpath = cache/'launcher.lock'
    fd = os.open(lockpath, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    with os.fdopen(fd, 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not running():
            logpath = cache/'web-server.log'
            fd = os.open(logpath, os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, 'O_NOFOLLOW', 0), 0o600)
            with os.fdopen(fd, 'a') as log:
                process = subprocess.Popen([sys.executable, '-u', str(APP_DIR/'exops.py'), 'web'], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
            deadline = time.monotonic()+12
            while time.monotonic()<deadline:
                if running(): break
                if process.poll() is not None: raise RuntimeError('EXOPS could not start. Check '+str(logpath))
                time.sleep(.25)
            else: raise RuntimeError('EXOPS did not become ready. Check '+str(logpath))
        fcntl.flock(lock, fcntl.LOCK_UN)
    opener = shutil.which('xdg-open')
    if not opener: raise RuntimeError('Cannot find xdg-open. Open '+URL+' manually.')
    subprocess.Popen([opener, URL], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

def main():
    if len(sys.argv)>1:
        os.execv(sys.executable, [sys.executable, str(APP_DIR/'exops.py'), *sys.argv[1:]])
    try:
        launch()
    except (RuntimeError, OSError) as exc:
        message=str(exc)
        print('EXOPS: '+message, file=sys.stderr)
        zenity=shutil.which('zenity')
        if zenity and (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            subprocess.run([zenity, '--error', '--title=EXOPS', '--text='+message], check=False)
        return 1
    return 0

if __name__=='__main__':
    sys.exit(main())
