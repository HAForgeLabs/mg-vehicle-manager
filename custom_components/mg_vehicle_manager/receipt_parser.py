"""Conservative, label/unit based OCR extraction; inputs are untrusted text.

No fixed positions, provider layouts, network calls or automatic saving.
Every candidate is a suggestion, not a confirmed measurement.
"""
import re
import unicodedata
from datetime import datetime, date, time

NUM=r"(?:\d{1,3}(?:\.\d{3})+,[ \t]*\d+|\d{1,3}(?:,\d{3})+\.[ \t]*\d+|\d{1,3}(?:[ \t]\d{3})+(?:[.,][ \t]*\d+)?|\d+(?:[.,][ \t]*\d+)?)"
CODES=r"RON|LEI|EUR|USD|GBP|CHF|PLN|CZK|HUF|SEK|NOK|DKK|CAD|AUD|NZD|SGD|HKD|JPY"
MONEY=rf"(?:{CODES}|[$€£])"
MON_RE=re.compile(rf"(?<![\w.,])(?P<p>{MONEY})\s*(?P<pn>{NUM})(?![\d.,])|(?<![\d.,])(?P<sn>{NUM})\s*(?P<s>{MONEY})(?![A-Za-z])",re.I)
TIME_RATE_RE=re.compile(r"^\s*(?:/|per\s+|pe\s+|pro\s+|par\s+|por\s+)\s*(?:min(?:ute[ns]?)?|h|hour|std|stunde)\b",re.I)
RATE_RE=re.compile(r"^\s*(?:/|per\s+|pe\s+|pro\s+|par\s+|por\s+)\s*kwh\b",re.I)
UNIT_RE=re.compile(r"^\s*(?:kwh|wh|kw|%|mins?\b|seconds?\b)",re.I)
ENERGY_RE=re.compile(rf"(?<![\d.,])({NUM})\s*\*?\s*(kwh|wh)\b(?!\s*/)",re.I)
REVERSE_ENERGY_RE=re.compile(rf"\b(kwh|wh)\s*:\s*({NUM})(?![\d.,])",re.I)
MONTHS={}
for month,names in enumerate(("january jan ianuarie januar janvier enero","february feb februarie februar fevrier febrero","march mar martie marz mars marzo","april apr aprilie avril abril","may mai mayo","june jun iunie juni juin junio","july jul iulie juli juillet julio","august aug august aout agosto","september sep sept septembrie septembre septiembre setiembre","october oct octombrie oktober octobre octubre","november nov noiembrie novembre noviembre","december dec decembrie dezember decembre diciembre"),1):
    for name in names.split():MONTHS[name]=month
MONTH="(?:"+"|".join(sorted(MONTHS,key=len,reverse=True))+")"
DATE=rf"(?<!\d)(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[./]\d{{1,2}}[./]\d{{4}}|\d{{1,2}}\.\d{{1,2}}\.\d{{2}}|{MONTH}\s+\d{{1,2}},?\s+\d{{4}}|\d{{1,2}}\.?\s+(?:de\s+)?{MONTH},?\s+(?:de\s+)?\d{{4}})(?!\d)"
CLOCK=r"(?<!\d)\d{1,2}(?::|h)\d{2}(?::\d{2})?(?:\s*[ap]m\b)?(?!\d)"
DATES=re.compile(DATE,re.I)
CLOCKS=re.compile(CLOCK,re.I)
RANGES=re.compile(rf"({CLOCK})\s*[-–—]\s*({CLOCK})",re.I)

def fold(s):
    return "".join(ch for ch in unicodedata.normalize("NFKD",s.casefold()) if not unicodedata.combining(ch))

def label_text(s):
    """Discard leading OCR icon fragments for matching labels only."""
    return re.sub(r"^[\W_]+", "", s).strip()

def amount(s):
    try:
        s=re.sub(r"\s+","",s)
        if "." in s and "," in s:
            if s.rfind(",")>s.rfind("."):s=s.replace(".","").replace(",",".")
            else:s=s.replace(",","")
        v=float(s.replace(",","."))
    except (TypeError,ValueError):return None
    return v if 0<=v<=1000000 else None

def one(values):
    vals={v for v in values if v is not None}
    return next(iter(vals)) if len(vals)==1 else None

def currency(token,local):
    token=token.upper()
    if token=="LEI":return "RON"
    if token=="€":return "EUR"
    if token=="£":return "GBP" if "GBP" in local else None
    if token=="$":return one(local&{"USD","CAD","AUD","NZD","SGD","HKD"})
    return token

def parse_date(s,day_first=False):
    s=fold(s).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}",s):
        try:return date.fromisoformat(s)
        except ValueError:return None
    m=re.fullmatch(r"(\d{1,2})([./])(\d{1,2})\2(\d{4}|\d{2})",s)
    if m:
        a,sep,b,y=m.groups()
        if len(y)==2: # two-digit years are supported only in dotted European dates
            if sep!=".":return None
            y="20"+y
        a,b,y=int(a),int(b),int(y)
        possibilities=[(b,a)] if sep=="." or day_first else [(a,b),(b,a)]
        vals=[]
        for mo,d in possibilities:
            try:vals.append(date(y,mo,d))
            except ValueError:pass
        return one(vals)
    words=re.sub(r"\bde\s+","",s.replace(",","")).replace(".","").split()
    if len(words)==3:
        try:
            if words[0] in MONTHS:mo,d,y=MONTHS[words[0]],int(words[1]),int(words[2])
            else:d,mo,y=int(words[0]),MONTHS[words[1]],int(words[2])
            return date(y,mo,d)
        except (ValueError,KeyError):pass
    return None

def parse_clock(s):
    s=re.sub(r"\s*([ap]m)$",r" \1",s.strip(),flags=re.I).upper().replace("H",":")
    for fmt in ("%H:%M","%H:%M:%S","%I:%M %p","%I:%M:%S %p"):
        try:return datetime.strptime(s,fmt).time()
        except ValueError:pass
    return None

def local_iso(d,t):
    # This is the clock printed on the receipt, never an inferred UTC offset.
    return datetime.combine(d,t).isoformat(timespec="seconds" if t.second else "minutes")

def read_datetime(fragment,day_first=False):
    f=fold(fragment)
    d=one(parse_date(x.group(),day_first) for x in DATES.finditer(f))
    t=one(parse_clock(x.group()) for x in CLOCKS.finditer(f))
    return local_iso(d,t) if d and t else None

