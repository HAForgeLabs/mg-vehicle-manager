"""Pure helpers for trip history; no network or Home Assistant calls."""
from datetime import datetime, timezone
from math import isfinite
import hashlib


def numeric(value):
    try:
        n = float(value)
        return n if isfinite(n) else None
    except (ValueError,TypeError):
        return None


def average_consumption(efficiency):
    n = numeric(efficiency)
    return round(100/n,2) if n is not None and n > 0 else None


def parse_time(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z','+00:00'))
        return dt if dt.tzinfo else None
    except (ValueError,TypeError,AttributeError):
        return None


def near_snapshot(samples, target, side):
    """Use only timestamped live readings within two minutes of boundary.
    Start prefers a reading at/before departure; end prefers at/after arrival.
    This is an observed counter, not a reconstruction of the dashboard display.
    """
    target = parse_time(target)
    if not target: return None
    options = []
    for sample in samples:
        stamp = parse_time(sample.get('at'))
        if not stamp or sample.get('freshness') != 'live': continue
        delta = (stamp-target).total_seconds()
        if abs(delta)>120: continue
        if side=='start' and delta>15: continue
        if side=='end' and delta < -15: continue
        options.append((abs(delta),sample))
    if not options: return None
    sample = dict(min(options,key=lambda pair:pair[0])[1])
    charge_stamp = parse_time(sample.get('charging_at'))
    if charge_stamp and abs((charge_stamp-target).total_seconds())>120:
        sample['avg_since_charge'] = None
        sample['avg_driving_since_charge'] = None
    return sample


def trip_record(car, raw, samples):
    start,end=raw.get('start_ts'),raw.get('end_ts')
    if not parse_time(start) or not parse_time(end) or parse_time(end)<parse_time(start): return None
    distance=numeric(raw.get('distance_km'))
    if distance is None or distance<=0: return None
    result={'id':hashlib.sha256(f'{car}|{parse_time(start).astimezone(timezone.utc).isoformat()}|{parse_time(end).astimezone(timezone.utc).isoformat()}'.encode()).hexdigest()[:24], 'car':car,'start_ts':start,'end_ts':end,'distance_km':distance,'retrospective':bool(raw.get('retrospective')),'timing':raw.get('timing'),'short_trip':bool(raw.get('short_trip')),'counter_reset_detected':bool(raw.get('counter_reset_detected')),'charged_during_park':bool(raw.get('charged_during_park'))}
    for key in ('duration_s','energy_kWh','consumption_kWh_per_100km','soc_used_pct','energy_kWh_counter','energy_kWh_soc','consumption_kWh_per_100km_counter','consumption_kWh_per_100km_soc'):
        result[key]=numeric(raw.get(key))
    result['start_sample']=near_snapshot(samples,start,'start') if not result['retrospective'] else None
    result['end_sample']=near_snapshot(samples,end,'end') if not result['retrospective'] else None
    return result


def history_boundary(rows, target, side):
    """Only actual recorded state updates, not a synthetic start-of-window state."""
    target=parse_time(target)
    if not target:return None
    candidates=[]
    for stamp,value in rows:
        stamp=parse_time(stamp); n=numeric(value)
        if stamp is None or n is None:continue
        delta=(stamp-target).total_seconds()
        if abs(delta)>120 or (side=='start' and delta>15) or (side=='end' and delta< -15):continue
        candidates.append((abs(delta),stamp,n))
    if not candidates:return None
    _,stamp,n=min(candidates,key=lambda x:x[0])
    return n,stamp.isoformat()
