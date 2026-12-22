"""Independent management layer for MG SAIC."""
import asyncio
import json
import logging
import re
from pathlib import Path
import voluptuous as vol
from homeassistant.components import websocket_api, panel_custom, frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er, device_registry as dr
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from datetime import timedelta
from .health import dependency_health
from .command_confirmation import CommandTracker
from .safety_alerts import SafetyAlerts, DEFAULT_DELAYS
from .photos import validate_photo
from . import charging
from .routes import point_from_state, route_for_trip
from .telemetry import trip_record, numeric, average_consumption, parse_time, history_boundary
from .temperature import choose, celsius, distance_km
from uuid import uuid4
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import callback

DOMAIN = "mg_vehicle_manager"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
_LOGGER = logging.getLogger(__name__)
URL = "/mg_vehicle_manager_static"
PANEL = "mg-vehicle-manager"

def norm(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")

class Manager:
    def __init__(self, hass, catalog):
        self.hass = hass
        self.catalog = catalog
        self.store = Store(hass, 1, DOMAIN)
        self.photo_store = Store(hass, 1, DOMAIN + "_photos")
        self.photos = {}
        self.data = {"programs": [], "journal": []}
        self.lock = asyncio.Lock()
        self.running = set()
        self.command_tracker = CommandTracker(self)
        self.safety_alerts = SafetyAlerts(self)
        self.alert_unsub = None
        self.unsub = None
        self.trip_unsub = None
        self.charge_unsub = None
        self.energy_unsub = None
        self.receipt_store = Store(hass, 1, DOMAIN + "_charge_receipts")
        self.charge_curve_store = Store(hass, 1, DOMAIN + "_charge_curves")
        self.charge_pending_store = Store(hass, 1, DOMAIN + "_charge_pending")
        self.curve_lock = asyncio.Lock()
        self.charge_curves = {}
        self.charge_pending = {"samples":{},"live_start":{}}
        self.receipts = {}
        self.ocr_busy = False
        self.gps_unsub = None
        self.gps_points = {}
        self.gps_prune_day = None
        self.tick_lock = asyncio.Lock()
        self.observed = {}
        self.active_cycles = {}
        self.refresh_tasks = set()
        self.history_tasks = set()
        self.history_lock = asyncio.Lock()
        self.stopped = False

    def vehicles(self):
        registry = er.async_get(self.hass)
        devices = dr.async_get(self.hass)
        result = {}
        for e in registry.entities.values():
            if e.platform != "mg_saic" or not e.device_id or e.disabled_by:
                continue
            device = devices.async_get(e.device_id)
            if not device:
                continue
            car = result.setdefault(e.device_id, {"id": e.device_id, "name": device.name_by_user or device.name or "MG", "model":device.model or "", "entities": {}, "all": []})
            domain, slug = e.entity_id.split(".", 1)
            candidates = []
            for item in self.catalog:
                d, key = item["key"].split(".", 1)
                if d != domain:
                    continue
                original = norm(e.original_name)
                if original == norm(item["name"]) or original.endswith("_" + norm(item["name"])) or slug.endswith("_" + key) or slug == key:
                    candidates.append(item["key"])
            if candidates:
                car["entities"][max(candidates, key=len)] = e.entity_id
            car["all"].append(e.entity_id)
        return {k:v for k,v in result.items() if "climate.climate" in v["entities"] or "sensor.state_of_charge" in v["entities"]}

    async def save(self):
        await self.store.async_save(self.data)

    async def log(self, car, action, status, detail=""):
        async with self.lock:
            self.data["journal"].insert(0, {"time": dt_util.now().isoformat(), "car":car, "action":action, "status":status,"detail":detail})
            self.data["journal"] = self.data["journal"][:1000]
            await self.save()

    def state(self, car, key):
        return self.hass.states.get(car["entities"].get(key, ""))

    def stamp(self, car):
        st = self.state(car, "sensor.last_update_time")
        value = dt_util.parse_datetime(st.state) if st else None
        return value if value and value.tzinfo else None

    def outside(self, car):
        cfg=self.data.get("temperature_settings",{}).get(car["id"],{})
        mode=cfg.get("mode","auto")
        st=self.state(car,"sensor.exterior_temperature")
        raw=celsius(st.state,st.attributes.get("unit_of_measurement","°C")) if st else None
        power=self.state(car,"sensor.power_mode")
        parked=bool(power and power.state=="off")
        stamp=self.stamp(car)
        fresh=self.state(car,"sensor.data_freshness")
        valid=bool(raw is not None and stamp and fresh and fresh.state=="live" and 0 <= (dt_util.utcnow()-stamp).total_seconds() <= 3600)
        # A global vehicle timestamp does not certify the individual outdoor reading.
        alts=[]
        if cfg.get("primary") or cfg.get("secondary"):
            gps=self.state(car,"device_tracker.gps_location")
            home=self.hass.states.get("zone.home")
            dist=distance_km((gps.attributes.get("latitude"),gps.attributes.get("longitude")),(home.attributes.get("latitude"),home.attributes.get("longitude"))) if gps and home and gps.state not in ("unknown","unavailable") else None
            local=dist is not None and dist<=cfg.get("radius",25)
            if local:
                for eid in (cfg.get("primary"),cfg.get("secondary")):
                    if not eid: continue
                    alt=self.hass.states.get(eid)
                    v=None
                    if alt and alt.state not in ("unknown","unavailable"):
                        updated=getattr(alt,"last_reported",None) or alt.last_updated
                        if 0 <= (dt_util.utcnow()-updated).total_seconds() <= 7200:
                            if eid.startswith("weather."):
                                v=celsius(alt.attributes.get("temperature"),alt.attributes.get("temperature_unit","°C"))
                            else: v=celsius(alt.state,alt.attributes.get("unit_of_measurement",""))
                    alts.append((eid,v))
        value,source,reason=choose(raw,valid,parked,alts,mode,cfg.get("threshold",3))
        return {"value":value,"source":source,"reason":reason,"raw":raw,"alternatives":dict(alts),"mg_timestamp":stamp.isoformat() if stamp else None}

    def snapshot(self, car):
        def read(key):
            st = self.state(car, key)
            return st.state if st else None
        stamp = parse_time(read("sensor.last_update_time"))
        charge_stamp = parse_time(read("sensor.charging_data_last_updated"))
        charge_fresh = read("sensor.charging_data_freshness")
        valid_charge = bool(stamp and charge_stamp and abs((stamp-charge_stamp).total_seconds())<=120 and charge_fresh=="live")
        outside=self.outside(car)
        return {"at": read("sensor.last_update_time"),
                "charging_at": read("sensor.charging_data_last_updated"),
                "charging_freshness": charge_fresh,
                "freshness": read("sensor.data_freshness"),
                "hvac": read("binary_sensor.hvac_status"),
                "power_mode": read("sensor.power_mode"),
                "inside": numeric(read("sensor.interior_temperature")),
                "outside": outside["value"], "outside_detail":outside,
                "range": numeric(read("sensor.electric_range")),
                "soc": numeric(read("sensor.state_of_charge")),
                "odometer": numeric(read("sensor.mileage")),
                "voltage_12v": numeric(read("sensor.ancillary_battery_voltage")),
                "avg_since_charge": average_consumption(read("sensor.efficiency_since_last_charge_driving_and_parked")) if valid_charge else None,
                "avg_driving_since_charge": average_consumption(read("sensor.efficiency_since_last_charge_driving_only")) if valid_charge else None}

    def error_marker(self, car):
        st = self.state(car, "event.command_errors")
        return st.state if st else None

    async def entity_call(self, car, entity, service, *, expected_state=None, **data):
        state = self.hass.states.get(entity or "")
        if not state or state.state == "unavailable":
            raise HomeAssistantError("Entity unavailable")
        before = self.error_marker(car)
        started = dt_util.utcnow()
        await self.log(car["id"], entity, "service_sending", json.dumps({"service":service, "parameters":data, "expected_state":expected_state, "entity_state_before":state.state, "before":self.snapshot(car)}, ensure_ascii=False))
        try:
            # For UI toggles, reject a stale intent immediately before the service.
            # Scheduler commands and existing clients remain compatible (no expected_state).
            if expected_state is not None:
                current_state = self.hass.states.get(entity)
                if not current_state or current_state.state != expected_state:
                    await self.log(car["id"],entity,"state_changed",json.dumps({"expected":expected_state,"actual":current_state.state if current_state else None}))
                    raise HomeAssistantError("Vehicle state changed")
            if getattr(self, "command_tracker", None):
                self.command_tracker.mark_sent(car, entity, service)
            await self.hass.services.async_call(entity.split('.')[0], service, {"entity_id":entity, **data}, blocking=True)
            current = self.error_marker(car)
            if current and current not in ("unknown", "unavailable") and current != before:
                error = self.state(car, "event.command_errors")
                kind = error.attributes.get("event_type", "command_error")
                raise HomeAssistantError("MG SAIC: " + str(kind))
            reported = self.hass.states.get(entity)
            await self.log(car["id"], entity, "service_returned", json.dumps({"seconds":round((dt_util.utcnow()-started).total_seconds(),2),"entity_state_after":reported.state if reported else None,"after":self.snapshot(car)},ensure_ascii=False))
            if entity == car["entities"].get("button.update_vehicle_data"):
                stamp = self.stamp(car)
                if stamp and stamp >= started-timedelta(seconds=1) and self.snapshot(car)["freshness"]=="live":
                    await self.log(car["id"],entity,"refresh_observed",stamp.isoformat())
        except Exception as exc:
            # Capture only the structured command event metadata, not arbitrary
            # SAIC messages which can contain VINs, account or request details.
            error = self.state(car, "event.command_errors")
            detail = {"exception":type(exc).__name__, "service":service}
            if error and error.state not in ("unknown", "unavailable") and error.state != before:
                attrs = error.attributes
                kind = attrs.get("event_type")
                if kind in ("command_error", "command_rejected", "command_limit_reached", "vehicle_not_locked"):
                    detail["event_type"] = kind
                code = attrs.get("code")
                if type(code) is int and 0 <= code <= 99999:
                    detail["saic_code"] = code
                elif isinstance(code, str) and code.isascii() and code.isdigit() and len(code) <= 5:
                    detail["saic_code"] = int(code)
            await self.log(car["id"], entity, "service_error", json.dumps(detail))
            raise

    async def call(self, car, key, service, **data):
        await self.entity_call(car, car["entities"].get(key), service, **data)

    async def observe(self, car):
        cid = car["id"]
        snap = self.snapshot(car)
        old = self.observed.get(cid)
        self.observed[cid] = snap
        # Keep a time-bounded record of observed cumulative consumption around trips.
        if snap["freshness"] == "live" and snap["at"] and (not old or old["at"] != snap["at"]):
            samples = self.data.setdefault("trip_samples", {}).setdefault(cid, [])
            if not samples or samples[-1]["at"] != snap["at"]:
                samples.append(snap)
                del samples[:-360]
            # Persist at trip power transitions; completed trips also persist samples.
            if not old or old["power_mode"] != snap["power_mode"]:
                async with self.lock: await self.save()
        if snap["freshness"] == "live" and snap["at"] and snap["voltage_12v"] is not None:
            stamp = parse_time(snap["at"])
            if stamp and 0 <= (dt_util.utcnow()-stamp).total_seconds() <= 3600:
                rows = self.data.setdefault("voltage_history", {}).setdefault(cid, [])
                if not rows or rows[-1]["at"] != snap["at"]:
                    rows.append({"at":snap["at"], "v":snap["voltage_12v"], "power":snap["power_mode"], "hvac":snap["hvac"]})
                    cutoff = dt_util.utcnow()-timedelta(days=30)
                    rows[:] = [r for r in rows[-10000:] if parse_time(r["at"]) and parse_time(r["at"]) >= cutoff]
                    async with self.lock: await self.save()
        cycle = self.active_cycles.get(cid)
        if not cycle: return
        stamp = self.stamp(car)
        if stamp and stamp.isoformat() != cycle.get("last_stamp") and snap["freshness"] == "live":
            cycle["last_stamp"] = stamp.isoformat()
            if stamp >= cycle["started"]:
                await self.log(cid, cycle["name"], "climate_sample", json.dumps(snap,ensure_ascii=False))
                if snap["hvac"] == "on" and not cycle["seen_on"]:
                    cycle["seen_on"] = True
                    await self.log(cid,cycle["name"],"climate_observed_on", "after_command_error; requested settings not confirmed" if cycle.get("request_error") else "")
                elif snap["hvac"] == "off" and cycle["seen_on"]:
                    await self.log(cid,cycle["name"],"climate_observed_off", json.dumps({"elapsed_s":round((stamp-cycle["started"]).total_seconds()),"initial":cycle["initial"],"final":snap},ensure_ascii=False))
                    self.active_cycles.pop(cid,None)
                    return
        if (dt_util.utcnow()-cycle["started"]).total_seconds() > 900:
            await self.log(cid,cycle["name"],"climate_observation_timeout")
            self.active_cycles.pop(cid,None)

    async def on_climate_confirmed(self, car, target, at, source):
        cid=car["id"]
        cycle=self.active_cycles.get(cid)
        if not cycle or at<cycle["started"]:return
        if target=="off":
            self.active_cycles.pop(cid,None)
            await self.log(cid,cycle["name"],"climate_observed_off_"+source,at.isoformat())
        elif not cycle["seen_on"]:
            cycle["seen_on"]=True
            await self.log(cid,cycle["name"],"climate_observed_on_"+source,at.isoformat())

    @callback
    def gps_changed(self, event):
        entity = event.data.get("entity_id")
        configs = self.data.get("gps_settings", {})
        if not any(c.get("tracker") == entity for c in configs.values()): return
        st = event.data.get("new_state")
        if not st: return
        point = point_from_state(st.attributes, st.last_updated.isoformat())
        if point is None: return
        now = dt_util.utcnow()
        for cid, config in configs.items():
            if config.get("tracker") != entity: continue
            car = self.vehicles().get(cid)
            if not car: continue
            power = self.state(car,"sensor.power_mode")
            stamp = self.stamp(car)
            if not power or power.state not in ("on","start") or not stamp or not 0 <= (now-stamp).total_seconds() <= 600: continue
            gate = config.get("gate")
            if gate:
                state = self.hass.states.get(gate)
                if not state or state.state != "on": continue
            points = self.gps_points.setdefault(cid, [])
            if points and point[1:3] == points[-1][1:3]: continue
            points.append(point)
            cutoff = now-timedelta(hours=12)
            self.gps_points[cid] = [x for x in points[-5000:] if parse_time(x[0]) >= cutoff]

    def prune_routes(self):
        now = dt_util.utcnow()
        changed = False
        count = {}
        for row in self.data.get("trips", []):
            if not row.get("route"): continue
            cid = row["car"]
            days = self.data.get("gps_settings",{}).get(cid,{}).get("days",30)
            end = parse_time(row.get("end_ts"))
            count[cid] = count.get(cid,0)+1
            if not end or (days and end < now-timedelta(days=days)) or count[cid]>2000:
                row.pop("route",None); changed=True
        return changed

    def zone_label(self, point):
        from math import cos, radians, hypot
        matches=[]
        for st in self.hass.states.async_all("zone"):
            a=st.attributes
            lat,lon,radius=map(numeric,(a.get("latitude"),a.get("longitude"),a.get("radius")))
            if None in (lat,lon,radius): continue
            dist=111195*hypot(point[1]-lat,(point[2]-lon)*cos(radians(lat)))
            if dist<=radius: matches.append((dist,a.get("friendly_name",st.entity_id)))
        return min(matches)[1] if matches else None

    def car_for_event(self, event):
        # MG SAIC emits this before all HA sensors have been written. Wait only
        # locally for the entity states; never poll the vehicle for statistics.
        vin = event.data.get("vin")
        if not vin: return
        car = None
        for candidate in self.vehicles().values():
            sensor = self.state(candidate,"sensor.vin")
            if sensor and sensor.attributes.get("vin_full") == vin:
                car = candidate; break
            entity_id = candidate["entities"].get("sensor.vin")
            entry = er.async_get(self.hass).async_get(entity_id) if entity_id else None
            if entry and vin in entry.unique_id:
                car = candidate; break
        return car
    async def charge_completed(self, event):
        car = self.car_for_event(event)
        if not car or self.stopped: return
        await self.record_charge(car,event.data)

    async def record_charge(self,car,raw,notify=True):
        end = parse_time(raw.get("end_ts"))
        if not end: return
        row = {"car":car["id"], "end_ts":end.isoformat()}
        start = parse_time(raw.get("start_ts"))
        row["start_ts"] = start.isoformat() if start else None
        for key in ("duration_s","soc_start_pct","soc_end_pct","energy_added_kWh","average_power_kW","range_added_km"):
            row[key] = numeric(raw.get(key))
        row["method"] = str(raw.get("method", "unknown"))[:40]
        row["capacity_kwh"] = numeric(self.data.get("capacities",{}).get(car["id"]))
        async with self.lock:
            rows = self.data.setdefault("charges", [])
            saved, created, changed = charging.upsert_mg(rows,row)
            if changed: await self.save()
            if saved is not None:
                try: await self.archive_charge_curve(saved)
                except Exception: _LOGGER.exception("MG charge curve archive failed")
            if not changed: return
        if saved is not None:
            self.schedule_charge_meters(saved)
        if notify and created:await self.notify_charge(car,saved)

    async def notify_charge(self,car,saved):
        if self.data.get("charge_settings",{}).get(car["id"],{}).get("notify",True):
            try:
                lang=self.data.get("preferences",{}).get("language","auto")
                if lang=="auto": lang=getattr(self.hass.config,"language","en")
                title={"ro":"Încărcare MG finalizată","de":"MG-Ladung abgeschlossen"}.get(lang,"MG charging completed")
                message={"ro":"Completează energia și costul în MG Vehicle Manager → Încărcări.","de":"Energie und Kosten in MG Vehicle Manager → Ladevorgänge ergänzen."}.get(lang,"Complete energy and cost in MG Vehicle Manager → Charging sessions.")
                await self.hass.services.async_call("persistent_notification","create",{"title":title,"message":f"{car.get('name','MG')} — {message}","notification_id":"mg_charge_"+saved["id"]},blocking=False)
            except Exception:
                _LOGGER.debug("Could not create charge notification",exc_info=True)

    def current_charge_observation(self,car):
        def read(key):
            st=self.state(car,key)
            return st.state if st else None
        p=self.state(car,"sensor.charging_power")
        return charging.charge_observation(dt_util.utcnow(),read("sensor.charging_data_last_updated"),
            read("sensor.charging_data_freshness"),read("sensor.charging_status"),read("switch.charging"),
            p.state if p else None,p.attributes.get("unit_of_measurement") if p else None,
            read("sensor.state_of_charge"),read("sensor.last_update_time"),read("sensor.data_freshness"))

    async def recover_last_charge(self,car):
        # The MG sensor restores the last completed session even if its event was missed.
        st=self.state(car,"sensor.last_charge_energy")
        if not st:return
        raw=dict(st.attributes)
        end=parse_time(raw.get("end_ts"))
        if not end or end>dt_util.utcnow()+timedelta(minutes=2):return
        value=numeric(st.state)
        if value is None:return
        unit=raw.get("unit_of_measurement")
        if numeric(raw.get("energy_added_kWh")) is None:
            if unit not in ("Wh","kWh"):return
            raw["energy_added_kWh"]=value/1000 if unit=="Wh" else value
        memo=getattr(self,"last_charge_recovery",{})
        fingerprint=(raw.get("end_ts"),raw.get("energy_added_kWh"))
        if memo.get(car["id"])==fingerprint or end.isoformat() in self.data.get("deleted_charge_ends",{}).get(car["id"],[]):return
        await self.record_charge(car,raw,notify=False)
        memo[car["id"]]=fingerprint
        self.last_charge_recovery=memo

    async def observe_charge_curve(self,car):
        o=self.current_charge_observation(car);cid=car["id"]
        if o["mode"]=="unknown":return
        candidates=[]
        async with self.curve_lock:
            pending=self.charge_pending
            old=pending["samples"].get(cid,[])
            old_start=pending["live_start"].get(cid)
            # Nonterminal inactive readings can be a scheduled pause; retain samples.
            terminal=o.get("terminal",False) and o["mode"]=="inactive"
            start=(old_start or o["at"]) if o["mode"]=="active" else (None if terminal else old_start)
            points=charging.append_curve_sample(old,o["sample"],dt_util.utcnow())
            if old!=points or start!=old_start:
                pending["samples"][cid]=points
                pending["live_start"][cid]=start
                await self.charge_pending_store.async_save(pending)
            if terminal and points:
                stamp=parse_time(o.get("at"))
                eligible=[p for p in points if stamp and parse_time(p["at"])<=stamp]
                # For upgrade recovery the previous version leaves live_start null.
                # If active_start is available, split older orphan samples separately.
                if old_start:
                    prior=[p for p in eligible if p["at"]<old_start]
                    current=[p for p in eligible if p["at"]>=old_start]
                    candidates=charging.observed_groups(prior)+([current] if current else [])
                else:candidates=charging.observed_groups(eligible)
        await self.finalize_observed_groups(car,candidates,o.get("at"))

    async def finalize_observed_groups(self,car,candidates,stop=None):
        # Never acquire manager lock while holding curve_lock (event path reverses it).
        cid=car["id"]
        for group in candidates:
            row=charging.observed_row(cid,group,stop,numeric(self.data.get("capacities",{}).get(cid)))
            if row is None:continue
            async with self.lock:
                saved,created=charging.upsert_observed(self.data.setdefault("charges",[]),row)
                if saved is None:continue
                if created:await self.save()
                await self.archive_charge_curve(saved,group)
            if created:await self.notify_charge(car,saved)

    async def recover_orphan_curves(self,car):
        # 0.1.30/31 cleared live_start after an inactive observation but left samples
        # pending if the completion event was absent. No fresh poll is needed to
        # preserve the already observed interval; never claim an exact stop time.
        cid=car["id"]
        if self.charge_pending["live_start"].get(cid) is not None:return
        if self.current_charge_observation(car)["mode"]=="active":return
        points=charging.append_curve_sample(self.charge_pending["samples"].get(cid,[]),None,dt_util.utcnow())
        await self.finalize_observed_groups(car,charging.observed_groups(points))

    def charge_live(self):
        result={}
        for cid,car in self.vehicles().items():
            o=self.current_charge_observation(car)
            start=self.charge_pending["live_start"].get(cid)
            points=self.charge_pending["samples"].get(cid,[])
            if start and o["mode"] in ("active","unknown"):
                points=[p for p in points if p["at"]>=start]
            else:points=[]
            result[cid]={k:v for k,v in o.items() if k!="sample"}
            result[cid].update(observed_start=start,points=points)
        return result

    async def archive_charge_curve(self,row,observed_points=None):
        # The completion event gives the authoritative session boundaries.
        # Keep the pending store separately so a restart during charging retains samples.
        async with self.curve_lock:
            cid=row["car"]
            points=self.charge_pending["samples"].get(cid,[])
            if observed_points is None:chosen=charging.points_for_session(points,row)
            else:
                selected={p["at"] for p in observed_points}
                chosen=[p for p in points if p["at"] in selected]
            if chosen:
                prior=self.charge_curves.get(row["id"],[])
                combined={p["at"]:p for p in prior+chosen}
                self.charge_curves[row["id"]]=sorted(combined.values(),key=lambda p:p["at"])[-charging.MAX_CURVE_POINTS:]
                await self.charge_curve_store.async_save(self.charge_curves)
            end=charging.time_string(row.get("end_ts"))
            if end:
                chosen_times={p["at"] for p in chosen}
                remaining=[p for p in points if p["at"] not in chosen_times]
                later=[p for p in remaining if p["at"]>end]
                old_start=self.charge_pending["live_start"].get(cid)
                if old_start and old_start<=end:
                    self.charge_pending["live_start"][cid]=later[0]["at"] if later else None
                    self.charge_pending["samples"][cid]=remaining
                    await self.charge_pending_store.async_save(self.charge_pending)
                elif points!=remaining:
                    self.charge_pending["samples"][cid]=remaining
                    await self.charge_pending_store.async_save(self.charge_pending)

    def schedule_charge_meters(self,row):
        cfg=self.data.get("charge_settings",{}).get(row["car"],{})
        if row.get("origin")=="observed" or not cfg.get("auto_home_meter") or not cfg.get("meters",{}).get("wall_kwh") or row.get("wall_kwh") is not None or not row.get("start_ts") or row.get("kind") not in ("unknown","home"):return
        snapshot=dict(row);cid=row["car"]
        async def run():
            try:
                # Wait until Recorder has had a chance to persist the end boundary.
                end=parse_time(snapshot["end_ts"])
                await asyncio.sleep(max(0, min(150, 150-(dt_util.utcnow()-end).total_seconds())))
                if self.stopped:return
                values=await self.read_charge_meters(snapshot,cfg)
                if values.get("wall_kwh",0)<=0:return
                async with self.lock:
                    current=next((x for x in self.data.get("charges",[]) if x["id"]==snapshot["id"] and x["car"]==cid),None)
                    if not current or self.data.get("charge_settings",{}).get(cid)!=cfg or current.get("wall_kwh") is not None or current.get("kind") not in ("unknown","home") or current.get("energy_manager_id"):return
                    for k,v in values.items():
                        if current.get(k) is None:current[k]=v
                    current.update(kind="home",wall_quality="estimated",meter_source="recorder")
                    if "pack_kwh" in values:current["pack_quality"]="estimated"
                    for k in ("currency","grid_rate","solar_rate","battery_rate"):
                        if current.get(k) is None and cfg.get(k) is not None:current[k]=cfg[k]
                    await self.save()
            except Exception:
                _LOGGER.debug("Automatic charge meter enrichment unavailable",exc_info=True)
        task=self.hass.async_create_task(run())
        self.history_tasks.add(task);task.add_done_callback(self.history_tasks.discard)

    async def energy_charge_completed(self,event):
        raw=event.data
        cid=raw.get("car")
        if self.stopped or not isinstance(cid,str) or cid not in self.vehicles():return
        if not self.data.get("charge_settings",{}).get(cid,{}).get("energy_import",False):return
        try:
            async with self.lock:
                rows=self.data.setdefault("charges",[])
                if any(r["car"]==cid and r.get("energy_manager_id")==raw.get("session_id") for r in rows):return
                charging.import_energy(rows,cid,raw)
                await self.save()
        except ValueError as exc:
            _LOGGER.warning("Energy charge import rejected: %s",exc)

    async def read_charge_meters(self, row, settings):
        from homeassistant.components.recorder import get_instance, history
        start,end=parse_time(row.get("start_ts")),parse_time(row.get("end_ts"))
        if not start or not end or end <= start or end-start>timedelta(days=7):raise ValueError("Invalid session dates")
        ids={k:v for k,v in settings.get("meters",{}).items() if v}
        if not ids:raise ValueError("No dedicated charging meters configured")
        def query():
            return history.get_significant_states(self.hass,start-timedelta(seconds=120),end+timedelta(seconds=120),list(set(ids.values())),include_start_time_state=False,significant_changes_only=False)
        async with self.history_lock:
            history_data=await get_instance(self.hass).async_add_executor_job(query)
        return {k:n for k,eid in ids.items() if (n:=charging.counter_delta([(st.last_updated.isoformat(),st.state,st.attributes.get("unit_of_measurement")) for st in history_data.get(eid,[])],row["start_ts"],row["end_ts"])) is not None}

    async def trip_completed(self, event):
        car = self.car_for_event(event)
        if not car: return
        await asyncio.sleep(2)
        if not self.stopped:
            await self.record_trip(car,event.data)
            self.schedule_history(car,180)

    def schedule_history(self,car,delay):
        async def run():
            await asyncio.sleep(delay)
            if self.stopped:return
            try: await self.recover_history(car,limit=1)
            except Exception: _LOGGER.debug("Automatic Recorder recovery unavailable",exc_info=True)
        task=self.hass.async_create_task(run())
        self.history_tasks.add(task)
        task.add_done_callback(self.history_tasks.discard)

    async def recover_history(self, car, limit=20):
        async with self.history_lock:
            return await self._recover_history(car,limit)

    async def _recover_history(self, car, limit=20):
        """Bounded local Recorder queries; preserve existing samples and routes."""
        from homeassistant.components.recorder import get_instance, history
        cid=car["id"]
        fields={"soc":"sensor.state_of_charge","odometer":"sensor.mileage","range":"sensor.electric_range","avg_since_charge":"sensor.efficiency_since_last_charge_driving_and_parked"}
        ids={k:car["entities"][v] for k,v in fields.items() if v in car["entities"]}
        if not ids:return 0
        rows=[r for r in self.data.get("trips",[]) if r["car"]==cid and any(any((r.get(side+"_sample") or {}).get(k) is None for k in ids) for side in ("start","end"))][:limit]
        count=0
        for row in rows:
            if self.stopped:break
            patch={}
            for side in ("start","end"):
                target=parse_time(row.get(side+"_ts"))
                if not target:continue
                sample=dict(row.get(side+"_sample") or {})
                missing={k:v for k,v in ids.items() if sample.get(k) is None}
                if not missing:continue
                def query():
                    result=history.get_significant_states(self.hass,target-timedelta(seconds=120),target+timedelta(seconds=120),list(missing.values()),include_start_time_state=False,significant_changes_only=False)
                    return {eid:[(st.last_updated.isoformat(),st.state) for st in states] for eid,states in result.items()}
                result=await get_instance(self.hass).async_add_executor_job(query)
                recovered={}
                for key,eid in missing.items():
                    hit=history_boundary(result.get(eid,[]),target.isoformat(),side)
                    if not hit:continue
                    val,stamp=hit
                    if key=="soc" and not 0<=val<=100:continue
                    if key in ("range","odometer") and val<0:continue
                    if key=="avg_since_charge":val=average_consumption(val)
                    if val is None:continue
                    recovered[key]={"value":val,"at":stamp}
                if recovered:patch[side]=recovered
            if patch:
                async with self.lock:
                    current=next((r for r in self.data.get("trips",[]) if r["id"]==row["id"]),None)
                    if current is None:continue
                    for side,values in patch.items():
                        sample=current.get(side+"_sample") or {}
                        current[side+"_sample"]=sample
                        for key,info in values.items():
                            if sample.get(key) is None:
                                sample[key]=info["value"]
                                sample.setdefault("recorder_fields",{})[key]=info["at"]
                    await self.save()
                    count+=1
        return count

    async def record_trip(self, car, raw):
        cid = car["id"]
        snap = self.snapshot(car)
        samples = list(self.data.setdefault("trip_samples", {}).get(cid, []))
        if snap["freshness"] == "live" and snap["at"]: samples.append(snap)
        row = trip_record(cid, raw, samples)
        if row is None: return
        async with self.lock:
            rows = self.data.setdefault("trips", [])
            if any(r["id"] == row["id"] for r in rows): return
            points = route_for_trip(self.gps_points.get(cid,[]),row)
            if len(points)>=2:
                row["route"]={"points":points,"source":"phone","start_zone":self.zone_label(points[0]),"end_zone":self.zone_label(points[-1])}
            rows.insert(0,row)
            rows.sort(key=lambda r:r.get("end_ts") or "",reverse=True)
            self.data["trips"] = rows[:2000]
            self.prune_routes()
            await self.save()

    def begin_cycle(self, car, name):
        self.active_cycles[car["id"]] = {"name":name,"started":dt_util.utcnow(),"initial":self.snapshot(car),"last_stamp":None,"seen_on":False}

    async def manual_climate(self, car, p):
        """Track the attempted start without treating a service reply as physical execution."""
        cid = car["id"]
        expected = p.get("expected_hvac_state")
        current = self.state(car,"binary_sensor.hvac_status")
        if expected is not None and (not current or current.state != expected):
            await self.log(cid,"climate","state_changed",json.dumps({"expected":expected,"actual":current.state if current else None}))
            raise HomeAssistantError("Vehicle state changed")
        attempt = None
        # Applying settings or stopping an existing session must not reset its timer.
        if p["mode"] != "off" and (not current or current.state != "on"):
            self.begin_cycle(car,"climate / manual")
            attempt = self.active_cycles[cid]
        try:
            await self.climate(car,p)
        except Exception:
            # Even a server error (e.g. SAIC 500) does not prove that the car
            # did nothing. Retain the observation record but mark it ambiguous.
            if attempt is not None and self.active_cycles.get(cid) is attempt:
                attempt["request_error"] = True
                await self.log(cid,"climate / manual","climate_request_error","Await physical telemetry; requested settings not confirmed")
            raise

    def is_urban(self, car):
        model = self.state(car, "sensor.model")
        detected = norm((model.state if model else "") + " " + (car.get("model") or ""))
        return "urban" in detected and "mg4" in detected

    async def save_production_year(self, car_id, value):
        """Store the document-based year separately from the MG model-year sensor."""
        async with self.lock:
            if car_id not in self.vehicles():
                raise ValueError("Vehicle missing")
            if value is not None and (type(value) is not int or not 1900 <= value <= dt_util.now().year):
                raise ValueError("Invalid production year")
            previous = self.data.get("production_years")
            updated = dict(previous or {})
            if value is None:
                updated.pop(car_id, None)
            else:
                updated[car_id] = value
            if updated == (previous or {}):
                return value
            self.data["production_years"] = updated
            try:
                await self.save()
            except Exception:
                if previous is None:
                    self.data.pop("production_years", None)
                else:
                    self.data["production_years"] = previous
                raise
            return value

    async def save_manual_temperature(self, car_id, value):
        """Persist the user's normal climate setpoint, independent of telemetry."""
        async with self.lock:
            car = self.vehicles().get(car_id)
            if not car:
                raise ValueError("Vehicle missing")
            climate = self.state(car, "climate.climate")
            attrs = climate.attributes if climate else {}
            minimum = numeric(attrs.get("min_temp"))
            maximum = numeric(attrs.get("max_temp"))
            low = max(17, minimum if minimum is not None else 17)
            high = min(33, maximum if maximum is not None else 33)
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Temperature out of range")
            previous = self.data.get("manual_temperatures")
            updated = dict(previous or {})
            if updated.get(car_id) == value:
                return value
            updated[car_id] = value
            self.data["manual_temperatures"] = updated
            try:
                await self.save()
            except Exception:
                if previous is None:
                    self.data.pop("manual_temperatures", None)
                else:
                    self.data["manual_temperatures"] = previous
                raise
            return value

    async def climate(self, car, p):
        s = self.state(car,"climate.climate")
        if not s or s.state in ("unavailable","unknown"):
            raise HomeAssistantError("Climate unavailable")
        mode = p["mode"]
        if mode == "high":
            if "high" not in s.attributes.get("preset_modes",[]):
                raise HomeAssistantError("HIGH preset unavailable")
            await self.call(car,"climate.climate","set_preset_mode",preset_mode="high")
            return
        if mode not in s.attributes.get("hvac_modes",[]):
            raise HomeAssistantError("Unsupported climate mode")
        if mode != "off":
            temp = p["temperature"]
            if not s.attributes.get("min_temp",17) <= temp <= s.attributes.get("max_temp",33):
                raise HomeAssistantError("Temperature out of range")
            if self.is_urban(car) and mode in ("heat", "cool", "heat_cool"):
                # This is local in MG SAIC 2.0.0, and clears a previous HIGH
                # temperature override when the user selects a different value.
                # Prefer the documented plain target number when present; both
                # paths are local aliases in MG SAIC. Never start a second time.
                target=self.state(car,"number.climate_target_temperature")
                if target and target.state not in ("unknown","unavailable"):
                    await self.call(car,"number.climate_target_temperature","set_value",value=temp)
                else:
                    await self.call(car,"climate.climate","set_temperature",temperature=temp)
                def local_values():
                    values={}
                    climate=self.state(car,"climate.climate")
                    number_state=self.state(car,"number.climate_target_temperature")
                    if climate: values["climate_target"]=numeric(climate.attributes.get("temperature"))
                    if number_state: values["number_target"]=numeric(number_state.state)
                    return values
                values=local_values()
                known=[v for v in values.values() if v is not None]
                # HA may publish the two aliases a fraction of a second apart.
                # This is local observation only, no additional command to the car.
                for _ in range(5):
                    if not known or all(abs(v-temp)<=.1 for v in known):break
                    await asyncio.sleep(.2)
                    values=local_values()
                    known=[v for v in values.values() if v is not None]
                # The actual car setpoint is not returned by the SAIC API.
                await self.log(car["id"],"climate_temperature","target_preflight",json.dumps({"requested":temp,**values,"vehicle_target_verified":False}))
                if known and any(abs(v-temp)>.1 for v in known):
                    raise HomeAssistantError("Local climate target did not synchronize")
                await self.call(car,"switch.air_conditioning","turn_on")
                return
            await self.call(car,"climate.climate","set_temperature",temperature=temp)
        await self.call(car,"climate.climate","set_hvac_mode",hvac_mode=mode)

    def guard(self, car, p):
        def val(key):
            s = self.state(car,key)
            return s.state if s else "unknown"
        if val("lock.lock") != "locked":
            return "vehicle_not_locked_or_unknown"
        if val("sensor.power_mode") != "off":
            return "vehicle_not_parked_or_unknown"
        if val("sensor.data_freshness") != "live":
            return "data_not_live"
        last = self.state(car,"sensor.last_update_time")
        stamp = dt_util.parse_datetime(last.state) if last else None
        if not stamp or stamp.tzinfo is None or not 0 <= (dt_util.utcnow()-stamp).total_seconds() <= 3600:
            return "data_too_old"
        try:
            if float(val("sensor.state_of_charge")) < p["min_soc"]:
                return "low_soc"
            if p.get("max_outside") is not None:
                outside=self.outside(car)["value"]
                if outside is None: return "outside_temperature_unknown"
                if outside > p["max_outside"]: return "outside_temperature"
        except (ValueError,TypeError):
            return "condition_unknown"
        if val("switch.holiday_mode") == "on":
            return "holiday_mode"
        if val("binary_sensor.hvac_status") != "off":
            return "climate_already_running_or_unknown"
        return None

    async def execute(self, car, action, fn, reserved=False):
        cid = car["id"]
        if self.stopped or (cid in self.running and not reserved):
            raise HomeAssistantError("Another command is in progress or manager unloaded")
        self.running.add(cid)
        try:
            await self.log(cid,action,"sending",json.dumps(self.snapshot(car),ensure_ascii=False))
            await fn()
            await self.log(cid,action,"submitted_unconfirmed",json.dumps(self.snapshot(car),ensure_ascii=False))
        except Exception as exc:
            await self.log(cid,action,"error",type(exc).__name__ + (": " + str(exc) if isinstance(exc, HomeAssistantError) and str(exc).startswith("MG SAIC:") else ""))
            raise
        finally:
            if not reserved:
                self.running.discard(cid)

    def cycles(self, car, p):
        mode = p.get("cycles", "single")
        if mode == "double": return 2
        if mode == "auto":
            value=self.outside(car)["value"]
            return 2 if value is not None and value < p.get("double_below",0) else 1
        return 1

    async def urban_seat_on(self, car, side, expected_state=None):
        """One physical heating level: select Low locally, then activate once."""
        select_key = "select.heated_seat_front_" + side + "_level"
        switch_key = "switch.heated_seat_front_" + side
        level = self.state(car, select_key)
        if not level or level.state == "unavailable" or "low" not in level.attributes.get("options", []):
            raise HomeAssistantError("Urban seat level 1 unavailable")
        if expected_state is not None:
            current = self.state(car, switch_key)
            if not current or current.state != expected_state:
                raise HomeAssistantError("Vehicle state changed")
        if level.state != "low":
            await self.call(car, select_key, "select_option", option="low")
            level = self.state(car, select_key)
            if not level or level.state != "low":
                raise HomeAssistantError("Urban seat level 1 not reported")
        # Guard the switch after the local select too. Only this call reaches the car.
        await self.call(car, switch_key, "turn_on", **({"expected_state": expected_state} if expected_state is not None else {}))

    async def comfort(self, car, p):
        # Front defrost is a separate HVAC mode, never send both starts.
        if p.get("front_defrost"):
            await self.call(car,"switch.front_defrost","turn_on")
        elif p.get("climate_enabled", True):
            await self.climate(car,p)
        for side in ("left", "right"):
            level = p.get("seat_"+side, "off")
            if level != "off":
                if self.is_urban(car):
                    await self.urban_seat_on(car, side)
                else:
                    await self.call(car,"select.heated_seat_front_"+side+"_level","select_option",option=level)
                    await self.call(car,"switch.heated_seat_front_"+side,"turn_on")
        for field,key in (("steering","heated_steering_wheel"),("rear_defrost","rear_window_defrost"),("battery_heat","battery_heating")):
            if p.get(field): await self.call(car,"switch."+key,"turn_on")

    async def cycle_refresh(self, car, name):
        try:
            await self.execute(car,name,lambda:self.call(car,"button.update_vehicle_data","press"))
        except Exception:
            _LOGGER.warning("MG second cycle refresh failed")

    async def tick(self, now):
        if self.stopped or self.tick_lock.locked(): return
        async with self.tick_lock:
            for car in self.vehicles().values():
                try: await self.recover_last_charge(car)
                except Exception: _LOGGER.debug("MG last charge recovery unavailable",exc_info=True)
                try: await self.observe_charge_curve(car)
                except Exception: _LOGGER.exception("MG charge curve observation failed")
                try: await self.observe(car)
                except Exception: _LOGGER.exception("MG telemetry observation failed")
                if getattr(self,"safety_alerts",None):
                    try: await self.safety_alerts.tick(car)
                    except Exception: _LOGGER.exception("MG safety alert observation failed")
            await self.run_schedules(now)
            if getattr(self,"gps_prune_day",None) != now.date():
                self.gps_prune_day=now.date()
                if self.prune_routes():
                    async with self.lock: await self.save()

    async def run_schedules(self, now):
        now = dt_util.as_local(now)
        for p in list(self.data["programs"]):
            if not p["enabled"]: continue
            car = self.vehicles().get(p["car"])
            if not car: continue
            for day in (now.date(), now.date()+timedelta(days=1)):
                if day.weekday() not in p["days"]: continue
                hour,minute = map(int,p["time"].split(":"))
                departure = now.replace(year=day.year,month=day.month,day=day.day,hour=hour,minute=minute,second=0,microsecond=0)
                date = day.isoformat()
                cycles = self.cycles(car,p)
                first = departure-timedelta(minutes=10*cycles) if p.get("departure",False) else departure
                second = first+timedelta(minutes=10)
                prior = p.get("last_run") == date
                if prior:
                    if p.get("second_pending") != date: continue
                    st = self.state(car,"binary_sensor.hvac_status")
                    stamp = self.stamp(car)
                    started = dt_util.parse_datetime(p.get("first_started", ""))
                    if not started or started.tzinfo is None:
                        # Old pending schedules cannot be replayed safely after upgrade.
                        p.pop("second_pending",None); await self.save()
                        await self.log(p["car"],p["name"],"skipped","missing_first_cycle_timestamp")
                        continue
                    if st and st.state == "on" and stamp and stamp >= started and p.get("first_seen_on") != date and self.snapshot(car)["freshness"] == "live":
                        p["first_seen_on"] = date; await self.save()
                        await self.log(p["car"],p["name"],"first_cycle_observed_on",json.dumps(self.snapshot(car)))
                    # Wait until ten minutes after actual first command, not just
                    # the nominal start. At most one extra refresh per program.
                    due = max(second, dt_util.as_local(started)+timedelta(minutes=10))
                    deadline = min(second+timedelta(minutes=3), departure) if p.get("departure",False) else second+timedelta(minutes=3)
                    if now < due: continue
                    if now >= deadline:
                        p.pop("second_pending",None); await self.save()
                        await self.log(p["car"],p["name"],"skipped","second_cycle_timeout: "+json.dumps({"first_seen_on":p.get("first_seen_on")==date,"refresh_requested":p.get("second_refresh_requested")==date,"state":self.snapshot(car)}))
                        continue
                    error = self.error_marker(car)
                    if error and error not in ("unknown","unavailable") and error != p.get("first_error_marker"):
                        p.pop("second_pending",None); await self.save()
                        await self.log(p["car"],p["name"],"skipped","command_error_since_first_cycle")
                        continue
                    fresh_off = bool(st and st.state == "off" and stamp and stamp >= due-timedelta(seconds=10) and self.snapshot(car)["freshness"]=="live")
                    if not fresh_off or p.get("first_seen_on") != date:
                        if p.get("second_refresh_requested") != date and now >= due+timedelta(seconds=15) and p["car"] not in self.running:
                            refresh = self.state(car,"binary_sensor.data_refresh")
                            # Never wake a car that now appears to be driving or unlocked.
                            if self.snapshot(car)["power_mode"] != "off" or not self.state(car,"lock.lock") or self.state(car,"lock.lock").state != "locked" or (self.state(car,"switch.holiday_mode") and self.state(car,"switch.holiday_mode").state=="on"):
                                p.pop("second_pending",None); await self.save()
                                await self.log(p["car"],p["name"],"skipped","vehicle_not_parked_or_locked")
                                continue
                            if refresh and refresh.state == "off":
                                p["second_refresh_requested"] = date; await self.save()
                                await self.log(p["car"],p["name"],"second_cycle_refresh",json.dumps(self.snapshot(car)))
                                task = self.hass.async_create_task(self.cycle_refresh(car,p["name"]+" / refresh"))
                                self.refresh_tasks.add(task)
                                task.add_done_callback(self.refresh_tasks.discard)
                        continue
                    if p["car"] in self.running: continue
                    reason = self.guard(car,p)
                    async with self.lock:
                        if p.get("second_pending") != date or p not in self.data["programs"]: continue
                        p.pop("second_pending",None); await self.save()
                    if reason: await self.log(p["car"],p["name"],"skipped",reason); continue
                    if dt_util.now() >= deadline: await self.log(p["car"],p["name"],"skipped","second_cycle_deadline"); continue
                    try:
                        self.begin_cycle(car,p["name"]+" / 2")
                        await self.execute(car,p["name"]+" / 2",lambda: self.call(car,"switch.front_defrost","turn_on") if p.get("front_defrost") else self.climate(car,p))
                    except Exception:
                        self.active_cycles.pop(car["id"],None)
                        _LOGGER.warning("MG second cycle failed")
                    continue
                if not first <= now < first+timedelta(minutes=1): continue
                async with self.lock:
                    if p.get("last_run") == date or p not in self.data["programs"]: continue
                    p["last_run"] = date
                    skip = p.pop("skip_next",False)
                    p.pop("second_pending",None)
                    p.pop("first_seen_on",None)
                    p.pop("second_refresh_requested",None)
                    await self.save()
                reason = "skip_next" if skip else "another_command_in_progress" if p["car"] in self.running else self.guard(car,p)
                if reason: await self.log(p["car"],p["name"],"skipped",reason); continue
                try:
                    await self.log(p["car"],p["name"],"schedule_decision",json.dumps({"departure":departure.isoformat(),"first":first.isoformat(),"cycles":cycles,"settings":{k:p.get(k) for k in ("mode","temperature","front_defrost","climate_enabled","seat_left","seat_right","steering","rear_defrost","battery_heat")},"state":self.snapshot(car)}))
                    first_started = dt_util.utcnow()
                    first_error = self.error_marker(car)
                    if p.get("climate_enabled",True) or p.get("front_defrost"): self.begin_cycle(car,p["name"]+" / 1")
                    await self.execute(car,p["name"],lambda: self.comfort(car,p))
                    if cycles == 2 and (p.get("climate_enabled",True) or p.get("front_defrost")):
                        async with self.lock:
                            p["second_pending"] = date
                            p["first_started"] = first_started.isoformat()
                            p["first_error_marker"] = first_error
                            await self.save()
                except Exception:
                    self.active_cycles.pop(car["id"],None)
                    _LOGGER.warning("Scheduled MG comfort request failed")

    async def start(self):
        self.data = await self.store.async_load() or self.data
        self.photos = await self.photo_store.async_load() or {}
        self.receipts = await self.receipt_store.async_load() or {}
        self.charge_curves = await self.charge_curve_store.async_load() or {}
        self.charge_pending = await self.charge_pending_store.async_load() or {"samples":{},"live_start":{}}
        self.charge_pending.setdefault("samples",{})
        self.charge_pending.setdefault("live_start",{})
        charging.migrate(self.data.setdefault("charges", []))
        for row in sorted(self.data["charges"],key=lambda r:r.get("end_ts") or "",reverse=True)[:10]:
            end=parse_time(row.get("end_ts"))
            if end and timedelta(0)<=dt_util.utcnow()-end<=timedelta(days=7):
                if row.get("origin") in ("mg","observed") and self.charge_pending["samples"].get(row["car"]):
                    try: await self.archive_charge_curve(row)
                    except Exception: _LOGGER.debug("Pending curve recovery unavailable",exc_info=True)
                self.schedule_charge_meters(row)
        self.data.setdefault("trips", [])
        self.data.setdefault("trip_samples", {})
        self.alert_unsub = self.hass.bus.async_listen("mobile_app_notification_action",self.safety_alerts.action)
        self.gps_unsub = self.hass.bus.async_listen("state_changed",self.gps_changed)
        self.trip_unsub = self.hass.bus.async_listen("mg_saic_trip_completed",self.trip_completed)
        self.charge_unsub = self.hass.bus.async_listen("mg_saic_charge_completed",self.charge_completed)
        self.energy_unsub = self.hass.bus.async_listen("home_energy_manager_ev_charge_completed",self.energy_charge_completed)
        self.unsub = async_track_time_interval(self.hass,self.tick,timedelta(seconds=15))
        # Recover only the last trip published by MG SAIC, if available. No API call.
        for car in self.vehicles().values():
            try: await self.recover_last_charge(car)
            except Exception: _LOGGER.debug("Initial last charge recovery unavailable",exc_info=True)
            try: await self.observe_charge_curve(car)
            except Exception: _LOGGER.debug("Initial charge observation unavailable",exc_info=True)
            try: await self.recover_orphan_curves(car)
            except Exception: _LOGGER.debug("Orphan charge recovery unavailable",exc_info=True)
            st = self.state(car,"sensor.last_trip_distance")
            if st and st.attributes.get("end_ts"):
                await self.record_trip(car,dict(st.attributes))
            self.schedule_history(car,30)

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/get"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    if m is None:
        connection.send_error(msg["id"],"not_loaded","MG Vehicle Manager is not loaded")
        return
    for car in m.vehicles().values():
        m.command_tracker.unsynced(car, "climate")
    connection.send_result(msg["id"], {"cars":list(m.vehicles().values()), **{k:v for k,v in m.data.items() if k != "trip_samples"}, "active_cycles":{cid:{"name":c["name"],"started":c["started"].isoformat(),"seen_on":c["seen_on"],"request_error":c.get("request_error",False),"initial_inside":c["initial"].get("inside")} for cid,c in m.active_cycles.items()}, "gps_counts":{cid:len(pts) for cid,pts in m.gps_points.items()}, "health":await dependency_health(hass,m.vehicles()), "photo_revisions":{cid:p["revision"] for cid,p in m.photos.items()}, "command_receipts":{cid:m.command_tracker.public(cid) for cid in m.vehicles() if m.command_tracker.public(cid)}, "climate_cache_receipts":{cid:m.command_tracker.public(cid, cache=True) for cid in m.vehicles() if m.command_tracker.public(cid, cache=True)}, "alert_notify_services":m.safety_alerts.services(),"alert_status":{cid:m.safety_alerts.status(cid) for cid in m.vehicles()}, "catalog":m.catalog,"charge_live":m.charge_live(),"outside_values":{cid:m.outside(car) for cid,car in m.vehicles().items()}})

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/program",vol.Required("operation"):vol.In(["save","delete","skip"]),vol.Required("program"):dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_program(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    if m is None:
        connection.send_error(msg["id"],"not_loaded","MG Vehicle Manager is not loaded")
        return
    p = msg["program"]
    try:
        async with m.lock:
            old = next((x for x in m.data["programs"] if x["id"] == p.get("id")),None)
            if msg["operation"] == "delete" and old:
                m.data["programs"].remove(old)
            elif msg["operation"] == "skip" and old:
                old["skip_next"] = not old.get("skip_next",False)
            elif msg["operation"] == "save":
                schema = vol.Schema({vol.Required("car"):str,vol.Required("name"):vol.All(str,vol.Length(min=1,max=80)),vol.Required("time"):vol.Match(r"^(?:[01]\d|2[0-3]):[0-5]\d$"),vol.Required("days"):vol.All([vol.All(int,vol.Range(min=0,max=6))],vol.Length(min=1,max=7)),vol.Required("enabled"):bool,vol.Required("mode"):vol.In(["heat","cool","heat_cool","fan_only","high"]),vol.Required("temperature"):vol.All(vol.Coerce(int),vol.Range(min=17,max=33)),vol.Required("min_soc"):vol.All(vol.Coerce(int),vol.Range(min=0,max=100)),vol.Optional("max_outside"):vol.Any(None,vol.All(vol.Coerce(float),vol.Range(min=-50,max=60))),vol.Optional("departure",default=True):bool,vol.Optional("cycles",default="single"):vol.In(["single","double","auto"]),vol.Optional("double_below",default=0):vol.All(vol.Coerce(float),vol.Range(min=-30,max=20)),vol.Optional("climate_enabled",default=True):bool,vol.Optional("front_defrost",default=False):bool,vol.Optional("rear_defrost",default=False):bool,vol.Optional("steering",default=False):bool,vol.Optional("battery_heat",default=False):bool,vol.Optional("seat_left",default="off"):vol.In(["off","low","medium","high"]),vol.Optional("seat_right",default="off"):vol.In(["off","low","medium","high"])},extra=vol.REMOVE_EXTRA)
                new = schema(p)
                vehicle = m.vehicles().get(new["car"])
                if not vehicle:
                    raise ValueError("Vehicle missing")
                if m.is_urban(vehicle):
                    for key in ("seat_left", "seat_right"):
                        if new[key] != "off": new[key] = "low"
                new.update(id=old["id"] if old else uuid4().hex,last_run=old.get("last_run") if old else None,skip_next=old.get("skip_next",False) if old else False)
                if old: m.data["programs"].remove(old)
                m.data["programs"].append(new)
            else:
                raise ValueError("Program missing")
            await m.save()
        connection.send_result(msg["id"],m.data["programs"])
    except (ValueError,vol.Invalid) as exc:
        connection.send_error(msg["id"],"invalid_program",str(exc))

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/production_year",vol.Required("car"):str,vol.Required("year"):vol.Any(None,int)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_production_year(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    if not m:
        connection.send_error(msg["id"], "not_loaded", "Manager not loaded")
        return
    try:
        year = await m.save_production_year(msg["car"], msg["year"])
    except ValueError as exc:
        connection.send_error(msg["id"], "invalid_production_year", str(exc))
        return
    except Exception:
        _LOGGER.exception("Unable to save vehicle production year")
        connection.send_error(msg["id"], "save_failed", "Unable to save vehicle production year")
        return
    connection.send_result(msg["id"], {"year": year})

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/manual_temperature",vol.Required("car"):str,vol.Required("temperature"):vol.All(int,vol.Range(min=17,max=33))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_manual_temperature(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    if not m:
        connection.send_error(msg["id"], "not_loaded", "Manager not loaded")
        return
    try:
        value = await m.save_manual_temperature(msg["car"], msg["temperature"])
    except ValueError as exc:
        connection.send_error(msg["id"], "invalid_temperature", str(exc))
        return
    except Exception:
        _LOGGER.exception("Unable to save manual climate temperature")
        connection.send_error(msg["id"], "save_failed", "Unable to save manual climate temperature")
        return
    connection.send_result(msg["id"], {"temperature": value})

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/climate",vol.Required("car"):str,vol.Required("mode"):vol.In(["off","heat","cool","heat_cool","fan_only","high"]),vol.Required("temperature"):vol.All(vol.Coerce(int),vol.Range(min=17,max=33)),vol.Optional("expected_hvac_state"):vol.In(["on","off"])})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_climate(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    if m is None:
        connection.send_error(msg["id"],"not_loaded","MG Vehicle Manager is not loaded")
        return
    car = m.vehicles().get(msg["car"])
    if not car:
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing")
        return
    expected = msg.get("expected_hvac_state")
    hvac = m.state(car,"binary_sensor.hvac_status")
    if expected is not None and (not hvac or hvac.state != expected):
        connection.send_error(msg["id"],"state_changed","Vehicle state changed; check the current action")
        return
    try:
        if car["id"] in m.running: raise HomeAssistantError("Another command in progress")
        target = "off" if msg["mode"] == "off" else "on"
        if m.command_tracker.unsynced(car, "climate"):
            connection.send_error(msg["id"], "state_changed", "Awaiting Home Assistant state synchronization; refresh the vehicle")
            return
        if expected in ("on", "off") and expected != target:
            receipt = m.command_tracker.start(car, "climate", target, "climate", lambda:m.manual_climate(car,msg))
            connection.send_result(msg["id"], {"status":"queued", "command_id":receipt["id"]})
            return
        await m.execute(car,"climate",lambda:m.manual_climate(car,msg))
        connection.send_result(msg["id"],{"status":"submitted_unconfirmed"})
    except HomeAssistantError as exc:
        if str(exc) == "Vehicle state changed":
            connection.send_error(msg["id"],"state_changed","Vehicle state changed; check the current action")
        else:
            connection.send_error(msg["id"],"command_failed","Command failed; see journal")
    except Exception:
        connection.send_error(msg["id"],"command_failed","Command failed; see journal")

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/command",vol.Required("car"):str,vol.Required("entity"):str,vol.Required("service"):str,vol.Optional("parameters",default={}):dict,vol.Optional("expected_state"):vol.In(["on","off","locked","unlocked"])})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_command(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    car = m.vehicles().get(msg["car"]) if m else None
    entity = msg["entity"]
    allowed = {"switch":{"turn_on":set(),"turn_off":set()},"button":{"press":set()},"lock":{"lock":set(),"unlock":set()},"select":{"select_option":{"option"}},"number":{"set_value":{"value"}},"time":{"set_value":{"time"}},"datetime":{"set_value":{"datetime"}}}
    params = msg["parameters"]
    keys = allowed.get(entity.split(".")[0],{}).get(msg["service"])
    if not car or entity not in car["all"] or keys is None or set(params)!=keys:
        connection.send_error(msg["id"],"invalid_command","Invalid vehicle command"); return
    expected = msg.get("expected_state")
    if expected is not None:
        expected_for_service = {"lock":"unlocked","unlock":"locked","turn_on":"off","turn_off":"on"}.get(msg["service"])
        current_state = hass.states.get(entity)
        if expected_for_service != expected or not current_state or current_state.state != expected:
            connection.send_error(msg["id"],"state_changed","Vehicle state changed; check the current action")
            return
    try:
        # A manual live refresh uses a fresh MG timestamp as proof,
        # not completion of the underlying service or the data-refresh spinner.
        if entity == car["entities"].get("button.update_vehicle_data") and msg["service"]=="press":
            receipt=m.command_tracker.start(car,"refresh","live",entity,lambda:m.entity_call(car,entity,"press"))
            connection.send_result(msg["id"],{"status":"queued","command_id":receipt["id"]})
            return
        # Physical toggles: return a receipt immediately, observe independently.
        target = {"turn_on":"on","turn_off":"off","lock":"locked","unlock":"unlocked"}.get(msg["service"])
        kind = ("climate" if entity == car["entities"].get("switch.air_conditioning")
                else "lock" if entity == car["entities"].get("lock.lock") else None)
        if kind and m.command_tracker.unsynced(car, kind):
            connection.send_error(msg["id"], "state_changed", "Awaiting Home Assistant state synchronization; refresh the vehicle")
            return
        if kind and expected is not None and target and expected != target:
            # AC switch and physical HVAC binary status must agree before dispatch.
            hvac = m.state(car, "binary_sensor.hvac_status") if kind == "climate" else None
            if kind == "climate" and (not hvac or hvac.state != expected):
                connection.send_error(msg["id"], "state_changed", "Vehicle state changed; check the current action")
                return
            receipt = m.command_tracker.start(car,kind,target,entity,lambda:m.entity_call(car,entity,msg["service"],expected_state=expected,**params))
            connection.send_result(msg["id"], {"status":"queued", "command_id":receipt["id"]})
            return
        # Normalize Urban commands from every panel, including older card versions.
        side = next((side for side in ("left", "right") if car["entities"].get("switch.heated_seat_front_"+side) == entity), None)
        seat_select = any(car["entities"].get("select.heated_seat_front_"+side+"_level") == entity for side in ("left", "right"))
        if m.is_urban(car) and seat_select and msg["service"] == "select_option" and params.get("option") not in ("off","low"):
            connection.send_error(msg["id"],"invalid_command","MG4 Urban supports one seat heating level"); return
        if m.is_urban(car) and side and msg["service"] == "turn_on":
            await m.execute(car,entity,lambda:m.urban_seat_on(car,side,expected_state=expected))
        else:
            await m.execute(car,entity,lambda:m.entity_call(car,entity,msg["service"],expected_state=expected,**params))
        connection.send_result(msg["id"],{"status":"submitted_unconfirmed"})
    except HomeAssistantError as exc:
        if str(exc) == "Vehicle state changed":
            connection.send_error(msg["id"],"state_changed","Vehicle state changed; check the current action")
        else:
            connection.send_error(msg["id"],"command_failed","Command failed; see journal")
    except Exception:
        connection.send_error(msg["id"],"command_failed","Command failed; see journal")

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/command_status",vol.Required("car"):str,vol.Required("command_id"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_command_status(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    receipt = m.command_tracker.public(msg["car"], msg["command_id"]) if m and msg["car"] in m.vehicles() else None
    if receipt is None:
        connection.send_error(msg["id"], "receipt_missing", "Command receipt unavailable")
        return
    connection.send_result(msg["id"], receipt)

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/capacity",vol.Required("car"):str,vol.Required("capacity"):vol.Any(None,vol.All(vol.Coerce(float),vol.Range(min=1,max=200)))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_capacity(hass, connection, msg):
    m = hass.data[DOMAIN].get("manager")
    if not m or msg["car"] not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing")
        return
    async with m.lock:
        capacities = m.data.setdefault("capacities", {})
        if msg["capacity"] is None:
            capacities.pop(msg["car"],None)
        else:
            capacities[msg["car"]] = msg["capacity"]
        await m.save()
    connection.send_result(msg["id"],dict(capacities))

@websocket_api.websocket_command({
    vol.Required("type"):DOMAIN+"/safety_alerts",vol.Required("car"):str,
    vol.Required("enabled"):bool,vol.Required("notify"):str,
    vol.Required("categories"):[vol.In(list(DEFAULT_DELAYS))],
    vol.Required("delays"):{vol.Required(k):vol.All(int,vol.Range(min=60,max=3600)) for k in DEFAULT_DELAYS},
    vol.Optional("phone_tracker",default=""):str,vol.Optional("vehicle_tracker",default=""):str,
    vol.Optional("distance_m",default=30):vol.All(int,vol.Range(min=10,max=500)),
    vol.Optional("except_zones",default=[]):[str],
    vol.Optional("language",default="ro"):vol.In(["ro","en","de"])
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_safety_alerts(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager")
    cid=msg["car"]
    if not m or cid not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    if msg["enabled"] and (msg["notify"] not in m.safety_alerts.services() or not msg["categories"]):
        connection.send_error(msg["id"],"invalid_settings","Select a mobile notification service and at least one alert");return
    for tracker in (msg["phone_tracker"],msg["vehicle_tracker"]):
        if tracker and (not tracker.startswith("device_tracker.") or not hass.states.get(tracker)):
            connection.send_error(msg["id"],"invalid_tracker","Select a device_tracker entity");return
    if len(msg["except_zones"])>30 or any(not z.startswith("zone.") or not hass.states.get(z) for z in msg["except_zones"]):
        connection.send_error(msg["id"],"invalid_zone","Select registered zones");return
    cfg={k:msg[k] for k in ("enabled","notify","categories","delays","phone_tracker","vehicle_tracker","distance_m","except_zones","language")}
    cfg["categories"]=list(dict.fromkeys(cfg["categories"]))
    cfg["except_zones"]=list(dict.fromkeys(cfg["except_zones"]))
    async with m.lock:
        m.data.setdefault("safety_alerts",{})[cid]=cfg
        await m.save()
    m.safety_alerts.reset(cid)
    connection.send_result(msg["id"],cfg)

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/gps",vol.Required("car"):str,vol.Required("tracker"):str,vol.Optional("gate",default=""):str,vol.Optional("days",default=30):vol.In([7,30,90,180,365,0]),vol.Optional("erase",default=False):bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_gps(hass, connection, msg):
    m=hass.data[DOMAIN].get("manager")
    cid=msg["car"]
    if not m or cid not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing"); return
    tracker=msg["tracker"]; gate=msg["gate"]
    if tracker and (not tracker.startswith("device_tracker.") or not hass.states.get(tracker)):
        connection.send_error(msg["id"],"invalid_tracker","Select a device_tracker entity"); return
    if gate and (not gate.startswith("binary_sensor.") or not hass.states.get(gate)):
        connection.send_error(msg["id"],"invalid_gate","Select a binary_sensor entity"); return
    async with m.lock:
        settings=m.data.setdefault("gps_settings",{})
        settings[cid]={"tracker":tracker,"gate":gate,"days":msg["days"]}
        m.gps_points.pop(cid,None)
        if msg["erase"]:
            for row in m.data.get("trips",[]):
                if row["car"]==cid: row.pop("route",None)
        m.prune_routes()
        await m.save()
    connection.send_result(msg["id"],settings)

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/recover_history",vol.Required("car"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_recover_history(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager")
    car=m.vehicles().get(msg["car"]) if m else None
    if not car:
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    try:
        count=await m.recover_history(car)
        connection.send_result(msg["id"],{"updated":count})
    except Exception:
        _LOGGER.exception("Local Recorder recovery failed")
        connection.send_error(msg["id"],"history_unavailable","Recorder history unavailable")

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/temperature",vol.Required("car"):str,vol.Required("mode"):vol.In(["auto","mg","alternate"]),vol.Required("primary"):str,vol.Required("secondary"):str,vol.Required("threshold"):vol.All(vol.Coerce(float),vol.Range(min=1,max=15)),vol.Required("radius"):vol.All(vol.Coerce(float),vol.Range(min=1,max=100))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_temperature(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager")
    if not m or msg["car"] not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    for k in ("primary","secondary"):
        eid=msg[k]
        if eid:
            st=hass.states.get(eid)
            if not st or not (eid.startswith("weather.") or (eid.startswith("sensor.") and st.attributes.get("unit_of_measurement") in ("°C","°F","C","F"))):
                connection.send_error(msg["id"],"invalid_source","Select a temperature sensor or weather entity");return
    async with m.lock:
        m.data.setdefault("temperature_settings",{})[msg["car"]]={k:msg[k] for k in ("mode","primary","secondary","threshold","radius")}
        await m.save()
    connection.send_result(msg["id"],True)

COLORS = ['dover_white', 'pebble_black', 'camden_grey', 'brighton_blue', 'cosmic_silver', 'stone_green', 'dynamic_red', 'windsor_violet', 'kensington_blue_design', 'dynamic_red_design']

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/appearance",vol.Required("car"):str,vol.Required("theme"):vol.In(["auto","light","dark"]),vol.Required("color"):vol.In(COLORS),vol.Optional("back_mode"):vol.In(["history","dashboard","off"]),vol.Optional("back_path"):vol.All(str,vol.Length(min=1,max=512)),vol.Optional("coffee_header"):bool,vol.Optional("image_mode"):vol.In(["auto","catalog","custom","generic"]),vol.Optional("photo_scale"):vol.All(vol.Coerce(int),vol.Range(min=50,max=150)),vol.Optional("photo_x"):vol.All(vol.Coerce(int),vol.Range(min=-30,max=30)),vol.Optional("photo_y"):vol.All(vol.Coerce(int),vol.Range(min=-30,max=30))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_appearance(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager")
    if not m or msg["car"] not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    path=msg.get("back_path")
    if path is not None and (not path.startswith("/") or path.startswith("//") or "\\" in path or any(ord(c)<32 or ord(c)==127 for c in path)):
        connection.send_error(msg["id"],"invalid_path","Use a local Home Assistant path starting with / (e.g. /lovelace/0)");return
    async with m.lock:
        entry=m.data.setdefault("appearance",{}).setdefault(msg["car"],{})
        entry.update({k:msg[k] for k in ("theme","color","back_mode","back_path","coffee_header","image_mode","photo_scale","photo_x","photo_y") if k in msg})
        await m.save()
    connection.send_result(msg["id"],dict(m.data["appearance"]))

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/photo",vol.Required("car"):str,vol.Required("operation"):vol.In(["get","save","delete"]),vol.Optional("photo"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_photo(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager")
    car=msg["car"]
    if not m or car not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    op=msg["operation"]
    async with m.lock:
        if op=="get":
            connection.send_result(msg["id"],m.photos.get(car));return
        updated=dict(m.photos)
        if op=="save":
            try:
                photo=await hass.async_add_executor_job(validate_photo,msg.get("photo"))
            except ValueError as exc:
                connection.send_error(msg["id"],"invalid_photo",str(exc));return
            updated[car]={"photo":photo,"revision":uuid4().hex}
        else:
            updated.pop(car,None)
        await m.photo_store.async_save(updated)
        m.photos=updated
    connection.send_result(msg["id"],m.photos.get(car))

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/charge_settings",vol.Required("car"):str,vol.Required("settings"):dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_charge_settings(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager");cid=msg["car"]
    if not m or cid not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    raw=msg["settings"]
    try:
        defaults=charging.validate_details({k:raw[k] for k in ("currency","grid_rate","solar_rate","battery_rate") if k in raw})
        meters={}
        for k in charging.METERS:
            eid=raw.get("meters",{}).get(k,"")
            if eid:
                st=hass.states.get(eid)
                if not isinstance(eid,str) or not eid.startswith("sensor.") or not st or st.attributes.get("unit_of_measurement") not in ("Wh","kWh") or st.attributes.get("state_class") not in ("total","total_increasing"):
                    raise ValueError("Select dedicated cumulative energy sensors (Wh/kWh)")
                if eid in meters.values():raise ValueError("Duplicate meter")
                meters[k]=eid
        cfg={**defaults,"meters":meters,"notify":raw.get("notify") is True,"energy_import":raw.get("energy_import") is True,"auto_home_meter":raw.get("auto_home_meter") is True and "wall_kwh" in meters}
        async with m.lock:
            m.data.setdefault("charge_settings",{})[cid]=cfg
            await m.save()
        connection.send_result(msg["id"],cfg)
    except (ValueError,TypeError,AttributeError) as exc:connection.send_error(msg["id"],"invalid_settings",str(exc))

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/charge_session",vol.Required("car"):str,vol.Required("operation"):vol.In(["save","delete","meters","receipt_get","receipt_save","receipt_delete","ocr","ocr_text","curve"]),vol.Optional("session",default={}):dict,vol.Optional("photo"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_charge_session(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager");cid=msg["car"];raw=msg["session"];op=msg["operation"]
    if not m or cid not in m.vehicles():
        connection.send_error(msg["id"],"vehicle_missing","Vehicle missing");return
    try:
        if op=="ocr_text":
            # The image is recognized entirely by the browser. Only bounded
            # text is parsed here; no OCR executable, network or file access.
            text=raw.get("text")
            if not isinstance(text,str) or len(text)>8000:raise ValueError("Invalid OCR text")
            from .receipt_parser import compare_passes
            result=await hass.async_add_executor_job(compare_passes,text,raw.get("passes"))
            connection.send_result(msg["id"],{"status":"ok",**result})
            return
        if op=="ocr":
            if m.ocr_busy:raise ValueError("OCR already running")
            m.ocr_busy=True
            try:result=await hass.async_add_executor_job(charging.ocr_receipt,msg.get("photo"))
            finally:m.ocr_busy=False
            connection.send_result(msg["id"],result);return
        async with m.lock:
            rows=charging.migrate(m.data.setdefault("charges",[]))
            row=next((r for r in rows if r["car"]==cid and r["id"]==raw.get("id")),None)
            if op!="save" and not row:raise ValueError("Session missing")
            if op=="curve":
                connection.send_result(msg["id"],m.charge_curves.get(row["id"],[]));return
            if op=="meters":
                if raw.get("kind")!="home":raise ValueError("Confirm home charging first")
                target=dict(row)
                cfg=dict(m.data.get("charge_settings",{}).get(cid,{}))
            elif op=="receipt_get":
                connection.send_result(msg["id"],m.receipts.get(row["id"]));return
            elif op in ("receipt_save","receipt_delete"):
                updated=dict(m.receipts)
                if op=="receipt_save":updated[row["id"]]=await hass.async_add_executor_job(validate_photo,msg.get("photo"))
                else:updated.pop(row["id"],None)
                await m.receipt_store.async_save(updated);m.receipts=updated
                row["has_receipt"]=op=="receipt_save";await m.save()
                connection.send_result(msg["id"],row);return
            elif op=="delete":
                updated=dict(m.receipts);updated.pop(row["id"],None)
                await m.receipt_store.async_save(updated);m.receipts=updated
                async with m.curve_lock:
                    if row["id"] in m.charge_curves:
                        m.charge_curves.pop(row["id"],None)
                        await m.charge_curve_store.async_save(m.charge_curves)
                ends=m.data.setdefault("deleted_charge_ends",{}).setdefault(cid,[])
                ends.append(charging.time_string(row.get("end_ts")));del ends[:-200]
                rows.remove(row);await m.save()
                connection.send_result(msg["id"],None);return
            elif op=="save":
                details=charging.validate_details(raw)
                if row is None:
                    if raw.get("id"):raise ValueError("Session missing")
                    a,b=charging.validate_times(raw.get("start_ts"),raw.get("end_ts"))
                    if not a:raise ValueError("Start time required")
                    if parse_time(b)>dt_util.utcnow()+timedelta(minutes=5):raise ValueError("Session is in the future")
                    if any(r["car"]==cid and (charging.time_string(r["end_ts"])==b or charging.overlap(r,{"start_ts":a,"end_ts":b})) for r in rows):raise ValueError("Matching session already exists; edit it instead")
                    row={"id":charging.charge_id(cid,b),"car":cid,"start_ts":a,"end_ts":b,"duration_s":(parse_time(b)-parse_time(a)).total_seconds(),"origin":"manual","kind":"unknown","capacity_kwh":numeric(m.data.get("capacities",{}).get(cid))}
                    rows.insert(0,row)
                elif row.get("origin") in ("manual","observed") and ("start_ts" in raw or "end_ts" in raw):
                    a,b=charging.validate_times(raw.get("start_ts"),raw.get("end_ts"))
                    if not a or parse_time(b)>dt_util.utcnow()+timedelta(minutes=5):raise ValueError("Invalid session dates")
                    if any(r is not row and r["car"]==cid and (charging.time_string(r["end_ts"])==b or charging.overlap(r,{"start_ts":a,"end_ts":b})) for r in rows):raise ValueError("Matching session already exists")
                    row.update(start_ts=a,end_ts=b,duration_s=(parse_time(b)-parse_time(a)).total_seconds())
                row.update(details)
                await m.save()
                connection.send_result(msg["id"],row);return
        if op=="meters":
            connection.send_result(msg["id"],await m.read_charge_meters(target,cfg))
    except (ValueError,TypeError,AttributeError) as exc:
        connection.send_error(msg["id"],"invalid_charge",str(exc))
    except Exception:
        _LOGGER.exception("Charge session operation failed")
        connection.send_error(msg["id"],"charge_error","Charge operation failed; see log")

