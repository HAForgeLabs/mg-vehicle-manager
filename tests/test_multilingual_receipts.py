"""Translated semantic labels, currency and date ambiguity regression tests."""
import json, sys, types, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'mg_vehicle_manager'
pkg=types.ModuleType('mgmultitest');pkg.__path__=[str(ROOT)];sys.modules['mgmultitest']=pkg
from mgmultitest.receipt_parser import fields, duration_seconds

class MultilingualReceipts(unittest.TestCase):
    def test_full_localized_receipts(self):
        cases=json.loads((Path(__file__).parent/'fixtures'/'multilingual_receipts.json').read_text())
        for lang,c in cases.items():
            with self.subTest(lang=lang):
                self.assertEqual(fields(c['text']),c['expected'])
    def test_german_printer_spacing_and_meter(self):
        result=fields("Ladestation E01\nOrt Beispielstadt\nStartzeitpunkt 21.03.22 16:00\nEndzeitpunkt 21.03.22 17:00\nZeit 60 Min\nStartzählerstand 11,699*kWh\nEndzählerstand 12,738*kWh\nGeladene Energie 1, 039*kWh\nPreis pro kWh 0,40 EUR\nSumme 2,42 EUR\nTotal 2,03 0,39 2,42")
        self.assertEqual(result['wall_kwh'],1.039)
        self.assertEqual(result['station'],'E01')
        self.assertEqual(result['location'],'Beispielstadt')
        self.assertEqual(result['paid_cost'],2.42)
        self.assertEqual(result['start_ts'],'2022-03-21T16:00')
        self.assertEqual(result['receipt_duration_s'],3600)
    def test_french_credit_note_and_itemized_energy(self):
        d=fields("Facture Spécification\n29/07/2024 18:44:40 | kWh: 35,70 | Durée: 41 minutes, 18 secondes EUR EUR\nStation de recharge: FR*ABC*E001 -15,03 -18,04\nTotal TTC: -18,04 EUR")
        self.assertEqual(d['wall_kwh'],35.7)
        self.assertEqual(d['receipt_duration_s'],2478)
        self.assertEqual(d['station'],'FR*ABC*E001')
        self.assertNotIn('paid_cost',d)
        self.assertNotIn('start_ts',d)
    def test_total_and_discount_never_confused(self):
        d=fields("Valor: 20,00 €\nCupón de descuento: - 1,00 €\nTotal 19,00 €")
        self.assertEqual(d['paid_cost'],19)
        self.assertNotIn('fixed_fee',d)
        self.assertNotIn('paid_cost',fields("Total HT : 18,00 €\nTVA : 3,60 €\nTotal TTC : - 21,60 €"))
        self.assertEqual(fields("Importe total: 1.234,56 EUR")['paid_cost'],1234.56)
        self.assertEqual(fields("Montant total : 1 234,56 EUR")['paid_cost'],1234.56)
        self.assertNotIn('paid_cost',fields("Importe estimado: 22 EUR\nTotal IVA: 3 EUR"))
    def test_multiple_sessions_never_combined(self):
        self.assertEqual(fields("10/08/2026 08:00 20 kWh EUR 8,00\n11/08/2026 09:00 25 kWh EUR 10,00\nTotal 18 EUR"),{})
    def test_unlabelled_duration_only_on_completed_receipt(self):
        d=fields("Gracias por recargar\n20 kWh\n45min\nTotal 10 EUR")
        self.assertEqual(d['receipt_duration_s'],2700)
        self.assertNotIn('receipt_duration_s',fields("Gracias por recargar\n45min\n30min\nTotal 10 EUR"))
        self.assertNotIn('receipt_duration_s',fields("45min\nTotal 10 EUR"))
    def test_localized_period_table(self):
        d=fields("Hora de inicio 19/12/2026 14:00\nHora de finalización 19/12/2026 14:30\nDuración de la sesión 30min\nPeriodos de recarga\nInicio Estado Duración Importe\n19/12/2026 Recarga 30min 5,00 EUR")
        self.assertEqual(d['paid_cost'],5)
        self.assertEqual(d['receipt_duration_s'],1800)
    def test_duration_units(self):
        for text,seconds in [('1 Stunde 3 Minuten 2 Sekunden',3782),('1 heure et 3 minutes',3780),('1 hora y 3 minutos',3780),('00:49:58',2998)]:
            self.assertEqual(duration_seconds(text),seconds)
if __name__=='__main__':unittest.main()
