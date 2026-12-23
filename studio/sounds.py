"""Generate VΛRDEN's four original one-shot UI tones offline. Standard Python + FFmpeg."""
from pathlib import Path
import math, struct, subprocess

DEST=Path(__file__).resolve().parents[1]/'home/assets/sounds'
RATE=48000
# (seconds, peak amplitude, [(delay, note in Hz, decay, gain)])
CUES={
 'step':(.102,.102,[(0,659.255,.019,1),(.001,987.767,.016,.32),(.0006,329.628,.024,.52)]),
 'select':(.293,.172,[(0,493.883,.047,1),(.039,739.989,.062,.76),(.004,246.942,.054,.57)]),
 'back':(.227,.13,[(0,554.365,.037,.82),(.036,369.994,.043,1)]),
 'VardenLight':(.914,.24,[(0,329.628,.141,.88),(.035,493.883,.138,.76),(.096,659.255,.14,.67),(.193,987.767,.136,.3),(.06,246.942,.165,.42)])
}
def render(length,peak,notes):
 signal=[]
 for i in range(round(RATE*length)):
  t=i/RATE;sample=0.
  for start,hz,decay,gain in notes:
   a=t-start
   if a<0:continue
   phase=math.tau*hz*a+.035*(1-math.exp(-a/.008))
   attack=1-math.exp(-a/min(.006,decay*.09))
   sample+=gain*attack**2*math.exp(-a/decay)*(math.sin(phase)+.17*math.sin(phase*2.002+.16)*math.exp(-3*a/decay)+.043*math.sin(phase*3.013)*math.exp(-4*a/decay))
  signal.append(sample*math.sin(math.pi*.5*min(1,(length-t)/.018))**2)
 scale=peak*32767/max(map(abs,signal))
 return struct.pack('<%dh'%len(signal),*(round(v*scale) for v in signal))

if __name__=='__main__':
 DEST.mkdir(parents=True,exist_ok=True)
 for name,shape in CUES.items():
  samples=render(*shape)
  subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','s16le','-ar',str(RATE),'-ac','1','-i','pipe:0',
     '-map_metadata','-1','-c:a','libvorbis','-q:a','7','-flags:a','+bitexact','-fflags','+bitexact',
     '-metadata','title='+name,str(DEST/(name+'.ogg'))],input=samples,check=True)
