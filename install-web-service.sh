#!/bin/sh
# Explicit optional installation of the user-level web server; operations stay stopped.
set -eu
cd "$(dirname "$0")"
python3 - <<'PY'
import os, sys, shutil
from pathlib import Path
p=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/'systemd/user/exops-web.service'
p.parent.mkdir(parents=True,exist_ok=True)
if p.exists():
    print('Replacing existing EXOPS web service unit:',p)
def quoted(s):
    s=str(s)
    if '\n' in s or '\r' in s: raise SystemExit('Unsupported newline in path')
    return '"'+s.replace('\\','\\\\').replace('"','\\"').replace('%','%%').replace('$','$$')+'"'
root=Path.cwd().resolve()
path=os.environ.get('PATH','/usr/local/bin:/usr/bin:/bin')
if not shutil.which('node'): print('Warning: node not found. Source NVM first if you want AI.')
unit='''[Unit]
Description=EXOPS local Operations Center
After=network.target

[Service]
Type=simple
'''+f'WorkingDirectory={quoted(root)}\nExecStart={quoted(sys.executable)} -u {quoted(root/"exops.py")} web\nEnvironment={quoted("PATH="+path)}\n'
if os.environ.get('EXOPS_XPLANE_DIR'): unit+=f'Environment={quoted("EXOPS_XPLANE_DIR="+os.environ["EXOPS_XPLANE_DIR"])}\n'
unit+='''Restart=on-failure
RestartSec=5
KillMode=control-group
KillSignal=SIGINT
TimeoutStopSec=15

[Install]
WantedBy=default.target
'''
p.write_text(unit); print('Written:',p)
PY
systemctl --user daemon-reload
systemctl --user enable --now exops-web.service
systemctl --user restart exops-web.service
printf '\nOpen http://127.0.0.1:8765 in AviTab or Firefox.\n'
