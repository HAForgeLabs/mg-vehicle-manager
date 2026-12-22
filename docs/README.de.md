# MG Vehicle Manager 1.0.0 — HaForge Labs

Eine unabhängige Home-Assistant-Integration für MG-Fahrzeuge auf Basis der
bereits konfigurierten [MG SAIC Integration](https://github.com/townsmcp/mg-saic-ha).
Ein weiteres MG-Konto oder ein Energy Manager ist nicht erforderlich.

[Ausführliche Dokumentation (Englisch)](../README.md) · [Änderungen](../CHANGELOG.md)

## Installation

Deklarierte Mindestversion: Home Assistant 2026.12.0. Referenz für die
Entwicklung: MG SAIC 2.0.0 und MG4 Urban. Je nach Fahrzeugmodell stehen
unterschiedliche Funktionen zur Verfügung.

Nach der Veröffentlichung: In HACS `https://github.com/HAForgeLabs/mg-vehicle-manager` als
benutzerdefiniertes Repository vom Typ Integration hinzufügen. Integration
installieren und Home Assistant neu starten. Die Aufnahme in den
HACS-Standardkatalog ist ein gesonderter Schritt.

Manuell: Backup erstellen, den Ordner `custom_components/mg_vehicle_manager`
nach `/config/custom_components/` kopieren, neu starten und unter
Einstellungen → Geräte & Dienste → Integration hinzufügen → MG Vehicle
Manager auswählen. Das Seitenleisten-Panel ist für Administratoren verfügbar.

Beim Update nur den Code-Ordner ersetzen, vorhandene Konfiguration und
`.storage/mg_vehicle_manager*` behalten. Bei einer manuell angelegten
Dashboard-Ressource den JavaScript-Modulpfad auf
`/mg_vehicle_manager_static/mg-vehicle-card.js?v=1.0.0` aktualisieren.

```yaml
type: custom:mg-vehicle-card
```

## Funktionen und Hinweise

- Fahrzeugstatus, Reichweite, Batterie, Türen/Fenster, Verriegelung und
  Schnellsteuerung.
- Klimatisierung mit interaktiver Darstellung und Zeitplänen. Die
  gewünschte Temperatur wird lokal gespeichert; die tatsächlich angewandte
  Temperatur und die iSMART-Einstellung sind derzeit nicht verifizierbar.
  Rückmeldungen von MG SAIC können verzögert sein. Keine Befehle wiederholen,
  solange der ursprüngliche Dienst läuft.
- Automatisch beobachtete und manuelle Ladesitzungen, getrennte Darstellung
  von Batterieenergie, gelieferter Energie, Energiedifferenz und Kosten,
  Ladeverläufe und CSV-Export. Messwerte, Schätzwerte und unvollständige
  Beobachtungen werden unterschieden. Fehlende Werte sind keine Nullwerte.
- Belege als JPG/PNG/WebP (max. 10 MB) hochladen. Lokale Texterkennung
  unterstützt Deutsch, Englisch, Rumänisch, Französisch und Spanisch.
  Vorschläge vor dem Speichern prüfen, bei Bedarf manuell ergänzen.
- Optional eigene EV-Energiezähler für Netz, PV und Heimspeicher konfigurieren.
  Die Energiedifferenz ist nicht zwingend ein reiner Ladeverlust.
  Abgerechnete Kosten haben Vorrang. Energy Manager bleibt optional.
- Fahrten, optionale GPS-Routen, Karten, GPX und 12-V-Historie.
- Optionale Benachrichtigungen nach beobachtetem Verlassen des Fahrzeugs
  (Einstellungen). Companion-App, Kategorien und Zeitverzögerungen wählen.
  GPS ist optional; aktuelle Fahrzeugdaten sind erforderlich. Eine
  Verriegelung erfolgt nur auf ausdrückliche Anforderung und nach Prüfung.
  Kein zertifiziertes Sicherheits- oder Alarmsystem.
- Helles/dunkles Design, DE/EN/RO, illustrative Farbvarianten und eigene Fotos.

## Datenschutz und Support

Belege, OCR und Verlaufsdaten werden lokal verarbeitet. Kartenanbieter
erhalten ggf. Anfragen für den betrachteten Kartenausschnitt; alternativ ist
eine GPS-Skizze ohne externe Karten verfügbar. Keine Sicherungen, VIN,
persönlichen Belege, Zugangsdaten oder privaten GPS-Daten veröffentlichen.
Bei Problemen Versionen, Modell, reproduzierbare Schritte und bereinigte
Diagnosedaten angeben.

MIT-Lizenz, separate Lizenzen für Drittanbieter-Software. Das Projekt ist
unabhängig und weder mit MG Motor/SAIC noch mit Home Assistant verbunden.
[Entwicklung unterstützen](https://buymeacoffee.com/haforgelabs) (freiwillig).
