"""Charge ledger: independent of the energy manager and MG network calls."""
import base64
import hashlib
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from .telemetry import numeric, parse_time
from .photos import validate_photo

KINDS = ("unknown", "home", "public", "work", "other")
METERS = ("wall_kwh", "grid_kwh", "solar_kwh", "battery_kwh", "pack_kwh")
NUMBERS = (*METERS, "soc_start_pct", "soc_end_pct", "tariff", "grid_rate",
           "solar_rate", "battery_rate", "fixed_fee", "paid_cost",
           "receipt_average_power_kw", "receipt_peak_power_kw", "receipt_duration_s")
TEXTS = {"station": 150, "operator": 100, "location": 250, "notes": 1000}
def time_string(v):
    d = parse_time(v)
    return d.astimezone(timezone.utc).isoformat() if d else None

def charge_id(car, end):
    return hashlib.sha256(f"{car}:{time_string(end)}".encode()).hexdigest()[:24]

def migrate(rows):
    for row in rows:
        row.setdefault("id", charge_id(row["car"], row["end_ts"]))
        row.setdefault("kind", "unknown")
        row.setdefault("origin", "mg")
    return rows

def number_field(v, name):
    if v in (None, ""): return None
    n = numeric(v)
    limit = 100 if name.startswith("soc_") else 1000 if name in ("receipt_average_power_kw", "receipt_peak_power_kw") else 7*86400 if name=="receipt_duration_s" else 1000000
    if isinstance(v, bool) or n is None or not 0 <= n <= limit:
        raise ValueError(f"Invalid {name}")
    return n

def validate_details(raw):
    result = {}
    for key in NUMBERS:
        if key in raw: result[key] = number_field(raw[key], key)
    for key, limit in TEXTS.items():
        if key in raw:
            if not isinstance(raw[key], str) or len(raw[key]) > limit:
                raise ValueError(f"Invalid {key}")
            result[key] = raw[key].strip()
    for key, choices in (("kind", KINDS), ("charge_type", ("unknown", "AC", "DC")),
                         ("pack_quality", ("measured", "estimated", "unknown")),
                         ("wall_quality", ("measured","estimated","unknown"))):
        if key in raw:
            if raw[key] not in choices: raise ValueError(f"Invalid {key}")
            result[key] = raw[key]
    if "currency" in raw:
        if raw["currency"] in (None,""):
            result["currency"]=None
            return result
        cur = str(raw["currency"]).upper()
        if not re.fullmatch(r"[A-Z]{3}", cur): raise ValueError("Invalid currency")
        result["currency"] = cur
    return result

def validate_times(start,end):
    a,b = time_string(start),time_string(end)
    if not b or (start and not a) or (a and parse_time(a)>=parse_time(b)):
        raise ValueError("Invalid session dates")
    if a and parse_time(b)-parse_time(a)>timedelta(days=7):
        raise ValueError("Session longer than 7 days")
    return a,b

def overlap(a,b):
    # Near-identical boundaries with real overlap, never merge just by date.
    x,y,u,v = (parse_time(z) for z in (a.get("start_ts"),a.get("end_ts"),b.get("start_ts"),b.get("end_ts")))
    return bool(x and y and u and v and max(x,u)<min(y,v)
                and abs((x-u).total_seconds())<=300 and abs((y-v).total_seconds())<=300)

def observed_match(observed, other):
    if observed.get("origin")!="observed":return False
    a,b,u,v=(parse_time(x) for x in (observed.get("observed_start_ts"),observed.get("observed_end_ts"),other.get("start_ts"),other.get("end_ts")))
    if not u and v:
        duration=numeric(other.get("duration_s"))
        if duration and duration>0:u=v-timedelta(seconds=duration)
    if not all((a,b,u,v)) or u>v:return False
    # Require actual overlap and both sampled edges inside the authoritative interval
    # (a two-minute tolerance accounts for telemetry and clock skew).
    return max(a,u)<=min(b,v) and u-timedelta(seconds=120)<=a and b<=v+timedelta(seconds=120)

def upsert_mg(rows,row):
    migrate(rows)
    row["end_ts"] = time_string(row["end_ts"])
    existing = [r for r in rows if r["car"]==row["car"] and time_string(r["end_ts"])==row["end_ts"]]
    if not existing:
        existing=[r for r in rows if r["car"]==row["car"] and r.get("origin")!="mg" and (overlap(r,row) or observed_match(r,row))]
    if len(existing)==1:
        old=existing[0]
        if old.get("origin")!="mg":
            old.update({k:v for k,v in row.items() if k not in ("id","kind","origin") and v is not None})
            old["origin"]="mg"
            old["timing_approximate"]=False
            if row.get("energy_added_kWh") is not None or (row.get("soc_start_pct") is not None and row.get("soc_end_pct") is not None):old["observed_only"]=False
            return old, False, True
        # A later report may fill fields missing from the first report.
        additions={k:v for k,v in row.items() if v is not None and old.get(k) is None}
        if additions:
            old.update(additions)
            if old.get("energy_added_kWh") is not None:old["observed_only"]=False
        return old,False,bool(additions)
    if existing: return None,False,False
    row.update(id=charge_id(row["car"],row["end_ts"]),kind="unknown",origin="mg")
    rows.insert(0,row)
    return row,True,True

