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
      // AOSP trim.txt. Keep a two-pixel black guard outside nonblack content,
      // align to multiples of four, and never rescale the artwork.
      const tile=document.createElement('canvas'),out=tile.getContext('2d',{alpha:false});
      window.frame=(i,loop) => {
        if(loop){
          ctx.drawImage(sheet,(i%6)*96,Math.floor(i/6)*48,96,48,432,204,96,48);
        }else{
          ctx.drawImage(sheet,(i%2)*960,Math.floor(i/2)*288,960,288,0,0,960,288);
        }
        const rgba=ctx.getImageData(0,0,960,288).data;
        let x=960,y=288,r=-1,b=-1;
        for(let v=0;v<288;v++){
          for(let u=0,idx=v*3840;u<960;u++,idx+=4){
            if(!(rgba[idx]|rgba[idx+1]|rgba[idx+2]))continue;
            x=Math.min(x,u);y=Math.min(y,v);r=Math.max(r,u);b=Math.max(b,v);
          }
        }
        if(r<0)x=y=r=b=0;
        x=Math.max(0,(x-2)&~3);y=Math.max(0,(y-2)&~3);
        const w=Math.min(960,(r+6)&~3)-x,h=Math.min(288,(b+6)&~3)-y;
        tile.width=w;tile.height=h;out.drawImage(film,x,y,w,h,0,0,w,h);
        return [tile.toDataURL('image/png').split(',')[1],w,h,x,y]

      }
    }""")
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        def put(name,data):
            z.writestr(zipfile.ZipInfo(name,(2026,1,1,0,0,0)),data)
        put('desc.txt',desc)
        trim=[[],[]]
        for i in range(108):
            loop = i >= 60
            if i == 60:
                page.evaluate('src=>load(src,576,384)',sheet('lights'))
            elif not loop and i % 6 == 0:
                page.evaluate('src=>load(src,1920,864)',sheet(i//6))
            frame,w,h,x,y = page.evaluate('args=>frame(...args)',[i-60 if loop else i%6,loop])
            trim[int(loop)].append(f'{w}x{h}+{x}+{y}\n')
            put(f'part{int(loop)}/{i:04d}.png',base64.b64decode(frame))
            if i in (59,107):
                put(f'part{int(loop)}/trim.txt',''.join(trim[int(loop)]))
    browser.close()

with zipfile.ZipFile(out) as z:
    assert z.testzip() is None and z.read('desc.txt') == desc.encode()
    assert len(z.infolist()) == 111
    for part,first,end in ((0,0,60),(1,60,108)):
        files=[f'part{part}/{i:04d}.png' for i in range(first,end)]
        assert [f for f in z.namelist() if f in files] == files
        sizes=z.read(f'part{part}/trim.txt').decode('ascii').splitlines()
        assert len(sizes)==len(files)
        pixels=0
        for path,rect in zip(files,sizes):
            w,h,x,y=map(int,rect.replace('x','+').split('+'))
            assert w>0 and h>0 and 0<=x<=960-w and 0<=y<=288-h
            data=z.read(path)
            assert not z.getinfo(path).compress_type and data.startswith(b'\x89PNG\r\n\x1a\n')
            assert struct.unpack('>II',data[16:24])==(w,h)
            pixels+=w*h
        print(f'part{part} {pixels} pixels, {pixels*4/1048576:.2f} MiB at 4 bytes/pixel')
        if part==1:assert pixels<960*288*48*.50
    assert len({z.getinfo(f'part1/{i:04d}.png').CRC for i in range(60,108)}) >= 40
print('Boot animation validated',out.stat().st_size)