# Match translated semantic labels, never a fixed operator or screen layout.
TOTAL=re.compile(r"^(?:grand total|total(?:\s+(?:de plata|paid|amount|cost|due|price|charged|a payer|ttc|pagado|abonado|a pagar|general))?|amount(?: paid| due)?|suma(?: totala)?|cost total|gesamt(?:\s*(?:betrag|kosten|preis|summe))?|summe|endbetrag|rechnungsbetrag|zahlbetrag|betrag(?: brutto)?|montant(?: total| ttc| paye| a payer)?|prix total|cout total|importe(?: total| pagado| a pagar)?|monto total|coste total|precio total)(?=\s|:|=|$)",re.I)
TOTAL_EXCLUDE=re.compile(r"^(?:total\s+(?:energy|energie|kwh|duration|time|tax|fees|ht\b|hors taxes?|tva\b|iva\b|netto|mwst|sin iva|descuento|ahorro|recargas?|estimado|estimated)|(?:amount|importe|betrag|montant)\s+(?:per|/|of|rate|refunded|netto|ht\b|hors taxes?|sin iva|estimado|estimated|por|par|pro|de descuento)|gesamt\s+(?:volumen|zeit|energie|co2|dauer|netto|geschatzte|voraussichtliche)|(?:summe|gesamtbetrag)\s+netto|subtotal|sous-total|zwischensumme)",re.I)
TOTAL_STRONG=re.compile(r"^(?:grand total|total(?:\s+(?:ttc|paid|due|a payer|a pagar|pagado|de plata))?|gesamt(?:\s*(?:betrag|kosten|preis|summe))?|summe|endbetrag|rechnungsbetrag|zahlbetrag|montant (?:total|ttc|paye|a payer)|importe (?:total|pagado|a pagar)|monto total|cout total|coste total|precio total|betrag brutto|prix total|suma totala|cost total)\b",re.I)
ENERGY_LABEL=re.compile(r"^(?:total energia|total energie|total energy(?: delivered| dispensed| supplied| charged)?|energy (?:delivered|dispensed|supplied|charged)|energy|energie (?:furnizata|livrata|incarcata|delivree|fournie|consommee|transferee|rechargee|livree|chargee)|ati utilizat|you (?:have )?used|energie|gelieferte energie|geladene energie|geladen|gesamt\s*volumen|gesamt\s*energie|power consumption|verbrauchte energie|energie geliefert|lademenge|ladung(?:smenge)?|ladestrommenge|strommenge|energieverbrauch|energia(?: (?:entregada|suministrada|consumida|recargada|transferida|cargada|total))?|carga(?: (?:realizada|total))?|consumo(?: de energia)?|quantite d['’]energie)\b",re.I)
PACK_LABEL=re.compile(r"^(?:energy (?:stored|added to (?:the )?battery)|energie acumulata (?:in baterie|in bateria ev)|gespeicherte energie|energie im akku|energie (?:stockee|ajoutee a la batterie)|energia (?:almacenada|acumulada|anadida a la bateria))\b",re.I)
START=re.compile(r"^(?:ora (?:de )?(?:incepere|inceput|start)|inceput|start(?: time| of charging)?|charging start(?:ed)?|session start(?: time)?|begin|beginn|start\s*zeit(?:\s*punkt)?|ladebeginn|beginn des ladevorgangs|ladevorgang start|start des ladevorgangs|debut(?: de (?:la )?(?:recharge|charge|connexion|session))?|heure de debut|demarrage(?: de la recharge)?|inicio(?: de (?:la )?(?:recarga|carga|sesion|conexion))?|hora de inicio|fecha de inicio|comienzo(?: de la recarga)?)\b",re.I)
END=re.compile(r"^(?:ora (?:de )?(?:finalizare|sfarsit|oprire)|sfarsit|end(?: time| of charging)?|charging end(?:ed)?|session end(?: time)?|finish(?: time)?|stop|ende|end\s*zeit(?:\s*punkt)?|ladeende|ende des ladevorgangs|ladevorgang ende|fin(?: de (?:la )?(?:recharge|charge|connexion|session))?|heure de fin|finalizacion(?: de (?:la )?(?:recarga|carga|sesion))?|hora de (?:fin|finalizacion)|fecha de fin|fin de recarga)\b",re.I)
DURATION_LABEL=re.compile(r"^(?:durata (?:sesiunii|sesiune|incarcare)|session duration|charging duration|charging time|sesiune|ladedauer|ladesitzungsdauer|gesamtdauer|gesamt\s*zeit|dauer des ladevorgangs|ladezeit|dauer|duration|zeit|duree(?: de (?:la )?(?:recharge|charge|session)| totale de (?:la )?(?:recharge|charge|session))?|duree totale|duracion(?: de (?:la )?(?:sesion|recarga|carga)| total)?|tiempo(?: de (?:recarga|carga)| total)?)\s*[:=]?\s*(.+)",re.I)
POWER_AVG=r"putere medie|medie|average(?: power)?|avg(?: power)?|durchschnitt(?:sleistung)?|mittlere (?:lade)?leistung|durchschnittliche (?:lade)?leistung|puissance moyenne|moyenne|potencia media|potencia promedio|media|promedio"
POWER_MAX=r"putere maxima|varf|max(?:imum)? power|peak(?: power)?|spitzenleistung|maximale (?:lade)?leistung|maximalleistung|ladeleistung max(?:imal)?|puissance max(?:imale)?|pic de puissance|puissance de crete|potencia maxima|potencia pico|pico"
STATION_LABEL=r"(?:station(?: id| name)?|charge point[- ]id|charging point[- ]id|statie|ladestation(?:snummer)?|ladepunkt(?: id)?|ladesaule|borne(?: de recharge)?|station de recharge|point de recharge|estacion(?: de recarga| de carga)?|punto de (?:recarga|carga)|id (?:de )?(?:estacion|borne))"
OPERATOR_LABEL=r"(?:operator|provider|betreiber|ladestationsbetreiber|ladeanbieter|anbieter|operateur(?: de recharge)?|fournisseur|operador(?: de recarga)?|proveedor)"
LOCATION_LABEL=r"(?:station address|locatie|location|ort|adresse|standort|ladestandort|ladestationsbetreiber\s*/\s*standort|localisation|emplacement|lieu|adresse de la borne|ubicacion|direccion|localizacion|lugar)"
LABEL=re.compile(rf"^(?:(?:{STATION_LABEL}|{OPERATOR_LABEL}|{LOCATION_LABEL}|station energy meter)\s*:|(?:charging duration|charging time|station time rate|energy rate|receipt date|receipt number|price set by|transaction started|questions|putere|durata|perioade|inactiv|idle|inaktiv|inactif|inactivo|{POWER_AVG}|{POWER_MAX}|preis pro kwh|tarif|prix|precio|taxe|tax|vat|mwst|iva|tva|netto|brutto|rabatt|remise|descuento|blockiergebuhr|parkgebuhr|einmalgebuhr|energiegebuhr|startzahlerstand|endzahlerstand|reception des informations|duree totale du stationnement)\b)",re.I)
PERIODS=re.compile(r"^(?:charging periods|perioade(?:le)? de incarcare|ladeabschnitte|ladezeiten|periodes de recharge|periodos? de (?:recarga|carga))\b",re.I)
SUMMARY=re.compile(r"^(?:session summary|rezumatul sesiunii|sitzungsubersicht|ladeubersicht|zusammenfassung des ladevorgangs|resume de (?:la )?(?:session|recharge)|recapitulatif de (?:la )?recharge|resumen de (?:la )?(?:sesion|recarga|carga))\b",re.I)
ADDRESS_WORD=re.compile(r"\b(?:road|street|way|avenue|boulevard|blvd|lane|drive|place|square|court|terrace|strada|strasse|rue|platz|allee|calle|avenida|carretera|plaza|straat|plein)\b|\w+(?:strasse|platz)\b",re.I)
RATE_LABEL=re.compile(r"^(?:preis (?:pro|je) kwh|price per kwh|arbeitspreis|tarif (?:energie|energetique|par kwh)|prix (?:de l['’]energie|par kwh|au kwh)|precio (?:por kwh|de la energia)|tarifa (?:de energia|energetica|por kwh))\s*[:=]?",re.I)
# Localized text is evidence for day-first slash dates; English-only or mixed
# ambiguous slash dates remain unresolved. Require multiple distinct clues.
DAY_FIRST_HINTS=re.compile(r"\b(?:ladebeginn|ladeende|ladedauer|geladene energie|gesamtbetrag|startzeitpunkt|endzeitpunkt|debut de (?:la )?(?:recharge|connexion)|fin de (?:la )?(?:recharge|connexion)|duree de (?:la )?recharge|energie delivree|montant total|total ttc|hora de inicio|hora de finalizacion|fin de la recarga|inicio de la recarga|energia (?:entregada|suministrada|consumida)|duracion de (?:la )?(?:sesion|recarga)|importe total|coste total|ora incepere|ora finalizare|durata sesiune|energie furnizata|suma totala)\b",re.I)
def is_label(f):
    f=label_text(f)
    return bool(LABEL.match(f) or START.match(f) or END.match(f) or TOTAL.match(f) or ENERGY_LABEL.match(f) or PERIODS.match(f) or SUMMARY.match(f) or DURATION_LABEL.match(f) or PACK_LABEL.match(f))

