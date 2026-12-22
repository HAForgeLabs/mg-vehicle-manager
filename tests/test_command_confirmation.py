"""Remote receipts and bounded read-only verification, without an HA runtime."""
import asyncio
import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("confirmation", Path(__file__).resolve().parents[1] / "custom_components/mg_vehicle_manager/command_confirmation.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
T = datetime(2026, 12, 21, 6, 51, 10, tzinfo=timezone.utc)
CAR = {"id":"car", "entities":{"climate.climate":"climate.mg","switch.air_conditioning":"switch.mg","lock.lock":"lock.mg"}}

def cached(at, code):
    return {"status_time":at.isoformat(), "fields":{"remoteClimateStatus":code}}

class ProofTests(unittest.TestCase):
    def test_strict_matching_and_timestamp(self):
        for value in (0, 1, 2, 3, 5, 6, 4, True, "0", None):
            for target in ("on","off"):
                with self.subTest(value=value,target=target):
                    expected = type(value) is int and (value == 0 if target=="off" else value in (1,2,3,5))
                    self.assertEqual(bool(mod.cache_climate_stamp(cached(T+timedelta(seconds=1), value), target, T, T+timedelta(seconds=2))),expected)
        for at in (T-timedelta(seconds=1), T, T+timedelta(seconds=3)):
            self.assertIsNone(mod.cache_climate_stamp(cached(at,0),"off",T,T+timedelta(seconds=2)))
        self.assertIsNone(mod.cache_climate_stamp({"status_time":"bad"},"off",T,T))
        self.assertIsNone(mod.cache_climate_stamp({"status_time":T.isoformat(),"fields":None},"off",T,T))

class Fake:
    def __init__(self):
        self.stopped=False
        self.running=set()
        self.now=T
        self.at=T-timedelta(seconds=2)
        self.states={"binary_sensor.hvac_status":"on","sensor.data_freshness":"live","lock.lock":"locked","binary_sensor.lock_status":"off"}
        self.cars={"car":CAR}
        self.logs=[]
        self.remote=0
        self.reads=[]
        self.response=cached(T+timedelta(seconds=1),0)
        self.support=True
        self.hass=SimpleNamespace(async_create_task=asyncio.create_task,services=self)
    def state(self,car,key):
        return SimpleNamespace(state=self.states[key],attributes={}) if key in self.states else None
    def stamp(self,car): return self.at
    def vehicles(self): return self.cars
    def has_service(self,d,s): return self.support
    async def async_call(self,d,s,payload,**kwargs):
        self.reads.append((d,s,payload,kwargs))
        self.now=T+timedelta(seconds=3)
        return self.response
    async def execute(self,car,action,fn,reserved=False):
        assert reserved
        await fn()
    async def log(self,*args): self.logs.append(args)

class TrackingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.m=Fake()
        self.t=mod.CommandTracker(self.m, now=lambda:self.m.now)
        self.patch=patch.multiple(mod,CACHE_AT=(.01,.03,.05),VERIFY_SECONDS=.10,CHECK_INTERVAL=.005)
        self.patch.start()
    async def asyncTearDown(self):
        self.patch.stop()
        for task in list(self.t.tasks):task.cancel()
        await asyncio.gather(*self.t.tasks,return_exceptions=True)
    async def wait_for(self,predicate):
        for _ in range(100):
            if predicate(): return
            await asyncio.sleep(.005)
        self.fail("condition not reached")
    async def test_confirmation_before_failed_service_and_no_duplicate(self):
        release=asyncio.Event()
        async def send():
            self.m.remote+=1
            self.t.mark_sent(CAR,"climate.mg","set_hvac_mode")
            await release.wait()
            raise RuntimeError("SAIC return code 4")
        ack=self.t.start(CAR,"climate","off","climate",send)
        self.assertEqual(ack["state"],"queued")
        await self.wait_for(lambda:self.t.public("car")["state"]=="confirmed")
        r=self.t.public("car")
        self.assertEqual(r["source"],"cache")
        self.assertFalse(r["service_done"])
        self.assertIn("car",self.m.running)
        self.assertEqual(self.m.states["binary_sensor.hvac_status"],"on")
        self.assertEqual(self.m.remote,1)
        self.assertEqual(len(self.m.reads),1)
        self.assertEqual(self.m.reads[0],("mg_saic","read_cached_status",{},{"blocking":True,"return_response":True}))
        with self.assertRaises(RuntimeError): self.t.start(CAR,"climate","off","climate",send)
        release.set()
        await self.wait_for(lambda:self.t.public("car")["finished"])
        self.assertTrue(self.t.public("car")["error_reported"])
        self.assertEqual(self.t.public("car")["state"],"confirmed")
        self.assertTrue(self.t.unsynced(CAR,"climate"))
        with self.assertRaises(RuntimeError): self.t.start(CAR,"climate","off","climate",send)
        self.m.at=T+timedelta(seconds=3);self.m.states["binary_sensor.hvac_status"]="off"
        self.assertFalse(self.t.unsynced(CAR,"climate"))
    async def test_stale_status_and_timeout_no_retry(self):
        self.m.response=cached(T-timedelta(seconds=1),0)
        async def send():
            self.m.remote+=1
            self.t.mark_sent(CAR,"climate.mg","set_hvac_mode")
        self.t.start(CAR,"climate","off","climate",send)
        await self.wait_for(lambda:self.t.public("car")["finished"])
        self.assertEqual(self.t.public("car")["state"],"unconfirmed")
        self.assertEqual(self.m.remote,1)
        self.assertEqual(len(self.m.reads),3)
    async def test_start_local_preparation_not_dispatch(self):
        async def send():
            self.t.mark_sent(CAR,"climate.mg","set_temperature")
            raise RuntimeError("local preparation failed")
        self.t.start(CAR,"climate","on","climate",send)
        await self.wait_for(lambda:self.t.public("car")["finished"])
        self.assertEqual(self.t.public("car")["state"],"not_sent")
        self.assertFalse(self.m.reads)
    async def test_live_lock_independent_of_error(self):
        async def send():
            self.m.remote+=1
            self.t.mark_sent(CAR,"lock.mg","unlock")
            self.m.now=T+timedelta(seconds=2)
            self.m.at=T+timedelta(seconds=1)
            self.m.states["lock.lock"]="unlocked";self.m.states["binary_sensor.lock_status"]="on"
            raise RuntimeError("API error")
        self.t.start(CAR,"lock","unlocked","lock",send)
        await self.wait_for(lambda:self.t.public("car")["finished"])
        self.assertEqual(self.t.public("car")["source"],"live")
        self.assertTrue(self.t.public("car")["error_reported"])
        self.assertFalse(self.m.reads)
    async def test_multi_vehicle_requires_vin(self):
        self.m.cars["other"]={}
        self.assertIsNone(self.t.payload(CAR))
        self.m.states["sensor.vin"]="LSJABCDEFG1234567"
        self.assertEqual(self.t.payload(CAR),{"vin":"LSJABCDEFG1234567"})
    async def test_without_cache_falls_back_to_live(self):
        self.m.support=False
        async def send():
            self.t.mark_sent(CAR,"climate.mg","set_hvac_mode")
            self.m.now=T+timedelta(seconds=2); self.m.at=T+timedelta(seconds=1)
            self.m.states["binary_sensor.hvac_status"]="off"
        self.t.start(CAR,"climate","off","climate",send)
        await self.wait_for(lambda:self.t.public("car")["finished"])
        self.assertEqual(self.t.public("car")["source"],"live")
        self.assertFalse(self.m.reads)

class ReconciliationTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_refresh_after_cache_confirmation(self):
        m=Fake()
        car={"id":"car","entities":{**CAR["entities"],"button.update_vehicle_data":"button.refresh"}}
        m.cars["car"]=car
        m.states["binary_sensor.data_refresh"]="off"
        tracker=mod.CommandTracker(m,now=lambda:m.now)
        refreshed=[]
        async def call(*args,**kwargs):
            refreshed.append(args)
            assert m.remote==1
            assert "car" in m.running
            m.states["binary_sensor.hvac_status"]="off"
            m.now=T+timedelta(seconds=5);m.at=T+timedelta(seconds=4)
        m.call=call
        async def send():
            m.remote+=1
            tracker.mark_sent(car,"climate.mg","set_hvac_mode")
            raise RuntimeError("SAIC 4")
        with patch.multiple(mod,CACHE_AT=(.01,),CHECK_INTERVAL=.005,VERIFY_SECONDS=.10,RECONCILE_GRACE=.005,RECONCILE_BUSY_WAIT=.05,RECONCILE_WAIT=.1):
            tracker.start(car,"climate","off","climate",send)
            await asyncio.wait_for(asyncio.gather(*tracker.tasks),1)
        r=tracker.public("car")
        self.assertEqual(r["state"],"confirmed")
        self.assertEqual(r["source"],"cache")
        self.assertTrue(r["ha_synced"])
        self.assertEqual(r["reconciliation"],"synced")
        self.assertEqual(len(refreshed),1)
        self.assertEqual(m.remote,1)
        self.assertFalse(tracker.unsynced(car,"climate"))
    async def test_refresh_receipt_uses_live_stamp_even_while_service_running(self):
        m=Fake()
        car={"id":"car","entities":{"button.update_vehicle_data":"button.refresh"}}
        m.cars["car"]=car;tracker=mod.CommandTracker(m,now=lambda:m.now)
        gate=asyncio.Event()
        async def send():
            tracker.mark_sent(car,"button.refresh","press")
            m.now=T+timedelta(seconds=3);m.at=T+timedelta(seconds=2)
            m.states["binary_sensor.data_refresh"]="on"
            await gate.wait()
        with patch.multiple(mod,CHECK_INTERVAL=.005,VERIFY_SECONDS=.1):
            tracker.start(car,"refresh","live","refresh",send)
            for _ in range(50):
                if tracker.public("car")["state"]=="confirmed":break
                await asyncio.sleep(.005)
            self.assertEqual(tracker.public("car")["state"],"confirmed")
            self.assertFalse(tracker.public("car")["service_done"])
            gate.set()
            await asyncio.wait_for(asyncio.gather(*tracker.tasks),1)
        self.assertFalse(m.reads)
