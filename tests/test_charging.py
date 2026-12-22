"""Charge ledger validation, merge and meter attribution."""
import sys, types, unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'mg_vehicle_manager'
pkg=types.ModuleType('mgcharge');pkg.__path__=[str(ROOT)];sys.modules['mgcharge']=pkg
from mgcharge import charging as c

START='2026-12-19T10:00:00+00:00'
END='2026-12-19T11:00:00+00:00'
class ChargingTest(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(c.validate_details({'wall_kwh':'0','paid_cost':0,'currency':'ron','tariff':''}),{'wall_kwh':0,'paid_cost':0,'currency':'RON','tariff':None})
        for v in ['nan','inf',-1,True,1000001]:
            with self.assertRaises(ValueError):c.validate_details({'wall_kwh':v})
        with self.assertRaises(ValueError):c.validate_details({'soc_end_pct':102})
        with self.assertRaises(ValueError):c.validate_details({'currency':'RON<script>'})
        with self.assertRaises(ValueError):c.validate_times(END,START)
    def test_merge_mg_after_external(self):
        rows=[]
        r=c.import_energy(rows,'car',{'session_id':'s1','start_ts':START,'end_ts':END,'wall_kwh':20,'paid_cost':10,'currency':'RON'})
        id=r['id']
        mg={'car':'car','start_ts':START,'end_ts':'2026-12-19T11:01:00+00:00','soc_start_pct':30,'soc_end_pct':65,'energy_added_kWh':18,'method':'soc'}
        c.upsert_mg(rows,dict(mg));c.upsert_mg(rows,dict(mg))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['origin'],'mg')
        self.assertEqual(rows[0]['id'],id)
        self.assertEqual(rows[0]['wall_kwh'],20)
        self.assertEqual(rows[0]['energy_added_kWh'],18)
    def test_merge_import_after_mg(self):
        rows=[]
        c.upsert_mg(rows,{'car':'car','start_ts':START,'end_ts':END,'energy_added_kWh':18})
        row=c.import_energy(rows,'car',{'session_id':'s','start_ts':START,'end_ts':END,'wall_kwh':20,'grid_kwh':12,'solar_kwh':8})
        self.assertEqual(len(rows),1)
        self.assertEqual(row['kind'],'home')
        self.assertEqual(row['energy_added_kWh'],18)
        c.import_energy(rows,'other',{'session_id':'s','start_ts':START,'end_ts':END,'wall_kwh':9})
        self.assertEqual(len(rows),2)
    def test_migration(self):
        row={'car':'a','end_ts':END,'energy_added_kWh':1}
        c.migrate([row]);i=row['id'];c.migrate([row]);self.assertEqual(row['id'],i)
        self.assertEqual(row['kind'],'unknown')
    def test_read_meter(self):
        samples=[('2026-12-19T09:59:30+00:00','10000','Wh'),('2026-12-19T10:30:00+00:00','15','kWh'),('2026-12-19T11:00:20+00:00','19','kWh')]
        self.assertEqual(c.counter_delta(samples,START,END),9)
        self.assertIsNone(c.counter_delta(samples[1:],START,END))
        self.assertIsNone(c.counter_delta(samples[:2],START,END))
        self.assertIsNone(c.counter_delta([samples[0],(samples[1][0],'unknown','kWh'),samples[-1]],START,END))
        self.assertIsNone(c.counter_delta([samples[0],(samples[1][0],'1','kWh'),samples[-1]],START,END))
    def test_receipt(self):
        d=c.receipt_fields('Energy 24,2 kWh\nTarif 2,30 lei/kWh\nTotal: 55,66 lei')
        self.assertEqual(d,{'wall_kwh':24.2,'tariff':2.3,'paid_cost':55.66,'currency':'RON'})
        self.assertNotIn('wall_kwh',c.receipt_fields('10 kWh 20 kWh'))
    def test_receipt_currency_and_ambiguous_dates(self):
        d=c.receipt_fields("Energy delivered: 24.2 kWh\nBattery energy: 22 kWh\nTariff: EUR 0.30/kWh\nTotal: €7.26\nStart: 12/19/2026 10:00 AM\nEnd: 12/19/2026 11:00 AM")
        self.assertEqual(d["wall_kwh"],24.2);self.assertEqual(d["currency"],"EUR")
        self.assertEqual(d["paid_cost"],7.26);self.assertEqual(d["tariff"],0.30)
        self.assertEqual(d["start_ts"],"2026-12-19T10:00");self.assertEqual(d["end_ts"],"2026-12-19T11:00")
        a=c.receipt_fields("Total: $15.18\nStart: 04/05/2026 10:00")
        self.assertNotIn("currency",a);self.assertNotIn("paid_cost",a);self.assertNotIn("start_ts",a)
        a=c.receipt_fields("USD\nTotal: $15.18")
        self.assertEqual(a["paid_cost"],15.18);self.assertEqual(a["currency"],"USD")
    def test_multiline_receipts_and_cross_checks(self):
        # Fictional examples exercise structure, not any user's receipts.
        text="ExampleNet - Receipt\nStation ID:\nTEST STATION / 2A\n75 kW DC\nCharging duration:\nAugust 20, 2025 at 6:00 PM - 6:30 PM\nTotal Energy Dispensed:\n20.00 kWh\nEnergy Rate\n20.00 kWh @ S0.50/kWh $10.00\n6:00:15 PM - 6:30:15 PM\nTotal $10.00\nStation Address:\nExample Street\nExample City, United States"
        d=c.receipt_fields(text)
        self.assertEqual(d["wall_kwh"],20);self.assertEqual(d["paid_cost"],10);self.assertEqual(d["tariff"],.5)
        self.assertEqual(d["start_ts"],"2025-08-20T18:00:15");self.assertEqual(d["charge_type"],"DC")
        self.assertEqual(d["operator"],"ExampleNet");self.assertEqual(d["currency"],"USD")
        self.assertNotIn("tariff",c.receipt_fields(text.replace("S0.50","S0.65")))
    def test_summary_dark_and_paired_columns(self):
        d=c.receipt_fields("Rezumatul Sesiunii\nEnergie 19,25 kWh\nMedie 48,12 kW\n40% 62%\nSoC initial SoC final\nSuma totala RON39,95\nSesiune 24min 0sec\nPutere maxima 57,90 kW\n08:00 08:24\n16.10.2026 16.10.2026\nPutere (kW) SoC (%)\n60 100%\n30 50%\n0 0%")
        self.assertEqual(d["wall_kwh"],19.25);self.assertEqual(d["paid_cost"],39.95)
        self.assertEqual(d["soc_start_pct"],40);self.assertEqual(d["soc_end_pct"],62)
        self.assertEqual(d["start_ts"],"2026-10-16T08:00");self.assertEqual(d["end_ts"],"2026-10-16T08:24")
        self.assertEqual(d["receipt_duration_s"],1440);self.assertEqual(d["receipt_average_power_kw"],48.12);self.assertEqual(d["receipt_peak_power_kw"],57.9)
    def test_subscription_usage_not_remaining_or_period_fee(self):
        d=c.receipt_fields("Rezumatul Sesiunii\n2310 kWh Putere medie: 22.00 kW\nEnergie\nOra incepere 4:00 PM 08.02.2026\nOra finalizare 5:03 PM 08.02.2026\nDurata sesiune 1o 3m\nAti utilizat 23.10 kWh gratuiti din abonamentul\ndumneavoastra. V-au mai ramas 117.00 kWh gratuiti.\nPerioade de incarcare\nInceput Judet Durata Suma\n4:00 PM 08.02.2026 incarcare 1o 3m RON2.00*")
        self.assertEqual(d["wall_kwh"],23.1);self.assertNotIn("paid_cost",d)
        self.assertEqual(d["receipt_duration_s"],3780);self.assertEqual(d["start_ts"],"2026-02-08T16:00")
    def test_soc_captions_above_below_and_in_reverse_order(self):
        for text in (
            "59% 99%\nca) Start SoC End SoC",
            "Start SoC End SoC\n59% 99%",
            "Start SoC 59% End SoC 99%",
            "End SoC Start SoC\n99% 59%",
            "59% SoC initial\n99% SoC final",
            "SOC Start: 59%\nSOC End: 99%",
        ):
            with self.subTest(text=text):
                d=c.receipt_fields(text)
                self.assertEqual(d["soc_start_pct"],59)
                self.assertEqual(d["soc_end_pct"],99)
        for text in ("SoC (%)\n100% 50% 0%", "59% 99%\nPhone battery",
                     "30% 60%\nStart SoC End SoC\n40% 90%",
                     "Start SoC 150%\nEnd SoC 110%"):
            d=c.receipt_fields(text)
            self.assertNotIn("soc_start_pct",d)
            self.assertNotIn("soc_end_pct",d)
        self.assertNotIn("soc_start_pct",c.receipt_fields("Start SoC 40%\nStart SoC 42%"))
    def test_session_summary_english_short_labels(self):
        d=c.receipt_fields("Session Summary\nEnergy 22,14 kWh\nAverage 55,35 kW\nPeak 108,20 kW\n31% 73%\nStart SoC End SoC\nTotal amount €10,22\nStart time 14:02 18.09.2026\nEnd time 14:26 18.09.2026\nSession duration 24min 2sec\nIdle 1sec")
        self.assertEqual(d["wall_kwh"],22.14)
        self.assertEqual(d["receipt_average_power_kw"],55.35)
        self.assertEqual(d["receipt_peak_power_kw"],108.20)
        self.assertEqual(d["soc_start_pct"],31)
        self.assertEqual(d["soc_end_pct"],73)
        self.assertEqual(d["paid_cost"],10.22)
        self.assertEqual(d["receipt_duration_s"],1442)
    def test_summary_with_amount_and_period_header(self):
        d=c.receipt_fields("< _ Session Summary\n© Example Grove/Green Way\n=| Amount Paid via\n& €1.20 a\nStart time 11:10 09/09/2025\nEnd time 12:10 09/09/2025\nSession duration 1h\nEnergy delivered 1.50 kWh\nAverage power 1.50 kW\nIdle 10m\nCharging Periods\nStart State Duration Amount\n12:00 09/09/2025 Idle 10m €0.00\n11:10 09/09/2025 Charging 50m €1.20")
        self.assertEqual(d["start_ts"],"2025-09-09T11:10")
        self.assertEqual(d["end_ts"],"2025-09-09T12:10")
        self.assertEqual(d["paid_cost"],1.20)
        self.assertEqual(d["location"],"Example Grove/Green Way")
        self.assertNotIn("soc_start_pct",d)
        self.assertNotIn("receipt_peak_power_kw",d)
        self.assertNotIn("location",c.receipt_fields("Session Summary\nTesla model 3\nEnergy 1 kWh"))
        self.assertNotIn("start_ts",c.receipt_fields("Charging Periods\nStart State Duration Amount\n12:00 09/09/2025 Idle 10m €0.00"))
        self.assertEqual(c.receipt_fields("Start time:\n11:10 09/09/2025")["start_ts"],"2025-09-09T11:10")
    def test_cropped_summary_one_complete_charging_period(self):
        text="Session start: 19:08 06.12.2024\nFinish 19:58 06.12.2024\nCharging duration: 49m 58s\nEnergy: 16.63 kWh\nAverage Power: 19.97 kW\nIdle 0s\nCharging Periods\nStart State Duration Amount\n06.12.2024 Charging 49m58s 39.75RON"
        d=c.receipt_fields(text)
        self.assertEqual(d["start_ts"],"2024-12-06T19:08")
        self.assertEqual(d["end_ts"],"2024-12-06T19:58")
        self.assertEqual(d["paid_cost"],39.75)
        for ambiguous in (text+"*",text+"\n06.12.2024 Idle 3m 0.40RON",
                          text.replace("49m58s","9m58s"), "Subscription\n"+text):
            self.assertNotIn("paid_cost",c.receipt_fields(ambiguous))
        self.assertEqual(c.receipt_fields(text+"\nTotal: 42RON")["paid_cost"],42)
    def test_explicit_ocr_fields(self):
        d=c.receipt_fields("Stație: Sibiu Test\nOperator: Test EV\nLocație: Sibiu\nTip încărcare: DC\nSOC inițial: 25%\nSOC final: 72%\nÎnceput: 19.12.2026 10:00\nSfârșit: 19.12.2026 10:25\nEnergy: 25 kWh\nTotal: 50 RON")
        self.assertEqual(d["station"],"Sibiu Test");self.assertEqual(d["operator"],"Test EV")
        self.assertEqual(d["soc_start_pct"],25);self.assertEqual(d["soc_end_pct"],72)
        self.assertEqual(d["start_ts"],"2026-12-19T10:00");self.assertEqual(d["end_ts"],"2026-12-19T10:25")
        self.assertEqual(d["charge_type"],"DC")
    def test_observed_merge_import(self):
        pts=[{"at":"2026-12-19T10:10:00+00:00","power_kw":6,"soc":30},{"at":"2026-12-19T10:12:00+00:00","power_kw":6,"soc":31}]
        row=c.observed_row("car",pts);rows=[];c.upsert_observed(rows,row)
        got=c.import_energy(rows,"car",{"session_id":"x","start_ts":START,"end_ts":END,"wall_kwh":10})
        self.assertEqual(len(rows),1);self.assertEqual(got["id"],row["id"]);self.assertEqual(got["wall_kwh"],10);self.assertEqual(got["observed_energy_kwh"],0.2)
    def test_curve_only_fresh_active_and_units(self):
        now=datetime.fromisoformat(END)
        def obs(**changes):
            kwargs=dict(now=now,stamp=END,freshness="live",status="charging",switch="on",power="7200",unit="W",soc="62",soc_stamp=END,soc_freshness="live")
            kwargs.update(changes);return c.charge_observation(**kwargs)
        self.assertEqual(obs()["sample"],{"at":END,"power_kw":7.2,"soc":62})
        self.assertEqual(obs(power="-7200")["sample"]["power_kw"],7.2)
        self.assertIsNone(obs(status="v2x_discharging")["sample"])
        self.assertIsNone(obs(status="scheduled_charging")["sample"])
        self.assertIsNone(obs(freshness="cached")["sample"])
        self.assertIsNone(obs(stamp=START)["sample"])
        self.assertIsNone(obs(unit="kWh")["sample"])
        self.assertIsNone(obs(soc_stamp=START)["sample"]["soc"])
        self.assertEqual(obs(power="0")["sample"]["power_kw"],0)
        self.assertEqual(obs(status="unknown",switch="off",power="0")["mode"],"inactive")
        self.assertEqual(obs(status="unknown",switch="on",power="7200")["mode"],"unknown")
        self.assertEqual(obs(status="charging_dc")["mode"],"active")
        self.assertEqual(obs(status="charging_finished")["mode"],"inactive")
    def test_pending_prune_dedup_and_merge(self):
        now=datetime.fromisoformat(END)
        first={"at":START,"power_kw":4.3,"soc":None}
        last={"at":END,"power_kw":5,"soc":55}
        pts=c.append_curve_sample([],first,now)
        pts=c.append_curve_sample(pts,dict(first,soc=40),now)
        pts=c.append_curve_sample(pts,last,now)
        pts=c.append_curve_sample(pts,last,now)
        self.assertEqual(len(pts),2);self.assertEqual(pts[0]["soc"],40)
        self.assertEqual(c.points_for_session(pts,{"start_ts":START,"end_ts":END}),pts)
        self.assertEqual(c.points_for_session(pts,{"end_ts":END,"duration_s":3600}),pts)
        self.assertEqual(c.points_for_session(pts,{"end_ts":END}),[])
        self.assertEqual(c.append_curve_sample(pts,None,now+timedelta(days=8)),[])
if __name__=='__main__':unittest.main()
