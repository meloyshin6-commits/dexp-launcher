"""Check the real Android screenshot before sending OK. Only for the offline 720p CI display."""
import shutil
import subprocess
import sys

ffmpeg=shutil.which("ffmpeg")
if not ffmpeg:
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()

def bright_pixels(path):
    # The settings control at top right is dark at rest and fills white
    # when selected. Ignore the clock and the neighbouring search button.
    region=subprocess.check_output([ffmpeg,'-loglevel','error','-i',path,
        '-vf','crop=46:51:1186:31','-frames:v','1','-pix_fmt','gray','-f','rawvideo','-'])
    if len(region)!=46*51:
        raise ValueError('Unexpected screenshot geometry')
    return sum(v>=230 for v in region)

before,after=map(bright_pixels,sys.argv[1:])
print('Bright pixels at Settings before/after a single Up:',before,after)
if not (before<300 and after>800):
    sys.exit('Settings did not receive focus, refusing to activate an unrelated tile')
