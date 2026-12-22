"""Offline unit tests for the scheduling logic and trip helpers (no HA runtime)."""
import sys, types, ast, asyncio, importlib.util, json, logging, unittest, re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'mg_vehicle_manager'
spec=importlib.util.spec_from_file_location('telemetry', ROOT/'telemetry.py')
t=importlib.util.module_from_spec(spec); spec.loader.exec_module(t)
pkg=types.ModuleType('mgtest');pkg.__path__=[str(ROOT)];sys.modules['mgtest']=pkg
from mgtest.temperature import choose,celsius,distance_km
from mgtest import charging
class Clock:
    current=datetime(2026,12,17,5,0,10,tzinfo=timezone.utc)
    def utcnow(self): return self.current
    def now(self): return self.current
    def as_local(self,x): return x
    parse_datetime=staticmethod(t.parse_time)
clock=Clock()
ns={'charging':charging,'choose':choose,'celsius':celsius,'distance_km':distance_km,'callback':lambda f:f,'asyncio':asyncio,'json':json,'timedelta':timedelta,'dt_util':clock,'_LOGGER':logging.getLogger('test'),'HomeAssistantError':RuntimeError,'numeric':t.numeric,'average_consumption':t.average_consumption,'parse_time':t.parse_time,'trip_record':t.trip_record,'norm':lambda x:re.sub(r'[^a-z0-9]+','_', (x or '').lower()).strip('_')}
node=next(n for n in ast.parse((ROOT/'__init__.py').read_text()).body if isinstance(n,ast.ClassDef) and n.name=='Manager')
exec(compile(ast.Module(body=[node],type_ignores=[]),'manager','exec'),ns)
class FakeManager(ns['Manager']):
    def __init__(self):
        self.hass=SimpleNamespace(async_create_task=asyncio.create_task)
        self.data={'programs':[{'id':'p','car':'c','name':'test','time':'05:20','days':[3],'enabled':True,'mode':'high','temperature':22,'departure':True,'cycles':'double','min_soc':30}], 'journal':[]}
        self.curve_lock=asyncio.Lock()
        self.charge_curves={}
        self.charge_pending={"samples":{},"live_start":{}}
        class MemStore:
            def __init__(self): self.data=None
            async def async_save(self,data): self.data=json.loads(json.dumps(data))
        self.charge_curve_store=MemStore();self.charge_pending_store=MemStore()
        self.lock=asyncio.Lock();self.running=set();self.active_cycles={};self.refresh_tasks=set();self.stopped=False
        self.observed={}; self.commands=[]; self.st={}
        for k,v in {'sensor.power_mode':'off','lock.lock':'locked','sensor.data_freshness':'live','binary_sensor.hvac_status':'off','sensor.state_of_charge':'90','sensor.exterior_temperature':'-1','switch.holiday_mode':'off','binary_sensor.data_refresh':'off','sensor.model':'MG4 EV URBAN','event.command_errors':'unknown'}.items(): self.set(k,v)
        self.set('climate.climate','off',{'preset_modes':['high'],'hvac_modes':['off','heat_cool'],'min_temp':17,'max_temp':33})
        self.set('sensor.last_update_time',clock.current.isoformat())
    def set(self,k,v,attrs=None): self.st[k]=SimpleNamespace(state=v,attributes=attrs or {})
    def state(self,c,k): return self.st.get(k)
    def vehicles(self): return {'c':{'id':'c','entities':{}}}
    async def save(self): pass
    async def call(self,c,k,service,**kw):
        self.commands.append((k,service,kw))
        if k=='button.update_vehicle_data':
            self.set('binary_sensor.hvac_status','off');self.set('sensor.last_update_time',clock.current.isoformat())
    async def log(self,car,action,status,detail=''): self.data['journal'].append((action,status,detail))
    async def step(self,minute,second):
        clock.current=datetime(2026,12,17,5,minute,second,tzinfo=timezone.utc)
        await self.run_schedules(clock.current)
        await asyncio.sleep(0)
        if self.refresh_tasks: await asyncio.gather(*list(self.refresh_tasks))