def import_energy(rows,car,raw):
    sid=raw.get("session_id")
    if not isinstance(sid,str) or not sid.strip() or len(sid)>160: raise ValueError("Missing session_id")
    a,b=validate_times(raw.get("start_ts"),raw.get("end_ts"))
    if not a: raise ValueError("Missing start_ts")
    details=validate_details({k:v for k,v in raw.items() if k in (*METERS,"paid_cost","currency","pack_quality","wall_quality")})
    if details.get("wall_kwh") is None: raise ValueError("Missing wall_kwh")
    migrate(rows)
    matches=[r for r in rows if r["car"]==car and r.get("energy_manager_id")==sid]
    if not matches:
        matches=[r for r in rows if r["car"]==car and not r.get("energy_manager_id") and (overlap(r,{"start_ts":a,"end_ts":b}) or observed_match(r,{"start_ts":a,"end_ts":b}))]
    if len(matches)>1: raise ValueError("Ambiguous match")
    if matches: row=matches[0]
    else:
        row={"id":charge_id(car,b),"car":car,"start_ts":a,"end_ts":b,"origin":"energy_manager","kind":"home"}
        if any(r["id"]==row["id"] for r in rows): raise ValueError("Conflicting session")
        rows.insert(0,row)
    for k,v in details.items():
        if row.get(k) is None:row[k]=v
    if row.get("origin")=="observed" and row.get("timing_approximate"):
        row.update(start_ts=a,end_ts=b,duration_s=(parse_time(b)-parse_time(a)).total_seconds(),timing_approximate=False)
    row.update(energy_manager_id=sid,kind="home",meter_source="energy_manager")
    return row

def counter_delta(samples,start,end):
    """Cumulative dedicated EV meter, reject missing/invalid/reset readings.
    Inputs are actual Recorder timestamps, state, unit; no interpolation."""
    a,b=parse_time(start),parse_time(end)
    if not a or not b or a>=b:return None
    parsed=[]
    for stamp,val,unit in samples:
        t=parse_time(stamp); n=numeric(val)
        if not t:continue
        parsed.append((t,n if n is not None and n>=0 and unit in ("Wh","kWh") else None,unit))
    parsed.sort(key=lambda v:v[0])
    begin=[v for v in parsed if a-timedelta(seconds=120)<=v[0]<=a]
    finish=[v for v in parsed if b<=v[0]<=b+timedelta(seconds=120)]
    if not begin or not finish:return None
    values=[v for v in parsed if begin[-1][0]<=v[0]<=finish[0][0]]
    if any(v[1] is None for v in values):return None
    nums=[v[1]/1000 if v[2]=="Wh" else v[1] for v in values]
    if any(y<x for x,y in zip(nums,nums[1:])):return None
    return round(nums[-1]-nums[0],4)

def ocr_receipt(encoded):
    """No cloud upload and no runtime installation; optional host executable."""
    sanitized=validate_photo(encoded)
    cmd=shutil.which("tesseract")
    if not cmd:return {"status":"unavailable","text":"","suggestions":{}}
    try:
        p=subprocess.run([cmd,"stdin","stdout","--psm","6"],input=base64.b64decode(sanitized),
                         capture_output=True,timeout=12,check=True)
    except (OSError,subprocess.SubprocessError):return {"status":"failed","text":"","suggestions":{}}
    text=p.stdout.decode("utf-8","replace")[:8000]
    from .receipt_parser import compare_passes
    return {"status":"ok","text":text,**compare_passes(text)}

def receipt_fields(text):
    from .receipt_parser import fields
    return fields(text)

# These explicit modes are not inferred from a plugged-in cable or schedule.
ACTIVE_CHARGE_MODES = frozenset(("charging", "ac_charging", "dc_charging", "charging_ac", "charging_dc", "charging_in_progress"))
INACTIVE_CHARGE_MODES = frozenset(("off","idle","not_charging","unplugged","charging_completed","charging_finished","charge_completed","completed","charging_stopped","scheduled_charging","plugged_in","connecting","v2l_adapter_connected","v2x_discharging","v2x_discharge_stopped","discharging","v2l_discharging"))
MAX_CURVE_POINTS = 4096

