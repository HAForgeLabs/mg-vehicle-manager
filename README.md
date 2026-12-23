# MG Vehicle Manager

**HaForge Labs · 1.0.0**

An independent, open-source Home Assistant integration for managing compatible
MG vehicles through the existing [MG SAIC integration](https://github.com/townsmcp/mg-saic-ha).
No second MG login or Energy Manager installation is required.

[Română](docs/README.ro.md) · [Deutsch](docs/README.de.md) ·
[Changelog](CHANGELOG.md) · [MIT License](LICENSE)

![Illustrative MG4 Urban exterior](custom_components/mg_vehicle_manager/frontend/urban-original.png)

## Features

- Home: battery, range, vehicle status, doors/windows, central locking and quick controls.
- Climate: manual controls, desired temperature saved in HA, overhead cabin with heating/cooling animations, scheduled preconditioning.
- Charging: automatic session detection from available MG observations, manual
  and public charging records, receipt-first entry, costs, home-source breakdown,
  measured/estimated battery energy, supplied energy and estimated losses.
- Interactive charging power/time and power/SOC graphs, 12 V voltage history,
  trip history, optional GPS routes, maps, GPX and CSV.
- Optional post-exit mobile alerts, with acknowledgement and guarded lock action.
- Responsive light/dark interface, Romanian, English and German; local receipt OCR
  supports English, Romanian, German, French and Spanish. Vehicle illustrations
  are indicative; own photo upload is supported.

## Requirements

- Home Assistant 2026.12.0 or newer (declared baseline).
- MG SAIC installed and configured. Development reference: MG SAIC 2.0.0 and
  MG4 EV Urban. Other vehicles/versions may expose different capabilities.
- Home Assistant administrator access for the panel and management APIs.
- The Companion app notification service is optional, as are GPS and home
  charging energy sensors. Energy Manager is not required.

<!-- ha-marketplace:exclude-start -->
## Installation

### Home Assistant Marketplace (recommended)

Marketplace is built into Home Assistant 2026.11 and newer. MG Vehicle
Manager requires Home Assistant 2026.12.0 or newer; HACS is not required.

[![Open MG Vehicle Manager in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=HAForgeLabs&repository=mg-vehicle-manager&category=integration)

1. Back up Home Assistant and make sure MG SAIC is configured.
2. In your own Home Assistant, open **Settings → Marketplace** and select
   **Add from link**.
3. Enter `https://github.com/HAForgeLabs/mg-vehicle-manager` and select Add.
   If prompted, connect your GitHub account using the code shown by Home
   Assistant; select **Integration** if the repository type is not detected.
4. Open **MG Vehicle Manager**, select Install and restart Home Assistant.

The installation button above opens your own Home Assistant instance. If
My Home Assistant asks for an address, enter your Home Assistant URL, not
the GitHub repository URL. Alternatively, use the manual Marketplace steps
above. The integration can be added from its link before it is included in
the default Marketplace catalog.

### Manual installation (alternative)

1. Back up Home Assistant.
2. Extract the release archive and copy `custom_components/mg_vehicle_manager`
   into `/config/custom_components/`.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

1. After installation and restart, go to **Settings → Devices & services →
   Add integration** and select **MG Vehicle Manager** if it is not already
   configured.
2. Follow guided setup, review discovered entities and select the vehicle.
3. Open the MG Vehicle Manager sidebar panel as an administrator.

If MG SAIC is missing, install and configure it separately, restart HA and
use the manager's dependency check again. Do not overwrite MG SAIC's folder.

Optional dashboard card: add the JavaScript module resource
`/mg_vehicle_manager_static/mg-vehicle-card.js?v=1.0.0`, then use:

```yaml
type: custom:mg-vehicle-card
```

### Upgrade from 0.1.x

Back up first. If installed through Marketplace, use the update offered by
Home Assistant and restart when prompted. Keep the existing integration entry.
For a manual upgrade, replace only the previous `custom_components/mg_vehicle_manager`
code directory (including removal of obsolete bundled artwork); keep HA
configuration entries and all `.storage/mg_vehicle_manager*` files.
Restart HA. For a manually registered dashboard resource, update its version
query to `1.0.0`; reload the browser/app if cached assets remain.
No data migration or reset is required by 1.0.0.

## Setup and everyday use

**Settings:** review the detected model, vehicle entities, battery capacity,
language, appearance and optional GPS. Use the actual usable battery capacity
when estimating energy by SOC; the estimate is not a meter reading.

**Climate:** the desired temperature is saved locally and passed to the MG SAIC
control when available. The remote physical setpoint and iSMART slider cannot
be independently verified. Do not treat this local number as proof of the
applied temperature. The source of a command confirmation is shown separately
from completion of the HA service; upstream errors and delayed data can occur.
Do not resend commands merely because the service is still waiting.

**Schedules:** create your own schedules. They use HA local time and check the
available telemetry, operating conditions, SOC and other configured limits.
Missed schedules are not replayed. A stale or missing condition may prevent
execution. Verify after setup before relying on scheduled actions.

**Charging sessions:** the first metric in every session is energy added to
the EV battery, separately from station/meter energy, energy difference and
cost. Source labels show whether battery energy was recorded or estimated
from SOC. Missing values stay missing. A partial observed energy integral is
labelled separately and is not a measured session total. Charging curves
depend on the actual MG sample timestamps; short or unobserved sessions can
be missed. Historical curves cannot be reconstructed if samples did not exist.

For public charging, choose a photo or screenshot of the receipt first. The
local browser OCR proposes fields for review; ambiguous entries remain empty
or need correction. Nothing is automatically saved. You can retry with a
specific OCR language or fill the form manually. Verify the local date/time,
currency, fees, station and energy. JPEG, PNG and WebP files up to 10 MB can
be uploaded; PDF is not supported. Energy included in a subscription is not
necessarily free of all charges.

For home charging, optionally configure exclusive, cumulative per-EV energy
meters in Charging → Settings. Whole-home meters or shared EVSE meters cannot
reliably measure an individual vehicle session. Source totals and calculated
cost require consistent data; billed cost has priority. Energy difference may
include auxiliaries and other overhead, not solely charger conversion losses.
Different currencies are not added together. The optional
[Energy Manager event contract](docs/ENERGY_MANAGER.md) is not a dependency.

**Safety alerts:** disabled until configured. Select a Companion phone, alert
categories and delays. Default delays are 2 minutes for ignition, 3 for
doors/bonnet/boot and 5 for windows/central locking. Timing is primary, with
optional location as a secondary signal. Monitoring requires an observed
exit transition and sufficiently recent MG data. Notifications can be
acknowledged. The lock action requires explicit user input and revalidation;
there is no automatic locking, remote engine shutoff or window closing.
This is advisory software, not a certified alarm or anti-theft system.

## Data and privacy

Management requests use the local Home Assistant WebSocket connection. MG
communication is performed by MG SAIC, not by an additional MG API client.
Receipt OCR workers, models and assets are served locally; no external OCR
service is used. Images and history are kept in HA storage. GPS is optional;
maps request tiles from the selected provider and can reveal the viewed area.
Choose GPS outline only for maps without external tiles. The donation link is
optional and opens the external page only when clicked.

Do not publish HA backups, private receipts, GPS history, credentials or raw
MG SAIC logs. Review and redact diagnostics before sharing. Only upload images
you are permitted to use.

## Support and compatibility

Report reproducible issues through [GitHub Issues](https://github.com/HAForgeLabs/mg-vehicle-manager/issues). Include HA, MG SAIC and Manager versions, vehicle model, steps and
redacted diagnostic information; do not include VIN or raw coordinates.
Automated offline tests cover the existing features, but real vehicle behaviour
and availability depend on MG SAIC, the remote service and model capabilities.

This project is unofficial and is not affiliated with MG Motor, SAIC Motor,
or Home Assistant. Distributed under MIT; see [third-party notices](THIRD_PARTY_NOTICES.md).
If you would like to support development, [Buy me a coffee](https://buymeacoffee.com/haforgelabs).
