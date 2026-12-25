"""Read-only simulated flight following; no Hoppie or AI calls here."""
import datetime as dt
import math
import os
import re
import time
from pathlib import Path

VATSIM='https://data.vatsim.net/v3/vatsim-data.json'
VATSPY='https://raw.githubusercontent.com/vatsimnetwork/vatspy-data-project/master/'
AWC='https://aviationweather.gov/api/data/'
DATIS='https://datis.clowd.io/api/'


def icao(x):
    x=str(x or '').upper(); return x if re.fullmatch(r'[A-Z]{4}',x) else None

def point(obj):
    if not isinstance(obj,dict): return None
    try:
        lat=float(obj.get('pos_lat',obj.get('latitude'))); lon=float(obj.get('pos_long',obj.get('longitude')))
        if -90<=lat<=90 and -180<=lon<=180: return lat,lon
    except (TypeError,ValueError): pass
    return None

def wrap(lon): return (lon+180)%360-180

def distance(a,b):
    x,y=map(math.radians,(a[0],b[0])); dl=math.radians(wrap(b[1]-a[1])); h=math.sin((y-x)/2)**2+math.cos(x)*math.cos(y)*math.sin(dl/2)**2
    return 3440.065*2*math.asin(min(1,math.sqrt(max(0,h))))

def interp(a,b,t):
    # Great-circle interpolation, including across the antimeridian.
    def vec(p):
        x,y=map(math.radians,p); return (math.cos(x)*math.cos(y),math.cos(x)*math.sin(y),math.sin(x))
    va,vb=vec(a),vec(b); angle=math.acos(max(-1,min(1,sum(x*y for x,y in zip(va,vb)))))
    if angle<1e-8: return a
    if abs(math.sin(angle))<1e-8: return (a[0]+(b[0]-a[0])*t,wrap(a[1]+wrap(b[1]-a[1])*t))
    v=[(math.sin((1-t)*angle)*x+math.sin(t*angle)*y)/math.sin(angle) for x,y in zip(va,vb)]
    return math.degrees(math.atan2(v[2],math.hypot(v[0],v[1]))),math.degrees(math.atan2(v[1],v[0]))

def route_points(plan):
    nav=plan.get('navlog',[]) if plan else []
    if isinstance(nav,dict): nav=nav.get('fix',[])
    if not isinstance(nav,list): nav=[]
    items=[plan.get('origin',{}),*nav,plan.get('destination',{})] if plan else []
    pts=[]
    for x in items:
        p=point(x)
        if p and (not pts or distance(pts[-1],p)>.01): pts.append(p)
    return pts

def route_samples(plan):
    pts=route_points(plan); out=[]; total=0
    if not pts: return []
    out=[(0,pts[0])]
    for a,b in zip(pts,pts[1:]):
        d=distance(a,b); n=max(1,math.ceil(d/8))
        out.extend((total+d*i/n,interp(a,b,i/n)) for i in range(1,n+1)); total+=d
    return out

def remaining_samples(plan,position):
    pts=route_samples(plan)
    if not pts or position is None: return []
    idx=min(range(len(pts)),key=lambda i:distance(position,pts[i][1]))
    if distance(position,pts[idx][1])>100: return [] # do not assume reroute
    start=pts[idx][0]; return [(0,position)]+[(max(0,d-start),p) for d,p in pts[idx:]]

def clean(text): return ' '.join(str(text or '').split())

def stamp_age(value):
    try:
        t=dt.datetime.fromisoformat(str(value).replace('Z','+00:00'))
        if t.tzinfo is None: return None
        return (dt.datetime.now(dt.timezone.utc)-t).total_seconds()
    except (ValueError,TypeError): return None

def fresh(row,limit=240):
    age=stamp_age(row.get('last_updated')); return age is None or -120<=age<=limit

def text_lines(row):
    x=row.get('text_atis'); return ' '.join(str(i) for i in x) if isinstance(x,list) else str(x or '')