def read_label(lines,pattern,limit=1,allow_follow=True):
    candidates=[]
    for i,line in enumerate(lines):
        match=re.match(pattern,fold(line))
        if not match:continue
        remainder=line.split(":",1)[1].strip(" :\t-")
        values=[remainder] if remainder else []
        if not remainder and allow_follow:
            for nxt in lines[i+1:i+1+limit]:
                if is_label(fold(nxt)) or re.search(r"^.{1,55}:",nxt):break
                if nxt:values.append(nxt)
        if values:candidates.append(", ".join(values))
    return one(candidates)

SOC_START=r"(?:soc[\s-]*(?:at[\s-]*)?(?:initial|start|beginning|inceput|de inicio|inicial|au debut|debut)|(?:initial|start(?:ing)?|beginning|anfangs|anfang|start|inicio)[\s-]*soc|(?:ladezustand|ladestand|akkustand|batteriestand) (?:zu beginn|am anfang|bei ladebeginn|initial)|anfangs(?:ladezustand|ladestand)|(?:etat de charge|niveau de batterie|batterie|soc) (?:initiale?|au debut)|(?:estado de carga|nivel de bateria|bateria|soc) (?:inicial|al inicio|de inicio))"
SOC_END=r"(?:soc[\s-]*(?:at[\s-]*)?(?:final|end|sfarsit|de fin|fin|a la fin)|(?:final|end(?:ing)?|ende|fin)[\s-]*soc|(?:ladezustand|ladestand|akkustand|batteriestand) (?:am ende|bei ladeende|final)|end(?:ladezustand|ladestand)|(?:etat de charge|niveau de batterie|batterie|soc) (?:finale?|a la fin)|(?:estado de carga|nivel de bateria|bateria|soc) (?:final|al final|de fin))"
SOC_LABEL=re.compile(rf"(?<!\w)(?:(?P<start>{SOC_START})|(?P<end>{SOC_END}))(?!\w)",re.I)
PERCENT=re.compile(rf"(?<![\d.,-])({NUM})\s*%")

def soc_fields(lines):
    """Match labelled percentages only, including captions below two columns.

    Both captions can be in either order. The order of the adjacent pair of
    values must follow the caption order; conflicting candidates are omitted.
    """
    readings={"start":[], "end":[]}
    def values(line):
        return [amount(m.group(1)) for m in PERCENT.finditer(line)]
    def valid(vals,count):
        return len(vals)==count and all(x is not None and 0<=x<=100 for x in vals)
    def pct_only(line):
        # No heading, clock time, phone status or other text on a value row.
        return bool(re.fullmatch(rf"\s*{NUM}\s*%\s*[|;·, /–—-]*\s*",line))
    for i,line in enumerate(lines):
        labels=[m.lastgroup for m in SOC_LABEL.finditer(line)]
        if len(labels)==2 and set(labels)=={"start","end"}:
            pairs=[]
            here=values(line)
            if valid(here,2):
                pairs.append(tuple(here))
            elif not here:
                for j in (i-1,i+1):
                    if not 0<=j<len(lines) or SOC_LABEL.search(lines[j]):continue
                    other=lines[j]
                    # Two adjacent percentages only, not a row of plot ticks.
                    if not re.fullmatch(rf"\s*{NUM}\s*%\s*[|;·, /–—-]*\s*{NUM}\s*%\s*",other):continue
                    vals=values(other)
                    if valid(vals,2):pairs.append(tuple(vals))
            pair=one(pairs)
            if pair:
                for label,val in zip(labels,pair):readings[label].append(val)
        elif len(labels)==1:
            here=values(line)
            if valid(here,1):
                readings[labels[0]].append(here[0])
            elif not here:
                adjacent=[]
                for j in (i-1,i+1):
                    if 0<=j<len(lines) and pct_only(lines[j]):
                        vals=values(lines[j])
                        if valid(vals,1):adjacent.append(vals[0])
                v=one(adjacent)
                if v is not None:readings[labels[0]].append(v)
    out={}
    for side,key in (("start","soc_start_pct"),("end","soc_end_pct")):
        v=one(readings[side])
        if v is not None:out[key]=v
    return out

def duration_seconds(s,allow_hm=False):
    s=fold(s).strip().rstrip(".")
    # OCR may read the zero in an explicitly unit-labelled "0h" as O.
    s=re.sub(r"^o(?=\s*h\b)", "0", s)
    if allow_hm:
        hm=re.fullmatch(r"(\d{1,3}):(\d{2})(?:\s*h)?",s)
        if hm:
            h,mn=map(int,hm.groups())
            value=h*3600+mn*60
            return value if mn<60 and 0<value<=7*86400 else None
    # HH:MM:SS is unambiguous. Do not treat 12:45 as duration without units.
    clock=re.fullmatch(r"(\d{1,3}):(\d{2}):(\d{2})(?:\s*h)?",s)
    if clock:
        h,mn,sec=map(int,clock.groups())
        v=h*3600+mn*60+sec
        return v if mn<60 and sec<60 and 0<v<=7*86400 else None
    s=re.sub(r"[,;]\s*|\s+(?:et|und|y|and)\s+"," ",s)
    match=re.fullmatch(r"(?:(\d+)\s*(?:h|hr|hrs|hours?|o|ore|stunde[n]?|std\.?|heures?|horas?)\s*)?(?:(\d+)\s*(?:m|min\.?|minutes?|minuten|minutos?)\s*)?(?:(\d+)\s*(?:s|sec\.?|seconds?|secondes?|sek\.?|sekunden|seg\.?|segundos?)\s*)?",s)
    if match and any(match.groups()):
        h,mn,sec=(int(x or 0) for x in match.groups())
        v=h*3600+mn*60+sec
        return v if 0<v<=7*86400 else None
    return None

def negative_before(line,pos):
    return bool(re.search(r"[-−–]\s*$",line[:pos]))