class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self): clock.current=datetime(2026,12,17,5,0,10,tzinfo=timezone.utc)
    async def test_double_with_refresh(self):
        m=FakeManager();await m.step(0,10)
        self.assertEqual(m.commands,[('climate.climate','set_preset_mode',{'preset_mode':'high'})])
        m.set('binary_sensor.hvac_status','on');m.set('sensor.last_update_time','2026-12-17T05:01:00+00:00')
        await m.step(1,10);await m.step(10,30);await m.step(10,45);await m.step(11,0)
        self.assertEqual([x[1] for x in m.commands],['set_preset_mode','press','set_preset_mode'])
        self.assertNotIn('second_pending',m.data['programs'][0])
    async def test_double_start_time(self):
        m=FakeManager();m.data['programs'][0].update(time='05:00',departure=False)
        await m.step(0,10)
        m.set('binary_sensor.hvac_status','on');m.set('sensor.last_update_time','2026-12-17T05:01:00+00:00');await m.step(1,10)
        m.set('binary_sensor.hvac_status','off');m.set('sensor.last_update_time','2026-12-17T05:10:15+00:00');await m.step(10,30)
        self.assertEqual([x[1] for x in m.commands],['set_preset_mode','set_preset_mode'])
    async def test_charge_event_deduplicated(self):
        m=FakeManager();m.car_for_event=lambda e:m.vehicles()['c']
        e=SimpleNamespace(data={'end_ts':'2026-12-17T05:00:00+00:00','start_ts':'2026-12-17T04:00:00+00:00','energy_added_kWh':5,'method':'soc'})
        await m.charge_completed(e);await m.charge_completed(e)
        self.assertEqual(len(m.data['charges']),1)
        self.assertEqual(m.data['charges'][0]['energy_added_kWh'],5)
    async def test_charge_curve_archives_only_session_samples(self):
        m=FakeManager();m.car_for_event=lambda e:m.vehicles()['c']
        p=lambda at,power:{"at":at,"power_kw":power,"soc":40}
        before=p("2026-12-17T03:59:00+00:00",3)
        first=p("2026-12-17T04:30:00+00:00",7)
        second=p("2026-12-17T05:00:00+00:00",6)
        next_charge=p("2026-12-17T05:01:00+00:00",8)
        m.charge_pending={"samples":{"c":[before,first,second,next_charge]},"live_start":{"c":"2026-12-17T04:30:00+00:00"}}
        e=SimpleNamespace(data={"start_ts":"2026-12-17T04:00:00+00:00","end_ts":"2026-12-17T05:00:00+00:00"})
        await m.charge_completed(e);await m.charge_completed(e)
        row=m.data["charges"][0]
        self.assertEqual(m.charge_curves[row["id"]],[first,second])
        self.assertEqual(m.charge_curve_store.data[row["id"]],[first,second])
        self.assertEqual(m.charge_pending["samples"]["c"],[before,next_charge])
        self.assertEqual(m.charge_pending["live_start"]["c"],next_charge["at"])
        self.assertEqual(m.charge_pending_store.data,m.charge_pending)
    async def test_real_orphan_recovery_and_late_event(self):
        clock.current=datetime.fromisoformat("2026-12-19T08:29:00+00:00")
        m=FakeManager();car=m.vehicles()['c']
        points=[{"at":"2026-12-19T08:20:55+00:00","power_kw":6.45,"soc":51.5},{"at":"2026-12-19T08:23:03+00:00","power_kw":3.35,"soc":51.8},{"at":"2026-12-19T08:25:12+00:00","power_kw":5.18,"soc":52.2}]
        m.charge_pending={"samples":{"c":points.copy()},"live_start":{"c":None}}
        m.set("sensor.charging_data_freshness","live");m.set("sensor.charging_data_last_updated","2026-12-19T08:27:24+00:00")
        m.set("sensor.charging_status","charging_stopped");m.set("sensor.last_charge_energy","unknown")
        await m.recover_last_charge(car);await m.observe_charge_curve(car);await m.recover_orphan_curves(car)
        self.assertEqual(len(m.data["charges"]),1)
        row=m.data["charges"][0];sid=row["id"]
        self.assertTrue(row["observed_only"]);self.assertEqual(row["origin"],"observed")
        self.assertAlmostEqual(row["observed_energy_kwh"],(6.45+3.35)*128/7200+(3.35+5.18)*129/7200,places=4)
        self.assertEqual(row["observed_coverage_s"],257)
        self.assertEqual((row["soc_start_pct"],row["soc_end_pct"]),(51.5,52.2))
        self.assertEqual(m.charge_curves[sid],points)
        self.assertEqual(m.charge_pending["samples"]["c"],[])
        self.assertFalse(m.commands)
        await m.observe_charge_curve(car);await m.recover_orphan_curves(car)
        self.assertEqual(len(m.data["charges"]),1)
        await m.record_charge(car,{"start_ts":"2026-12-19T08:18:00+00:00","end_ts":"2026-12-19T08:27:24+00:00","energy_added_kWh":0.5,"method":"soc","soc_start_pct":51,"soc_end_pct":52.3})
        self.assertEqual(len(m.data["charges"]),1)
        self.assertEqual(m.data["charges"][0]["id"],sid)
        self.assertEqual(m.data["charges"][0]["origin"],"mg")
        self.assertEqual(m.charge_curves[sid],points)
    async def test_active_pause_does_not_finalize(self):
        m=FakeManager();car=m.vehicles()["c"]
        m.current_charge_observation=lambda c:{"mode":"active","at":clock.current.isoformat(),"sample":{"at":clock.current.isoformat(),"power_kw":6.0,"soc":70}}
        await m.observe_charge_curve(car)
        m.current_charge_observation=lambda c:{"mode":"inactive","at":clock.current.isoformat(),"sample":None,"terminal":False}
        await m.observe_charge_curve(car)
        self.assertFalse(m.data.get("charges"));self.assertIsNotNone(m.charge_pending["live_start"]["c"])
        clock.current+=timedelta(minutes=1)
        m.current_charge_observation=lambda c:{"mode":"inactive","at":clock.current.isoformat(),"sample":None,"terminal":True}
        await m.observe_charge_curve(car)
        self.assertEqual(len(m.data["charges"]),1)
        self.assertIsNone(m.data["charges"][0]["observed_energy_kwh"])
    def test_retention_no_expiry(self):
        m=FakeManager();m.data['gps_settings']={'c':{'days':0}};m.data['trips']=[{'car':'c','end_ts':'2025-01-01T00:00:00+00:00','route':{'points':[],'source':'phone'}}]
        self.assertFalse(m.prune_routes());self.assertIn('route',m.data['trips'][0])
    async def test_no_second_without_first_observed(self):
        m=FakeManager();await m.step(0,10);await m.step(10,30);await m.step(11,0);await m.step(13,0)
        self.assertEqual([x[1] for x in m.commands],['set_preset_mode','press'])
        self.assertTrue(any('second_cycle_timeout' in x[2] for x in m.data['journal']))
    async def test_second_without_extra_poll_when_fresh(self):
        m=FakeManager();await m.step(0,10)
        m.set('binary_sensor.hvac_status','on');m.set('sensor.last_update_time','2026-12-17T05:01:00+00:00');await m.step(1,10)
        m.set('binary_sensor.hvac_status','off');m.set('sensor.last_update_time','2026-12-17T05:10:15+00:00');await m.step(10,30)
        self.assertEqual([x[1] for x in m.commands],['set_preset_mode','set_preset_mode'])
    async def test_vehicle_unlocked_no_second(self):
        m=FakeManager();await m.step(0,10);m.set('lock.lock','unlocked');await m.step(10,30)
        self.assertEqual(len(m.commands),1)
    async def test_urban_normal_one_remote_start(self):
        m=FakeManager();await m.climate(m.vehicles()['c'],{'mode':'heat_cool','temperature':24})
        self.assertEqual([x[1] for x in m.commands],['set_temperature','turn_on'])
    async def test_urban_number_target_one_remote_command(self):
        m=FakeManager();car=m.vehicles()['c']
        m.set('number.climate_target_temperature','24')
        old=m.call
        async def local(c,k,service,**kw):
            await old(c,k,service,**kw)
            if k=='number.climate_target_temperature':
                m.set(k,str(kw["value"]))
                m.st['climate.climate'].attributes["temperature"]=kw["value"]
        m.call=local
        await m.climate(car,{"mode":"heat_cool","temperature":21})
        self.assertEqual([x[1] for x in m.commands],["set_value","turn_on"])
        self.assertTrue(any("target_preflight"==r[1] and '"requested": 21' in r[2] for r in m.data["journal"]))
    async def test_urban_unsynchronized_target_no_remote_command(self):
        m=FakeManager();car=m.vehicles()['c']
        m.set('number.climate_target_temperature','24')
        with self.assertRaises(RuntimeError):
            await m.climate(car,{"mode":"heat_cool","temperature":21})
        self.assertEqual([x[1] for x in m.commands],["set_value"])
    async def test_manual_start_error_observes_late_telemetry_without_retry(self):
        m=FakeManager();car=m.vehicles()['c']
        async def fail(c,p): raise RuntimeError("MG SAIC: command_error")
        m.climate=fail
        with self.assertRaises(RuntimeError):
            await m.execute(car,"climate",lambda:m.manual_climate(car,{"mode":"heat_cool","temperature":21,"expected_hvac_state":"off"}))
        cycle=m.active_cycles["c"]
        self.assertTrue(cycle["request_error"]);self.assertFalse(cycle["seen_on"])
        self.assertFalse(m.running)
        clock.current += timedelta(seconds=30)
        m.set("binary_sensor.hvac_status","on")
        m.set("sensor.last_update_time",clock.current.isoformat())
        await m.observe(car)
        self.assertTrue(cycle["seen_on"])
        self.assertTrue(any("after_command_error" in r[2] for r in m.data["journal"]))
        clock.current += timedelta(minutes=10)
        m.set("binary_sensor.hvac_status","off")
        m.set("sensor.last_update_time",clock.current.isoformat())
        await m.observe(car)
        self.assertNotIn("c",m.active_cycles)
        self.assertEqual(m.commands,[])
    async def test_apply_and_stop_failure_preserve_existing_cycle(self):
        m=FakeManager();car=m.vehicles()['c'];m.begin_cycle(car,"scheduled")
        old=m.active_cycles["c"];old["seen_on"]=True;m.set("binary_sensor.hvac_status","on")
        async def fail(c,p): raise RuntimeError("error")
        m.climate=fail
        for mode in ("heat_cool","off"):
            with self.assertRaises(RuntimeError):
                await m.manual_climate(car,{"mode":mode,"temperature":21,"expected_hvac_state":"on"})
            self.assertIs(m.active_cycles["c"],old)
    async def test_error_journal_captures_code_not_private_messages(self):
        m=FakeManager();car={"id":"c","entities":{"event.command_errors":"event.error"}}
        entity="switch.ac"
        m.hass.states=SimpleNamespace(get=lambda e:SimpleNamespace(state="off" if e==entity else "unknown",attributes={}))
        async def send(*a,**kw):
            m.set("event.command_errors","new-error",{"event_type":"command_error","code":"500","error":"private data"})
        m.hass.services=SimpleNamespace(async_call=send)
        with self.assertRaises(RuntimeError): await m.entity_call(car,entity,"turn_on")
        entry=next(r for r in m.data["journal"] if r[1]=="service_error")
        self.assertEqual(json.loads(entry[2])["saic_code"],500)
        self.assertNotIn("private data",entry[2])
    def test_trip_missing_not_zero(self):
        raw={'start_ts':'2026-12-17T05:20:00+00:00','end_ts':'2026-12-17T05:40:00+00:00','distance_km':12.5,'energy_kWh':2.5,'consumption_kWh_per_100km':20}
        r=t.trip_record('c',raw,[{'at':raw['start_ts'],'freshness':'live','avg_since_charge':23}]);self.assertEqual(r['start_sample']['avg_since_charge'],23);self.assertIsNone(r['end_sample']);self.assertNotIn('vin',r)
        self.assertEqual(t.average_consumption(5),20);self.assertIsNone(t.average_consumption(0));self.assertIsNone(t.average_consumption('unknown'))
    def test_temperature_selection(self):
        self.assertEqual(choose(0,True,True,[('weather.home',6)]),(6,'weather.home','parked_disagreement'))
        self.assertEqual(choose(0,True,False,[('weather.home',6)])[0],0)
        self.assertEqual(choose(None,False,True,[('a',None),('b',7)])[0],7)
        self.assertIsNone(choose(None,False,True,[])[0])
        self.assertEqual(celsius(32,'°F'),0)
        self.assertIsNone(distance_km((None,None),(1,2)))
    def test_history_boundary(self):
        target='2026-12-17T05:20:00+00:00'
        self.assertEqual(t.history_boundary([('2026-12-17T05:19:30+00:00','90'),('2026-12-17T05:20:30+00:00','89')],target,'start')[0],90)
        self.assertIsNone(t.history_boundary([('2026-12-17T05:10:00+00:00','90')],target,'start'))
    def test_retrospective_avoids_false_boundaries(self):
        raw={'start_ts':'2026-12-17T05:20:00+00:00','end_ts':'2026-12-17T05:40:00+00:00','distance_km':12,'retrospective':True}
        r=t.trip_record('c',raw,[{'at':raw['start_ts'],'freshness':'live','avg_since_charge':23}]);self.assertIsNone(r['start_sample']);self.assertIsNone(r['energy_kWh'])
    async def test_ui_state_guard_after_log(self):
        m=FakeManager();car=m.vehicles()['c']
        m.hass.states=m.st;calls=[]
        async def service(*args,**kw):calls.append((args,kw))
        m.hass.services=SimpleNamespace(async_call=service)
        m.snapshot=lambda c:{"freshness":"live"}
        original=m.log
        async def race(*args):
            await original(*args)
            if args[2]=="service_sending":m.set("lock.lock","unlocked")
        m.log=race
        with self.assertRaisesRegex(RuntimeError,"Vehicle state changed"):
            await m.entity_call(car,"lock.lock","unlock",expected_state="locked")
        self.assertEqual(calls,[])
        self.assertTrue(any(x[1]=="state_changed" for x in m.data["journal"]))
    async def test_ui_state_guard_success_and_legacy(self):
        m=FakeManager();car=m.vehicles()['c']
        m.hass.states=m.st;calls=[]
        async def service(domain,action,params,**kw):
            calls.append((domain,action,params));m.set("lock.lock","unlocked" if action=="unlock" else "locked")
        m.hass.services=SimpleNamespace(async_call=service)
        m.snapshot=lambda c:{"freshness":"live"}
        await m.entity_call(car,"lock.lock","unlock",expected_state="locked")
        self.assertEqual(calls,[("lock","unlock",{"entity_id":"lock.lock"})])
        journal={status:json.loads(detail) for _,status,detail in m.data["journal"]}
        self.assertEqual(journal["service_sending"]["entity_state_before"],"locked")
        self.assertEqual(journal["service_returned"]["entity_state_after"],"unlocked")
        await m.entity_call(car,"lock.lock","lock")
        self.assertEqual(len(calls),2)
    async def test_urban_single_seat_level(self):
        m=FakeManager();car=m.vehicles()['c']
        m.set('select.heated_seat_front_left_level','high',{'options':['off','low','medium','high']})
        m.set('switch.heated_seat_front_left','off')
        orig=m.call
        async def service(c,k,action,**kw):
            await orig(c,k,action,**kw)
            if action=='select_option':m.set(k,kw['option'],{'options':['off','low','medium','high']})
        m.call=service
        await m.urban_seat_on(car,'left',expected_state='off')
        self.assertEqual(m.commands,[('select.heated_seat_front_left_level','select_option',{'option':'low'}),('switch.heated_seat_front_left','turn_on',{'expected_state':'off'})])
        m.commands.clear()
        await m.comfort(car,{'climate_enabled':False,'seat_left':'high'})
        self.assertEqual(m.commands,[('switch.heated_seat_front_left','turn_on',{})])
    async def test_urban_refuses_unavailable_or_unconfirmed_level(self):
        m=FakeManager();car=m.vehicles()['c']
        m.set('select.heated_seat_front_right_level','high',{'options':['off','high']})
        with self.assertRaisesRegex(RuntimeError,'level 1 unavailable'):
            await m.urban_seat_on(car,'right')
        self.assertEqual(m.commands,[])
        m.set('select.heated_seat_front_right_level','high',{'options':['off','low','high']})
        with self.assertRaisesRegex(RuntimeError,'level 1 not reported'):
            await m.urban_seat_on(car,'right')
        self.assertEqual([x[1] for x in m.commands],['select_option'])
    async def test_regular_model_keeps_three_seat_levels(self):
        m=FakeManager();car=m.vehicles()['c'];m.set('sensor.model','MG4 Electric')
        await m.comfort(car,{'climate_enabled':False,'seat_right':'medium'})
        self.assertEqual(m.commands,[('select.heated_seat_front_right_level','select_option',{'option':'medium'}),('switch.heated_seat_front_right','turn_on',{})])
    async def test_manual_temperature_persisted_independent_of_high(self):
        m=FakeManager();disk={}
        async def save():disk.update(json.loads(json.dumps(m.data)))
        m.save=save
        self.assertEqual(await m.save_manual_temperature("c",21),21)
        self.assertEqual(m.commands,[])
        self.assertEqual(disk["manual_temperatures"],{"c":21})
        restarted=FakeManager();restarted.data=json.loads(json.dumps(disk))
        restarted.set("climate.climate","off",{"temperature":33,"preset_modes":["high"],"hvac_modes":["off","heat_cool"],"min_temp":17,"max_temp":33})
        await restarted.climate(restarted.vehicles()["c"],{"mode":"high"})
        self.assertEqual(restarted.data["manual_temperatures"]["c"],21)
        self.assertEqual(restarted.commands,[("climate.climate","set_preset_mode",{"preset_mode":"high"})])
        self.assertEqual(restarted.data["programs"][0]["temperature"],22)
    async def test_manual_temperature_per_car_validation_and_rollback(self):
        m=FakeManager();m.vehicles=lambda:{"c":{"id":"c","entities":{}},"other":{"id":"other","entities":{}}}
        await m.save_manual_temperature("c",21)
        await m.save_manual_temperature("other",25)
        self.assertEqual(m.data["manual_temperatures"],{"c":21,"other":25})
        for v in (16,34,21.5,True,"21"):
            with self.assertRaises(ValueError):await m.save_manual_temperature("c",v)
        with self.assertRaises(ValueError):await m.save_manual_temperature("missing",21)
        m.set("climate.climate","off",{"min_temp":18,"max_temp":30})
        with self.assertRaises(ValueError):await m.save_manual_temperature("c",31)
        async def fail():raise OSError("disk unavailable")
        m.save=fail
        with self.assertRaises(OSError):await m.save_manual_temperature("c",22)
        self.assertEqual(m.data["manual_temperatures"],{"c":21,"other":25})
        self.assertEqual(m.commands,[])
    async def test_production_year_is_separate_and_persistent(self):
        m=FakeManager();disk={}
        m.set("sensor.model_year","2025")
        async def save():disk.update(json.loads(json.dumps(m.data)))
        m.save=save
        self.assertEqual(await m.save_production_year("c",2026),2026)
        self.assertEqual(disk["production_years"],{"c":2026})
        self.assertEqual(m.state(m.vehicles()["c"],"sensor.model_year").state,"2025")
        self.assertEqual(m.commands,[])
        restarted=FakeManager();restarted.data=json.loads(json.dumps(disk))
        self.assertEqual(restarted.data["production_years"]["c"],2026)
        self.assertIsNone(await restarted.save_production_year("c",None))
        self.assertEqual(restarted.data["production_years"],{})
    async def test_production_year_validation_isolation_and_rollback(self):
        m=FakeManager();m.vehicles=lambda:{"c":{"id":"c"},"other":{"id":"other"}}
        await m.save_production_year("c",2026)
        await m.save_production_year("other",2024)
        for value in (1899,2027,2025.5,True,"2026"):
            with self.assertRaises(ValueError):await m.save_production_year("c",value)
        with self.assertRaises(ValueError):await m.save_production_year("missing",2026)
        async def fail():raise OSError("disk unavailable")
        m.save=fail
        with self.assertRaises(OSError):await m.save_production_year("c",None)
        self.assertEqual(m.data["production_years"],{"c":2026,"other":2024})
        self.assertEqual(m.commands,[])
if __name__=='__main__':unittest.main()
