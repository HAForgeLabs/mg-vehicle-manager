# 1.0.0 release gates — HaForge Labs

This archive is a public-release candidate, not an already published repository.

- [x] Consistent 1.0.0 code and resource versions.
- [x] MIT license and separate third-party notices.
- [x] Remove old manufacturer-app exterior catalogue imagery.
- [x] New approved exterior and retained approved cabin; provisional square
  brand preview from the approved artwork.
- [x] README, RO/DE setup guides, changelog, HACS metadata file, CI workflows.
- [x] Created private GitHub repository: https://github.com/HAForgeLabs/mg-vehicle-manager (owner-provided screenshot).
- [x] Set manifest repository documentation and issue tracker URLs.
- [ ] Verify @HAForgeLabs is the maintainer account (initially selected from the repository owner).
- [ ] Review visual assets and brand preview on HA desktop/mobile. Approve
  copyright holder name and repository identity.
- [ ] Install the archive over 0.1.40 in a backed-up test HA and verify:
  - home status and lock/door distinction;
  - climate start/stop, disabled controls and reconciled messages; actual
    temperature is not verified by MG;
  - alerts configured with test phone, acknowledgement and guarded lock;
  - automatic short charging session, manual session and receipt import;
  - charging card energy, cost, unknown/estimated values and curve touch/hover;
  - GPS trip map, 12 V chart, schedules, RO/EN/DE, light/dark, mobile/desktop;
  - existing photos, settings and histories survive the update.
- [ ] Review no personal credentials, VIN, private images or HA storage in
  the repository; review source and asset redistribution rights.
- [ ] Push to GitHub and run Offline tests and HACS/hassfest validations.
  Resolve any failures before marking as publicly ready.
- [ ] Make repository public when approved; enable Issues and create
  release tag 1.0.0, matching the manifest, with notes below.
- [ ] Test installation and upgrade through HACS custom repository.
- [ ] Consider submitting to the HACS default catalogue separately; consult
  https://www.hacs.xyz/docs/publish/include/ and meet current requirements.
  Do not advertise default catalogue availability until accepted.

## GitHub release notes

**MG Vehicle Manager 1.0.0 — first public release**

Manage your MG vehicle from Home Assistant through MG SAIC. The release
includes vehicle status, manual climate and schedules, charging history
with costs and energy sources, local multilingual receipt OCR, interactive
charging and battery history, optional GPS routes and time-first mobile alerts.
Each charging session distinguishes battery energy, supplied energy,
estimated energy difference and cost. Includes an original Urban illustration
and customizable appearance.

Independent project. Home Assistant 2026.12.0+ and configured MG SAIC required.
Reference: MG SAIC 2.0.0, MG4 Urban. Data availability and remote command
confirmation vary; the physical climate setpoint is not independently verified.
MIT license; donations optional.

## Suggested repository description

MG Vehicle Manager for Home Assistant — vehicle controls, charging history,
local receipt OCR, trips and alerts, powered by MG SAIC.

Suggested topics: home-assistant, hacs, mg, saic, electric-vehicle, ev-charging.
