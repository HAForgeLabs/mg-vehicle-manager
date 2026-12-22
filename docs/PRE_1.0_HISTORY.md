## 0.1.40 – Approved Urban overhead cabin visual

- Replace the angled MG4 Urban cutaway with the user-approved transparent portrait render, based on the previous Urban image. Front and dashboard face up, seats centered and visible. No CSS rotation.
- Place the independent fan status icon outside the vehicle on the left; calibrate airflow to run down toward the front seats in the unrotated image coordinate plane. Keep heat/cool/neutral colors, telemetry gating and reduced-motion behavior.
- Keep the generic visual for other models. No changes to vehicle commands, alert logic, charging statistics or stored data. The older cutaway remains included for compatibility.
- Bump all frontend module and asset versions for cache refresh.

## 0.1.39 – Safety alerts, climate and command reconciliation

- Configurable, opt-in post-drive alerts: contact 2 min, doors/bonnet/boot 3 min, windows/central locking 5 min by default. The timer starts on an observed ignition-off or stationary driver-door-open transition. GPS is optional, can accelerate the alert, and is not required for normal alerts. The selected notification service must exist in HA. Enable under Settings → Safety alerts; configure the phone, categories and delays. Optional zone exceptions suppress alerts if position is unavailable.
- Fresh MG telemetry is required for alerts; unknown sensor values are not treated as open. At most two targeted refresh attempts per episode, no permanent aggressive polling. Alerts are grouped and deduplicated. After HA restart, monitoring waits for a new observed exit. A missed exit transition or unavailable telemetry may prevent alerts; this is not a certified safety or anti-theft system.
- Mobile notifications: acknowledge, view state, and explicitly request locking only for a verified stationary, ignition-off vehicle with closed doors, windows, bonnet and boot and an isolated unlocked condition. Revalidate before issuing the lock command. Never automatically lock, close windows, or switch off the car. Notification action support depends on the HA Companion app.
- A/C: restore the vertical cabin image and align airflow overlay; orange for heating, blue for cooling. Auto mode uses a labelled estimate only when cabin temperature and desired local target support one; otherwise neutral. No animation for unconfirmed climate operation.
- Keep physical confirmation separate from service completion; stop the manual climate timer on confirmed cache stop. Try at most one targeted HA state refresh after service completion when cached MG confirmation and HA disagree. Do not repeat the original vehicle command. Successful banners clear after five seconds once the receipt finishes; controls remain guarded during the service. Original MG SAIC notifications may still appear. Latency depends on MG telemetry and cannot be guaranteed.
- Climate temperature: prefer the MG SAIC target number, fall back to climate.set_temperature, then check available local aliases before a single A/C start. Log requested and local values without claiming a verified vehicle setpoint. See the [MG SAIC integration documentation](https://github.com/townsmcp/mg-saic-ha). The desired target is passed to the MG SAIC integration; the iSMART app preference and actual physical setpoint are not verified or synchronized by Manager. The journal includes the target_preflight event to diagnose this on real hardware.
- Regression tests cover the safety engine, asynchronous commands, local target checks, frontend controls and existing charging/OCR functions. Actual vehicle behavior still requires live testing.

## 0.1.38 – Parallel command feedback (MG SAIC 2.0.0)

- Climate start/stop and central-lock toggles now return a command receipt immediately. Verification runs in the HA backend even if the dashboard closes. The original service is dispatched once; errors are not evidence of failure after dispatch.
- Climate only: bounded read_cached_status checks (5, 10, 15, 25, 40, 55 s), never an additional live vehicle refresh. Accept only MG timestamps strictly later than dispatch, with a matching remote HVAC code. HA live reports can confirm independently. Multi-car cache reads require an exact VIN. Lock commands use live HA telemetry only.
- An MG cache confirmation reports remote HVAC on/off, not the actual cabin target temperature. HA entity values are never overwritten; climate commands remain disabled while the original service runs or the observed cache state is newer than unsynchronized HA state. If HA remains stale, the climate panel offers a manual MG data refresh. The original MG SAIC persistent notification may still appear.
- Logs separate dispatch, service result, observed timestamp, and final receipt. No automatic retries. If there is no matching new status after 65 seconds, execution is not confirmed; the original service may still be running.
- The other backlog items (alerts, graphical changes and remote temperature protocol) are not implemented in this focused release.

## 0.1.37 – Safer receipt OCR across real-world layouts

- Local OCR now compares up to three independent readings (multiline, sparse layout and a language-specific retry in automatic mode). Explicit language selection uses that model for both layout modes. The overall OCR time is bounded; all workers are local.
- Compact word geometry links labels to adjacent values in cards, tables and station display photos, including labels above or below their values. Added German/English duration, EVSE-ID, operator and explicit AC/DC variants. No fixed operator templates.
- Separate a live/estimated charging screen from a completed receipt. Do not copy estimated costs into amount paid; show a warning that visible energy/duration may be partial. Histories and monthly aggregate statements require selecting a single session.
- Do not silently choose conflicting OCR values or combine sessions; reject suspicious leading-zero currency integers, implausible single-EV energy >500 kWh and likely decimal shifts against an explicit energy/rate. No guessed decimal insertion, total calculation or automatic saving. Manual input remains available.
- Improved recognition of German captions, duration HH:MM when explicitly labelled and time-based price exclusion. Local OCR text and geometry are bounded and parsed in an executor; image files are not sent to OCR services.
- Regression tests cover multilingual receipts, layout geometry, safety classification and disagreement. No changes to vehicle commands, charging data store or tariff calculations.

## 0.1.36 – Multilingual receipt OCR (RO / EN / DE / FR / ES)

- Five locally bundled OCR language models, automatic multilingual mode and optional explicit language on retry; no external OCR calls or model downloads.
- Translated semantic labels for session timestamps, duration, delivered/stored energy, SOC, average/peak power, station, operator, location, charge type, rate, explicitly aggregated additional fees and total (tax included).
- Local month names, French 10h30 clocks, short dotted German dates, day-first slash dates when supported by multiple localized labels, decimal separators and Wh-to-kWh conversion.
- Distinguish gross totals, taxes, discounts and credit/negative amounts; do not silently combine multiple dated charging rows. In a clearly completed session, a single unit-labelled duration can be suggested when no competing parking/idle times are present.
- Leave unavailable or ambiguous values empty; always verify suggestions before saving. Local-only German, French, Spanish synthetic image/semantic regression tests plus English regressions.
- No changes to vehicle commands or persisted session schema. Automatic five-language reading may take longer on slower devices; single-language retry is available.

## 0.1.35 – OCR: receipt summaries and charging periods

- Recognize Session start / Finish, and exclude table headings from session timestamps.
- Recognize a summary Amount preceded by OCR artefacts and suggest a clearly address-like location directly under Session Summary.
- If no grand total is printed, suggest a single charging-period amount only when its duration covers the entire session, with no visible additional periods, notes, or subscription indicators. Verify before saving.
- SOC and peak power remain blank when not explicitly printed, never inferred from graph axes.
- No changes to vehicle commands, data stores, or the bundled OCR engine.

## 0.1.34 – OCR: SoC captions and short average-power labels

- Recognize Start SoC / End SoC and SoC Start / SoC End with labelled percentages inline or in two adjacent columns (also reversed caption order); skip conflicting or unlabelled readings.
- Recognize Average and Avg followed by kW, without requiring the word Power.
- No changes to vehicle commands, data stores, or the bundled OCR engine.

## 0.1.33 – Self-contained receipt OCR and SOC chart zoom

- Includes the Tesseract.js 7.0.0 browser worker, compatible LSTM WebAssembly engines, and a local English/Latin-script recognition model. Nothing is installed in Home Assistant Core, and no CDN or OCR service is used. The original image is recognized on the client; only bounded OCR text goes to Home Assistant for parsing, and the receipt itself is stored only when saved. All proposed fields remain editable. If a browser cannot run OCR or the image is unreadable, manual entry remains available.
- Extract receipt data by semantic labels, adjacent rows, units, paired values and consistency checks, not provider layout. Distinguish delivered energy, subscription credits remaining, totals and period fees. Capture explicit average/peak power and reported duration separately. International receipts with ambiguous currencies, dates or time zones require manual confirmation.
- Power/SOC plots use the observed SOC interval by default (minimum two percentage points), with a 0–100% switch. Power retains a zero baseline and points retain actual timestamps, power and SOC, even for an almost flat AC charge.
- No changes to vehicle commands, scheduled actions or persistent charging history.

## 0.1.32 – Charging recovery and clearer interaction

- Independent local fallback from fresh MG charging power observations; recovers orphan samples saved by previous releases, even when the completion event or last-charge sensor is missing. Approximate sessions are flagged and their partial observed power integral is not grid energy, pack energy or full-session energy. Late completion events reconcile matching sessions; optional Energy Manager import remains supported.
- Interactive charging and 12 V history charts with real time coordinates, touch/hover/keyboard selection and voltage time filters.
- Latest available trip map loads automatically; selecting another trip updates the map.
- Receipt-first entry and automatic local OCR when Tesseract is installed; suggestions are editable and never overwrite manual input. If OCR fails, retry or enter manually.
- Localized charging statuses and separate physical door/lock status. Existing climate illustration unchanged.

## 0.1.31 – Compact charging controls

- Single localized period selector replaces separate period buttons and month picker. The desktop toolbar shares one row; mobile uses two balanced rows.
- Primary add-session button stays visible; settings and CSV export move into an accessible overflow menu.
- Optional charging type/location filters are collapsed until requested, with an active-filter count and one reset action. Historical options and all charging calculations remain available. Unclassified filters include sessions with missing classifications.
- Non-charging status has a compact single-line presentation; live graphs and the in-progress status remain unchanged. No backend or vehicle polling changes.

## 0.1.30 – Live charging curves and responsive charging ledger

- Responsive charging statistics: six main metrics and a separate group for the three home-energy sources; consistent filter widths and mobile controls.
- Live charging status shows only a confirmed, fresh MG SAIC charging status (AC/DC/generic). The charging switch alone is not sufficient because it also represents V2X discharging. Scheduled and stopped states are not active charging. Session count continues to include completed sessions only.
- Sample the existing MG charging-power sensor and associated fresh SOC when available, on the existing local 15-second observation timer. Deduplicate using the actual charging data timestamp; do not make an extra SAIC request. W and kW are supported; signed power is displayed as magnitude only when charging is explicitly confirmed. Stale/unavailable data are omitted. Preserve gaps over five minutes.
- Two observed curves: power versus time since first valid observation, and power versus SOC. Maximum observed power, number of points and observed time interval are shown. Saved session curves can be opened from history. These are battery-side MG observations, not the wall charger's input power.
- Pending samples persist in a separate local store across restart. The MG SAIC completion event bounds which samples belong to the session; unmatched or unreported periods are not fabricated. Existing ledger rows are kept. Previously completed sessions without collected samples have no retroactive curve in this release. Sampling is bounded to 4096 points per vehicle in the pending buffer and a seven-day retention window; sample density depends entirely on MG SAIC updates.
- Reference for charging-status keys and session completion event: https://github.com/townsmcp/mg-saic-ha/blob/main/docs/sensors.md

## 0.1.29 – Charging sessions / Încărcări

- New dedicated charging ledger, independent of Home Energy Manager. Existing MG SAIC completion events are retained and deduplicated; no additional car/API polling.
- Record public, work, home and other charging locations; unknown stays unclassified until confirmed. Add manual sessions, edit details, retain stations/tariffs, log AC/DC, SOC, metered energy, invoice total, tariff, extra fees, currency and notes. Receipt images are stored locally in a separate private HA Store, not served as public static files.
- Session totals by selected month, current year or all history, AC/DC and location filters, source breakdown, energy difference and efficiency, per-currency costs, cost per kWh, indicative spend per 100 km of recorded trips, all-session CSV export. Missing values are not zero; mixed currencies are not added together. Billed cost takes precedence. Home sources require coherent complete measurements for effective cost. Battery/auxiliary difference is not necessarily pure conversion loss; SOC-based energy and near-boundary Recorder readings are estimates.
- Optional completion notification. Optional cumulative EV-only sensors (Wh/kWh, total or total_increasing), read at session boundaries from Recorder. No interpolation or meter reset reconstruction. Optional automatic enrichment requires an exclusive per-car home meter; do not select a whole-home meter or a charger shared with another car. A positive exclusive meter delta is treated as home charging. Configure actual source rates; do not count previously purchased stored electricity twice.
- Receipt upload: PNG, JPEG or WebP (up to 10 MB), converted to bounded WebP and stripped of metadata. Since 0.1.33, OCR uses the bundled local browser worker, without installing Tesseract in HA Core. Manual entry remains available if OCR fails. OCR proposes unambiguous energy, tariff, total and currency and shows text for user review; never automatically saves suggested values. PDF documents are not supported in this release; upload a screenshot instead.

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

## 0.1.28 – Vehicle status on the home page

- Home page shows doors, windows, bonnet/boot and ignition state with individual open locations and fresh/cached/unknown indicators. Active ignition or open closures are highlighted; incomplete telemetry never claims that everything is closed. MG4 Urban expects all four doors and windows.
- Data are read from existing Home Assistant states, not by additional requests to the car. The same summary refreshes when HA state changes during a vehicle command. No changes to remote commands, schedules or polling.
- Romanian, English and German labels; responsive light and dark styling.

## 0.1.27 – Horizontally aligned Urban cabin illustration

- Rotate the MG4 Urban cutaway clockwise by 28° through CSS so its longitudinal axis is closer to horizontal. Rotate the animated airflow plane with the picture, keep the separate fan icon upright, and preserve the original transparent WebP asset.
- Includes 0.1.26 climate error handling and journal diagnostics. No new vehicle commands or polling.

## 0.1.26 – Climate error and telemetry feedback

- Keep manual setpoint and MG-reported mode separate. A failed or unconfirmed remote start no longer displays a running countdown. A later fresh observed HVAC-on state can be shown independently, without implying the requested settings were applied.
- Log the structured MG SAIC command event type and numeric response code if supplied by upstream. Never copy raw upstream error messages into the manager journal. Preserve an existing observed cycle when applying settings or stopping fails.
- A SAIC 500 response does not establish a command-limit refusal or the physical result. No change to the documented remote climate command sequence, scheduled double cycles, polling frequency or retry behavior. Live vehicle validation required.

## 0.1.25 – MG4 Urban cutaway with animated cabin airflow

- Use the user-approved AI-reconstructed MG4 Urban cutaway (black left-hand-drive steering wheel, distinct displays, and revised center console) specifically for detected Urban vehicles. This is an illustration, not an exact technical rendering. Other models retain the generic transparent overhead cabin.
- Three diagonal animated airflow paths travel from the dashboard toward seats, plus the fan indicator, only when fresh telemetry confirms HVAC is on. Off, unavailable, unknown or stale data do not animate. Reduced-motion mode retains the static active indication without movement.
- Both WebP images are served by Home Assistant locally. No changes to command handling, scheduling, car polling, or stored preferences.

## 0.1.24 – Climate cabin visualization

- Replace the schematic with an original AI-generated roof-cutaway car illustration, optimized locally to transparent WebP. This is a representative electric hatchback, not a model-specific technical drawing or photo.
- Show a neutral fan symbol when off or unknown; highlight and animate the airflow only for fresh reported HVAC-on telemetry. Supports light/dark themes, responsive sizing and reduced-motion preferences.
- No changes to vehicle commands, scheduled preheating, stored temperature, or network polling. The image is served locally by Home Assistant.

## 0.1.23 – Document-based production year

- Distinguish the raw MG SAIC model year from the actual production year. A new per-vehicle, optional production-year field under Settings → Vehicle details is populated from the owner's documents, never inferred from model year, VIN or registration date.
- Show the manually configured production year alongside the unchanged model-year entity. Unknown values stay unknown. Validate, save and clear locally through Home Assistant; no vehicle requests.
- Includes all 0.1.22 changes and regression tests for year persistence, validation, per-car settings and failed saves.

## 0.1.22 – Persistent manual climate setpoint

- Store the manual climate temperature per vehicle in Home Assistant immediately when adjusted, without issuing a vehicle command. Use it for normal manual start/apply, independently of scheduled preheating, HIGH preset and reported vehicle setpoint. For upgrades without a saved preference, use 22°C within the supported range; the former in-memory selection cannot be recovered.
- Acknowledge local storage success or failure in the dashboard. Validate the value on the server, keep the prior saved value if saving fails, and prevent an older local sync result from overriding a newer acknowledged setpoint.
- Schedules and their run logic are unchanged. Offline regression tests include restart simulation, HIGH, multiple vehicles, invalid values, failed storage, and manual command parameters.

## 0.1.21 – Urban heated seats and readable schedules

- MG4 Urban: one physical heating level. Present on/off controls and normalize saved or newly edited active seat levels to `low` at execution. The MG SAIC Level select is a local setting; verify it reports Low before invoking the seat switch once. The existing switch off command is unchanged. Other models retain their supported levels.
- Show planned starts and cycle count for both start and departure schedules, smart threshold, effective climate mode, all comfort settings, weekday, skip state and SOC/temperature conditions. Planned times are nominal; the second start remains conditional on existing scheduler checks. The scheduler timing logic is unchanged.
- Documentation: [official MG December 2026 brochure, page 17](https://media.mgmotor.eu/MG4_EV_Urban_Brochure_Dec_2026.pdf), [MG SAIC heated seats](https://github.com/townsmcp/mg-saic-ha/blob/main/docs/controls.md#heated-seats) and [SAIC-iSmart-API MQTT gateway](https://github.com/SAIC-iSmart-API/saic-python-mqtt-gateway). The latter two are community sources, not a manufacturer-published API specification. Real vehicle confirmation remains required.
- Includes offline regression tests for single-level controls, old schedules, multiple levels on other models, start/departure/automatic scheduling summaries and midnight boundaries.

## 0.1.20 – State-aware controls and reported command feedback

- Show actual/last reported state separately from the available action, with icons and color. Locks, switches and climate start/stop update even while a focused control prevents a full card redraw. Unknown or transitional states disable ambiguous toggles.
- Commands use an explicit intended service. The backend checks the expected state immediately before toggle services to reject stale intent. Existing clients remain compatible.
- Wait passively for fresh matching vehicle telemetry (up to 45 seconds) when available, or for reported HA setting values (up to 15 seconds). Otherwise show an unconfirmed outcome; no automatic retry or added vehicle polling. Boot/window actions are confirmed only when corresponding telemetry is supported and a change is observed.
- Preserve scheduled preheating, trip maps, histories and existing settings. Expand Romanian, English and German control feedback. Offline frontend and manager regression tests included; live vehicle validation is still required.

## 0.1.19 – Reliable trip maps on desktop and mobile

- Default **Automatic** map source uses the native Home Assistant map_tiles raster proxy on Core 2026.9+ (or when map_tiles is detected). It requests a short-lived, map-only token through the authenticated HA WebSocket and sends it only to the same-origin raster endpoint. Older Core versions use direct OpenStreetMap.
- Settings → Maps: select Automatic, Home Assistant, direct OpenStreetMap, a user-authorized HTTPS XYZ raster provider with required attribution, or GPS outline only. For a custom provider, follow its usage and attribution terms; CORS must be supported. Any API key in the URL is visible to the browser. Provider settings are saved with the existing integration preferences.
- Direct raster requests use the browser's normal HTTP cache and an origin-only cross-site referrer. Native HA tiles also use HA's server cache. Four tile requests at most can be active across all displayed route cards; no prefetch. Tiles are fetched only for visible inline cards or explicitly opened maps. Requests are canceled on navigation. No automatic external-provider failover on a blocked request.
- Validate successful HTTP and raster content before displaying tiles. On network, authentication, decode or HTTP failures (including 403/429), retain a local GPS outline and show a readable message. The failed provider enters a one-minute network-error cooldown; retry is manual. A server that returns a valid error PNG with HTTP 200 cannot always be distinguished from real cartography.
- No changes to vehicle commands, GPS recording, trip history or MG SAIC polling. Tile requests disclose the displayed geographic tile areas (not the raw route) to the chosen provider. The local outline mode makes no tile requests.
- Automated JavaScript tests simulate successful and blocked desktop/mobile requests and verify token isolation, provider selection, request limits and fallback. An optional Playwright browser test is also included. Live HA testing remains required.

References: https://www.home-assistant.io/integrations/map_tiles/ and https://operations.osmfoundation.org/policies/tiles/.

## 0.1.18 – Photo upload compatibility

- Show Urban colour choices only when the catalogue is active; show upload controls only in custom mode or automatic mode with an existing photo. Preserve the catalogue colour when switching sources.

- Accept browser-generated static WebP containing ICCP, EXIF or XMP chunks, stripping these before storage. Retain size and dimension limits; animated WebP remains unsupported.

## 0.1.13 – Refined branding & support footer

- Replaced header donation shortcut with a shared, non-sticky support footer on every tab. Locally styled Buy Me a Coffee link, no external scripts or network requests until clicked.
- Added a stylized MG identification emblem in the header, removed redundant branding in the vehicle hero, and added an unofficial/non-affiliation notice in About. Trademark and image redistribution rights have not been independently cleared.
- Existing appearance settings and vehicle history remain compatible; legacy coffee_header setting is accepted but no longer used.

## 0.1.12 – Support & navigation

- Configurable back button and optional Buy Me a Coffee header shortcut. Support link also available in Settings → About. Opens only on click; no external widget or background requests.

## 0.1.9

- Per-vehicle outdoor temperature source selection: MG, automatic or preferred local alternative. Configure two sources, disagreement threshold and radius around Home. Uses last known MG GPS; rejects unavailable or old HA reports, no new polling. MG global freshness is not proof of individual sensor freshness.
- Same selection for dashboard, schedule guards, automatic cycles and new observations.
- Local Recorder recovery: most recent incomplete trip after startup or completed-trip event; manual button for up to 20 incomplete trips per operation. Only real recorded changes close to boundaries; approximate, per-field timestamps retained, no manufactured SOC. No guarantee if excluded or purged.
- Offline tests only; validate Recorder and source selection in live HA.

## 0.1.7

Interactive street map per recorded trip, on-demand OpenStreetMap raster tiles with attribution. GPS data stays local; tile requests disclose displayed areas to the provider. No new vehicle polling. Existing schematic and GPX remain. No Recorder backfill in this release.

## 0.1.6
- Fixed two-cycle schedules using start time.
- GPS retention 7/30/90/180/365 days or no age expiry (global 2000 trip cap).
- Passive local voltage history and charging-completed event history.
- GPS settings layout and status. Street maps and polling control not included.