def energy_values(line):
    vals=[]
    for pattern,number,unit in ((ENERGY_RE,1,2),(REVERSE_ENERGY_RE,2,1)):
        for m in pattern.finditer(line):
            if negative_before(line,m.start()):continue
            # A bare adjacent digit can mean OCR lost a decimal separator.
            if pattern is ENERGY_RE and re.search(r"(?:^|[ \t])\d+[ \t]+$",line[:m.start()]):continue
            v=amount(m.group(number))
            if v is not None:vals.append(v/1000 if m.group(unit).casefold()=="wh" else v)
    return vals

def duration_caption(s):
    f=label_text(fold(s)).strip(" :")
    return bool(re.fullmatch(r"(?:session duration|charging duration|charging time|duration|durata(?: sesiunii| incarcare)?|ladedauer|ladesitzungsdauer|gesamtdauer|gesamt\s*zeit|ladezeit|dauer|duree(?: de (?:la )?(?:recharge|session))?|duracion(?: de (?:la )?(?:recarga|sesion))?|tiempo total)(?:\s*\(h:min\))?",f))

def money_amount(m,line):
    """Reject likely OCR-decimal loss rather than reinsert a guessed separator."""
    raw=m.group("pn") or m.group("sn")
    compact=re.sub(r"\s+","",raw)
    if re.fullmatch(r"0+\d+",compact) and any(ch!="0" for ch in compact):
        return None
    if m.group("sn") and re.search(r"(?:^|[ \t])\d+[ \t]+$",line[:m.start()]):
        return None
    if m.group("pn") and compact.isdigit() and re.match(r"[ \t]+\d{1,2}(?![\d.,])",line[m.end():]):
        return None
    return amount(raw)