def charge_observation(now, stamp, freshness, status, switch, power, unit, soc=None, soc_stamp=None, soc_freshness=None):
    """Only sample actual reported, fresh charging telemetry. Never poll the car."""
    ts=parse_time(stamp)
    if not ts or freshness!="live" or not -1 <= (now-ts).total_seconds() <= 300:
        return {"mode":"unknown","sample":None}
    raw=numeric(power)
    kw=(raw/1000 if unit=="W" else raw if unit=="kW" else None) if raw is not None else None
    status=(status or "").strip().lower()
    status={"charging (ac)":"charging_ac","charging (dc)":"charging_dc","charging finished":"charging_finished","not charging":"not_charging","plugged in":"plugged_in","scheduled charging":"scheduled_charging","charging stopped":"charging_stopped","v2x discharging":"v2x_discharging"}.get(status,status)
    if kw is not None and status in ACTIVE_CHARGE_MODES:kw=abs(kw)
    if kw is not None and not 0<=kw<=1000:kw=None
    if status in INACTIVE_CHARGE_MODES:
        return {"mode":"inactive","sample":None,"at":time_string(stamp),"terminal":status in ("off","idle","not_charging","unplugged","charging_completed","charging_finished","charge_completed","completed","charging_stopped","v2l_adapter_connected","v2x_discharging","v2x_discharge_stopped","discharging","v2l_discharging")}
    active=status in ACTIVE_CHARGE_MODES
    if not active:
        return {"mode":"inactive" if switch=="off" and (kw is None or kw==0) else "unknown","sample":None,"at":time_string(stamp),"terminal":False}
    s=numeric(soc);st=parse_time(soc_stamp)
    if s is None or not 0<=s<=100 or not st or soc_freshness!="live" or abs((st-ts).total_seconds())>120 or not -1 <= (now-st).total_seconds()<=300:s=None
    return {"mode":"active","at":time_string(stamp),"power_kw":kw,"soc":s,
            "sample":{"at":time_string(stamp),"power_kw":kw,"soc":s} if kw is not None else None}

def append_curve_sample(points, sample, now):
    """Bound the pending buffer and deduplicate by the actual MG timestamp."""
    cutoff=now-timedelta(days=7)
    kept=[p for p in points if (ts:=parse_time(p.get("at"))) and ts>=cutoff]
    if sample:
        # Keep a sample time at most once; a later SOC reading can fill a missing value.
        hit=next((p for p in reversed(kept) if p["at"]==sample["at"]),None)
        if hit is None:kept.append(dict(sample))
        elif hit.get("soc") is None and sample.get("soc") is not None:
            kept=[dict(p,soc=sample["soc"]) if p["at"]==sample["at"] else p for p in kept]
    kept.sort(key=lambda p:parse_time(p["at"]))
    return kept[-MAX_CURVE_POINTS:]

def points_for_session(points,row):
    end=parse_time(row.get("end_ts"));start=parse_time(row.get("start_ts"))
    if not start and end:
        duration=numeric(row.get("duration_s"))
        if duration and 0<duration<=7*86400:start=end-timedelta(seconds=duration)
    if row.get("origin")=="observed":
        start=parse_time(row.get("observed_start_ts")) or start
        end=parse_time(row.get("observed_end_ts")) or end
    if not start or not end or start>end:return []
    return [p for p in points if (at:=parse_time(p.get("at"))) and start<=at<=end]

def observed_groups(points, start=None):
    """Recover orphaned samples conservatively; a gap over 10 min may be a new session."""
    groups=[]
    for p in sorted(points,key=lambda x:x.get("at","")):
        at=parse_time(p.get("at"));kw=numeric(p.get("power_kw"))
        if not at or kw is None or kw<0 or (start and at<parse_time(start)):continue
        if not groups or at-parse_time(groups[-1][-1]["at"])>timedelta(minutes=10):groups.append([])
        groups[-1].append(p)
    return groups

def observed_row(car,points,stop=None,capacity=None):
    """Only integrate measured points; no extrapolation to start/end of vehicle session."""
    if not points or not any((numeric(p.get("power_kw")) or 0)>0 for p in points):return None
    a=parse_time(points[0]["at"]);b=parse_time(points[-1]["at"])
    if not a or not b:return None
    end=parse_time(stop)
    # A stop report is an upper bound only, not a measured power point.
    if not end or end<b or end-b>timedelta(minutes=5):end=b
    if end<a:return None
    e=0.;covered=0.
    for left,right in zip(points,points[1:]):
        dt=(parse_time(right["at"])-parse_time(left["at"])).total_seconds()
        if 0<dt<=300:
            e+=(float(left["power_kw"])+float(right["power_kw"]))*dt/7200
            covered+=dt
    socs=[numeric(p.get("soc")) for p in points if numeric(p.get("soc")) is not None]
    return {"car":car,"id":charge_id(car,end.isoformat()),"origin":"observed","kind":"unknown",
            "method":"observed_power_estimate","observed_only":True,"timing_approximate":True,
            "start_ts":a.isoformat() if end>a else None,"end_ts":end.isoformat(),"duration_s":(b-a).total_seconds() if b>a else None,
            "observed_start_ts":a.isoformat(),"observed_end_ts":b.isoformat(),
            "observed_energy_kwh":round(e,4) if covered else None,"observed_coverage_s":covered,
            "soc_start_pct":socs[0] if socs else None,"soc_end_pct":socs[-1] if socs else None,
            "capacity_kwh":capacity}
def upsert_observed(rows,row):
    migrate(rows)
    existing=[r for r in rows if r["car"]==row["car"] and (r["id"]==row["id"] or observed_match(row,r) or overlap(r,row))]
    if existing:return existing[0] if len(existing)==1 else None,False
    rows.insert(0,row)
    return row,True
