### Optional inter-integration contract (Home Energy Manager)

The receiving side is implemented; the sender must implement the following HA event contract and use the exact car ID shown in Charging → Settings. Enable optional import per vehicle. Emit after a completed, durable Energy Manager session; replay the same ID after reconnect/restart if necessary. No dependency or direct access to either integration's storage. Example event:

```yaml
event: home_energy_manager_ev_charge_completed
event_data:
  car: "<MG Vehicle Manager car ID>"
  session_id: "stable-unique-energy-manager-session-id"
  start_ts: "2026-12-19T10:00:00+00:00"
  end_ts: "2026-12-19T11:00:00+00:00"
  wall_kwh: 20.0
  grid_kwh: 8.0
  solar_kwh: 7.0
  battery_kwh: 5.0
  wall_quality: measured
  currency: RON
  paid_cost: 10.0
```

All fields except car, session_id, start_ts, end_ts and wall_kwh are optional; optional pack_kwh/pack_quality can only be supplied if they represent energy added to the EV battery, not wall energy. If known costs are calculated rather than billed, send the known total and document the method in the sending integration. Unknown values omitted; never emit fake zeros. Unique per-car IDs prevent duplicate events. A single existing session with overlapping intervals and start/end within five minutes is matched; ambiguous matches are rejected. Unmatched records are retained and can be correlated with a later MG event. No claim of support by existing Energy Manager releases until its sender is implemented and tested.