def fields(text,*,sparse=False):
    lines=[line.strip() for line in text[:8000].replace("\u00a0"," ").replace("\u202f"," ").splitlines() if line.strip()]
    fs=[fold(line) for line in lines]
    text="\n".join(lines)
    out={}
    day_first=len(set(DAY_FIRST_HINTS.findall(fold(text))))>=2 and not re.search(r"\b(?:start time|end time|session start|session end)\b",fold(text))
    # A history/invoice table with multiple dated energy rows is not one
    # session. Never silently combine the amounts across those rows.
    if sum(bool(DATES.search(f) and energy_values(line)) for f,line in zip(fs,lines))>1:
        return {}
    # Match delivered and stored energy separately, not battery capacity or kW.
    delivered=[];stored=[];other=[]
    for i,line in enumerate(lines):
        f=label_text(fs[i])
        vals=energy_values(line)
        if PACK_LABEL.match(f):
            stored+=vals or (energy_values(lines[i+1]) if not sparse and i+1<len(lines) else [])
        elif ENERGY_LABEL.match(f) and not re.search(r"tarif|prix|precio|kosten|preis|rate|/\s*kwh|batteriekapazitat|capacidad|capacite",f):
            delivered+=vals or (energy_values(lines[i+1]) if not sparse and i+1<len(lines) else [])
        if not PACK_LABEL.match(f) and not re.search(r"capacity|capacitate|kapazitat|ramas|remaining|restguthaben|capacite|capacidad|restant|restante|zahlerstand|meter|compteur|contador|estime|estimated|estimad|remaining|tarif|preis|precio|prix|kosten|/\s*kwh",f):other+=vals
    wall=one(delivered) if delivered else one(other)
    pack=one(stored)
    if wall is not None:out["wall_kwh"]=wall
    if pack is not None:out["pack_kwh"]=pack
    # Currency must occur next to a monetary amount (stray OCR symbols do not count).
    matches=[]
    for i,line in enumerate(lines):
        for m in MON_RE.finditer(line):
            if negative_before(line,m.start()):continue
            token=m.group("p") or m.group("s")
            val=money_amount(m,line)
            after=line[m.end():];rate=bool(RATE_RE.match(after) or RATE_LABEL.match(label_text(fold(line[:m.start()]))))
            if val is None or TIME_RATE_RE.match(after) or (not rate and UNIT_RE.match(after)):continue
            # A suffix currency and a second numeric token may be part of a date;
            # the strict currency vocabulary prevents common ambiguous matches.
            matches.append((i,token,val,rate))
    explicit={currency(tok,set()) for _,tok,_,_ in matches if tok not in ("$","£")}
    # An unattached ISO code is accepted only as a distinct explicit token.
    explicit|={c.upper() for c in re.findall(rf"\b({CODES})\b",text,re.I) if c.upper()!="LEI"}
    explicit.discard(None)
    # $ is not USD by itself. A country printed on the receipt can resolve it.
    if any(tok=="$" for _,tok,_,_ in matches) and not (explicit&{"USD","CAD","AUD","NZD","SGD","HKD"}):
        for country,code in ((r"united states(?: of america)?|\bu\.s\.a\.", "USD"),(r"\bcanada\b","CAD"),(r"\baustralia\b","AUD"),(r"\bnew zealand\b","NZD"),(r"\bsingapore\b","SGD"),(r"\bhong kong\b","HKD")):
            if re.search(country,fold(text)):explicit.add(code)
    cur=one(explicit)
    total_candidates=[]
    strong_numeric=False
    if cur:
        out["currency"]=cur
        valid=[(i,val,rate) for i,tok,val,rate in matches if currency(tok,explicit)==cur]
        ranked_totals={1:[],2:[]}
        in_periods=False
        for i,f in enumerate(fs):
            f=label_text(f)
            if PERIODS.match(f):in_periods=True
            if not TOTAL.match(f) or TOTAL_EXCLUDE.match(f):continue
            # A bare amount in an itemized periods table is not the bill total.
            if in_periods and re.match(r"^(?:amount|suma|betrag|montant|importe)\b",f) and not re.match(r"^(?:amount (?:paid|due)|suma totala|betrag brutto|montant (?:total|ttc|paye)|importe (?:total|pagado))\b",f):continue
            if TOTAL_STRONG.match(f) and re.search(r"\d",f):strong_numeric=True
            for j in range(i,min(i+(1 if sparse else 2),len(lines))):
                if j>i and (is_label(fs[j]) or re.search(r"\d",f)):break
                vals=[val for k,val,rate in valid if k==j and not rate]
                if vals:
                    # Multiple monetary columns on a total row are not a
                    # single amount (unless an independent clear total exists).
                    if len(vals)==1:ranked_totals[2 if TOTAL_STRONG.match(f) else 1].extend(vals)
                    break
        total_candidates=ranked_totals[2] or ([] if strong_numeric else ranked_totals[1])
        total=one(total_candidates)
        tariff=one(val for _,val,rate in valid if rate)
        # Common OCR substitution "$" -> "S". Accept only a rate consistent with
        # the explicit billed total and energy (no guessed tariff from division).
        if tariff is None and cur in {"USD","CAD","AUD","NZD","SGD","HKD"} and wall and total is not None:
            suspected=[amount(x) for x in re.findall(rf"(?<![\w])S\s*({NUM})\s*/\s*kwh\b",text,re.I)]
            tariff=one(v for v in suspected if v is not None and abs(v*wall-total)<=.011)
        if total is not None:out["paid_cost"]=total
        if tariff is not None:out["tariff"]=tariff
        # Only an explicitly aggregated additional-fee amount, never VAT,
        # a per-minute rate, an individual fee, or a negative discount.
        extra=[]
        for i,f in enumerate(fs):
            if re.match(r"^(?:additional fees|total additional fees|taxe suplimentare|zusatzgebuhren|zusatzkosten|frais supplementaires|total des frais supplementaires|cargos adicionales|tasas adicionales|costes adicionales)\b",label_text(f)):
                vals=[val for j,val,rate in valid if j==i and not rate]
                if len(vals)==1:extra.extend(vals)
        fee=one(extra)
        if fee is not None:out["fixed_fee"]=fee
    # Recognize the label meaning independently of the provider's layout:
    # "Start SoC" / "SoC start", "End SoC" / "SoC final", etc.
    # Work line by line so an unrelated percentage elsewhere (graph axis,
    # phone battery or remaining credits) cannot be attached to a label.
    out.update(soc_fields(fs))
    # Other explicitly printed telemetry, separate from MG telemetry and curve.
    for key,label in (("receipt_average_power_kw",POWER_AVG),("receipt_peak_power_kw",POWER_MAX)):
        v=one(amount(x) for x in re.findall(rf"(?<!\w)(?:{label})\s*[:=]*\s*({NUM})\s*kw\b",fold(text),re.I))
        if v is not None and v<=1000:out[key]=v
    durations=[]
    for i,f in enumerate(fs):
        m=DURATION_LABEL.match(label_text(f))
        if m:
            v=duration_seconds(m.group(1),allow_hm=True)
            if v is not None:durations.append(v)
        if not m and not sparse and i+1<len(fs) and duration_caption(f):
            v=duration_seconds(fs[i+1],allow_hm=True)
            if v is not None:durations.append(v)
        # Explicit duration inside a detail row separated by columns.
        for m in re.finditer(r"\|\s*(?:duree|duracion|ladedauer|duration)\s*:\s*([^|]+)",f):
            v=duration_seconds(re.sub(r"\s+(?:eur|ron|usd|chf|gbp)(?:\s+(?:eur|ron|usd|chf|gbp))*$","",m.group(1)))
            if v is not None:durations.append(v)
    duration=one(durations)
    # A cropped, clearly completed-session screen can lose the duration label.
    # Accept a lone duration with an explicit unit only when no other time or
    # duration fields could be confused with it; never take a graph tick.
    if not durations and not re.search(r"\b(?:idle|parking|stationnement|parkzeit|inactiv[oaef]?|inaktiv|ocupacion|espera)\b",fold(text)) and re.search(r"gracias por recargar|thanks for charging|merci pour (?:votre|la) recharge|ladevorgang abgeschlossen|ladevorgang wurde beendet|danke fur ihre ladung|recarga finalizada|recharge terminee",fold(text)):
        possible=[]
        for f in fs:
            m=re.fullmatch(r"[^\d]{0,20}(\d+\s*(?:min\.?|minutes?|minutos?|minuten|h|heures?|horas?|stunden?)(?:\s*\d+\s*(?:min|m|s|sec|secondes?|segundos?|sekunden?))?)",label_text(f))
            if m and not re.search(r"idle|parking|stationnement|parkzeit|inactiv|inaktiv|ocupacion|espera|graph|grafico|estimated|estimad|aprox",f):
                v=duration_seconds(m.group(1))
                if v is not None:possible.append(v)
        if len(possible)==1:duration=possible[0]
    if duration is not None:out["receipt_duration_s"]=duration
    for key,pattern,limit,maxlen in (
        ("station",rf"^{STATION_LABEL}\s*:",1,150),
        ("operator",rf"^{OPERATOR_LABEL}\s*:",1,100),
        ("location",rf"^{LOCATION_LABEL}\s*:",2,250)):
        v=read_label(lines,pattern,limit,not sparse)
        if not v and key=="operator":
            v=one(m.group(1).strip() for line in lines if (m:=re.fullmatch(r"(?i)(?:operator|betreiber|ladestationsbetreiber|ladeanbieter|operateur|operador|proveedor)\s+([\w][\w &.,'’-]{1,95})",line)) and re.search(r"[A-Za-z]",m.group(1)))
        if not v and key=="station":
            v=one(m.group(1) for line in lines if (m:=re.fullmatch(r"(?i)(?:charge point[- ]id|charging point[- ]id|ladepunkt[- ]id)\s*:?\s*([A-Z]{2}\*[A-Z0-9]{2,}\*[A-Z0-9]+(?:\*[A-Z0-9]+)*)",line)))
        if not v and key in ("station","location"):
            # Receipt printers often omit the colon on short DE labels.
            short=r"^ladestation\s+(.+)$" if key=="station" else r"^(?:ort|standort)\s+(.+)$"
            v=one(m.group(1).strip() for line in lines if (m:=re.match(short,line,re.I)))
        if v and key=="station":
            evse=re.match(r"^([A-Z]{2}\*[A-Z0-9]{2,}\*[A-Z0-9]+)(?:\s|$)",v,re.I)
            if evse:v=evse.group(1)
        if v and len(v)<=maxlen:out[key]=v
    if "location" not in out:
        # Some summaries show an unlabelled address immediately under the
        # title, often with a location-pin icon. Accept only address-like text.
        locations=[]
        for i,f in enumerate(fs):
            if not SUMMARY.match(label_text(f)):continue
            for raw in lines[i+1:i+4]:
                candidate=label_text(raw)
                normalized=fold(candidate)
                if is_label(normalized):break
                if (ADDRESS_WORD.search(normalized) and 5<=len(candidate)<=250
                        and not DATES.search(normalized) and not CLOCKS.search(normalized)
                        and not MON_RE.search(candidate)
                        and not re.search(r"\b(?:paid|payment|receipt|vehicle|model|energy|power|kwh|kw)\b",normalized)):
                    locations.append(candidate)
        v=one(locations)
        if v:out["location"]=v
    if "location" not in out and (document_kind(text)=="live" or any(SUMMARY.match(label_text(f)) for f in fs)):
        addresses=[]
        for raw,f in zip(lines,fs):
            if ADDRESS_WORD.search(f) and re.search(r"\b\d{5}\b",f) and re.search(r",\s*\d{5}\b",f) and not DATES.search(f) and not MON_RE.search(raw) and not CLOCKS.search(f):
                addresses.append(re.sub(r"(\b\d{5})\s+[A-Za-z0-9]$",r"\1",label_text(raw).strip()))
        address=one(addresses)
        if address and 5<=len(address)<=250:out["location"]=address
    if "operator" not in out:
        # Receipt issuer in a title, not a guessed provider based on location.
        issuer=one(m.group(1).strip() for line in lines[:4] for m in re.finditer(r"\b([A-Za-z][A-Za-z0-9 .&']{1,60})\s*[-–—]\s*(?:Receipt|Factura|Chitanta|Beleg|Rechnung|Recu|Reçu)\b",line,re.I))
        if issuer:out["operator"]=issuer
    type_tokens={"ac":"AC","ca":"AC","dc":"DC","cc":"DC","wechselstrom":"AC","gleichstrom":"DC","courant alternatif":"AC","courant continu":"DC","corriente alterna":"AC","corriente continua":"DC"}
    type_pattern="|".join(re.escape(x) for x in type_tokens)
    types={type_tokens[x] for x in re.findall(rf"^\s*(?:tip incarcare|charging type|ladeart|ladeart des fahrzeugs|type de (?:recharge|charge)|tipo de (?:recarga|carga))\s*:\s*({type_pattern})\s*$",fold(text),re.M)}
    types.update(x.upper() for x in re.findall(r"\b\d+(?:[.,]\d+)?\s*kw\s*(?:schnellladen\s*)?\(?(ac|dc)\b",text,re.I))
    types.update(x.upper() for x in re.findall(r"^\s*(?:product|produkt|ladeart|charging type)\s*:?\s*(ac|dc)\s*$",text,re.I|re.M))
    if len(types)==1:out["charge_type"]=next(iter(types))
    for key,pattern in (("start_ts",START),("end_ts",END)):
        vals=[]
        for i,f in enumerate(fs):
            f=label_text(f)
            m=pattern.match(f)
            if not m:continue
            remainder=f[m.end():].strip(" :\t-")
            v=read_datetime(remainder,day_first)
            # Do not consume a table header's next row (e.g. "Start State
            # Duration Amount"), a SOC caption, or another unrelated field.
            if (not sparse and not v and (not remainder or DATES.search(remainder) or CLOCKS.search(remainder))
                    and i+1<len(lines) and not is_label(fs[i+1])):
                v=read_datetime(remainder+" "+lines[i+1],day_first)
            if v:vals.append(v)
        v=one(vals)
        if v:out[key]=v
    # Date + time range, followed by possibly more precise matching times.
    # A receipt date alone is not evidence that charging occurred on that date.
    intervals=[]
    for f in fs:
        d=one(parse_date(m.group(),day_first) for m in DATES.finditer(f))
        for m in RANGES.finditer(f):
            a,b=map(parse_clock,m.groups())
            if d and a and b and a<b:intervals.append((d,a,b))
    interval=one(intervals)
    if interval:
        d,a,b=interval
        finer=[]
        for f in fs:
            for m in RANGES.finditer(f):
                aa,bb=map(parse_clock,m.groups())
                if aa and bb and aa.replace(second=0)==a.replace(second=0) and bb.replace(second=0)==b.replace(second=0) and aa<bb and (aa.second or bb.second):finer.append((aa,bb))
        exact=one(finer)
        if exact:a,b=exact
        out.setdefault("start_ts",local_iso(d,a));out.setdefault("end_ts",local_iso(d,b))
    if not ("start_ts" in out and "end_ts" in out):
        pairs=[]
        for i,f in enumerate(fs):
            clocks=[parse_clock(m.group()) for m in CLOCKS.finditer(f)]
            if len(clocks)!=2 or not all(clocks):continue
            for j in (i,i-1,i+1):
                if not 0<=j<len(fs):continue
                dates=[parse_date(m.group(),day_first) for m in DATES.finditer(fs[j])]
                if len(dates)!=2 or not all(dates):continue
                a,b=(datetime.combine(d,t) for d,t in zip(dates,clocks))
                if a<b and (b-a).total_seconds()<=7*86400:
                    reported=out.get("receipt_duration_s")
                    # If receipt reports duration, clock range must agree up to
                    # display rounding (one minute at each endpoint).
                    if reported is not None and abs((b-a).total_seconds()-reported)>120:continue
                    pairs.append((local_iso(a.date(),a.time()),local_iso(b.date(),b.time())))
        pair=one(pairs)
        if pair:
            out.setdefault("start_ts",pair[0]);out.setdefault("end_ts",pair[1])
    if out.get("start_ts") and out.get("end_ts") and out["start_ts"]>=out["end_ts"]:
        out.pop("start_ts");out.pop("end_ts")
    # When a crop has no grand total, propose the amount from a single
    # explicitly labelled charging period only if it covers the whole session.
    # No guessing from a partial/subscription/multi-period bill or footnote.
    if (cur and not total_candidates and not strong_numeric and "paid_cost" not in out
            and out.get("receipt_duration_s") and out.get("start_ts") and out.get("end_ts")
            and not re.search(r"subscription|abonament|abonnement|suscripcion|free|gratuit|gratis|discount|rabatt|remise|descuento|tax(?:es)?|\b(?:vat|iva|tva|mwst)\b|\*",
                              fold(text))):
        for i,f in enumerate(fs):
            if not PERIODS.match(label_text(f)):continue
            if i+2>=len(fs):continue
            if not re.fullmatch(r"(?:start\s+state\s+duration\s+amount|start(?:zeit)?\s+status\s+dauer\s+betrag|debut\s+etat\s+duree\s+montant|inicio\s+estado\s+duracion\s+importe|inceput\s+stare\s+durata\s+suma)",label_text(fs[i+1])):continue
            row=lines[i+2]
            # Require exactly one dated period row. Reject additional dated
            # periods (including idle) and amounts after the row.
            if any(DATES.search(x) or MON_RE.search(lines[j]) for j,x in enumerate(fs) if j>i+2):continue
            rowcharge=r"(?:charging|laden|ladevorgang|ladt|recharge|en charge|chargement|recarga|carga|cargando|incarcare)"
            m=re.fullmatch(rf"(?:(?P<date1>{DATE})(?:\s+(?P<time1>{CLOCK}))?|(?P<time2>{CLOCK})\s+(?P<date2>{DATE}))\s+{rowcharge}\s+(?P<duration>.+?)\s+(?P<money>{MONEY}\s*{NUM}|{NUM}\s*{MONEY})",fold(row),re.I)
            # Fold preserves currency symbols; match the original string with MON_RE.
            money=list(MON_RE.finditer(row))
            if not m or len(money)!=1:continue
            dt=parse_date(m.group("date1") or m.group("date2"),day_first);start=datetime.fromisoformat(out["start_ts"])
            end=datetime.fromisoformat(out["end_ts"]);duration=duration_seconds(m.group("duration"))
            printed_clock=m.group("time1") or m.group("time2")
            if (dt!=start.date() or (printed_clock and parse_clock(printed_clock)!=start.time())
                    or duration!=out["receipt_duration_s"] or abs((end-start).total_seconds()-duration)>120):continue
            price=money[0];token=price.group("p") or price.group("s")
            value=amount(price.group("pn") or price.group("sn"))
            if currency(token,explicit)==cur and value is not None:out["paid_cost"]=value
            break
    return out