@websocket_api.websocket_command({vol.Required("type"):DOMAIN+"/preferences",vol.Optional("language"):vol.In(["auto","ro","en","de"]),vol.Optional("setup_complete"):bool,vol.Optional("map_provider"):vol.In(["auto","ha","osm","custom","offline"]),vol.Optional("map_url"):vol.All(str,vol.Length(max=1500)),vol.Optional("map_attribution"):vol.All(str,vol.Length(max=250))})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_preferences(hass,connection,msg):
    m=hass.data[DOMAIN].get("manager")
    if not m:
        connection.send_error(msg["id"],"not_loaded","Manager not loaded");return
    async with m.lock:
        prefs=m.data.setdefault("preferences",{})
        prefs.update({k:msg[k] for k in ("language","setup_complete","map_provider","map_url","map_attribution") if k in msg})
        await m.save()
    connection.send_result(msg["id"],dict(prefs))

async def async_setup(hass, config):
    return True

async def async_setup_entry(hass, entry):
    root = Path(__file__).parent
    catalog = await hass.async_add_executor_job(lambda:json.loads((root/"catalog.json").read_text()))
    if DOMAIN not in hass.data:
        hass.data[DOMAIN] = {}
        await hass.http.async_register_static_paths([StaticPathConfig(URL,str(root/"frontend"),False)])
        for handler in (ws_get,ws_program,ws_production_year,ws_manual_temperature,ws_climate,ws_command,ws_command_status,ws_capacity,ws_safety_alerts,ws_gps,ws_temperature,ws_recover_history,ws_appearance,ws_preferences,ws_photo,ws_charge_settings,ws_charge_session):
            websocket_api.async_register_command(hass,handler)
    manager = Manager(hass,catalog)
    hass.data[DOMAIN]["manager"] = manager
    await manager.start()
    await panel_custom.async_register_panel(hass,frontend_url_path=PANEL,webcomponent_name="mg-vehicle-panel",sidebar_title="MG Vehicle Manager",sidebar_icon="mdi:car-electric",module_url=URL+"/mg-vehicle-card.js?v=1.0.0",require_admin=True)
    return True

async def async_unload_entry(hass,entry):
    manager = hass.data[DOMAIN].pop("manager",None)
    if manager:
        manager.stopped = True
        tasks = list(manager.refresh_tasks | manager.history_tasks | manager.command_tracker.tasks | manager.safety_alerts.tasks)
        for task in tasks: task.cancel()
        if tasks: await asyncio.gather(*tasks, return_exceptions=True)
    if manager and manager.unsub: manager.unsub()
    if manager and manager.trip_unsub: manager.trip_unsub()
    if manager and manager.charge_unsub: manager.charge_unsub()
    if manager and manager.energy_unsub: manager.energy_unsub()
    if manager and manager.gps_unsub: manager.gps_unsub()
    if manager and manager.alert_unsub: manager.alert_unsub()
    frontend.async_remove_panel(hass,PANEL)
    return True
