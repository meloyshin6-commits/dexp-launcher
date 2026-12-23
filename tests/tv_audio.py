"""Check the Android 12 TV overlay and product references independently from Home."""
from pathlib import Path
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[1]
tree=ET.parse(root/'overlay/frameworks/base/core/res/res/xml-television/audio_assets.xml').getroot()
assert tree.tag=='audio_assets' and tree.get('version')=='1.0'
mapping={a.attrib['id']:a.attrib['file'] for a in tree}
assert len(mapping)==len(tree)==11
expected={'FX_FOCUS_NAVIGATION_'+d:'Step' for d in ('UP','DOWN','LEFT','RIGHT')}
expected.update(FX_KEY_CLICK='Select',FX_BACK='Back')
mk=(root/'varden-product.mk').read_text()
assert 'PRODUCT_PACKAGE_OVERLAYS += vendor/varden/tv/overlay' in mk
for ident,name in expected.items():
    ogg='home/assets/sounds/'+name.lower()+'.ogg'
    assert mapping[ident]=='Varden'+name+'.ogg'
    assert 'vendor/varden/tv/'+ogg+':$(TARGET_COPY_OUT_PRODUCT)/media/audio/ui/'+mapping[ident] in mk
    assert (root/ogg).read_bytes().startswith(b'OggS')
assert all(mapping['FX_KEYPRESS_'+k.upper()]=='Keypress'+k+'.ogg'
           for k in ('Standard','Spacebar','Delete','Return','Invalid'))
assert 'ro.config.notification_sound?=VardenLight.ogg' in mk
print('PASS TV overlay has six navigation assignments, five unchanged keyboard effects')