def cpdlc(row):
    # Extract only explicit declarations, never infer from station callsign or PDC alone.
    text=text_lines(row).upper()
    if re.search(r'\b(?:NO|NOT|WITHOUT)\s+(?:ACTIVE\s+)?CPDLC\b|\bCPDLC\s+(?:IS\s+)?(?:OFFLINE|UNAVAILABLE|NOT AVAILABLE|INOP|NOT SUPPORTED|DISABLED)\b',text): return None
    if re.search(r'\bCPDLC[^.]{0,80}\bOR\b',text): return None
    codes=[]
    for pat in (r'\bCPDLC(?:\s+(?:LOGON|LOG\s*ON|CODE|ADDRESS|ID|AVAILABLE|ON|AT|TO|VIA|IS)){0,4}\s*[:=\-/]?\s*([A-Z][A-Z0-9]{3,6})\b',r'\b(?:LOGON|LOG\s*ON)\s*(?:FOR\s+CPDLC\s+)?(?:TO\s+)?[:=\-/]?\s*([A-Z][A-Z0-9]{3,6})\b'):
        if 'CPDLC' not in text: continue
        for m in re.finditer(pat,text):
            c=m[1]
            if c not in {'LOGON','CODE','ADDRESS','AVAIL','HOPPIE','ACTIVE','ONLINE','NOTAM','VOICE','ENABLED','SERVICE','ONLY','PLEASE','CONTACT','SUPPORT','DATALINK','CPDLC','UNABLE','USING','AFTER','BEFORE'} and (len(c)==4 or any(ch.isdigit() for ch in c)) and c not in {'NONE','AUTO','DATA','THIS','WITH','FROM','INOP','WHEN','HERE','FANS','INFO','NEXT','CALL','WILL','OPEN','BOTH','SEND','TEST','TRUE','YES','NOT','CODE'}: codes.append(c)
    return codes[0] if codes and len(set(codes))==1 else None

def atis_from_vatsim(feed,airport,kind):
    rank={'DEP':['D','DEP'],'ARR':['A','ARR']}[kind]; candidates=[]
    for row in feed.get('atis',[]):
        if not isinstance(row,dict) or not fresh(row): continue
        cs=str(row.get('callsign','')).upper(); m=re.fullmatch(re.escape(airport)+r'(?:_([A-Z]+))?_ATIS',cs)
        text=clean(text_lines(row))
        if not m or not text: continue
        typ=m[1]; score=2 if typ in rank else 1 if typ is None else 0
        if score: candidates.append((score,str(row.get('last_updated','')),row,text))
    if not candidates: return None
    _,_,r,text=max(candidates,key=lambda x:(x[0],x[1])); code=clean(r.get('atis_code'))
    return {'source':'VATSIM','code':code,'text':text,'frequency':clean(r.get('frequency')),'kind':kind,'airport':airport}

def real_atis(rows,airport,kind):
    if not isinstance(rows,list): return None
    candidates=[]
    for r in rows:
        if not isinstance(r,dict) or str(r.get('airport','')).upper()!=airport: continue
        typ=str(r.get('type','')).lower(); text=clean(r.get('datis'))
        if not text: continue
        score=2 if typ in ({'dep','departure'} if kind=='DEP' else {'arr','arrival'}) else 1 if typ in {'combined','both'} else 0
        if score: candidates.append((score,r,text))
    if not candidates: return None
    _,r,text=max(candidates,key=lambda x:x[0])
    # D-ATIS contains UTC time; reject if no timestamp or over 2 hours old.
    m=re.search(r'\b([0-2][0-9])([0-5][0-9])Z\b',text.upper())
    if not m or int(m[1])>23: return None
    now=dt.datetime.now(dt.timezone.utc); age=(now.hour*60+now.minute-int(m[1])*60-int(m[2]))%1440
    if age>120: return None
    return {'source':'REAL US D-ATIS VIA CLOWD','code':clean(r.get('code')),'text':text,'frequency':'','kind':kind,'airport':airport}

def atis_report(a):
    if not a: return ''
    return f"{a['airport']} {a['kind']} ATIS. SOURCE {a['source']}."+(f" INFO {a['code']}." if a['code'] else '')+(f" FREQ {a['frequency']}." if a['frequency'] else '')+' '+a['text']