# Document-level safety checks are shared by every OCR pass. An image depicting
# several sessions is not a single receipt, even when OCR only recognizes one.
_HISTORY=re.compile(r"\b(?:ladehistorie|ladevorgange|auf ladevorgange|charging history|charging sessions|istoric(?:ul)? (?:de )?incarcari|historique des recharges|historique de recharge|historial de recargas|historial de carga|transaktionen)\b")
_LIVE=re.compile(r"\b(?:lademonitor|kosten bisher|charging in progress|charging now|recharge en cours|charge en cours|recarga en curso|carga en curso|incarcare in curs|costs so far|current charging costs|cout actuel|coste hasta ahora)\b")
_ESTIMATE=re.compile(r"\b(?:geschatzte\s+(?:gesamt\s*)?kosten|voraussichtliche\s+(?:gesamt\s*)?kosten|estimated\s+(?:total\s*)?(?:cost|price|amount)|(?:cost|prix|montant)\s+estime|importe\s+estimado|coste\s+estimado|cost\s+estimat)\b")
# Month labels in history screenshots often omit the year entirely; require a
# heading or repeated dated energy rows, not just multiple receipt timestamps.
_LIST_DATE=re.compile(rf"(?<!\d)(?:\d{{1,2}}\s*\./?\s*\d{{1,2}}\s*\.\s*\d{{2,4}}|\d{{1,2}}[./]\d{{1,2}}[./]\d{{2,4}}|\d{{1,2}}\.?\s+(?:de\s+)?{MONTH}(?:\s+\d{{4}})?)(?!\d)")

