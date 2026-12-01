"""Local-only dashboard. No external JS, no credentials, no arbitrary command execution."""
import contextlib, hashlib, json, os, re, secrets, signal, subprocess, sys, threading, time, urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import exops as e
import ops_watch as ow
import telemetry as t
import math
import ofp_cache

HERE=Path(__file__).resolve().parent
PORT=8765
ORIGINS={f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'}
HOSTS={f'127.0.0.1:{PORT}',f'localhost:{PORT}'}
PDF_RENDER_SLOTS=threading.BoundedSemaphore(2)

def pdf_process(args,data,timeout=20):
    """Render only local cached PDFs; no shell or extra persistent files."""
    if not PDF_RENDER_SLOTS.acquire(timeout=2): raise e.Error('PDF viewer is busy')
    try:
        try: result=subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,check=False,env={**os.environ,'LC_ALL':'C'})
        except (OSError,subprocess.TimeoutExpired) as exc: raise e.Error('PDF renderer unavailable') from exc
        if result.returncode or len(result.stdout)>20_000_000: raise e.Error('Could not render PDF')
        return result.stdout
    finally: PDF_RENDER_SLOTS.release()

def pdf_page_count(data):
    info=pdf_process(['pdfinfo','-'],data)
    match=re.search(rb'^Pages:\s*(\d+)\s*$',info,re.M)
    count=int(match[1]) if match else 0
    if not 1<=count<=500: raise e.Error('PDF page count unavailable')
    return count

def pdf_page_image(data,page):
    if type(page) is not int or not 1<=page<=500: raise e.Error('Invalid page')
    image=pdf_process(['pdftoppm','-f',str(page),'-l',str(page),'-scale-to','1800','-singlefile','-png'],data)
    if not image.startswith(b'\x89PNG\r\n\x1a\n'): raise e.Error('PDF page unavailable')
    return image

def procedures(plan):
    def get(*keys):
        v=e.field(plan or {},*keys)
        if not isinstance(v,str) or not v.strip() or v.strip().upper() in ('N/A','NONE','-'): return None
        return v.strip()[:150]
    return {'origin':get('origin','icao_code'),'departure_runway':get('origin','plan_rwy'),
            'sid':get('general','sid_ident'),'sid_transition':get('general','sid_trans'),
            'destination':get('destination','icao_code'),'arrival_runway':get('destination','plan_rwy'),
            'star':get('general','star_ident'),'star_transition':get('general','star_trans'),
            'approach':None,'route':get('general','route'),'airac':get('params','airac')}

def fuel_uplift(plan, snapshot):
    """OFP ramp mass in kg, simulator FOB in kg; calculate only while on ground."""
    unit=str(e.field(plan or {},'params','units') or '').strip().upper()
    raw=e.field(plan or {},'fuel','plan_ramp')
    try:
        if isinstance(raw,bool) or raw is None: raise ValueError
        target=float(raw)
        if not math.isfinite(target) or target<=0 or target>10000000: raise ValueError
        if unit in ('LBS','LB'): target*=0.45359237
        elif unit not in ('KGS','KG'): raise ValueError
    except (ValueError, TypeError, OverflowError):
        return {'status':'NO_OFP'}
    fob=(snapshot or {}).get('fuel_kg')
    if not (snapshot or {}).get('connected') or type(fob) not in (int,float) or not math.isfinite(fob) or fob<0:
        return {'status':'NO_FOB','target_kg':target}
    if (snapshot or {}).get('on_ground')!=1:
        return {'status':'NOT_GROUND','target_kg':target,'fob_kg':fob}
    return {'status':'READY','target_kg':target,'fob_kg':fob,'uplift_kg':max(0,target-fob),'excess_kg':max(0,fob-target)}

