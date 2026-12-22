import base64, importlib.util, unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'custom_components'/'mg_vehicle_manager'/'photos.py'
spec=importlib.util.spec_from_file_location('photos',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class PhotoTests(unittest.TestCase):
    def test_existing_webp(self):
        for p in (p_root:=Path(__file__).resolve().parents[1]/'custom_components'/'mg_vehicle_manager'/'frontend'/'colors').glob('*.webp'):
            # Original catalog files may carry metadata; test a known clean WebP separately.
            self.assertEqual(p.read_bytes()[:4],b'RIFF')
    def test_valid(self):
        # Minimal header fixture; validation checks structure, not decoding.
        b=b'VP8L'+(5).to_bytes(4,'little')+b'\x2f\x00\x00\x00\x00\x00'
        raw=b'RIFF'+(len(b)+4).to_bytes(4,'little')+b'WEBP'+b
        v=base64.b64encode(raw).decode();self.assertEqual(m.validate_photo(v),v)
    def test_invalid(self):
        for v in (None,'not-base64!','a'*700000,base64.b64encode(b'hello').decode()):
            with self.assertRaises(ValueError):m.validate_photo(v)

    def test_browser_metadata_removed(self):
        def chunk(tag, b):
            return tag+len(b).to_bytes(4,'little')+b+b'\x00'*(len(b)%2)
        payload=b'WEBP'+chunk(b'VP8X',b'\x2c'+b'\x00'*9)+chunk(b'ICCP',b'profile')+chunk(b'VP8L',b'\x2f'+b'\x00'*4)+chunk(b'EXIF',b'private')+chunk(b'XMP ',b'private')
        raw=b'RIFF'+len(payload).to_bytes(4,'little')+payload
        clean=base64.b64decode(m.validate_photo(base64.b64encode(raw).decode()))
        self.assertNotIn(b'ICCP',clean);self.assertNotIn(b'EXIF',clean);self.assertNotIn(b'XMP ',clean);self.assertEqual(clean[20],0)
        self.assertEqual(m.validate_photo(base64.b64encode(clean).decode()),base64.b64encode(clean).decode())
    def test_animation_rejected(self):
        payload=b'WEBPVP8X'+(10).to_bytes(4,'little')+b'\x02'+b'\x00'*9
        raw=b'RIFF'+len(payload).to_bytes(4,'little')+payload
        with self.assertRaises(ValueError):m.validate_photo(base64.b64encode(raw).decode())