def document_kind(text):
    f=fold(text)
    lines=f.splitlines()
    dated_energy=sum(bool(DATES.search(line) and energy_values(line)) for line in lines)
    date_rows=sum(bool(_LIST_DATE.search(line)) for line in lines)
    address_rows=sum(bool(ADDRESS_WORD.search(line) and re.search(r"\b\d{5}\b",line)) for line in lines)
    if dated_energy>1 or (_HISTORY.search(f) and (date_rows>1 or address_rows>1 or sum(bool(energy_values(line)) for line in lines)>1)):
        return "multiple"
    # Monthly statements are aggregates, not evidence of a single session.
    # Require explicit statement/period language; a simple invoice date is fine.
    if re.search(r"\b(?:kostenaufstellung|monatsabrechnung|monthly statement|releve mensuel|resumen mensual|decont lunar)\b",f) and (re.search(rf"\b(?:zeitraum|abrechnungszeitraum|period|periode|periodo|perioada)\s*:?\s*{MONTH}\s+\d{{4}}",f) or re.search(rf"\b(?:zeitraum|abrechnungszeitraum|period|periode|periodo|perioada)\s*:?\s*\n(?:[^\n]*\n){{0,3}}\s*{MONTH}\s+\d{{4}}",f)):
        return "multiple"
    if _LIVE.search(f) or _ESTIMATE.search(f):
        return "live"
    return "single"

def _caption(s):
    """Match only entire captions, allowing a short stray OCR icon token."""
    f=fold(s).strip(" \t:;*'\u201d\u201c\u201e")
    f=label_text(f)
    # A two-letter icon fragment is only removed if the original does not match.
    return (f,re.sub(r"^[a-z0-9]{1,2}[)\].]?\s+","",f))

def _layout_label(s):
    for f in _caption(s):
        if re.fullmatch(r"(?:geladene energie|gelieferte energie|geladen|energie|gesamt\s*(?:energie|volumen)|energy(?: delivered| dispensed| supplied| charged)?|total energy|energie (?:fournie|livree|delivree|consommee)|energia(?: entregada| suministrada| consumida| recargada)?|carga(?: total)?|energie furnizata|energie incarcata|power consumption)(?:\s*\((?:kwh|wh)\))?",f):
            return "wall_kwh",f
        if re.fullmatch(r"(?:grand total|total(?: amount| cost| paid| ttc| de plata| a payer| a pagar)?|amount paid|gesamt\s*(?:betrag|kosten|preis|summe)|endbetrag|rechnungsbetrag|zahlbetrag|summe|montant total|importe total|coste total|suma totala)",f):
            return "paid_cost",f
        if duration_caption(f):
            return "receipt_duration_s",f
        if re.fullmatch(r"(?:(?:ø|o)\s*leistung|durchschnitt(?:sleistung)?|mittlere leistung|average(?: power)?|puissance moyenne|potencia media|putere medie)\s*(?:\(kw\))?",f):
            return "receipt_average_power_kw",f
    return None

def _layout_value(key,caption,s):
    t=s.strip(" \t|;")
    if key=="wall_kwh":
        # Explicit unit attached to a value, or on its own metric caption.
        m=re.fullmatch(rf"({NUM})\s*\*?\s*(kwh|wh)",t,re.I)
        if m:
            v=amount(m.group(1))
            return v/1000 if v is not None and m.group(2).casefold()=="wh" else v
        m=re.fullmatch(NUM,t)
        if m and re.search(r"\((?:kwh|wh)\)",caption):
            v=amount(t)
            return v/1000 if v is not None and "(wh)" in caption else v
    elif key=="paid_cost":
        m=MON_RE.fullmatch(t)
        if m:
            tok=m.group("p") or m.group("s")
            cur=currency(tok,set())
            v=money_amount(m,t)
            if cur and v is not None:return (v,cur)
    elif key=="receipt_duration_s":
        # Clock-like numbers are valid only next to a real duration caption.
        if "(h:min)" in caption and re.fullmatch(r"\d{1,3} \d{2}",t):
            t=t.replace(" ",":",1)
        return duration_seconds(t,allow_hm=True)
    elif key=="receipt_average_power_kw":
        m=re.fullmatch(rf"({NUM})\s*(?:kw)?",t,re.I)
        if m and ("(kw)" in caption or re.search(r"kw$",t,re.I)):
            v=amount(m.group(1))
            if v is not None and v<=1000:return v
    return None

