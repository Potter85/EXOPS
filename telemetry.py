"""Read-only simulator and MTBF adapter. No hidden failure state is exposed."""
import base64, math, re, time
from pathlib import Path

EXTRA = {
 'uuid':'CL650/afm/cur/uuid','registration':'CL650/afm/cur/reg','msn':'CL650/afm/cur/msn',
 'heading_deg':'sim/flightmodel/position/true_psi','replay':'sim/time/is_in_replay'}

# These four words from controller 1 were compared with the user's CL650
# EICAS in one observation. Values are still an experimental indication;
# ARINC status/validity flags are not yet independently verified.
FUEL_FIELDS=('FQTY_MN_L','FQTY_MN_R','FQTY_AUX','FQTY_TAIL')
FUEL_REFS={'CL_FUEL_MARKER':'CL650/fuel/tank/mass'}
for bus_key,bus in (('FSCU','FSCU-1'),('LDCU','L-DCU-2')):
    for field in FUEL_FIELDS:
        FUEL_REFS[bus_key+'_'+field]=f'abus/CL650/ARINC429/{bus}/words/FSCU/0/{field}'

def fuel_choice(get,available,generic):
    """Never substitute the generic total when CL650 indication is missing."""
    is_cl650=any(key in available for key in FUEL_REFS)
    if not is_cl650:
        value=finite(generic)
        return {'fuel_kg':value if value is not None and value>=0 else None,'fuel_source':'XPLANE_GENERIC'}
    for bus in ('FSCU','LDCU'):
        keys=[bus+'_'+name for name in FUEL_FIELDS]
        if not all(key in available for key in keys): continue
        values=[finite(get(key)) for key in keys]
        if any(v is None or v<0 or v>12000 for v in values): continue
        total=sum(values)
        # All zero may mean the FSCU is not powered or valid; do not guess.
        if 0<total<=12000:
            return {'fuel_kg':total,'fuel_source':'CL650_FSCU1' if bus=='FSCU' else 'CL650_LDCU_FSCU1'}
    return {'fuel_kg':None,'fuel_source':'CL650_FSCU_UNAVAILABLE'}

# Units verified against the user's CL650 cruise probe and EICAS.
ENGINE_FIELDS = {'N1':('n1_percent',1,0),'N2':('n2_percent',1,0),
 'ITT':('itt_c',1,-273.15),'OILP':('oil_psi',1/6894.757293,0),
 'OILT':('oil_c',1,-273.15),'FF':('fuel_flow_kg_h',1,0)}
CABIN_FIELDS = {'CABIN_ALT':('cabin_alt_ft',1/0.3048,0),
 'CABIN_DIFF_P':('cabin_diff_psi',1/6894.757293,0),
 'CABIN_RATE':('cabin_rate_fpm',60/0.3048,0)}
SYSTEM_REFS = {}
for side in (0,1):
    for bus in ('L','R'):
        for field in ENGINE_FIELDS:
            SYSTEM_REFS[f'{bus}_ENG_{side}_{field}']=f'abus/CL650/ARINC429/{bus}-DCU-2/words/ENG/{side}/{field}'
for bus,side in (('L',0),('R',1)):
    for field in CABIN_FIELDS:
        SYSTEM_REFS[f'{bus}_{field}']=f'abus/CL650/ARINC429/{bus}-CPAM-1/words/CPAM/{side}/{field}'

def systems(get):
    """Only verified units; no generic fallback, no hidden failure or writes.
    A zero is a reading, not evidence of missing data. ARINC validity flags
    have not been independently verified; source labels identify transport only.
    """
    result={}; sources={}
    def select(left,right,scale,offset):
        for key,bus in ((left,'L'),(right,'R')):
            value=finite(get(key))
            if value is not None:
                converted=finite(value*scale+offset)
                if converted is not None: return converted,bus
        return None,None
    for field,(name,scale,offset) in ENGINE_FIELDS.items():
        readings=[select(f'L_ENG_{i}_{field}',f'R_ENG_{i}_{field}',scale,offset) for i in (0,1)]
        result[name]=[v for v,b in readings]; sources[name]=[b+'-DCU-2' if b else None for v,b in readings]
    for field,(name,scale,offset) in CABIN_FIELDS.items():
        value,bus=select('L_'+field,'R_'+field,scale,offset)
        result[name]=value; sources[name]=bus+'-CPAM-1' if bus else None
    result['system_sources']=sources
    return result

def finite(v):
    return v if type(v) in (int,float) and math.isfinite(v) else None

def decode(v,kind):
    if kind=='data':
        try: return base64.b64decode(v,validate=True).split(b'\0',1)[0].decode('ascii').strip() or None
        except (ValueError,TypeError,UnicodeError): return None
    if kind in ('float_array','int_array') and isinstance(v,list): return [finite(i) for i in v[:16]]
    return finite(v)