def fir_mapping(data):
    section=''; out={}; airports={}
    for line in data.splitlines():
        line=line.strip()
        if line.startswith('['): section=line; continue
        if not line or line.startswith(';'): continue
        v=line.split('|')
        if section=='[FIRs]' and len(v)>=4 and v[3]:
            for k in {v[0],v[2]}-{''}: out.setdefault(k.upper(),set()).add(v[3].upper())
        if section=='[Airports]' and len(v)>=6:
            try: p=point({'latitude':v[2],'longitude':v[3]})
            except (ValueError,TypeError): p=None
            if p: airports[v[0].upper()]=p
    return out,airports

def polygons(data):
    out={}
    for f in data.get('features',[]):
        try:
            k=str(f['properties']['id']).upper(); g=f['geometry']; arr=g['coordinates']; arr=[arr] if g['type']=='Polygon' else arr if g['type']=='MultiPolygon' else []
            for poly in arr:
                if not poly: continue
                rings=[]
                for ring in poly:
                    # Exclude invalid projections, unwrap each ring along its edges.
                    xy=[]
                    for lon,lat,*_ in ring:
                        lon=float(lon); lat=float(lat)
                        if not (-180<=lon<=180 and -90<=lat<=90): raise ValueError()
                        if xy: lon=xy[-1][0]+wrap(lon-xy[-1][0])
                        xy.append((lon,lat))
                    if len(xy)<4: raise ValueError()
                    rings.append(xy)
                ring=rings[0]; xs,ys=zip(*ring); out.setdefault(k,[]).append((min(xs),max(xs),min(ys),max(ys),rings))
        except (ValueError,KeyError,TypeError,IndexError): continue
    return out

def in_ring(x,y,ring):
    inside=False; x=ring[0][0]+wrap(x-ring[0][0]); prev=ring[-1]
    for cur in ring:
        a,b=prev; c,d=cur
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a: inside=not inside
        prev=cur
    return inside

def contains(poly,p):
    x=p[1]; y=p[0]; lo,hi,bot,top,rings=poly
    x=rings[0][0][0]+wrap(x-rings[0][0][0])
    return lo<=x<=hi and bot<=y<=top and in_ring(x,y,rings[0]) and not any(in_ring(x,y,r) for r in rings[1:])

def controller_rows(feed,plan,snapshot,mapping,geometry,airports):
    if not plan: return []
    pos=point(snapshot); route=remaining_samples(plan,pos)
    # A missing/unaligned OFP route must not hide a sector containing the aircraft.
    # This is a position-only estimate, never a prediction of the route ahead.
    position_only=bool(pos and not route)
    if position_only: route=[(0,pos)]
    dep=icao(plan.get('origin',{}).get('icao_code')); arr=icao(plan.get('destination',{}).get('icao_code'))
    deppt=point(plan.get('origin')) or airports.get(dep); arrpt=point(plan.get('destination')) or airports.get(arr)
    speed=float((snapshot or {}).get('groundspeed_mps') or 0)*1.943844; result=[]
    fir_hits={}
    for row in feed.get('controllers',[]):
        if not isinstance(row,dict) or not fresh(row): continue
        cs=str(row.get('callsign','')).upper(); m=re.fullmatch(r'([A-Z0-9_\-]+)_(CTR|FSS|APP|DEP|TWR|GND|DEL)',cs)
        freq=str(row.get('frequency',''))
        if not m or not re.fullmatch(r'\d{3}\.\d{2,3}',freq) or not 118<=float(freq)<137: continue
        prefix,typ=m.groups(); ap=prefix.split('_')[0]; dist=None; label=None; coverage=None
        if typ in ('CTR','FSS'):
            parts=prefix.split('_'); ids=None
            while parts and not ids:
                key='_'.join(parts); ids=mapping.get(key) or ({key} if key in geometry else None); parts.pop()
            if not ids: continue
            for fid in ids:
                if fid not in fir_hits:
                    fir_hits[fid]=next((d for d,p in route if any(contains(poly,p) for poly in geometry.get(fid,[]))),None)
            ds=[fir_hits[fid] for fid in ids if fir_hits[fid] is not None]
            if ds:
                dist=min(ds); label='FIR AREA EST'
                coverage=('POSITION ONLY · ' if position_only else '')+('VATSPY PREFIX MATCH' if key==prefix else 'PARENT AREA ESTIMATE')
        elif ap==dep and deppt and pos and distance(pos,deppt)<=60:
            dist=0; label='DEPARTURE'
        elif ap==arr and arrpt and pos:
            dist=distance(pos,arrpt); label='DESTINATION'
        if dist is None: continue
        # FIR intersection is approximate, not a handoff instruction; ETA is indicative only.
        eta=round(dist/speed*60) if speed>=60 else None
        result.append({'callsign':cs,'frequency':freq,'facility':typ,'cpdlc':cpdlc(row),'distance_nm':round(dist),'eta_min':eta,'area':label,'coverage':coverage,'logon':str(row.get('logon_time',''))})
    return sorted(result,key=lambda r:(r['distance_nm'],r['callsign']))

