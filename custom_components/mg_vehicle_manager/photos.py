"""Bounded WebP validation for locally stored vehicle photos."""
import base64
import binascii

MAX_BYTES = 500_000

def validate_photo(value):
    if not isinstance(value, str) or len(value) > 4*((MAX_BYTES+2)//3):
        raise ValueError('Photo exceeds size limit')
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError('Invalid photo encoding') from exc
    if not 20 <= len(raw) <= MAX_BYTES or raw[:4]!=b'RIFF' or raw[8:12]!=b'WEBP' or int.from_bytes(raw[4:8],'little')+8!=len(raw):
        raise ValueError('Invalid WebP')
    pos=12; dims=None; image_dims=None; chunks=[]; seen=set()
    while pos+8<=len(raw):
        tag=raw[pos:pos+4]; n=int.from_bytes(raw[pos+4:pos+8],'little'); end=pos+8+n
        if end+(n%2)>len(raw): raise ValueError('Invalid WebP chunk')
        b=raw[pos+8:end]
        if tag in seen: raise ValueError('Duplicate WebP chunk')
        seen.add(tag)
        if tag==b'VP8X' and n==10 and not b[0]&0xc3 and b[1:4]==b'\x00'*3 and pos==12:
            b=bytes([b[0]&~0x2c])+b[1:]
            dims=(1+int.from_bytes(b[4:7],'little'),1+int.from_bytes(b[7:10],'little'))
        elif tag==b'VP8 ' and n>=10 and b[3:6]==b'\x9d\x01\x2a':
            if image_dims: raise ValueError('Multiple images')
            image_dims=(int.from_bytes(b[6:8],'little')&0x3fff,int.from_bytes(b[8:10],'little')&0x3fff)
        elif tag==b'VP8L' and n>=5 and b[0]==0x2f:
            if image_dims: raise ValueError('Multiple images')
            bits=int.from_bytes(b[1:5],'little'); image_dims=(1+(bits&0x3fff),1+((bits>>14)&0x3fff))
        elif tag in (b'ICCP',b'EXIF',b'XMP '):
            pos=end+(n%2)
            continue
        elif tag!=b'ALPH': raise ValueError('Unsupported WebP chunk or metadata')
        chunks.append(tag+len(b).to_bytes(4,'little')+b+(b'\x00' if len(b)%2 else b''))
        pos=end+(n%2)
    if pos!=len(raw) or not image_dims or (dims and dims!=image_dims) or not all(1<=x<=1200 for x in image_dims):
        raise ValueError('Invalid photo dimensions')
    payload=b'WEBP'+b''.join(chunks)
    return base64.b64encode(b'RIFF'+len(payload).to_bytes(4,'little')+payload).decode()
