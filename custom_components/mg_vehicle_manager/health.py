"""Local-only dependency health and anonymized summary."""
from homeassistant.loader import async_get_integration, IntegrationNotFound

async def dependency_health(hass, cars):
    try:
        integration = await async_get_integration(hass, "mg_saic")
    except IntegrationNotFound:
        return {"status": "missing", "version": None, "vehicles": 0, "entries": 0}
    entries = hass.config_entries.async_entries("mg_saic")
    loaded = sum(getattr(e.state, "value", e.state) == "loaded" for e in entries)
    status = "unconfigured" if not entries else "unavailable" if not loaded else "no_vehicles" if not cars else "ready"
    version = integration.manifest.get("version")
    return {"status": status, "version": version, "vehicles": len(cars), "entries": len(entries), "loaded": loaded, "tested_version": "2.0.0"}
