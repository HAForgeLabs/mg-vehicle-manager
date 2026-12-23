# MG Vehicle Manager 1.0.0 — HaForge Labs

Integrare independentă pentru Home Assistant, care folosește integrarea
[MG SAIC](https://github.com/townsmcp/mg-saic-ha) deja configurată. Nu ai
nevoie de un cont MG suplimentar sau de Energy Manager.

[Documentație completă în engleză](../README.md) · [Changelog](../CHANGELOG.md)

## Instalare și actualizare

Versiunea minimă declarată: HA 2026.12.0. Referință de dezvoltare: MG SAIC
2.0.0, MG4 Urban. Pentru alte modele pot exista funcții indisponibile.

<!-- ha-marketplace:exclude-start -->
### Instalare prin Marketplace (recomandat)

Marketplace este inclus în Home Assistant începând cu versiunea 2026.11.
MG Vehicle Manager necesită minimum 2026.12.0; nu trebuie instalat HACS.

[![Deschide MG Vehicle Manager în Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=HAForgeLabs&repository=mg-vehicle-manager&category=integration)

1. Fă un backup Home Assistant și asigură-te că MG SAIC este configurat.
2. În propria instanță Home Assistant, deschide **Setări → Marketplace →
   Adaugă prin link**.
3. Introdu `https://github.com/HAForgeLabs/mg-vehicle-manager` și apasă Adaugă.
   Dacă ți se cere, conectează contul GitHub folosind codul afișat de Home
   Assistant. Alege tipul **Integrare** dacă nu este detectat automat.
4. Deschide **MG Vehicle Manager**, apasă Instalează și repornește Home
   Assistant.

Butonul de mai sus deschide propria ta instanță Home Assistant. Dacă My
Home Assistant solicită o adresă, introdu URL-ul instanței tale, nu adresa
GitHub. Alternativ, urmează pașii de mai sus direct din Marketplace.
Integrarea poate fi adăugată prin link înainte de includerea în catalogul
implicit Marketplace.

### Instalare manuală (alternativă)

Fă backup HA, copiază directorul `custom_components/mg_vehicle_manager`
din arhiva versiunii în `/config/custom_components/` și repornește HA.
<!-- ha-marketplace:exclude-end -->

### Configurare inițială

După instalare și repornire, dacă integrarea nu este deja configurată,
mergi la **Setări → Dispozitive și servicii → Adaugă integrare →
MG Vehicle Manager**. Completează configurarea ghidată, verifică
entitățile detectate și selectează mașina. Panoul apare în bara laterală
pentru administratori. Dacă MG SAIC lipsește, instalează-l și configurează-l
separat; nu suprascrie directorul său.

La actualizare, fă backup și folosește actualizarea oferită de Home Assistant
dacă ai instalat integrarea prin Marketplace; repornește când ți se cere.
Pentru actualizare manuală, înlocuiește doar directorul de cod, fără a șterge integrarea,
configurarea sau fișierele `.storage/mg_vehicle_manager*`. Dacă ai adăugat
manual cardul Lovelace, actualizează resursa JavaScript Module la
`/mg_vehicle_manager_static/mg-vehicle-card.js?v=1.0.0` și reîncarcă pagina.

```yaml
type: custom:mg-vehicle-card
```

## Utilizare

- **Acasă:** SOC, autonomie, uși, geamuri, capotă, portbagaj, contact și
  închidere centralizată, comenzi rapide și starea datelor.
- **Climă:** imagine verticală, animație încălzire/răcire, temperatură țintă
  locală și programări. Temperatura efectiv aplicată și setarea iSMART nu
  pot fi încă verificate; un răspuns întârziat MG SAIC nu înseamnă neapărat
  că mașina nu a executat comanda. Nu repeta comanda cât timp rulează.
- **Încărcări:** detectare din datele MG disponibile, sesiuni manuale și
  externe, costuri, curbe interactive și export CSV. Fiecare sesiune
  afișează separat energia acumulată în bateria EV, energia furnizată,
  diferența energetică și costul. Sursele, estimările și datele incomplete
  sunt etichetate; datele lipsă nu sunt zero. Pot lipsi sesiuni scurte.
- Încarcă poza bonului sau captura (PNG, JPG, WebP, max. 10 MB). OCR local
  în browser: română, engleză, germană, franceză și spaniolă; verifică
  sugestiile sau completează manual. Nu se salvează automat. Verifică
  orele locale, moneda, costul și taxele.
- Acasă poți configura contoare cumulative dedicate EV-ului pentru
  măsurarea rețelei, panourilor și bateriei casei. Nu folosi un contor de
  casă comun pentru a estima exact energia unei singure sesiuni. Diferența
  de energie poate include și consumul auxiliar. Costurile facturate au
  prioritate. Energy Manager rămâne opțional.
- **Drumuri, Hartă, Statistici:** istoric, trasee GPS opționale,
  GPX, grafic 12 V. Harta poate folosi furnizorul ales sau doar schița GPS.
- **Setări → Alerte de siguranță:** activează opțional, selectează telefonul
  Companion și intervalele. Timpul este criteriul principal (implicit
  2 min contact, 3 min uși/capotă/portbagaj, 5 min geamuri/încuiere).
  Distanța e opțională. Sunt necesare o plecare observată și date MG
  recente. Poți confirma alerta; încuierea se face doar la cererea ta
  și cu verificări. Nu este un sistem de alarmă certificat.
- **Personalizare:** teme deschis/închis, RO/EN/DE, imagine originală
  cu nuanțe orientative, sau fotografia proprie.

## Confidențialitate și suport

OCR, poze și istoric sunt locale. MG SAIC gestionează comunicarea cu MG.
Furnizorul de hărți poate vedea zona pentru care sunt solicitate imaginile.
Nu distribui backupuri HA, VIN, trasee sau bonuri personale. În caz de
problemă, trimite versiuni, modelul mașinii, pași de reproducere și jurnal
anonimizat după verificare.

Licență MIT, cu licențe separate pentru dependențele terțe. Proiectul nu
este oficial MG Motor/SAIC/Home Assistant.
[Susține dezvoltarea](https://buymeacoffee.com/haforgelabs), opțional.
