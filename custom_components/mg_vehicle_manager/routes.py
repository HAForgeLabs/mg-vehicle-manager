"""Local GPS point validation and trip matching."""
from .telemetry import numeric, parse_time

def point_from_state(attrs, stamp):
    lat,lon,acc=map(numeric,(attrs.get("latitude"),attrs.get("longitude"),attrs.get("gps_accuracy")))
    if not parse_time(stamp) or None in (lat,lon,acc) or not -90<=lat<=90 or not -180<=lon<=180 or (lat==0 and lon==0) or not 0<acc<=100: return None
    return [stamp,round(lat,6),round(lon,6),round(acc,1)]

def route_for_trip(points,row):
    if row.get("retrospective"): return []
    start,end=map(parse_time,(row.get("start_ts"),row.get("end_ts")))
    if not start or not end: return []
    selected=[p for p in points if start<=parse_time(p[0])<=end]
    if len(selected)>300:
        selected=[selected[round(i*(len(selected)-1)/299)] for i in range(300)]
    return selected