def layout_fields(rows):
    """Local geometry from one OCR pass; never match across separate passes.

    Rows are small text fragments and same-scale integer bounding boxes.
    Same-row labels to the left of values have priority; vertical card labels
    require overlap, a small gap and no intervening fragment. Do not select
    between conflicting equally plausible matches.
    """
    if not isinstance(rows,list) or len(rows)>200:return {}
    boxes=[]
    for row in rows:
        if not isinstance(row,list) or len(row)!=5:continue
        t,x,y,w,h=row
        if (not isinstance(t,str) or not 1<=len(t)<=180 or not all(type(v) is int and 0<=v<=1000 for v in (x,y,w,h)) or not w or not h or x+w>1002 or y+h>1002):
            continue
        boxes.append((t,x,y,w,h))
    # OCR sometimes separates the unit caption from its label by a gap.
    # Join only an explicitly parenthesized unit on the same row.
    augmented=list(boxes);used=set()
    for i,(t,x,y,w,h) in enumerate(boxes):
        if not _layout_label(t):continue
        units=[]
        for j,(u,vx,vy,vw,vh) in enumerate(boxes):
            if (i!=j and re.fullmatch(r"\((?:kwh|wh|kw|h:min)\)",fold(u)) and 0<=vx-x-w<=3*max(h,vh) and abs(y+h/2-vy-vh/2)<=.8*max(h,vh)):
                units.append((j,u,vx,vy,vw,vh))
        if len(units)!=1:continue
        j,u,vx,vy,vw,vh=units[0]
        if _layout_label(t+" "+u):
            top=min(y,vy);augmented[i]=(t+" "+u,x,top,vx+vw-x,max(y+h,vy+vh)-top);used.add(j)
    boxes=[b for i,b in enumerate(augmented) if i not in used]
    captions={i:c for i,b in enumerate(boxes) if (c:=_layout_label(b[0]))}
    hits={}
    for i,(key,cap) in captions.items():
        t,x,y,w,h=boxes[i]
        options=[]
        for j,(value,vx,vy,vw,vh) in enumerate(boxes):
            if i==j or j in captions:continue
            val=_layout_value(key,cap,value)
            if val is None:continue
            # Above/below pairing uses overlap along X. Same-row association
            # only accepts values to the right, with comparable vertical centres.
            overlap=max(0,min(x+w,vx+vw)-max(x,vx))
            delta_y=abs(y+h/2-vy-vh/2)
            max_h=max(h,vh)
            horizontal=vx>=x+w-2 and delta_y<=max_h*.65 and vx-(x+w)<=min(350,12*max_h)
            gap_y=max(vy-y-h,y-vy-vh,0)
            vertical=overlap>=.45*min(w,vw) and delta_y>min(h,vh)*.6 and gap_y<=max(12,2.4*max_h)
            if not (horizontal or vertical):continue
            if horizontal:
                # Any intervening text in this row could be a different label.
                obstructed=any(k not in (i,j) and x+w-1<=bx<vx and abs(by+bh/2-y-h/2)<=max_h*.65 for k,(_,bx,by,bw,bh) in enumerate(boxes))
                score=0.25+delta_y/max_h+(max(0,vx-x-w)/max_h)*.05
            else:
                lo,hi=(y+h,vy) if vy>=y else (vy+vh,y)
                obstructed=any(k not in (i,j) and lo<=by+bh/2<=hi and max(0,min(x+w,bx+bw)-max(x,bx))>=.4*min(w,bw) for k,(_,bx,by,bw,bh) in enumerate(boxes))
                score=1.5+gap_y/max_h+abs(x+w/2-vx-vw/2)/max(w,vw)
            if not obstructed:options.append((score,j,val))
        options.sort(key=lambda q:q[0])
        if not options:continue
        best=options[0]
        if len(options)>1 and options[1][0]-best[0]<.6 and options[1][2]!=best[2]:continue
        # A value must not be assigned to two competing labels of different
        # meanings; we check ownership below before emitting any candidate.
        hits.setdefault(key,[]).append((best[1],best[2]))
    owners={}
    for key,vals in hits.items():
        for j,v in vals:owners.setdefault(j,set()).add(key)
    out={}
    for key,vals in hits.items():
        v=one(v for j,v in vals if len(owners[j])==1)
        if v is None:continue
        if key=="paid_cost":
            out[key],out["currency"]=v
        else:out[key]=v
    return out

def _pass_fields(p):
    data=fields(p["text"],sparse=p.get("mode")==11)
    geom=layout_fields(p.get("rows",[]))
    # Prefer directly read labelled text on the same pass. Geometry supplements
    # missing fields only; disagreement is suppressed by the cross-pass check.
    conflicts=set()
    for key,value in geom.items():
        if key=="paid_cost" and data.get("currency",geom.get("currency"))!=geom.get("currency"):continue
        if key in data and data[key]!=value:conflicts.add(key)
        else:data.setdefault(key,value)
    return data,conflicts

def compare_passes(text,passes=None):
    """Validate bounded local OCR readings, classify and merge without guessing.

    A differing plausible value is *not* resolved by OCR confidence or majority
    vote (several correlated OCR runs can all make the same mistake).
    """
    if not isinstance(text,str) or len(text)>8000:raise ValueError("Invalid OCR text")
    if passes is None:passes=[{"text":text,"mode":6}]
    if not isinstance(passes,list) or not 1<=len(passes)<=3:raise ValueError("Invalid OCR passes")
    valid=[]
    for p in passes:
        if not isinstance(p,dict) or not isinstance(p.get("text"),str) or len(p["text"])>8000 or p.get("mode",6) not in (6,11):raise ValueError("Invalid OCR pass")
        rows=p.get("rows",[])
        if not isinstance(rows,list) or len(rows)>200 or any(not isinstance(r,list) or len(r)!=5 or not isinstance(r[0],str) or len(r[0])>180 or any(type(v) is not int or not 0<=v<=1000 for v in r[1:]) for r in rows):
            raise ValueError("Invalid OCR geometry")
        confidence=p.get("confidence")
        if confidence is not None and (type(confidence) not in (int,float) or not 0<=confidence<=100):raise ValueError("Invalid OCR confidence")
        if p["text"].strip() and (confidence is None or confidence>=35):valid.append(p)
    kinds={document_kind(p["text"]) for p in valid}
    if "multiple" in kinds:
        return {"suggestions":{},"document_kind":"multiple","conflicts":[],"attempts":len(valid)}
    kind="live" if "live" in kinds else "single"
    parsed=[_pass_fields(p) for p in valid]
    readings=[r for r,_ in parsed]
    within=set().union(*(c for _,c in parsed)) if parsed else set()
    keys=set().union(*(r.keys() for r in readings)) if readings else set()
    merged={};conflicts=[]
    for key in sorted(keys):
        values=[r[key] for r in readings if key in r]
        if not values:continue
        if key in within:conflicts.append(key);continue
        norms={fold(v).strip() if isinstance(v,str) else v for v in values}
        if len(norms)==1:merged[key]=values[0]
        else:conflicts.append(key)
    # Large values are sometimes a lost decimal separator (e.g. 19 969
    # instead of 19.969 kWh). A single passenger-EV receipt above 500 kWh
    # must be entered manually, not silently rescaled.
    for key in ("wall_kwh","pack_kwh"):
        if merged.get(key,0)>500:
            merged.pop(key);conflicts.append(key)
    # Detect a suspicious decimal shift against an explicitly printed energy
    # and rate. Never calculate a replacement cost; time/parking fees and
    # discounts are intentionally excluded from this consistency check.
    if all(k in merged for k in ("wall_kwh","tariff","paid_cost")):
        expected=merged["wall_kwh"]*merged["tariff"]
        if expected>0 and merged["paid_cost"]>0 and not re.search(r"gebuhr|fee|surcharge|discount|rabatt|remise|descuento|stationnement|parking|idle|inactiv|abonament|subscription|abonnement|suscripcion|pauschale|coupon|gutschein",fold("\n".join(p["text"] for p in valid))):
            ratio=merged["paid_cost"]/expected
            if any(abs(ratio-scale)<=scale*.015 for scale in (.001,.01,.1,10,100,1000)):
                merged.pop("paid_cost");conflicts.append("paid_cost")
    if "start_ts" in conflicts or "end_ts" in conflicts:
        for key in ("start_ts","end_ts"):
            if key in merged:merged.pop(key);conflicts.append(key)
    if "currency" in conflicts:
        for key in ("paid_cost","tariff","fixed_fee"):
            if key in merged:merged.pop(key);conflicts.append(key)
    # Current-session and estimated amounts are not amount paid. The energy
    # and explicitly read elapsed duration may still help manual entry, but
    # are shown with a warning and never imply that the session is finished.
    if kind=="live":
        for key in ("paid_cost","fixed_fee","end_ts","soc_end_pct"):
            merged.pop(key,None)
    if merged.get("start_ts") and merged.get("end_ts") and merged["start_ts"]>=merged["end_ts"]:
        merged.pop("start_ts");merged.pop("end_ts");conflicts.extend(["start_ts","end_ts"])
    return {"suggestions":merged,"document_kind":kind,"conflicts":sorted(set(conflicts)),"attempts":len(valid)}