class Reader:
    def __init__(self, full=False): self.refs={}; self.base=None; self.expires=0; self.full=full
    def sample(self):
        import exops as e
        try:
            if time.monotonic()>=self.expires or not self.base:
                caps=e.json_request(e.XP+'/api/capabilities',timeout=2,local=True)
                v=next((v for v in ('v3','v2','v1') if v in caps.get('api',{}).get('versions',[])),None)
                if not v: raise e.Error('Unsupported X-Plane API')
                self.base=e.XP+'/api/'+v+'/datarefs'
                allrefs=e.json_request(self.base,timeout=5,local=True)['data']; wanted={**e.REFS,**EXTRA,**FUEL_REFS,**(SYSTEM_REFS if self.full else {k:v for k,v in SYSTEM_REFS.items() if k.endswith("_FF")})}
                lookup={r['name']:r for r in allrefs if isinstance(r,dict) and r.get('name') in wanted.values()}
                self.refs={k:lookup[n] for k,n in wanted.items() if n in lookup}; self.expires=time.monotonic()+60
            def get(k):
                r=self.refs.get(k)
                if not r: return None
                try: return decode(e.json_request(f"{self.base}/{r['id']}/value",timeout=2,local=True).get('data'),r.get('value_type'))
                except (e.Error,KeyError,TypeError,AttributeError): self.expires=0; return None
            first=get('uuid'); result={k:get(k) for k in (*e.REFS,*EXTRA) if k!='uuid'}
            result.update(fuel_choice(get,self.refs,result.get('fuel_kg')))
            if self.full: result.update(systems(get))
            else:
                flows=[]
                for i in (0,1):
                    v=get(f'L_ENG_{i}_FF')
                    if v is None: v=get(f'R_ENG_{i}_FF')
                    flows.append(v)
                result['fuel_flow_kg_h']=flows
            last=get('uuid')
            if first!=last:
                return {'connected':False,'sampled_at':e.utc()}
            if result.get('latitude') is None or result.get('longitude') is None: raise e.Error('No live position')
            result['uuid']=last if first==last else None
            result['connected']=True; result['sampled_at']=e.utc(); return result
        except (e.Error,OSError,KeyError,TypeError,AttributeError,ValueError):
            self.base=None; self.expires=0; return {'connected':False,'sampled_at':e.utc()}

def stable_read(path, newline=True):
    try:
        a=path.stat(); data=path.read_text(); b=path.stat()
        if a.st_size!=b.st_size or a.st_mtime_ns!=b.st_mtime_ns or (newline and not data.endswith('\n')): return None
        return data
    except (OSError,UnicodeError): return None

def safe_id(uuid):
    if not isinstance(uuid,str): return None
    key=re.sub(r'[^a-zA-Z0-9-]','',uuid)
    return key if 1<=len(key)<=128 and any(c!='0' and c!='-' for c in key) else None

def read_mtbf(directory,uuid):
    """Persistent airframe only. Never select by mtime or read failures.dat."""
    key=safe_id(uuid)
    if not key: return {'available':False,'reason':'Waiting for persistent airframe identity'}
    base=Path(directory)/('cl60_mtbf_af_'+key+'_')
    h=stable_read(Path(str(base)+'hours_base.dat'),newline=False); mx=stable_read(Path(str(base)+'mx.dat'))
    if not h or not mx: return {'available':False,'reason':'Matching MTBF files not available or being saved'}
    def num(v):
        try:
            n=float(v); return n if math.isfinite(n) and n>=0 else None
        except (ValueError,TypeError): return None
    lines=h.splitlines()
    if len(lines)!=32 or any(num(x) is None for x in lines): return {'available':False,'reason':'Incomplete MTBF counters'}
    entries={}; done=[]
    for line in mx.splitlines():
        p=line.split()
        if len(p)>=2: entries[p[0]]=p[1:]
        if len(p)==5 and p[0]=='done' and re.fullmatch(r'[A-Z0-9_]+',p[1]) and all(num(x) is not None for x in p[2:]):
            done.append({'task':p[1],'engine_hours_at_service':num(p[2]),'wall_time':num(p[3]),'apu_hours_at_service':num(p[4])})
    if not done or 'wall' not in entries or len(entries.get('w_env',[]))!=7 or 'w_fuelfind' not in entries: return {'available':False,'reason':'Incomplete MTBF maintenance file'}
    def at(k,i=0):
        a=entries.get(k,[]); return num(a[i]) if len(a)>i else None
    # Engineering-only hidden wear and failure lists are deliberately not returned.
    return {'available':True,'engine_hours':num(lines[0]),'calendar_hours':num(lines[1]),'electrical_hours':num(lines[3]),'engine_saved_wall':num(lines[2]),'maintenance_saved_wall':at('wall'),'apu_hours':at('apu_hours'),'landings':at('w_env',6),'completed_tasks':sorted(done,key=lambda d:d['task'])}

class Maintenance:
    def __init__(self,directory): self.directory=directory; self.last=None; self.count=0
    def sample(self,s):
        key=safe_id(s.get('uuid')) if s.get('connected') and s.get('replay')==0 else None
        self.count=self.count+1 if key and key==self.last else 1; self.last=key
        if self.count<2 or not key: return {'available':False,'reason':'Waiting for stable persistent airframe (not replay)'}
        return read_mtbf(self.directory,key)

def summary(m):
    if not m.get('available'): return 'MTBF MAINTENANCE RECORD UNAVAILABLE. VERIFY PERSISTENT AIRFRAME.'
    def f(k): return f'{m[k]:.1f}' if m.get(k) is not None else 'N/A'
    return f"MTBF SAVED RECORD. ENGINE CLOCK {f('engine_hours')} H. ELEC {f('electrical_hours')} H. APU {f('apu_hours')} H. LANDINGS {f('landings')}. NO AIRWORTHINESS RELEASE."
