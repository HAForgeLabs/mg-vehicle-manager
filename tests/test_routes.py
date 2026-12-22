import sys, types, importlib, unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'custom_components'/'mg_vehicle_manager'
pkg=types.ModuleType('gps_test_package');pkg.__path__=[str(root)];sys.modules[pkg.__name__]=pkg
r=importlib.import_module('gps_test_package.routes')
class RouteTests(unittest.TestCase):
 def test_valid(self):
  self.assertEqual(r.point_from_state({'latitude':45,'longitude':24,'gps_accuracy':10},'2026-12-17T05:00:00+00:00')[1:],[45,24,10])
 def test_invalid(self):
  for a in ({'latitude':0,'longitude':0,'gps_accuracy':1},{'latitude':45,'longitude':24,'gps_accuracy':120},{}): self.assertIsNone(r.point_from_state(a,'2026-12-17T05:00:00+00:00'))
 def test_matching(self):
  pts=[[f'2026-12-17T05:0{i}:00+00:00',45,24,10] for i in range(5)]
  trip={'start_ts':pts[1][0],'end_ts':pts[3][0]};self.assertEqual(r.route_for_trip(pts,trip),pts[1:4]);self.assertEqual(r.route_for_trip(pts,{**trip,'retrospective':True}),[])
