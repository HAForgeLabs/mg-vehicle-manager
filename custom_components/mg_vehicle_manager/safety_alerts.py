"""Timer-first parked-vehicle reminders. Never actuate automatically."""
import asyncio
import math
from datetime import datetime, timezone
from uuid import uuid4

DEFAULT_DELAYS = {"ignition":120,"doors":180,"openings":180,"windows":300,"unlocked":300}
DOORS = tuple("binary_sensor.door_"+s for s in ("front_left","front_right","rear_left","rear_right"))
WINDOWS = tuple("binary_sensor.window_"+s for s in ("front_left","front_right","rear_left","rear_right"))
OPENINGS = ("binary_sensor.bonnet_status","binary_sensor.boot_status")
ON_POWER = ("on","start","accessory")
MAX_STATE_AGE = 600
PROOF_AGE = 90
ACTION_AGE = 60
ACTION_TTL = 900
REFRESH_COOLDOWN = 150
MAX_REFRESHES = 2

LABELS = {
 "ro":{"ignition":"Contact rămas pornit","doors":"Uși deschise","openings":"Capotă / portbagaj deschis","windows":"Geamuri deschise","unlocked":"Mașină descuiată","ok":"E în regulă","lock":"Încuie mașina","view":"Vezi starea","title":"Verifică mașina","no_lock":"Nu am încuiat: starea nu mai este sigură sau confirmată. Verifică mașina.","sent":"Solicitare de încuiere transmisă. Verifică starea."},
 "en":{"ignition":"Ignition left on","doors":"Doors open","openings":"Bonnet / boot open","windows":"Windows open","unlocked":"Vehicle unlocked","ok":"It's OK","lock":"Lock vehicle","view":"View status","title":"Check your vehicle","no_lock":"Not locked: current state is not safe or confirmed. Check the vehicle.","sent":"Lock request submitted. Check the vehicle status."},
 "de":{"ignition":"Zündung noch an","doors":"Türen offen","openings":"Motorhaube / Kofferraum offen","windows":"Fenster offen","unlocked":"Fahrzeug entriegelt","ok":"Ist in Ordnung","lock":"Fahrzeug verriegeln","view":"Status ansehen","title":"Fahrzeug prüfen","no_lock":"Nicht verriegelt: Zustand nicht sicher oder bestätigt. Fahrzeug prüfen.","sent":"Verriegelung angefordert. Fahrzeugstatus prüfen."},
}

def value(state):
    return state.state if state else None

def number(v):
    try:
        n=float(v)
        return n if math.isfinite(n) else None
    except (ValueError,TypeError):
        return None

def parse_stamp(v):
    try:
        t=datetime.fromisoformat(v.replace("Z","+00:00"))
        return t if t.tzinfo else None
    except (TypeError,AttributeError,ValueError):
        return None

def age(now,stamp):
    return (now-stamp).total_seconds() if stamp and stamp.tzinfo else float("inf")

def distance_m(a,b):
    lat1,lon1,lat2,lon2=map(math.radians,(*a,*b))
    x=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 12742000*math.asin(math.sqrt(max(0,min(1,x))))

def position(st,now,vehicle=False):
    if not st or st.state in ("unknown","unavailable"): return None
    a=st.attributes
    if vehicle and a.get("gps_status") in ("invalid","lost","unavailable","no_fix"):return None
    lat,lon=number(a.get("latitude")),number(a.get("longitude"))
    if lat is None or lon is None or not -90<=lat<=90 or not -180<=lon<=180:return None
    at=parse_stamp(a.get("position_time")) if vehicle else None
    at=at or getattr(st,"last_reported",None) or getattr(st,"last_updated",None)
    if not 0<=age(now,at)<=(MAX_STATE_AGE if vehicle else 180):return None
    acc=number(a.get("gps_accuracy"))
    if acc is None or acc<0: acc=20 if vehicle else None
    if acc is None or acc>80:return None
    return (lat,lon),acc

def incident_state():
    return {"last_stamp":None,"last_power":None,"last_door":None,"was_moving":False,
            "armed":False,"epoch":None,"since":{},"notified":set(),"refreshes":0,
            "last_refresh":None,"near":False,"status":"waiting_for_exit"}

