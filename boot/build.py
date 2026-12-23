"""Pack Blender renders into the Android product's boot animation. Fully offline."""
import base64, os, struct, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright

here = Path(__file__).resolve().parent
out = here / 'bootanimation.zip'
desc = '960 288 30\np 1 0 part0 #000000\np 0 0 part1 #000000\n'

def sheet(name):
    data = (here / 'frames' / (str(name) + '.webp')).read_bytes()
    return 'data:image/webp;base64,' + base64.b64encode(data).decode('ascii')

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),
                                 args=['--no-sandbox','--disable-gpu'])
    page = browser.new_page()
    page.set_content('<canvas id="film" width="960" height="288"></canvas>')
    page.evaluate("""() => {
      const film=document.getElementById('film'),ctx=film.getContext('2d',{alpha:false});
      ctx.imageSmoothingEnabled=false;
      window.load=async (src,w,h) => {
        const img=new Image();img.src=src;await img.decode();
        if(img.naturalWidth!==w||img.naturalHeight!==h)throw Error('Invalid source size');
        window.sheet=img
      };
      window.frame=(i,loop) => {
        if(loop){
          ctx.drawImage(sheet,(i%6)*96,Math.floor(i/6)*48,96,48,432,204,96,48);
        }else{
          ctx.drawImage(sheet,(i%2)*960,Math.floor(i/2)*288,960,288,0,0,960,288);
        }
        return film.toDataURL('image/png').split(',')[1]
      }
    }""")
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        def put(name,data):
            z.writestr(zipfile.ZipInfo(name,(2026,1,1,0,0,0)),data)
        put('desc.txt',desc)
        for i in range(108):
            loop = i >= 60
            if i == 60:
                page.evaluate('src=>load(src,576,384)',sheet('lights'))
            elif not loop and i % 6 == 0:
                page.evaluate('src=>load(src,1920,864)',sheet(i//6))
            frame = page.evaluate('args=>frame(...args)',[i-60 if loop else i%6,loop])
            put(f'part{int(loop)}/{i:04d}.png',base64.b64decode(frame))
    browser.close()

with zipfile.ZipFile(out) as z:
    assert z.testzip() is None and z.read('desc.txt') == desc.encode()
    assert z.namelist()[1:] == [f'part{int(i>=60)}/{i:04d}.png' for i in range(108)]
    for entry in z.infolist()[1:]:
        data = z.read(entry)
        assert not entry.compress_type and data.startswith(b'\x89PNG\r\n\x1a\n')
        assert struct.unpack('>II',data[16:24]) == (960,288)
    assert len({z.getinfo(f'part1/{i:04d}.png').CRC for i in range(60,108)}) >= 40
print('Boot animation validated',out.stat().st_size)
