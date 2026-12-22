"""One-shot remote command receipts. Cached reads never wake the car or write HA state."""
import asyncio
import re
from datetime import datetime, timezone
from uuid import uuid4

CACHE_AT = (5, 10, 15, 25, 40, 55)
VERIFY_SECONDS = 65
CACHE_TIMEOUT = 4
CHECK_INTERVAL = .5
RECONCILE_GRACE = 3
RECONCILE_WAIT = 45
RECONCILE_BUSY_WAIT = 15
ACTIVE_REMOTE_CLIMATE = (1, 2, 3, 5)

def timestamp(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo is not None else None
    except (AttributeError, ValueError, TypeError, OverflowError):
        return None

def cache_climate_stamp(response, target, sent, now):
    """Accept only a new MG timestamp with the requested remote HVAC state."""
    if not isinstance(response, dict) or not sent:
        return None
    at = timestamp(response.get("status_time"))
    if not at or not sent < at <= now:
        return None
    fields = response.get("fields")
    if not isinstance(fields, dict):
        return None
    value = fields.get("remoteClimateStatus")
    if type(value) is not int:
        return None
    return at if (value == 0 if target == "off" else value in ACTIVE_REMOTE_CLIMATE) else None

class CommandTracker:
    def __init__(self, manager, now=None):
        self.manager = manager
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.records = {}
        self.climate_cache = {}
        self.tasks = set()
        self.cache_lock = asyncio.Lock()

    def public(self, cid, command_id=None, cache=False):
        r = (self.climate_cache if cache else self.records).get(cid)
        if not r or (command_id is not None and r["id"] != command_id):
            return None
        return {k: v.isoformat() if isinstance(v, datetime) else v
                for k, v in r.items() if not k.startswith("_")}

    def payload(self, car):
        vin = self.manager.state(car, "sensor.vin")
        if vin:
            for candidate in (vin.attributes.get("vin_full"), vin.state):
                if isinstance(candidate, str) and re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", candidate):
                    return {"vin": candidate}
        return {} if len(self.manager.vehicles()) == 1 else None

    def live_stamp(self, car, r):
        m = self.manager
        sent = r.get("sent_at")
        at = m.stamp(car)
        fresh = m.state(car, "sensor.data_freshness")
        if not sent or not at or not sent < at <= self.now() or not fresh or fresh.state != "live":
            return None
        if r["kind"] == "refresh":
            return at
        key = "binary_sensor.hvac_status" if r["kind"] == "climate" else "lock.lock"
        state = m.state(car, key)
        if not state or state.state != r["target"]:
            return None
        # The central-lock binary sensor, if available, must agree.
        if r["kind"] == "lock":
            binary = m.state(car, "binary_sensor.lock_status")
            if binary and binary.state in ("on","off") and binary.state != ("off" if r["target"] == "locked" else "on"):
                return None
        return at

    def unsynced(self, car, kind):
        """Don't let a stale HA toggle repeat a command already observed in cache."""
        r = self.climate_cache.get(car["id"])
        if kind != "climate" or not r:
            return False
        state = self.manager.state(car, "binary_sensor.hvac_status")
        if self.live_stamp(car, r):
            self.climate_cache.pop(car["id"], None)
            return False
        at = self.manager.stamp(car)
        # A newer live report may instead show a subsequent external change.
        fresh = self.manager.state(car, "sensor.data_freshness")
        if at and at > r["observed_at"] and fresh and fresh.state == "live" and state and state.state in ("on", "off"):
            self.climate_cache.pop(car["id"], None)
            return False
        return True

    def mark_sent(self, car, entity, service):
        r = self.records.get(car["id"])
        if not r or r["state"] != "queued" or r["service_done"]:
            return
        entities = car["entities"]
        if r["kind"] == "climate":
            matches = ((entity == entities.get("climate.climate") and service in ("set_hvac_mode", "set_preset_mode"))
                       or (entity == entities.get("switch.air_conditioning") and service in ("turn_on", "turn_off")))
        elif r["kind"] == "refresh":
            matches = entity == entities.get("button.update_vehicle_data") and service == "press"
        else:
            matches = entity == entities.get("lock.lock") and service in ("lock", "unlock")
        if matches:
            r.update(sent_at=self.now(), state="waiting")

    def start(self, car, kind, target, action, fn):
        cid = car["id"]
        m = self.manager
        if m.stopped or cid in m.running:
            raise RuntimeError("Another command in progress")
        if self.unsynced(car, kind):
            raise RuntimeError("Awaiting Home Assistant state synchronization")
        r = {"id": uuid4().hex, "kind": kind, "target": target, "state": "queued",
             "queued_at": self.now(), "sent_at": None, "observed_at": None,
             "source": None, "seconds": None, "service_done": False,
             "error_reported": False, "ha_synced": False, "finished": False, "cache_checks": []}
        self.records[cid] = r
        if kind == "climate":
            self.climate_cache.pop(cid, None)
        m.running.add(cid)
        try:
            task = m.hass.async_create_task(self.run(car, r, action, fn))
        except Exception:
            m.running.discard(cid)
            self.records.pop(cid, None)
            raise
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return self.public(cid)

    async def read_cache(self, car):
        m = self.manager
        if not m.hass.services.has_service("mg_saic", "read_cached_status"):
            return None
        payload = self.payload(car)
        if payload is None or self.cache_lock.locked():
            return None
        async with self.cache_lock:
            return await asyncio.wait_for(m.hass.services.async_call(
                "mg_saic", "read_cached_status", payload, blocking=True, return_response=True),
                CACHE_TIMEOUT)

    async def reconcile(self, car, r):
        """One targeted live refresh only after original command service returned.
        Never send another HVAC command, and never overlap an observed MG refresh."""
        m=self.manager
        if r["kind"]!="climate" or r["source"]!="cache" or not self.unsynced(car,"climate"):
            return
        if "button.update_vehicle_data" not in car["entities"]:
            return
        r["reconciliation"]="waiting"
        loop=asyncio.get_running_loop()
        start=loop.time()
        while not m.stopped and loop.time()-start<RECONCILE_BUSY_WAIT:
            if not self.unsynced(car,"climate"):
                r["ha_synced"]=True;r["reconciliation"]="synced";return
            refresh=m.state(car,"binary_sensor.data_refresh")
            if loop.time()-start>=RECONCILE_GRACE and refresh and refresh.state=="off":
                break
            await asyncio.sleep(CHECK_INTERVAL)
        else:
            r["reconciliation"]="manual_required";return
        r["reconciliation"]="refreshing"
        async def refresh_once():
            try:
                # The per-car reservation from start() is held throughout.
                await m.call(car,"button.update_vehicle_data","press")
            except Exception:
                r["reconciliation_error"]=True
        task=asyncio.create_task(refresh_once())
        try:
            deadline=loop.time()+RECONCILE_WAIT
            while not m.stopped and loop.time()<deadline:
                if not self.unsynced(car,"climate"):
                    r["ha_synced"]=True;r["reconciliation"]="synced"
                    break
                await asyncio.sleep(CHECK_INTERVAL)
            # Do not release the reserved vehicle while the refresh service is running.
            if not r["ha_synced"]:r["reconciliation"]="manual_required"
            await task
            if not self.unsynced(car,"climate"):
                r["ha_synced"]=True;r["reconciliation"]="synced"
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)

    async def run(self, car, r, action, fn):
        m = self.manager
        cid = car["id"]
        async def send():
            try:
                await m.execute(car, action, fn, reserved=True)
            except Exception:
                r["error_reported"] = True
            finally:
                r["service_done"] = True
                r["service_at"] = self.now()
                if not r["sent_at"]:
                    r["state"] = "not_sent"
        task = asyncio.create_task(send())
        schedule = iter(CACHE_AT)
        next_read = next(schedule, None)
        loop = asyncio.get_running_loop()
        sent_mono = None
        try:
            while not m.stopped:
                if r["sent_at"] and sent_mono is None:
                    sent_mono = loop.time()
                if r["sent_at"]:
                    at = self.live_stamp(car, r)
                    if at:
                        r["ha_synced"] = True
                        if r["kind"] == "climate":
                            self.climate_cache.pop(cid, None)
                    source = "live" if at else None
                    if r["state"] == "waiting" and not at and r["kind"] == "climate" and next_read is not None and loop.time() - sent_mono >= next_read:
                        next_read = next(schedule, None)
                        check_started=loop.time()
                        check={"elapsed_s":round(check_started-sent_mono,1)}
                        try:
                            response = await self.read_cache(car)
                            seen=timestamp(response.get("status_time")) if isinstance(response,dict) else None
                            check["mg_at"]=seen.isoformat() if seen else None
                            at = cache_climate_stamp(response, r["target"], r["sent_at"], self.now())
                            source = "cache" if at else None
                            check["result"]="match" if at else "no_match"
                            # A live report may have arrived while the cache request
                            # was in flight; prefer it, or discard superseded cache.
                            live_at = self.live_stamp(car, r)
                            if live_at:
                                at, source = live_at, "live"
                                r["ha_synced"] = True
                            elif at:
                                latest = m.stamp(car)
                                fresh = m.state(car, "sensor.data_freshness")
                                if latest and latest > at and fresh and fresh.state == "live":
                                    at, source = None, None
                        except asyncio.TimeoutError:
                            # A hung diagnostic must not create another concurrent read.
                            next_read = None
                            check["result"]="timeout"
                        except Exception:
                            check["result"]="error"
                            # A diagnostic failure isn't a command failure. Later bounded
                            # slots can try again; a timeout alone stops further reads.
                            pass
                        finally:
                            check["duration_s"]=round(loop.time()-check_started,1)
                            r["cache_checks"].append(check)
                    if r["state"] in ("waiting", "unconfirmed") and at:
                        r.update(state="confirmed", source=source, observed_at=at, confirmed_at=self.now(),
                                 seconds=round((self.now()-r["sent_at"]).total_seconds(), 1))
                        if source == "cache":
                            self.climate_cache[cid] = r
                        if r["kind"]=="climate" and getattr(m,"on_climate_confirmed",None):
                            try: await m.on_climate_confirmed(car,r["target"],at,source)
                            except Exception: pass
                        try:
                            await m.log(cid, action, "command_confirmed_"+source,
                                        "target="+r["target"]+"; MG timestamp="+at.isoformat()+"; seconds="+str(r["seconds"]))
                        except Exception:
                            pass
                    if r["state"] == "waiting" and loop.time()-sent_mono >= VERIFY_SECONDS:
                        r["state"] = "unconfirmed"
                    if r["state"] == "confirmed" and r["service_done"]:
                        if r["kind"]=="climate" and r["source"]=="cache" and not r["ha_synced"]:
                            await self.reconcile(car,r)
                        break
                    if r["state"] == "unconfirmed" and r["service_done"]:
                        break
                elif r["service_done"]:
                    break
                await asyncio.sleep(CHECK_INTERVAL)
            await task
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            r["finished"] = True
            m.running.discard(cid)
            if r["state"] in ("queued","waiting"):
                r["state"] = "unconfirmed" if r["sent_at"] else "not_sent"
            try:
                await m.log(cid, action, "command_receipt_"+r["state"],
                            "service_error="+str(r["error_reported"])+"; source="+str(r["source"])+"; cache_checks="+str(r["cache_checks"]))
            except Exception:
                pass