class SafetyAlerts:
    def __init__(self,manager,now=None):
        self.m=manager
        self.now=now or (lambda:datetime.now(timezone.utc))
        self.episodes={}
        self.tokens={}
        self.tasks=set()

    def config(self,car):
        return self.m.data.get("safety_alerts",{}).get(car["id"],{})

    def labels(self,cfg):
        return LABELS.get(cfg.get("language"),LABELS["ro"])

    def services(self):
        return sorted("notify."+s for s in self.m.hass.services.async_services().get("notify",{}) if s.startswith("mobile_app_"))

    def reset(self,cid):
        self.episodes.pop(cid,None)
        for key in list(self.tokens):
            if self.tokens[key]["car"]==cid:self.tokens.pop(key,None)

    def status(self,cid):
        e=self.episodes.get(cid)
        if not e:return "waiting_for_exit"
        return e["status"]

    def read(self,car,now):
        m=self.m
        st=m.stamp(car)
        if value(m.state(car,"sensor.data_freshness"))!="live" or not 0<=age(now,st)<=MAX_STATE_AGE:return None
        power=value(m.state(car,"sensor.power_mode"))
        speed=number(value(m.state(car,"sensor.speed")))
        if power not in ("off",*ON_POWER):return None
        moving=speed is not None and speed>0.5
        parked=(speed is not None and 0<=speed<=0.5) or (power=="off" and speed is None)
        if not parked and not moving:return None
        def states(keys):
            return [value(m.state(car,k)) for k in keys if k in car["entities"]]
        door=states(DOORS)
        windows=states(WINDOWS)
        openings=states(OPENINGS)
        lock=value(m.state(car,"lock.lock"))
        binary=value(m.state(car,"binary_sensor.lock_status"))
        if binary in ("on","off") and lock in ("locked","unlocked") and binary!=("on" if lock=="unlocked" else "off"):lock=None
        def any_open(items):
            if "on" in items:return True
            return False if items and all(x=="off" for x in items) else None
        return {"stamp":st,"power":power,"moving":moving,"parked":parked,
                "driver":value(m.state(car,DOORS[0])),
                "issues":{"ignition":power in ON_POWER,"doors":any_open(door),
                          "windows":any_open(windows),"openings":any_open(openings),
                          "unlocked":True if lock=="unlocked" else False if lock=="locked" else None},
                "lock_safe":parked and power=="off" and (speed is not None or "sensor.speed" not in car["entities"]) and lock=="unlocked" and len(door)==4 and all(x=="off" for x in door) and all(x=="off" for x in openings) and len(windows)==4 and all(x=="off" for x in windows)}

    def allowed_zone(self,car,cfg,now):
        zones=cfg.get("except_zones",[])
        if not zones:return True
        pos=position(self.m.hass.states.get(cfg.get("vehicle_tracker") or car["entities"].get("device_tracker.gps_location","")),now,True)
        if not pos:return False
        for zid in zones:
            z=self.m.hass.states.get(zid)
            if not z:return False
            lat,lon,r=map(number,(z.attributes.get("latitude"),z.attributes.get("longitude"),z.attributes.get("radius")))
            if lat is None or lon is None or r is None:return False
            if distance_m(pos[0],(lat,lon))<=r+pos[1]:return False
        return True

    def accelerates(self,car,cfg,e,now):
        if not cfg.get("phone_tracker"):return False
        phone=position(self.m.hass.states.get(cfg["phone_tracker"]),now)
        vehicle=position(self.m.hass.states.get(cfg.get("vehicle_tracker") or car["entities"].get("device_tracker.gps_location","")),now,True)
        if not phone or not vehicle:return False
        dist=distance_m(phone[0],vehicle[0]);margin=phone[1]+vehicle[1]
        radius=cfg.get("distance_m",30)
        if dist+margin<=radius: e["near"]=True
        return e["near"] and dist-margin>radius

    def notify_service(self,cfg):
        name=cfg.get("notify","")
        if not isinstance(name,str) or not name.startswith("notify.mobile_app_"):return None
        service=name.split(".",1)[1]
        if self.m.hass.services.has_service("notify",service):return service
        return None

    def launch(self,coro):
        task=self.m.hass.async_create_task(coro)
        self.tasks.add(task);task.add_done_callback(self.tasks.discard)

    async def refresh(self,car):
        m=self.m
        try:
            if car["id"] in m.running or m.stopped:return
            if value(m.state(car,"binary_sensor.data_refresh"))!="off":return
            await m.execute(car,"safety_alert_refresh",lambda:m.call(car,"button.update_vehicle_data","press"))
        except Exception:
            # One attempt, no repeated wake in a polling loop.
            pass

    async def push(self,car,cfg,e,keys,proof,now):
        token=uuid4().hex;labels=self.labels(cfg);service=self.notify_service(cfg)
        if not service or self.episodes.get(car["id"]) is not e or self.config(car)!=cfg or not e["armed"]:return
        actions=[{"action":"MVM_OK_"+token,"title":labels["ok"]}]
        if keys==["unlocked"] and proof["lock_safe"] and age(now,proof["stamp"])<=ACTION_AGE and "lock.lock" in car["entities"]:
            actions.append({"action":"MVM_LOCK_"+token,"title":labels["lock"]})
        actions.append({"action":"URI","title":labels["view"],"uri":"/mg-vehicle-manager"})
        self.tokens[token]={"car":car["id"],"epoch":e["epoch"],"keys":list(keys),"expires":now.timestamp()+ACTION_TTL,"lock":len(actions)==3}
        e["notified"].update(keys)
        try:
            await self.m.hass.services.async_call("notify",service,{"title":labels["title"]+" · "+car["name"],"message":" · ".join(labels[k] for k in keys),"data":{"tag":"mvm_"+token,"actions":actions}},blocking=True)
            await self.m.log(car["id"],"safety_alert","notified",",".join(keys))
        except Exception:
            await self.m.log(car["id"],"safety_alert","notify_failed",",".join(keys))

    async def tick(self,car):
        now=self.now();cid=car["id"];cfg=self.config(car)
        for key in list(self.tokens):
            if self.tokens[key]["expires"]<now.timestamp():self.tokens.pop(key,None)
        if not cfg.get("enabled") or not self.notify_service(cfg):
            self.reset(cid);return
        e=self.episodes.setdefault(cid,incident_state())
        proof=self.read(car,now)
        if proof and proof["stamp"]!=e["last_stamp"]:
            oldpower=e["last_power"];olddoor=e["last_door"]
            e["last_stamp"]=proof["stamp"];e["last_power"]=proof["power"];e["last_door"]=proof["driver"]
            if proof["moving"] or (oldpower=="off" and proof["power"] in ON_POWER):
                e.update(armed=False,epoch=None,since={},notified=set(),refreshes=0,last_refresh=None,near=False,status="moving" if proof["moving"] else "waiting_for_exit")
                e["was_moving"]=proof["moving"]
            elif proof["parked"]:
                stopped=oldpower in ON_POWER and proof["power"]=="off"
                door_event=olddoor=="off" and proof["driver"]=="on"
                # Never arm merely because HA restarted with a parked car.
                if not e["armed"] and (stopped or door_event):
                    e.update(armed=True,epoch=uuid4().hex,since={},notified=set(),refreshes=0,last_refresh=None)
                if e["armed"]:
                    for k,v in proof["issues"].items():
                        if v is True:e["since"].setdefault(k,now)
                        elif v is False:
                            e["since"].pop(k,None);e["notified"].discard(k)
                            for token,item in list(self.tokens.items()):
                                if item["car"]==cid and k in item["keys"]:self.tokens.pop(token,None)
                        else:
                            # Unknown data neither means open nor resolved; invalidate timer proof.
                            e["since"].pop(k,None)
        accelerated=self.accelerates(car,cfg,e,now)
        if not e["armed"]:return
        if proof and (proof["moving"] or not proof["parked"]):return
        if not self.allowed_zone(car,cfg,now):
            e["status"]="excluded_zone_or_unknown_position";return
        delays=cfg.get("delays",DEFAULT_DELAYS);enabled=cfg.get("categories",list(DEFAULT_DELAYS))
        due=[k for k,t in e["since"].items() if k in enabled and k not in e["notified"] and age(now,t)>=(min(delays.get(k,DEFAULT_DELAYS[k]),60) if accelerated else delays.get(k,DEFAULT_DELAYS[k]))]
        if not due:e["status"]="notified" if e["notified"] else "armed";return
        # A stale status never triggers a notification. At most two explicit
        # refreshes per exit, spaced apart, only for an unresolved timed issue.
        if not proof or age(now,proof["stamp"])>PROOF_AGE:
            e["status"]="waiting_fresh_data"
            m=self.m
            if e["refreshes"]<MAX_REFRESHES and (e["last_refresh"] is None or age(now,e["last_refresh"])>=REFRESH_COOLDOWN) and cid not in m.running and value(m.state(car,"binary_sensor.data_refresh"))=="off" and "button.update_vehicle_data" in car["entities"]:
                e["refreshes"]+=1;e["last_refresh"]=now
                self.launch(self.refresh(car))
            return
        keys=[k for k in DEFAULT_DELAYS if k in due and proof["issues"][k] is True]
        if keys:
            e["status"]="notified"
            # Capture before scheduling to deduplicate even during a slow push.
            e["notified"].update(keys)
            self.launch(self.push(car,cfg,e,keys,proof,now))

    async def action(self,event):
        action=event.data.get("action")
        if not isinstance(action,str):return
        if action.startswith("MVM_OK_"):token=action[7:];lock=False
        elif action.startswith("MVM_LOCK_"):token=action[9:];lock=True
        else:return
        item=self.tokens.pop(token,None)
        if not item or item["expires"]<self.now().timestamp():return
        car=self.m.vehicles().get(item["car"]);e=self.episodes.get(item["car"])
        if not car or not e or e["epoch"]!=item["epoch"]:return
        cfg=self.config(car);service=self.notify_service(cfg);labels=self.labels(cfg)
        if not cfg.get("enabled") or not service:return
        if not lock:
            await self.m.log(car["id"],"safety_alert","acknowledged",",".join(item["keys"]));return
        now=self.now();proof=self.read(car,now)
        allowed=item["lock"] and proof and proof["lock_safe"] and age(now,proof["stamp"])<=ACTION_AGE and self.allowed_zone(car,cfg,now) and car["id"] not in self.m.running
        if allowed:
            try:
                # The action was explicitly tapped; verify again at actual dispatch.
                async def send():
                    p=self.read(car,self.now())
                    if not p or not p["lock_safe"] or age(self.now(),p["stamp"])>ACTION_AGE:raise RuntimeError("Lock state changed")
                    await self.m.call(car,"lock.lock","lock",expected_state="unlocked")
                self.m.command_tracker.start(car,"lock","locked","safety_alert_lock",send)
                message=labels["sent"]
            except Exception:
                message=labels["no_lock"]
        else:message=labels["no_lock"]
        await self.m.hass.services.async_call("notify",service,{"title":car["name"],"message":message},blocking=True)
