import asyncio
import importlib.util
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location("safety_alerts",Path(__file__).resolve().parents[1]/"custom_components/mg_vehicle_manager/safety_alerts.py")
alerts=importlib.util.module_from_spec(spec);spec.loader.exec_module(alerts)
T=datetime(2026,12,21,9,0,tzinfo=timezone.utc)
entities={k:k for k in (*alerts.DOORS,*alerts.WINDOWS,*alerts.OPENINGS,"sensor.power_mode","sensor.speed","sensor.data_freshness","lock.lock","binary_sensor.lock_status","binary_sensor.data_refresh","button.update_vehicle_data","device_tracker.gps_location")}
CAR={"id":"c","name":"MG Urban","entities":entities}

class Mock:
    def __init__(self):
        self.now=T;self.at=T;self.stopped=False;self.running=set();self.push=[];self.refreshes=0;self.locks=0;self.execute_log=[]
        self.data={"safety_alerts":{"c":{"enabled":True,"notify":"notify.mobile_app_test_phone","language":"ro","categories":list(alerts.DEFAULT_DELAYS),"delays":dict(alerts.DEFAULT_DELAYS)}}}
        self.states={k:"off" for k in (*alerts.DOORS,*alerts.WINDOWS,*alerts.OPENINGS)}
        self.states.update({"sensor.power_mode":"off","sensor.speed":"0","sensor.data_freshness":"live","lock.lock":"unlocked","binary_sensor.lock_status":"on","binary_sensor.data_refresh":"off"})
        self.gps={}
        self.hass=SimpleNamespace(async_create_task=asyncio.create_task,services=self,states=SimpleNamespace(get=self.gps.get))
        self.command_tracker=SimpleNamespace(start=self.lock_start)
    def state(self,c,k):
        return SimpleNamespace(state=self.states[k],attributes={}) if k in self.states else None
    def stamp(self,c):return self.at
    def vehicles(self):return {"c":CAR}
    def has_service(self,d,s):return (d,s)==("notify","mobile_app_test_phone")
    def async_services(self):return {"notify":{"mobile_app_test_phone":{}}}
    async def async_call(self,d,s,payload,**kw):self.push.append(payload)
    async def log(self,*args):self.execute_log.append(args)
    async def execute(self,c,label,fn):await fn()
    async def call(self,c,k,service,**kw):
        if k=="button.update_vehicle_data":self.refreshes+=1
    def lock_start(self,*args):self.locks+=1

class SafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.m=Mock();self.a=alerts.SafetyAlerts(self.m,lambda:self.m.now)
    async def tick(self,n=0,fresh=True,**states):
        self.m.now=T+timedelta(seconds=n)
        if fresh:self.m.at=self.m.now
        self.m.states.update(states)
        await self.a.tick(CAR)
        if self.a.tasks:await asyncio.gather(*list(self.a.tasks))
    async def depart(self):
        await self.tick(0,**{"sensor.power_mode":"on","sensor.speed":"30"})
        await self.tick(15,**{"sensor.power_mode":"off","sensor.speed":"0"})
    async def test_initial_parked_does_not_send(self):
        await self.tick()
        await self.tick(900)
        self.assertEqual(self.m.push,[])
    async def test_time_primary_without_gps_and_repeat_suppression(self):
        await self.depart()
        await self.tick(314)
        self.assertFalse(self.m.push)
        await self.tick(315)
        self.assertEqual(len(self.m.push),1)
        self.assertIn("descuiată",self.m.push[0]["message"])
        self.assertEqual(len(self.m.push[0]["data"]["actions"]),3)
        ok=self.m.push[0]["data"]["actions"][0]["action"]
        await self.a.action(SimpleNamespace(data={"action":ok}))
        await self.tick(600)
        self.assertEqual(len(self.m.push),1)
        await self.tick(615,**{"binary_sensor.window_front_left":"on"})
        await self.tick(915)
        self.assertEqual(len(self.m.push),2)
        self.assertIn("Geamuri",self.m.push[1]["message"])
    async def test_power_left_on_only_after_door_event_and_stationary(self):
        await self.tick(0,**{"sensor.power_mode":"on","sensor.speed":"0"})
        await self.tick(15,**{"binary_sensor.door_front_left":"on"})
        await self.tick(135,**{"binary_sensor.door_front_left":"off"})
        self.assertEqual(len(self.m.push),1)
        self.assertIn("Contact",self.m.push[0]["message"])
        self.assertNotIn("Încuie",str(self.m.push[0]))
        await self.tick(320,**{"sensor.speed":"20"})
        self.assertEqual(len(self.m.push),1)
    async def test_stale_data_one_refresh_then_fresh_resolution(self):
        await self.depart()
        await self.tick(315,False)
        self.assertFalse(self.m.push)
        self.assertEqual(self.m.refreshes,1)
        await self.tick(330,False)
        self.assertEqual(self.m.refreshes,1)
        await self.tick(345,True,**{"lock.lock":"locked","binary_sensor.lock_status":"off"})
        self.assertFalse(self.m.push)
    async def test_unknown_door_is_not_open(self):
        await self.depart()
        await self.tick(315,**{"lock.lock":"locked","binary_sensor.lock_status":"off","binary_sensor.door_rear_left":"unknown"})
        self.assertFalse(self.m.push)
    async def test_explicit_lock_only_and_recheck(self):
        await self.depart();await self.tick(315)
        act=self.m.push[0]["data"]["actions"][1]["action"]
        self.assertEqual(self.m.locks,0)
        await self.a.action(SimpleNamespace(data={"action":act}))
        self.assertEqual(self.m.locks,1)
        await self.a.action(SimpleNamespace(data={"action":act}))
        self.assertEqual(self.m.locks,1)
    async def test_lock_denied_when_door_now_open(self):
        await self.depart();await self.tick(315)
        act=self.m.push[0]["data"]["actions"][1]["action"]
        self.m.states["binary_sensor.door_front_left"]="on"
        await self.a.action(SimpleNamespace(data={"action":act}))
        self.assertEqual(self.m.locks,0)
    async def test_zone_exception_no_position_no_alert(self):
        self.m.data["safety_alerts"]["c"]["except_zones"]=["zone.home"]
        await self.depart();await self.tick(315)
        self.assertFalse(self.m.push)
        self.assertEqual(self.a.status("c"),"excluded_zone_or_unknown_position")
    async def test_optional_gps_accelerates_only_after_near(self):
        cfg=self.m.data["safety_alerts"]["c"];cfg.update(phone_tracker="device_tracker.p",distance_m=30)
        def gps(lat,lon):return SimpleNamespace(state="home",attributes={"latitude":lat,"longitude":lon,"gps_accuracy":3},last_reported=self.m.now)
        await self.depart()
        self.m.gps["device_tracker.p"]=gps(45,24)
        self.m.gps["device_tracker.gps_location"]=gps(45,24)
        await self.tick(30)
        self.m.gps["device_tracker.p"]=gps(45.001,24)
        await self.tick(75)
        self.assertEqual(len(self.m.push),1)
    async def test_new_journey_rearms(self):
        await self.depart();await self.tick(315)
        await self.tick(400,**{"sensor.power_mode":"on","sensor.speed":"25"})
        await self.tick(415,**{"sensor.power_mode":"off","sensor.speed":"0"})
        await self.tick(715)
        self.assertEqual(len(self.m.push),2)
