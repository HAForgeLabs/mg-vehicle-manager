"""Regression cases built from observed OCR failure patterns; no private receipts."""
import sys, types, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"custom_components"/"mg_vehicle_manager"
pkg=types.ModuleType("mgconsensus");pkg.__path__=[str(ROOT)];sys.modules["mgconsensus"]=pkg
from mgconsensus.receipt_parser import fields, compare_passes, layout_fields, document_kind

def read(text,mode=6,rows=None,confidence=90):
    return {"text":text,"mode":mode,"rows":rows or [],"confidence":confidence}

def compare(*ps):
    return compare_passes(ps[0]["text"],list(ps))

class ReceiptConsensus(unittest.TestCase):
    def test_combine_independent_clear_readings(self):
        a=read("Gesamt Volumen\n5.01 kWh\nGesamt Zeit")
        b=read("Gesamt Kosten\n4,31 €")
        self.assertEqual(compare(a,b)["suggestions"],{"wall_kwh":5.01,"paid_cost":4.31,"currency":"EUR"})

    def test_conflicts_never_choose_majority(self):
        good=read("Gesamtbetrag 0,22 €")
        bad=read("Gesamtbetrag 22 €",confidence=99)
        result=compare(bad,good,good)
        self.assertNotIn("paid_cost",result["suggestions"])
        self.assertIn("paid_cost",result["conflicts"])

    def test_decimal_loss_reject_and_recover(self):
        bad=read("Gesamtbetrag 022€")
        self.assertNotIn("paid_cost",fields(bad["text"]))
        good=read("Gesamtbetrag 0,22€")
        self.assertEqual(compare(bad,good)["suggestions"]["paid_cost"],.22)
        self.assertNotIn("paid_cost",fields("Gesamtbetrag 3 21 €"))
        self.assertNotIn("paid_cost",fields("Gesamtbetrag €3 21"))
        self.assertNotIn("wall_kwh",fields("Gelieferte Energie 0 75 kWh"))
        self.assertEqual(fields("Gesamtbetrag 0,00 €")["paid_cost"],0)

    def test_large_energy_no_rescale_and_money_consistency(self):
        r=compare(read("Gelieferte Energie 19 969 kWh"))
        self.assertNotIn("wall_kwh",r["suggestions"])
        self.assertIn("wall_kwh",r["conflicts"])
        r=compare(read("Energy 20 kWh\nTariff 0.50 €/kWh\nTotal 1000 EUR"))
        self.assertNotIn("paid_cost",r["suggestions"])
        self.assertIn("paid_cost",r["conflicts"])
        # A nonzero time fee is not a unit energy tariff and a total may include it.
        d=compare(read("150 kW Schnellladen (DC)\nGesamtkosten: 14,46 €\nGelieferte Energie: 24,46 kWh\nDauer: 01:13:00\n0,39 €/kWh\nGebühr für die Ladezeit 0,12 €/min"))["suggestions"]
        self.assertEqual((d["paid_cost"],d["tariff"],d["charge_type"],d["receipt_duration_s"]),(14.46,.39,"DC",4380))

    def test_live_and_estimated_not_paid_or_completed(self):
        a=read("Lademonitor\nGeladen 36,5 kWh\nLadedauer 00:43\nGeschätzte Gesamtkosten 14,23 €")
        b=read("Gesamtkosten 14,23 €\nEnd: 19.12.2026 10:43\nEnd SoC 67%")
        r=compare(a,b)
        self.assertEqual(r["document_kind"],"live")
        self.assertEqual(r["suggestions"]["wall_kwh"],36.5)
        self.assertEqual(r["suggestions"]["receipt_duration_s"],2580)
        for k in ("paid_cost","end_ts","soc_end_pct"):self.assertNotIn(k,r["suggestions"])

    def test_multiple_history_strong_signal_on_any_pass(self):
        for text in ("Ladehistorie\n28 September 09:21am\n21 September 09:21am\n12,5 kWh\n14 September 09:21am",
                     "Ihre Ladevorgänge\n04. 08. 2024\n61.15 kWh\n30. 07. 2024\n46.75 kWh",
                     "Ladehistorie\nBeispielstraße 15, 12345 Berlin\nTeststraße 2, 54321 Bonn",
                     "Kostenaufstellung\nZeitraum:\nStandort\nApril 2026\nGesamtbetrag 0,22€"):
            with self.subTest(text=text):
                r=compare(read("20 kWh\nTotal 10 EUR"),read(text,mode=11))
                self.assertEqual(r["document_kind"],"multiple");self.assertEqual(r["suggestions"],{})
        self.assertEqual(document_kind("Ladeübersicht\nGesamt Volumen 5.01 kWh\n19/08/24\n5.01 kWh"),"single")

    def test_split_card_geometry_and_discount(self):
        rows=[["4 Gesamt Volumen",30,10,90,12],["9) Gesamt Zeit",190,10,80,12],
              ["5.01 kWh",32,34,72,17],["Oh 4m",200,34,55,17],
              ["al Gesamt Kosten”",30,110,95,12],["Gesamt CO2 gespart",190,110,100,12],
              ["€4,31",40,134,52,17],["4.17 kg",205,134,58,17]]
        self.assertEqual(layout_fields(rows),{"wall_kwh":5.01,"receipt_duration_s":240,"paid_cost":4.31,"currency":"EUR"})
        # Standalone values read below a semantic unit caption in a photo.
        photo=[["26,38",230,50,100,35],["Energie (kWh)",228,85,105,20],
               ["00 23",230,150,90,34],["Ladezeit",230,182,32,12],["(h:min)",270,182,54,12]]
        self.assertEqual(layout_fields(photo),{"wall_kwh":26.38,"receipt_duration_s":1380})

    def test_vat_never_used_as_total(self):
        sparse="Amount paid\nVAT (19%)\n3,71 EUR\nPrice per KWH\n0,45 EUR/KWH"
        self.assertNotIn("paid_cost",fields(sparse))
        self.assertNotIn("paid_cost",fields(sparse,sparse=True))
        geom=[["Amount paid",20,50,120,14],["23,23 EUR",240,50,90,14],
              ["VAT (19%)",20,76,110,14],["3,71 EUR",240,76,80,14]]
        result=compare(read("Amount paid 23,23 EUR\nVAT (19%) 3,71 EUR"),read(sparse,11,geom))
        self.assertEqual(result["suggestions"]["paid_cost"],23.23)

    def test_explicit_english_terminal_fields(self):
        d=fields("Operator Example GmbH\nCharge point-ID DE*ABC*E0123\nProduct AC\nStart of charging 29.03.2022 12:59:05\nEnd of charging 29.03.2022 17:16:35\nDuration 04:17:30\nPower consumption 51,63 KWH\nAmount paid 23,23 EUR\nVAT (19%) 3,71 EUR\nPrice per KWH 0,45 EUR/ KWH")
        self.assertEqual((d["operator"],d["station"],d["charge_type"],d["receipt_duration_s"]),("Example GmbH","DE*ABC*E0123","AC",15450))
        self.assertEqual((d["paid_cost"],d["wall_kwh"],d["tariff"]),(23.23,51.63,.45))
        self.assertEqual(d["start_ts"],"2022-03-29T12:59:05")

    def test_payload_bounded_low_confidence_ignored(self):
        self.assertEqual(compare(read("20 kWh"),read("99 kWh",confidence=15))["suggestions"]["wall_kwh"],20)
        with self.assertRaises(ValueError):compare(*[read("20 kWh")]*4)
        with self.assertRaises(ValueError):compare(read("20 kWh",rows=[["x",0,0,1.5,2]]))
        with self.assertRaises(ValueError):compare(read("a"*8001))
        with self.assertRaises(ValueError):compare(read("20 kWh",rows=[["x",0,0,1,1]]*201))

    def test_mixed_currencies_withheld(self):
        a=read("Total 20 EUR\nEnergy 10 kWh")
        b=read("Total 20 CHF\nEnergy 10 kWh")
        d=compare(a,b)["suggestions"]
        self.assertNotIn("paid_cost",d);self.assertNotIn("currency",d)
        self.assertEqual(d["wall_kwh"],10)

if __name__=="__main__":unittest.main()
