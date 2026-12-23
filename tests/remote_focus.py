"""Recognize the learned button and caption on an offline Android 12 display."""
import shutil
import subprocess
import sys

ffmpeg=shutil.which("ffmpeg")
if not ffmpeg:
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()

def capture(path):
    frame=subprocess.check_output([ffmpeg,'-loglevel','error','-i',path,
        '-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
    if len(frame)!=1280*720*3:
        raise ValueError('Expected 720p display')
    def roi(left,top,w,h):
        return b''.join(frame[i:i+3*w] for i in
                        ((y*1280+left)*3 for y in range(top,top+h)))
    # Remote from the Blender scene, plus its caption underneath.
    key=roi(274,368,60,54)
    label=roi(280,572,180,62)
    blue=sum(r+65<g and g>165 and b>183 for r,g,b in zip(key[0::3],key[1::3],key[2::3]))
    return key,label,blue

def distance(a,b):
    return sum(abs(x-y) for x,y in zip(a,b))/len(a)

expected,idle,pressed=map(capture,sys.argv[1:])
print('Wink highlight pixels during binding, idle probe and F5:',expected[2],idle[2],pressed[2])
if not (expected[2]>250 and idle[2]<80 and pressed[2]>250):
    sys.exit('Wink light did not turn on for the restored shortcut')
for i,name in enumerate(('button','caption')):
    before=distance(expected[i],idle[i])
    after=distance(expected[i],pressed[i])
    print('Wink',name,'mean absolute differences with binding screen:',round(before,2),round(after,2))
    if before<10 or after>4:
        sys.exit('Unexpected Wink '+name+' after cold boot')
