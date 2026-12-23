"""Generate product boot frames from the local JS canvas. No network."""
import base64,os,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
here=Path(__file__).parent
out=here/'bootanimation.zip'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'), args=['--no-sandbox','--disable-gpu'])
 page=b.new_page();page.set_content('<canvas id="film" width="720" height="224"></canvas>')
 page.add_script_tag(path=str(here/'scene.js'))
 with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
  def put(name,data):
   z.writestr(zipfile.ZipInfo(name,(2026,1,1,0,0,0)),data)
  put('desc.txt','720 224 30\np 1 0 part0 #050813\np 0 0 part1 #050813\n')
  for i in range(92):
   png=page.evaluate('i=>{frame(film,i);return film.toDataURL().split(",")[1]}',i)
   put(f'part{int(i>=44)}/{i:04d}.png',base64.b64decode(png))
 b.close()
with zipfile.ZipFile(out) as z:
 assert len(z.infolist())==93 and z.testzip() is None
 for entry in z.infolist()[1:]:
  assert not entry.compress_type and z.read(entry)[16:24]==bytes.fromhex('000002d0000000e0')
print('Boot animation validated',out.stat().st_size)
