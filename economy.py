"""Manual simulated EUR accrual ledger. No automatic billing or aircraft writes."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
import exops as e

def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS economic_entries (reference TEXT PRIMARY KEY, at TEXT NOT NULL, description TEXT NOT NULL, revenue INTEGER NOT NULL, fuel INTEGER NOT NULL, maintenance INTEGER NOT NULL, other INTEGER NOT NULL)')

def amount(value,limit='100000000'):
    try:
        v=Decimal(str(value))
        if not v.is_finite() or v<0 or v>Decimal(limit): raise ValueError
        return v
    except (InvalidOperation,ValueError,TypeError): raise e.Error('Enter valid non-negative amounts.') from None

def cents(v): return int((v*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

def record(db,o):
    reference=str(o.get('reference','')).strip().upper()
    desc=str(o.get('description','')).strip()
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9 _./-]{0,79}',reference) or not 1<=len(desc)<=160: raise e.Error('Unique reference and description required.')
    rev=cents(amount(o.get('revenue',0)))
    fuel=cents(amount(o.get('fuel_kg',0),'100000')*amount(o.get('fuel_price',0),'100'))
    mx=cents(amount(o.get('maintenance',0))); other=cents(amount(o.get('other',0)))
    with db:
        schema(db)
        if rev==fuel==mx==other==0: raise e.Error('Enter at least one non-zero amount.')
        cur=db.execute('INSERT OR IGNORE INTO economic_entries VALUES (?,?,?,?,?,?,?)',(reference,e.utc(),desc,rev,fuel,mx,other))
        if cur.rowcount!=1: raise e.Error('Reference already recorded; use a unique flight or maintenance reference.')

def read(db):
    schema(db)
    totals=db.execute('SELECT COALESCE(SUM(revenue),0),COALESCE(SUM(fuel),0),COALESCE(SUM(maintenance),0),COALESCE(SUM(other),0) FROM economic_entries').fetchone()
    rows=db.execute('SELECT reference,at,description,revenue,fuel,maintenance,other FROM economic_entries ORDER BY rowid DESC LIMIT 50').fetchall()
    return {'revenue':totals[0]/100,'fuel':totals[1]/100,'maintenance':totals[2]/100,'other':totals[3]/100,'margin':(totals[0]-sum(totals[1:]))/100,'rows':rows}
