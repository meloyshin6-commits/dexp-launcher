"""Generate an ephemeral local H.264 stream for the CI emulator, never a product asset."""
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ffmpeg=shutil.which("ffmpeg")
if not ffmpeg:
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()

rate=int(sys.argv[2]) if len(sys.argv)>2 else 30
if rate not in (30,60):
    raise ValueError('Expected 30 or 60 fps')
count=rate*3//2

def block(width, height):
    raw=subprocess.check_output([ffmpeg,'-hide_banner','-loglevel','error','-f','lavfi',
        '-i',f'testsrc2=size={width}x{height}:rate={rate}','-frames:v',str(count),'-an',
        '-pix_fmt','yuv420p','-c:v','libx264','-preset','ultrafast','-crf','30',
        '-threads','2','-x264-params','keyint=120:bframes=0:repeat-headers=1:aud=1',
        '-f','h264','pipe:1'])
    starts=[m.start() for m in re.finditer(rb'\x00\x00\x00\x01\x09',raw)]+[len(raw)]
    assert len(starts)==count+1 and starts[0]==0, f'Expected {count} access units'
    frames=[raw[i:j] for i,j in zip(starts, starts[1:])]
    # Preserve parameter sets and the key frame in each in-band resolution switch.
    headers=[b'\x00\x00\x00\x01'+n for n in re.split(rb'\x00\x00\x00?\x01',frames[0]) if n]
    assert [n[4]&31 for n in headers[:3]]==[9,7,8]
    assert any(n[4]&31==5 for n in headers)
    return headers[1:3], frames

csd,small=block(1280,720)
_,large=block(1920,1080)
dest=Path(sys.argv[1])
dest.parent.mkdir(exist_ok=True,parents=True)
with dest.open('wb') as out:
    for unit in csd+small+large+small:
        assert 0<len(unit)<1024*1024
        out.write(struct.pack('>I',len(unit)))
        out.write(unit)
print(f'AVC fixture {rate} fps {count} + {count} + {count} frames,',dest.stat().st_size,'bytes')