def atc_report(r,event=''):
    return 'VATSIM ADVISORY. '+r['callsign'].replace('_',' ')+' '+event+' FREQ '+r['frequency']+'. '+('CPDLC LOGON '+r['cpdlc']+' (PUBLISHED).' if r['cpdlc'] else 'CPDLC NOT CONFIRMED.')+f" {r['area']} {r['distance_nm']} NM."+(f" EST {r['eta_min']} MIN." if r['eta_min'] is not None else '')+' NOT ATC CLEARANCE.'

def metar_lines(raw,airport):
    """Return individual, normalized reports for exactly this ICAO."""
    if not icao(airport): return []
    reports=[]
    for line in str(raw or '').splitlines():
        line=clean(line).upper().rstrip('=').rstrip()
        m=re.fullmatch(r'(?:(?:METAR|SPECI) )?('+airport+r' \d{6}Z\b.+)',line)
        if m and not re.search(r'\b[A-Z]{4} \d{6}Z\b',m[1][12:]):
            reports.append(m[1])
    return reports

def xplane_metar(root,airport):
    """Read recent downloaded X-Plane Real Weather METARs, not synthesized sim weather."""
    folder=Path(root)/'Output'/'real weather'
    now=dt.datetime.now(dt.timezone.utc)
    candidates=[]
    try:
        paths=sorted(folder.glob('METAR*.txt'),key=lambda p:p.stat().st_mtime,reverse=True)[:8]
        for path in paths:
            try:
                if time.time()-path.stat().st_mtime>6*3600: continue
                if path.stat().st_size>32*1024*1024: continue
                for report in metar_lines(path.read_text(encoding='ascii',errors='replace'),airport):
                    stamp=report.split()[1]
                    for offset in (-1,0,1):
                        month=(now.year*12+now.month-1)+offset
                        try:
                            observed=dt.datetime(month//12,month%12+1,int(stamp[:2]),int(stamp[2:4]),int(stamp[4:6]),tzinfo=dt.timezone.utc)
                        except ValueError: continue
                        age=(now-observed).total_seconds()
                        if -900<=age<=3*3600:
                            candidates.append((observed,path.stat().st_mtime,report))
            except OSError: continue
    except OSError: return None
    return max(candidates)[2] if candidates else None

def metar_report(airport,report,source):
    return 'METAR '+source+'. '+report if report else 'METAR '+airport+' UNAVAILABLE.'

def weather_signature(report):
    """Suppress reissues with only a new observation time, remarks or source."""
    m=re.fullmatch(r'METAR (?:VATSIM|XPLANE)\. ([A-Z]{4}) \d{6}Z (.+)',report)
    if m: return ('METAR',m[1],m[2].split(' RMK ',1)[0].rstrip('= '))
    return report

class Services:
    def __init__(self,fetch_json,fetch_text,cache_dir,clock=time.monotonic,xplane_dir=None):
        self.xplane_dir=Path(xplane_dir) if xplane_dir is not None else Path(os.environ.get('EXOPS_XPLANE_DIR',Path.home()/'X-Plane 12')); self.json=fetch_json; self.text=fetch_text; self.path=Path(cache_dir); self.clock=clock; self.cache={}; self.mapping={}; self.geometry={}; self.airports={}; self.geo_attempt=-1e20; self.geo_ok=False
    def cached(self,key,ttl,fn):
        old=self.cache.get(key); now=self.clock()
        if old and now-old[0]<ttl: return old[1]
        try: data=fn()
        except Exception: data=None # bounded failure caching, never reuse stale data as current
        self.cache[key]=(now,data); return data
    def feed(self):
        def get():
            f=self.json(VATSIM,timeout=10)
            if not isinstance(f,dict) or not all(isinstance(f.get(k),list) for k in ('controllers','atis')): return None
            age=stamp_age(f.get('general',{}).get('update_timestamp'))
            return f if age is None or -120<=age<=240 else None
        return self.cached('vatsim',55,get)
    def load_geo(self,force=False):
        now=self.clock()
        if not force and (self.geo_ok or now-self.geo_attempt<300): return self.geo_ok
        self.geo_attempt=now
        try:
            self.path.mkdir(parents=True,exist_ok=True)
            import json
            a=self.path/'VATSpy.dat'; b=self.path/'Boundaries.geojson'
            def read(path,fn):
                if not force and path.exists() and time.time()-path.stat().st_mtime<7*86400: return path.read_text()
                value=fn(); tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(value); tmp.replace(path); return value
            dat=read(a,lambda:self.text(VATSPY+'VATSpy.dat',timeout=20))
            geo=json.loads(read(b,lambda:self.text(VATSPY+'Boundaries.geojson',timeout=25)))
            self.mapping,self.airports=fir_mapping(dat); self.geometry=polygons(geo); self.geo_ok=bool(self.mapping and self.geometry)
        except Exception: self.geo_ok=False
        return self.geo_ok
    def atc(self,plan,snapshot,feed=None):
        feed=self.feed() if feed is None else feed
        if feed is None: return None
        self.load_geo(); return controller_rows(feed,plan,snapshot,self.mapping,self.geometry,self.airports)
    def wx_source(self,airport,product):
        def get():
            def read(url,params):
                try:
                    raw=self.text(url,params,timeout=10).strip()
                    if not raw or raw.startswith(('<','{','[')) or not re.search(r'\b'+airport+r'\b',raw): return None
                    if product=='METAR':
                        reports=metar_lines(raw,airport)
                        return reports[-1] if reports else None
                    return clean(raw)[:1800]
                except Exception: return None
            if product=='METAR':
                r=read('https://metar.vatsim.net/'+airport,{})
                if r: return r,'VATSIM'
                r=xplane_metar(self.xplane_dir,airport)
                return (r,'XPLANE') if r else (None,'NONE')
            r=read(AWC+product.lower(),{'ids':airport,'format':'raw'})
            return (r,'AWC') if r else (None,'NONE')
        return self.cached((airport,product),300,get) or (None,'NONE')
    def wx(self,airport,product):
        return self.wx_source(airport,product)[0]
    def atis(self,airport,kind,feed=None):
        feed=self.feed() if feed is None else feed
        return atis_from_vatsim(feed or {},airport,kind)
    def report(self,airport,kind,feed=None):
        a=self.atis(airport,kind,feed)
        if a: return atis_report(a)
        metar,source=self.wx_source(airport,'METAR')
        return metar_report(airport,metar,source)

class Watch:
    """One live session. Dedupe snapshots and queue only current notifications."""
    def __init__(self,services,atc=False,atis=False):
        self.services=services; self.atc_enabled=atc; self.atis_enabled=atis; self.mission=None; self.seen_atc={}; self.current_atc=[]; self.seen_atis={}; self.pending={}; self.last_tick=-1e20; self.feed_status='PENDING'; self.route_status='PENDING'
    def reset(self,mission):
        if mission!=self.mission:
            self.mission=mission; self.seen_atc.clear(); self.current_atc=[]; self.seen_atis.clear(); self.pending.clear(); self.last_tick=-1e20; self.feed_status='PENDING'; self.route_status='PENDING'
    def enable(self,which,state):
        setattr(self,which+'_enabled',state)
        if not state:
            if which=='atc': self.current_atc=[]
            for k in list(self.pending):
                if k[0]==which: self.pending.pop(k)
        else:
            (self.seen_atc if which=='atc' else self.seen_atis).clear(); self.last_tick=-1e20
    def tick(self,plan,snapshot,mission,now=None):
        self.reset(mission)
        if not plan or not point(snapshot) or not (self.atc_enabled or self.atis_enabled):
            self.current_atc=[]
            return
        now=self.services.clock() if now is None else now
        if now-self.last_tick<55: return
        self.last_tick=now
        feed=self.services.feed()
        self.feed_status='OK' if feed is not None else 'UNAVAILABLE'
        if feed is None:
            self.current_atc=[]
            for k in list(self.pending):
                if k[0]=='atc': self.pending.pop(k)
        if self.atc_enabled and feed is not None:
            self.route_status='ALIGNED' if remaining_samples(plan,point(snapshot)) else 'POSITION_ONLY'
            rows=self.services.atc(plan,snapshot,feed); rows=rows if rows is not None else []
            self.current_atc=rows
            online={str(x.get('callsign','')).upper() for x in feed['controllers'] if isinstance(x,dict) and fresh(x)}
            relevant={r['callsign']:r for r in rows if r['distance_nm']<=100 or (r['eta_min'] is not None and r['eta_min']<=15)}
            # Silently forget departed/offline controllers; discard stale queued reports.
            # A later reconnection is a new ONLINE event, not a disconnect alert.
            for cs in list(self.seen_atc):
                if cs not in relevant or cs not in online:
                    self.pending.pop(('atc',cs),None)
                    self.seen_atc.pop(cs,None)
            for cs,r in relevant.items():
                if cs not in online: continue
                sig=(r['frequency'],r['cpdlc'],r['logon'])
                prev=self.seen_atc.get(cs)
                if prev is None or prev[0]!=sig:
                    event='ONLINE' if prev is None else 'UPDATED'
                    self.pending[('atc',cs)]=atc_report(r,event); self.seen_atc[cs]=(sig,r)
        if self.atis_enabled:
            if any(not point(plan.get(k)) for k in ('origin','destination')): self.services.load_geo()
            pos=point(snapshot); airborne=snapshot.get('on_ground')==0; speed=float(snapshot.get('groundspeed_mps') or 0)*1.943844
            for key,kind,limit in [('origin','DEP',50),('destination','ARR',150)]:
                ap=icao(plan.get(key,{}).get('icao_code')); p=point(plan.get(key)) or self.services.airports.get(ap)
                if not ap or not p: continue
                dist=distance(pos,p)
                active=dist<=limit and (kind=='ARR' or (snapshot.get('on_ground')==1 and speed<60))
                # Arrival report when within 150 NM (or 30 min at current groundspeed).
                if kind=='ARR' and airborne and speed>=60 and dist/speed*60<=30: active=True
                k=('atis',kind)
                if not active:
                    self.pending.pop(k,None); continue
                report=self.services.report(ap,kind,feed or {})
                if report.startswith('METAR ') and report.endswith(' UNAVAILABLE.'):
                    self.pending.pop(k,None); continue
                previous=self.seen_atis.get(k)
                self.seen_atis[k]=report
                if previous is None or weather_signature(previous)!=weather_signature(report):
                    self.pending[k]=report
                elif k in self.pending:
                    self.pending[k]=report
    def pop(self):
        if not self.pending: return None
        # ATIS first so a busy FIR does not starve the airport bulletin.
        key=next((k for k in self.pending if k[0]=='atis'),next(iter(self.pending)))
        return key,self.pending.pop(key)


def split_body(station,text,limit=220,max_parts=8):
    """Split at word boundaries before existing company_text truncates; reserve prefix."""
    text=re.sub(r'[^A-Z0-9 .,/+?:()=\-]', ' ', ' '.join(str(text).upper().split()))
    text=' '.join(text.split()); room=limit-len('FROM '+station+'. ')
    if len(text)<=room: return [text]
    if text.startswith(('METAR VATSIM. ','METAR XPLANE. ')):
        core=text.split(' RMK ',1)[0]
        if core!=text and len(core+' RMK OMITTED.')<=room:
            return [core+' RMK OMITTED.']
        suffix=' REPORT TRUNCATED.'
        return [core[:room-len(suffix)].rsplit(' ',1)[0]+suffix]
    room-=len('PART 8/8. '); chunks=[]
    while text and len(chunks)<max_parts:
        if len(text)<=room: chunks.append(text); text=''; break
        cut=text.rfind(' ',0,room+1)
        if cut<=0: cut=room
        chunks.append(text[:cut].strip()); text=text[cut:].strip()
    if text: chunks[-1]=chunks[-1][:room-17].rstrip()+' REPORT TRUNCATED.'
    return [f'PART {i+1}/{len(chunks)}. {part}' for i,part in enumerate(chunks)]