class Operations:
    def __init__(self, xplane=None):
        self.lock=threading.RLock(); self.token=secrets.token_urlsafe(32); self.child=None; self.logs=deque(maxlen=80)
        self.reader=t.Reader()
        self.snapshot={'connected':False}; self.closing=threading.Event(); self.sample_time=0
    def run_sampler(self):
        while not self.closing.is_set():
            s=self.reader.sample()
            with self.lock: self.snapshot=s; self.sample_time=time.monotonic()
            self.closing.wait(5 if s.get('connected') else 10)
    def running(self): return self.child is not None and self.child.poll() is None
    def start(self,opts):
        if not isinstance(opts,dict) or opts.get('consent') is not True: raise e.Error('Confirm your own ACARS station and aircraft address.')
        if not all(type(opts.get(k,False)) is bool for k in ('ai','atc','atis','import')): raise e.Error('Invalid options')
        if opts.get('ai') and opts.get('aiConsent') is not True: raise e.Error('Explicit ChatGPT sharing consent required.')
        with self.lock:
            if self.running(): raise e.Error('Operations already running.')
            e.load_config()
            if not e.read_hoppie_token(): raise e.Error('Run exops set-hoppie (or ./exops set-hoppie from a source checkout) first.')
            args=[sys.executable,'-u',str(HERE/'exops.py'),'live','--web-consent']
            for k,flag in [('ai','--ai'),('atc','--atc-watch'),('atis','--atis-watch'),('import','--import-ofp')]:
                if opts.get(k): args.append(flag)
            self.logs.clear(); self.logs.append('Starting dispatcher…')
            self.child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1,start_new_session=True)
            threading.Thread(target=self.drain,args=(self.child,),daemon=True).start()
    def drain(self,child):
        for line in child.stdout:
            with self.lock:
                if child is self.child: self.logs.append(line.rstrip()[:900])
        child.wait()
        with self.lock:
            if child is self.child: self.logs.append(f'Dispatcher exited ({child.returncode}).')
    def stop(self):
        with self.lock:
            if not self.running(): return
            child=self.child
            os.killpg(child.pid,signal.SIGINT)
        try: child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError): os.killpg(child.pid,signal.SIGTERM)
            try: child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError): os.killpg(child.pid,signal.SIGKILL)
                child.wait(timeout=2)
    def state(self):
        with self.lock:
            s=dict(self.snapshot); running=self.running(); logs=list(self.logs); pid=self.child.pid if running else None
            if time.monotonic()-self.sample_time>35: s={'connected':False}
        watch={}
        if running:
            try:
                w=json.loads((e.DATA/'web-watch.json').read_text())
                age=ow.stamp_age(w.get('at'))
                if w.get('pid')==pid and age is not None and -5<=age<200: watch=w
            except (OSError,ValueError,TypeError): pass
        try:
            c=e.load_config(); config={'station':c['station'],'aircraft':c['aircraft'],'configured':True,'hoppie_saved':bool(e.read_hoppie_token())}
        except e.Error: config={'configured':False}
        with contextlib.closing(e.Store().db) as db:
            row=db.execute('SELECT body,imported FROM plan WHERE id=1').fetchone(); p=json.loads(row[0]) if row else None
            plan={'summary':e.plan_summary(p),'points':ow.route_points(p),'imported':row[1] if row else None}
            if p: plan.update({'origin':e.value(p,'origin','icao_code'),'destination':e.value(p,'destination','icao_code'),'flight':e.planned_callsign(p),'pax':e.value(p,'weights','pax_count')})
            if p:
                rev=ofp_cache.revision(row[0],row[1]); ready=ofp_cache.available(rev)
                plan.update({'procedures':procedures(p),'pdf_revision':rev if ready else None,'pdf_status':'READY' if ready else 'UNAVAILABLE'})
            messages=db.execute('SELECT at,direction,callsign,body,status FROM messages ORDER BY id DESC LIMIT 50').fetchall()
        return {'version':e.VERSION,'sim':s,'running':running,'watch':watch,'config':config,'plan':plan,'fuel_uplift':fuel_uplift(p,s),'messages':messages,'logs':logs}


class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,addr,ops): self.ops=ops; super().__init__(addr,Handler)

