"""Local, conservative temperature source selection (no external requests)."""
from math import radians, sin, cos, asin, sqrt
from .telemetry import numeric

def distance_km(a,b):
    try:
        x,y,u,v=map(float,(a[0],a[1],b[0],b[1]))
        if not (-90<=x<=90 and -90<=u<=90 and -180<=y<=180 and -180<=v<=180): return None
        h=sin(radians(u-x)/2)**2+cos(radians(x))*cos(radians(u))*sin(radians(v-y)/2)**2
        return 12742*asin(sqrt(min(1,max(0,h))))
    except (TypeError,ValueError,IndexError): return None

def celsius(value,unit='°C'):
    n=numeric(value)
    if n is None:return None
    if unit in ('°F','F'): n=(n-32)*5/9
    elif unit not in ('°C','C'): return None
    return round(n,2) if -60<=n<=65 else None

def choose(raw, mg_valid, parked, alternatives, mode='auto', threshold=3):
    alt=next(((key,v) for key,v in alternatives if v is not None), (None,None))
    key,v=alt
    if mode=='alternate' and v is not None: return v,key,'preferred_alternative'
    if mode!='mg' and v is not None and (not mg_valid or (parked and abs(raw-v)>threshold)):
        return v,key,'mg_unverified' if not mg_valid else 'parked_disagreement'
    if mg_valid:return raw,'mg','mg_valid'
    return None,None,'no_valid_source'