class Handler(BaseHTTPRequestHandler):
    server_version='EXOPS'; sys_version=''
    def log_message(self,*a): pass
    def respond(self,status,body,content='application/json',pdf=False):
        if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',content); self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','SAMEORIGIN' if pdf else 'DENY')
        self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors "+("'self'" if pdf else "'none'")+"; base-uri 'none'; form-action 'self'")
        self.end_headers(); self.wfile.write(body)
    def permitted(self, public_navigation=False):
        # The static landing page contains no private state or session token.
        # Allow a top-level browser navigation from an external link, not API calls.
        navigation = (public_navigation and self.headers.get('Sec-Fetch-Mode') == 'navigate'
                      and self.headers.get('Sec-Fetch-Dest') == 'document')
        if self.headers.get('Host') not in HOSTS or self.headers.get('Origin') not in (None,*ORIGINS) or (self.headers.get('Sec-Fetch-Site')=='cross-site' and not navigation):
            self.respond(403,{'error':'Local origin required'}); return False
        return True
    def do_GET(self):
        path=urlsplit(self.path).path
        if not self.permitted(public_navigation=(path=='/')): return
        static={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
        if path in static:
            name,kind=static[path]; self.respond(200,(HERE/'web'/name).read_bytes(),kind)
        elif path=='/api/state':
            try: self.respond(200,self.server.ops.state())
            except (OSError,ValueError,e.Error): self.respond(503,{'error':'Local state unavailable'})
        elif path=='/api/session': self.respond(200,{'token':self.server.ops.token})
        elif path in ('/api/ofp.pdf','/api/ofp-info','/api/ofp-page.png'):
            try:
                qs=parse_qs(urlsplit(self.path).query)
                with contextlib.closing(e.Store().db) as db: row=db.execute('SELECT body,imported FROM plan WHERE id=1').fetchone()
                if not row or qs.get('revision')!=[ofp_cache.revision(row[0],row[1])]: self.respond(404,{'error':'OFP changed or unavailable'}); return
                data=ofp_cache.read(qs['revision'][0])
                if data is None: self.respond(404,{'error':'Temporary PDF unavailable; import the OFP again'}); return
                with contextlib.closing(e.Store().db) as db: current=db.execute('SELECT body,imported FROM plan WHERE id=1').fetchone()
                if current!=row: self.respond(404,{'error':'OFP changed during download'}); return
                if path=='/api/ofp-info':
                    body={'pages':pdf_page_count(data)}; content='application/json'
                elif path=='/api/ofp-page.png':
                    pages=qs.get('page',[])
                    if len(pages)!=1 or not re.fullmatch(r'[1-9][0-9]{0,2}',pages[0]): self.respond(400,{'error':'Invalid page'}); return
                    body=pdf_page_image(data,int(pages[0])); content='image/png'
                else: body=data; content='application/pdf'
                with contextlib.closing(e.Store().db) as db: current=db.execute('SELECT body,imported FROM plan WHERE id=1').fetchone()
                if current!=row: self.respond(404,{'error':'OFP changed during rendering'}); return
                self.respond(200,body,content,pdf=(path=='/api/ofp.pdf'))
            except (OSError, ValueError, e.Error): self.respond(502,{'error':'Unable to retrieve SimBrief PDF'})
        else: self.respond(404,{'error':'Not found'})
    def do_POST(self):
        if not self.permitted(): return
        if not secrets.compare_digest(self.headers.get('X-EXOPS-Token',''),self.server.ops.token): self.respond(403,{'error':'Invalid session token'}); return
        if self.headers.get('Content-Type','').split(';')[0]!='application/json': self.respond(415,{'error':'JSON required'}); return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4096: raise ValueError()
            opts=json.loads(self.rfile.read(size)); path=urlsplit(self.path).path
            if not isinstance(opts,dict): raise ValueError()
            if path=='/api/start': self.server.ops.start(opts)
            elif path=='/api/stop': self.server.ops.stop()
            else: self.respond(404,{'error':'Not found'}); return
            self.respond(200,{'ok':True})
        except e.Error as err: self.respond(400,{'error':str(err)})
        except (OSError,ValueError,TypeError): self.respond(400,{'error':'Request failed or invalid JSON'})

def serve():
    ops=Operations(); server=Server(('127.0.0.1',PORT),ops)
    threading.Thread(target=ops.run_sampler,daemon=True).start()
    print(f'EXOPS Operations Center: http://127.0.0.1:{PORT} (local only). Ctrl+C to stop.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: ops.closing.set(); ops.stop(); server.server_close()
